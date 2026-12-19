"""Backup institucional: pg_dump (formato custom) -> verificação -> criptografia com age (chave PÚBLICA) -> manifesto -> política de retenção.
Nenhuma credencial é lida ou gravada aqui: a conexão vem de variável de ambiente PG* / DSN passada pelo ambiente de execução e a chave
privada de recuperação NUNCA entra neste módulo (só a chave pública age). O envio ao Google Drive é feito pelo workflow (rclone)."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess

PADRAO = re.compile(r"^inst-(\d{8}T\d{6}Z)\.dump\.age$")
DIARIAS, MENSAIS = 30, 12


def nome_arquivo(agora):
    return "inst-" + agora.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".dump.age"


def _data(nome):
    m = PADRAO.match(nome)
    return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc) if m else None


def politica_retencao(nomes, diarias=DIARIAS, mensais=MENSAIS):
    """Retorna {'manter': [...], 'remover': [...]}: as `diarias` mais recentes (uma por dia) + o mais recente de cada um dos `mensais` meses mais recentes.
    Nomes fora do padrão nunca são removidos (podem ser de outra pessoa)."""
    validos = sorted((n for n in nomes if _data(n)), key=_data, reverse=True)
    por_dia, por_mes = {}, {}
    for n in validos:
        d = _data(n)
        por_dia.setdefault(d.date(), n)
        por_mes.setdefault((d.year, d.month), n)
    manter = set(list(por_dia.values())[:diarias]) | set(list(por_mes.values())[:mensais])
    return {"manter": sorted(n for n in nomes if n in manter or not _data(n)), "remover": sorted(n for n in validos if n not in manter)}


def _sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def executar(destino, destinatario_age, agora=None, pg_dump="pg_dump", conexao_args=(), age="age", pg_restore="pg_restore"):
    """Gera <destino>/inst-<UTC>.dump.age e o manifesto .json. Falha (exceção) se o dump não for legível ou a criptografia falhar.
    O dump NÃO criptografado existe só em diretório temporário privado e é apagado antes de retornar."""
    if not destinatario_age or not destinatario_age.startswith("age1"):
        raise ValueError("Informe a chave PÚBLICA age do destinatário (age1...)")
    agora = agora or dt.datetime.now(dt.timezone.utc)
    destino = pathlib.Path(destino); destino.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / ("inst-bkp-" + os.urandom(6).hex()); tmp.mkdir(mode=0o700)
    try:
        bruto = tmp / "dump"
        subprocess.run([pg_dump, "-Fc", "--no-owner", "-n", "inst_raw", "-n", "inst_core", "-n", "inst_hom", "-f", str(bruto), *conexao_args], check=True, capture_output=True)
        lista = subprocess.run([pg_restore, "-l", str(bruto)], check=True, capture_output=True, text=True).stdout
        itens = sum(1 for l in lista.splitlines() if l and not l.startswith(";"))
        if itens == 0:
            raise RuntimeError("Dump vazio: nenhum objeto institucional")
        saida = destino / nome_arquivo(agora)
        subprocess.run([age, "-r", destinatario_age, "-o", str(saida), str(bruto)], check=True, capture_output=True)
        manifesto = {"arquivo": saida.name, "sha256_criptografado": _sha256(saida), "bytes": saida.stat().st_size, "objetos_no_dump": itens,
                     "gerado_em_utc": agora.astimezone(dt.timezone.utc).isoformat(), "formato": "pg_dump -Fc + age", "esquemas": ["inst_raw", "inst_core", "inst_hom"]}
        (destino / (saida.name + ".json")).write_text(json.dumps(manifesto, indent=1))
        return manifesto
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


MAX_REMOCOES = 5


def plano_remocao(remotos, novo, verificado, maximo=MAX_REMOCOES):
    """Retenção segura: só remove algo se o arquivo NOVO está no destino E teve a integridade conferida lá (`verificado`).
    Falha de envio ou conferência => lista vazia (nenhum backup anterior é apagado). Limita remoções por execução."""
    if not verificado or novo not in set(remotos):
        return []
    return politica_retencao(list(remotos))["remover"][:maximo]


def verificar_arquivo(caminho, manifesto):
    """Integridade do arquivo criptografado contra o manifesto (não exige a chave privada)."""
    caminho = pathlib.Path(caminho)
    return caminho.stat().st_size == manifesto["bytes"] and _sha256(caminho) == manifesto["sha256_criptografado"]


def frescor(manifestos_utc, agora, max_horas=36):
    """Alerta independente: True se o backup mais recente tem até `max_horas` horas."""
    if not manifestos_utc:
        return False
    return (agora - max(manifestos_utc)).total_seconds() <= max_horas * 3600
