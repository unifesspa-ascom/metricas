"""Valida e publica o artefato intermediario do catalogo (job gerar -> job publicar).

validar: o diretorio deve conter somente catalogo.json, com tamanho limitado, sem credenciais/URLs/textos longos e com a
estrutura completa produzida por gerar_catalogo.py (campos obrigatorios, tipos, estrutura interna, arquivos essenciais).
Blocos externos (execucoes, supabase) podem estar indisponiveis, mas so de forma identificada (disponivel=false + motivo).
Se um catalogo atual e informado, o artefato nao pode ser mais antigo nem muito menor que ele (artefato obsoleto/truncado).

publicar: a cada tentativa busca a main, valida o artefato contra o catalogo dela, descarta artefato obsoleto, commita somente
historico/data/catalogo.json sobre a main atual e faz push fast-forward (sem rebase, sem sobrescrever informacao mais nova).
Nao faz nenhuma requisicao a Meta.
Uso: catalogo_artefato.py validar DIR [--atual ARQUIVO] | publicar DIR [--repo REPO]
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


def publicar(pasta, repo, tentativas=4, espera=5):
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
            (repo / ALVO).write_text(novo, encoding="utf-8")
            git(repo, "add", ALVO)
            exige(git(repo, "diff", "--cached", "--name-only").splitlines() == [ALVO], "escopo_do_commit")
            git(repo, "commit", "-q", "-m", "chore: atualiza catalogo de fontes")
            ANTES_DO_PUSH()
            git(repo, "push", "origin", "HEAD:refs/heads/main", env=env)
            print("catalogo: publicado")
            return "publicado"
        except ValueError as e:
            if str(e) in ("artefato_obsoleto", "artefato_truncado") or not str(e).startswith("git_"):
                raise
            print("catalogo: tentativa %d falhou (%s)" % (n, e), file=sys.stderr)
            time.sleep(espera * n)
    erro("sem_publicacao")


def main(argv=None):
    a = sys.argv[1:] if argv is None else list(argv)
    try:
        if len(a) >= 2 and a[0] == "validar":
            atual = None
            if "--atual" in a:
                atual = carregar_atual(a[a.index("--atual") + 1])
            validar(a[1], atual)
            print("catalogo: artefato valido")
            return 0
        if len(a) >= 2 and a[0] == "publicar":
            repo = a[a.index("--repo") + 1] if "--repo" in a else "."
            try:
                publicar(a[1], repo)
            except ValueError as e:
                if str(e) in ("artefato_obsoleto", "artefato_truncado"):
                    print("catalogo: artefato descartado (%s); a main ja tem informacao mais atual ou integra" % e)
                    return 0 if str(e) == "artefato_obsoleto" else 1
                raise
            return 0
        print("uso: catalogo_artefato.py validar DIR [--atual ARQ] | publicar DIR [--repo REPO]", file=sys.stderr)
        return 2
    except Exception as e:
        print("catalogo: artefato rejeitado (" + type(e).__name__ + ": " + str(e) + ")", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
