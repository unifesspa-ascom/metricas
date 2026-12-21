"""Valida e publica o artefato intermediario do catalogo (job gerar -> job publicar).

validar: o diretorio deve conter somente catalogo.json, com tamanho limitado, sem credenciais/URLs/textos longos e com a
estrutura completa produzida por gerar_catalogo.py (campos obrigatorios, tipos, estrutura interna, arquivos essenciais).
Blocos externos (execucoes, supabase) podem estar indisponiveis, mas so de forma identificada (disponivel=false + motivo).
Se um catalogo atual e informado, o artefato nao pode ser mais antigo nem muito menor que ele (artefato obsoleto/truncado).

publicar: a cada tentativa busca a main, valida o artefato contra o catalogo dela, descarta artefato obsoleto, commita somente
historico/data/catalogo.json sobre a main atual e faz push fast-forward (sem rebase, sem sobrescrever informacao mais nova).
Nao faz nenhuma requisicao a Meta.
Inventario: o artefato e confrontado com os arquivos *.json que existiam na main no commit em que foi gerado (--base) e com a
main atual. Omitir arquivo que existe na main, listar arquivo que nao existia ou divergir do conteudo real (bytes/json_valido)
bloqueia a publicacao; arquivos novos depois da geracao e remocoes legitimas depois da geracao sao tolerados e registrados.
Saida: se GITHUB_OUTPUT existir, grava resultado=publicado|inalterado|obsoleto (o job so tem sucesso nesses tres casos).
Uso: catalogo_artefato.py validar DIR [--atual ARQUIVO] [--repo REPO --base SHA] | publicar DIR --base SHA [--repo REPO]
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

MAX_BYTES = 1_000_000
ALVO = "historico/data/catalogo.json"
CHAVES = {"arquivos", "ausentes_esperados", "cobertura", "execucoes", "fuso", "gerado_em", "schema_version", "supabase"}
ESSENCIAIS = ("dados/contas.json", "dados/metricas.json", "dados/posts.json", "dados/stories.json")
SENSIVEL = re.compile(r"access_token|authorization|bearer\s|secret|password|https?://|\bEAA[A-Za-z0-9]{8,}|\bghp_|\bgithub_pat_", re.I)
TS = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\Z")
MOTIVO = re.compile(r"[a-z_]{3,60}\Z")
FRACAO_MINIMA = 0.5   # um catalogo com menos da metade dos arquivos do atual e tratado como truncado
ANTES_DO_PUSH = lambda: None   # gancho de teste (simula a main avancando entre buscar e publicar)


def erro(codigo):
    raise ValueError(codigo)


def exige(cond, codigo):
    if not cond:
        erro(codigo)


def textos(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from textos(k)
            yield from textos(x)
    elif isinstance(v, list):
        for x in v:
            yield from textos(x)


def eint(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def etexto(v):
    return isinstance(v, str) and bool(v)


def opt(v, f):
    return v is None or f(v)


def instante(v):
    if not (isinstance(v, str) and TS.match(v)):
        return None
    try:
        return dt.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def validar_arquivos(lista):
    exige(isinstance(lista, list) and lista, "arquivos")
    vistos = set()
    for a in lista:
        exige(isinstance(a, dict), "arquivos_item")
        exige(etexto(a.get("caminho")) and etexto(a.get("nome")) and a["caminho"].rsplit("/", 1)[-1] == a["nome"], "arquivos_nome")
        exige(a["caminho"] not in vistos and not a["caminho"].startswith(("/", "..")) and ".." not in a["caminho"].split("/"), "arquivos_caminho")
        vistos.add(a["caminho"])
        exige(eint(a.get("bytes")) and isinstance(a.get("json_valido"), bool), "arquivos_tipos")
        exige(opt(a.get("coletado_em"), etexto) and opt(a.get("registros"), eint) and a.get("precisao") in (None, "dia", "hora")
              and opt(a.get("campo_data"), etexto), "arquivos_campos")
        exige({"caminho", "nome", "bytes", "json_valido", "coletado_em", "registros", "precisao", "campo_data"} <= set(a), "arquivos_chaves")
    exige(set(ESSENCIAIS) <= vistos, "arquivos_essenciais")
    return vistos


def validar_bloco(b, nome, itens):
    exige(isinstance(b, dict) and isinstance(b.get("disponivel"), bool), nome + "_estrutura")
    exige(isinstance(b.get(itens), dict) and opt(b.get("obtido_em"), etexto), nome + "_itens")
    if b["disponivel"]:
        exige("motivo" not in b and instante(b.get("obtido_em")) and b[itens], nome + "_disponivel")
        for k, v in b[itens].items():
            exige(etexto(k) and isinstance(v, dict), nome + "_item")
            if itens == "workflows":
                exige({"estado", "cadencia", "ocorrencias"} <= set(v) and isinstance(v["ocorrencias"], list), nome + "_workflow")
            else:
                exige(eint(v.get("linhas")) and isinstance(v.get("periodos"), list) and opt(v.get("ultima_sincronizacao"), etexto), nome + "_tabela")
    else:
        # indisponibilidade legitima de fonte externa: aceita, mas sempre identificada por um motivo
        exige(isinstance(b.get("motivo"), str) and MOTIVO.match(b["motivo"]), nome + "_motivo")


def validar_cobertura(c):
    exige(isinstance(c, dict) and etexto(c.get("aviso")) and etexto(c.get("desde")), "cobertura")
    exige(isinstance(c.get("periodos"), list) and c["periodos"] and all(etexto(p) for p in c["periodos"]), "cobertura_periodos")
    exige(isinstance(c.get("linhas"), list) and c["linhas"], "cobertura_linhas")
    for l in c["linhas"]:
        exige(isinstance(l, dict) and etexto(l.get("id")) and etexto(l.get("nome")) and isinstance(l.get("celulas"), dict) and l["celulas"], "cobertura_linha")
        exige(all(isinstance(x, dict) and etexto(x.get("estado")) for x in l["celulas"].values()), "cobertura_celula")


def validar_documento(doc):
    exige(isinstance(doc, dict) and set(doc) == CHAVES, "chaves")
    exige(doc["schema_version"] == 1 and not isinstance(doc["schema_version"], bool) and doc["fuso"] == "America/Sao_Paulo", "esquema")
    exige(instante(doc["gerado_em"]) is not None, "gerado_em")
    caminhos = validar_arquivos(doc["arquivos"])
    exige(isinstance(doc["ausentes_esperados"], list) and all(etexto(x) for x in doc["ausentes_esperados"]), "ausentes_esperados")
    validar_bloco(doc["execucoes"], "execucoes", "workflows")
    validar_bloco(doc["supabase"], "supabase", "tabelas")
    validar_cobertura(doc["cobertura"])
    for t in textos(doc):
        exige(len(t) <= 400 and not SENSIVEL.search(t), "conteudo")
    return caminhos


def ler(pasta):
    pasta = Path(pasta)
    exige(pasta.is_dir() and not pasta.is_symlink(), "pasta_invalida")
    exige(sorted(p.name for p in pasta.iterdir()) == ["catalogo.json"], "arquivos_inesperados")
    arq = pasta / "catalogo.json"
    exige(arq.is_file() and not arq.is_symlink(), "arquivo_invalido")
    bruto = arq.read_bytes()
    exige(0 < len(bruto) <= MAX_BYTES, "tamanho")
    return json.loads(bruto.decode("utf-8"))


def comparar_com_atual(doc, atual):
    """Artefato nao pode ser mais antigo nem encolher drasticamente em relacao ao catalogo ja publicado."""
    exige(instante(doc["gerado_em"]) >= instante(atual["gerado_em"]), "artefato_obsoleto")
    exige(len(doc["arquivos"]) >= FRACAO_MINIMA * len(atual["arquivos"]), "artefato_truncado")


def validar(pasta, atual=None):
    doc = ler(pasta)
    validar_documento(doc)
    if atual is not None:
        comparar_com_atual(doc, atual)
    return doc


def carregar_atual(arquivo):
    try:
        doc = json.loads(Path(arquivo).read_text(encoding="utf-8"))
        validar_documento(doc)
        return doc
    except (OSError, ValueError):
        return None   # catalogo atual ausente/invalido: nada mais novo a proteger


# ---------- inventario contra a main ----------

HEX40 = re.compile(r"[0-9a-f]{40}\Z")


def diretorios():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gerar_catalogo import DIRETORIOS
    return DIRETORIOS


def inventario_git(repo, rev):
    """Caminhos *.json diretamente nas pastas inventariadas (mesma regra de gerar_catalogo.inventariar_arquivos)."""
    pastas = diretorios()
    saida = set()
    texto = git(repo, "ls-tree", "-r", "--name-only", rev, "--", *pastas)
    for rel in texto.splitlines():
        pasta, _, nome = rel.rpartition("/")
        if pasta in pastas and nome.endswith(".json") and rel != ALVO:
            saida.add(rel)
    return saida


def ids(repo, rev, caminhos):
    """Identificador de conteudo (sha do blob) de cada caminho em rev; ausentes ficam de fora."""
    if not caminhos:
        return {}
    saida = {}
    for linha in git(repo, "ls-tree", "-r", rev, "--", *sorted(caminhos)).splitlines():
        meta, _, rel = linha.partition("\t")
        saida[rel] = meta.split()[2]
    return saida


def blob(repo, rev, rel):
    r = subprocess.run(["git", "cat-file", "blob", rev + ":" + rel], cwd=repo, capture_output=True)
    exige(r.returncode == 0, "inventario_blob")
    return r.stdout


def verificar_inventario(doc, repo, base, relatorio=None):
    """Confronta o catalogo candidato com a main: omissao de arquivo existente, arquivo inexistente listado e entrada
    divergente do conteudo real bloqueiam; novos/removidos depois da geracao sao tolerados e registrados em `relatorio`."""
    exige(isinstance(base, str) and HEX40.match(base), "base_invalida")
    r = subprocess.run(["git", "cat-file", "-e", base + "^{commit}"], cwd=repo, capture_output=True)
    exige(r.returncode == 0, "base_ausente")
    na_base, agora = inventario_git(repo, base), inventario_git(repo, "HEAD")
    listados = {a["caminho"]: a for a in doc["arquivos"]}
    exige(not (set(listados) - na_base), "inventario_fantasma")                      # lista arquivo que nao existia na main
    omitidos = na_base - set(listados)
    exige(not (omitidos & agora), "inventario_omitido")                               # omite arquivo que existe na main
    for rel, item in listados.items():
        bruto = blob(repo, base, rel)
        try:
            json.loads(bruto.decode("utf-8")); valido = True
        except (ValueError, UnicodeDecodeError):
            valido = False
        exige(item["bytes"] == len(bruto) and item["json_valido"] is valido, "inventario_divergente")   # existente, mas invalido/incompleto
        exige(valido or (item.get("registros") is None and item.get("coletado_em") is None), "inventario_divergente")
    # Evidencia desatualizada: o catalogo descreve o conteudo em `base`. Se algum arquivo listado mudou na main depois da
    # geracao (comparado pelo sha do blob, nao pelo tamanho: mudancas de mesmo tamanho tambem contam), o catalogo estaria
    # publicando metadados antigos como atuais. Descarta (a mudanca em si dispara nova geracao; o cron de 3 h tambem).
    antes, depois = ids(repo, base, listados), ids(repo, "HEAD", listados)
    alterados = sorted(rel for rel in listados if rel in depois and depois[rel] != antes.get(rel))
    if relatorio is not None:
        relatorio["alterados_apos_geracao"] = alterados
    exige(not alterados, "evidencia_desatualizada")
    if relatorio is not None:
        relatorio.update(novos_apos_geracao=sorted(agora - na_base), removidos_apos_geracao=sorted(set(listados) - agora),
                         omitidos_removidos=sorted(omitidos - agora))
    return doc


# ---------- publicacao ----------

def git(repo, *args, env=None, entrada=None):
    r = subprocess.run(["git", *args], cwd=repo, env=env, input=entrada, capture_output=True, text=True)
    if r.returncode:
        erro("git_" + args[0])
    return r.stdout.strip()


def auth_env():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from posts_workflow_guard import auth_environment
    return auth_environment(os.environ)


def publicar(pasta, repo, base, tentativas=4, espera=5):
    repo = Path(repo)
    env = auth_env()
    git(repo, "config", "user.name", "github-actions[bot]")
    git(repo, "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    for n in range(1, tentativas + 1):
        try:
            git(repo, "fetch", "--no-tags", "origin", "refs/heads/main", env=env)
            git(repo, "reset", "-q", "--hard", "FETCH_HEAD")   # sempre sobre a main atual; nada local a preservar
            atual = carregar_atual(repo / ALVO)
            doc = validar(pasta, atual)   # obsoleto/truncado => ValueError => nao publica
            novo = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
            if atual is not None and (repo / ALVO).read_text(encoding="utf-8") == novo:
                print("catalogo: identico ao da main; nada a publicar")
                return "inalterado"
            rel = {}
            verificar_inventario(doc, repo, base, rel)   # nao publica catalogo que omita/invente arquivos da main
            for k, v in rel.items():
                if v:
                    print("catalogo: %s: %s" % (k, ", ".join(v)))
            (repo / ALVO).write_text(novo, encoding="utf-8")
            git(repo, "add", ALVO)
            exige(git(repo, "diff", "--cached", "--name-only").splitlines() == [ALVO], "escopo_do_commit")
            git(repo, "commit", "-q", "-m", "chore: atualiza catalogo de fontes")
            ANTES_DO_PUSH()
            git(repo, "push", "origin", "HEAD:refs/heads/main", env=env)
            print("catalogo: publicado")
            return "publicado"
        except ValueError as e:
            if not str(e).startswith("git_"):
                raise
            print("catalogo: tentativa %d falhou (%s)" % (n, e), file=sys.stderr)
            time.sleep(espera * n)
    erro("sem_publicacao")


def saida(**pares):
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            for k, v in pares.items():
                f.write("%s=%s\n" % (k, v))


def opcao(a, nome, padrao=None):
    return a[a.index(nome) + 1] if nome in a else padrao


def main(argv=None):
    a = sys.argv[1:] if argv is None else list(argv)
    try:
        if len(a) >= 2 and a[0] == "validar":
            atual = carregar_atual(opcao(a, "--atual")) if "--atual" in a else None
            doc = validar(a[1], atual)
            if "--base" in a:
                verificar_inventario(doc, opcao(a, "--repo", "."), opcao(a, "--base"))
            print("catalogo: artefato valido")
            return 0
        if len(a) >= 2 and a[0] == "publicar":
            try:
                resultado = publicar(a[1], opcao(a, "--repo", "."), opcao(a, "--base"))
            except ValueError as e:
                if str(e) in ("artefato_obsoleto", "evidencia_desatualizada"):
                    print("catalogo: artefato descartado (%s): a main tem catalogo mais recente ou arquivos alterados depois da geracao; nada foi publicado" % e)
                    saida(resultado="obsoleto")
                    return 0
                raise
            saida(resultado=resultado)
            return 0
        print("uso: catalogo_artefato.py validar DIR [--atual ARQ] [--repo R --base SHA] | publicar DIR --base SHA [--repo REPO]", file=sys.stderr)
        return 2
    except Exception as e:
        print("catalogo: artefato rejeitado (" + type(e).__name__ + ": " + str(e) + ")", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
