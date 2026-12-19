"""Backup institucional: pg_dump (formato custom) -> validação por restauração -> criptografia com age (chave PÚBLICA) -> manifesto.
Nenhuma credencial é lida ou gravada aqui: a conexão vem de variáveis PG* do ambiente de execução e a chave privada de recuperação
NUNCA entra neste módulo (só a chave pública age). Quem agenda, guarda o artefato diário e registra o arquivo mensal é o repositório
privado de backup (modelo em backup-repo/)."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess

ESQUEMAS = ("inst_raw", "inst_core", "inst_hom")
PADRAO = re.compile(r"^inst-(\d{8}T\d{6}Z)\.dump\.age$")
PADRAO_MENSAL = re.compile(r"^inst-(\d{6})\.dump\.age$")
LIMITE_FRESCOR_HORAS = 36
# Alertas de crescimento (bytes). O plano gratuito do GitHub limita artefatos+pacotes a 500 MB por conta/organização, compartilhados com outros usos.
AVISO_REPO_MB, CRITICO_REPO_MB = 300, 800
AVISO_ARTEFATOS_MB, CRITICO_ARTEFATOS_MB = 150, 300


def nome_arquivo(agora):
    return "inst-" + agora.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".dump.age"


def nome_mensal(agora):
    return "inst-" + agora.astimezone(dt.timezone.utc).strftime("%Y%m") + ".dump.age"


def _data(nome):
    m = PADRAO.match(nome)
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc) if m else None


def mensal_pendente(nomes_existentes, agora):
    """True se ainda NÃO existe o arquivo mensal do mês corrente (qualquer execução válida do mês pode criá-lo; nunca duplica)."""
    return nome_mensal(agora) not in set(nomes_existentes)


def _sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


# ---------- assinatura do banco (para provar que a restauração é fiel) ----------
_ACL = re.compile(r"/[^,}]+")      # remove "/quem-concedeu": ao restaurar com outro usuário, o concedente muda e o resto não


def assinatura(cur):
    """Impressão digital determinística do conteúdo e da estrutura dos esquemas inst_*: dados por tabela, funções (corpo, search_path,
    permissões), permissões de tabelas/sequências/esquemas, índices, gatilhos, visões, restrições, valor das sequências e permissões padrão."""
    q = lambda s, a=None: (cur.execute(s, a), cur.fetchall())[1]
    esq = list(ESQUEMAS)
    sig = {}
    for sch, tab in q("select schemaname, tablename from pg_tables where schemaname = any(%s) order by 1,2", (esq,)):
        cur.execute(f'select count(*), coalesce(md5(string_agg(x::text, \'|\' order by x::text)), \'\') from "{sch}"."{tab}" x')
        sig[f"dados:{sch}.{tab}"] = list(cur.fetchone())
    sig["funcoes"] = q("""select p.oid::regprocedure::text, coalesce(p.proacl::text,''), coalesce(p.proconfig::text,''), md5(p.prosrc), p.prosecdef::text
                          from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname = any(%s) and p.prokind='f' order by 1""", (esq,))
    sig["acl_relacoes"] = q("select c.oid::regclass::text, c.relkind::text, coalesce(c.relacl::text,'') from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname = any(%s) and c.relkind in ('r','v','S') order by 1", (esq,))
    sig["acl_esquemas"] = q("select nspname, coalesce(nspacl::text,'') from pg_namespace where nspname = any(%s) order by 1", (esq,))
    sig["indices"] = q("select schemaname, tablename, indexdef from pg_indexes where schemaname = any(%s) order by 1,2,3", (esq,))
    sig["gatilhos"] = q("""select t.tgrelid::regclass::text, t.tgname, pg_get_triggerdef(t.oid), t.tgenabled::text from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace
                           where n.nspname = any(%s) and not t.tgisinternal order by 1,2""", (esq,))
    sig["visoes"] = q("select schemaname||'.'||viewname, md5(definition) from pg_views where schemaname = any(%s) order by 1", (esq,))
    sig["restricoes"] = q("select c.conrelid::regclass::text, c.conname, pg_get_constraintdef(c.oid) from pg_constraint c join pg_namespace n on n.oid=c.connamespace where n.nspname = any(%s) order by 1,2", (esq,))
    sig["sequencias"] = q("select schemaname||'.'||sequencename, coalesce(last_value::text,'-') from pg_sequences where schemaname = any(%s) order by 1", (esq,))
    sig["acl_padrao"] = q("select coalesce(n.nspname,'*'), d.defaclobjtype::text, coalesce(d.defaclacl::text,'') from pg_default_acl d left join pg_namespace n on n.oid=d.defaclnamespace where n.nspname = any(%s) order by 1,2", (esq,))
    return json.loads(json.dumps(sig, default=str))


def _sem_concedente(valor):
    return _ACL.sub("", valor) if isinstance(valor, str) else valor


def comparar(origem, restaurado):
    """Lista de divergências entre duas assinaturas (vazia = restauração fiel). Ignora apenas o 'concedente' das permissões."""
    def norm(sig):
        out = {}
        for k, v in sig.items():
            if k.startswith("acl_") or k == "funcoes":
                out[k] = [[_sem_concedente(c) for c in lin] for lin in v]
            else:
                out[k] = v
        return out
    a, b = norm(origem), norm(restaurado)
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def criar_validador(origem_cur, admin_temp, papeis_sql, pg_restore="pg_restore"):
    """Validador por restauração de prova: cria os papéis e um banco TEMPORÁRIO no servidor `admin_temp` (conninfo libpq de um servidor local
    descartável, nunca o de produção), restaura o dump e compara a assinatura com a da origem. Qualquer divergência levanta RuntimeError."""
    import psycopg2
    from psycopg2.extensions import make_dsn

    def validar(dump):
        nome = "bkp_val_" + os.urandom(4).hex()
        adm = psycopg2.connect(admin_temp); adm.autocommit = True
        try:
            adm.cursor().execute(papeis_sql)
            adm.cursor().execute(f'create database "{nome}"')
            try:
                subprocess.run([pg_restore, "--no-owner", "-d", make_dsn(admin_temp, dbname=nome), str(dump)], check=True, capture_output=True)
                rc = psycopg2.connect(make_dsn(admin_temp, dbname=nome))
                try:
                    dif = comparar(assinatura(origem_cur), assinatura(rc.cursor()))
                finally:
                    rc.close()
                if dif:
                    raise RuntimeError("Restauração de prova divergente em: " + ", ".join(dif))
            finally:
                adm.cursor().execute(f'drop database if exists "{nome}" with (force)')
        finally:
            adm.close()
    return validar


def executar(destino, destinatario_age, agora=None, pg_dump="pg_dump", conexao_args=(), age="age", pg_restore="pg_restore", validar=None):
    """Gera <destino>/inst-<UTC>.dump.age e o manifesto .json. Falha (exceção) se o dump não for legível, se `validar(dump)` recusar
    ou se a criptografia falhar. O dump NÃO criptografado existe só em diretório temporário privado e é apagado antes de retornar.
    `validar` (opcional) recebe o caminho do dump e deve lançar exceção se a restauração de prova não for fiel."""
    if not destinatario_age or not destinatario_age.startswith("age1"):
        raise ValueError("Informe a chave PÚBLICA age do destinatário (age1...)")
    agora = agora or dt.datetime.now(dt.timezone.utc)
    destino = pathlib.Path(destino); destino.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / ("inst-bkp-" + os.urandom(6).hex()); tmp.mkdir(mode=0o700)
    try:
        bruto = tmp / "dump"
        subprocess.run([pg_dump, "-Fc", "--no-owner", *[x for e in ESQUEMAS for x in ("-n", e)], "-f", str(bruto), *conexao_args], check=True, capture_output=True)
        lista = subprocess.run([pg_restore, "-l", str(bruto)], check=True, capture_output=True, text=True).stdout
        itens = sum(1 for l in lista.splitlines() if l and not l.startswith(";"))
        if itens == 0:
            raise RuntimeError("Dump vazio: nenhum objeto institucional")
        if validar:
            validar(bruto)
        saida = destino / nome_arquivo(agora)
        subprocess.run([age, "-r", destinatario_age, "-o", str(saida), str(bruto)], check=True, capture_output=True)
        with open(saida, "rb") as f:
            if not f.read(21).startswith(b"age-encryption.org/v1"):
                raise RuntimeError("Arquivo criptografado inválido")
        manifesto = {"arquivo": saida.name, "sha256_criptografado": _sha256(saida), "bytes": saida.stat().st_size, "objetos_no_dump": itens,
                     "gerado_em_utc": agora.astimezone(dt.timezone.utc).isoformat(), "formato": "pg_dump -Fc + age", "esquemas": list(ESQUEMAS),
                     "validado_por_restauracao": bool(validar)}
        (destino / (saida.name + ".json")).write_text(json.dumps(manifesto, indent=1))
        return manifesto
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verificar_arquivo(caminho, manifesto):
    """Integridade do arquivo criptografado contra o manifesto (não exige a chave privada)."""
    caminho = pathlib.Path(caminho)
    return caminho.stat().st_size == manifesto["bytes"] and _sha256(caminho) == manifesto["sha256_criptografado"]


def frescor(datas_utc, agora, max_horas=LIMITE_FRESCOR_HORAS):
    """True se o backup mais recente tem até `max_horas` horas."""
    if not datas_utc:
        return False
    return (agora - max(datas_utc)).total_seconds() <= max_horas * 3600


def avaliar_estado(estado):
    """Alertas do monitor independente. `estado`: {agora, ultimo_sucesso, ultima_falha_sem_sucesso_posterior, mensais:[nomes], repo_bytes, artefatos_bytes}
    (datas em ISO-8601 UTC). Retorna lista de mensagens; vazia = tudo certo."""
    agora = dt.datetime.fromisoformat(estado["agora"])
    alertas = []
    ult = estado.get("ultimo_sucesso")
    if not ult:
        alertas.append("Nenhum backup diário bem-sucedido encontrado.")
    elif (agora - dt.datetime.fromisoformat(ult)).total_seconds() > LIMITE_FRESCOR_HORAS * 3600:
        alertas.append(f"Backup desatualizado: último sucesso em {ult} (limite de {LIMITE_FRESCOR_HORAS} h).")
    if estado.get("ultima_falha_sem_sucesso_posterior"):
        alertas.append("A última execução do backup falhou e ainda não houve sucesso depois dela.")
    if agora.day >= 5 and mensal_pendente(estado.get("mensais", []), agora):
        alertas.append(f"Backup mensal de {agora:%Y-%m} ainda não registrado (esperado até o dia 5).")
    mb = lambda b: b / (1024 * 1024)
    r, a = mb(estado.get("repo_bytes", 0)), mb(estado.get("artefatos_bytes", 0))
    if r >= CRITICO_REPO_MB: alertas.append(f"Repositório de backup com {r:.0f} MB (crítico, limite recomendado pelo GitHub: 1 GB).")
    elif r >= AVISO_REPO_MB: alertas.append(f"Repositório de backup com {r:.0f} MB (atenção).")
    if a >= CRITICO_ARTEFATOS_MB: alertas.append(f"Artefatos do backup com {a:.0f} MB (crítico: a cota gratuita de 500 MB é compartilhada com outros usos da organização).")
    elif a >= AVISO_ARTEFATOS_MB: alertas.append(f"Artefatos do backup com {a:.0f} MB (atenção).")
    return alertas
