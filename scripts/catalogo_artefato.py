"""Valida o artefato intermediario do catalogo (job gerar -> job publicar).

O diretorio deve conter somente catalogo.json: JSON valido, objeto com as chaves conhecidas do catalogo,
tamanho limitado e sem credenciais, URLs ou textos longos. Nao faz rede nem escreve nada.
Uso: python scripts/catalogo_artefato.py validar DIR
"""
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 1_000_000
CHAVES = {"arquivos", "ausentes_esperados", "cobertura", "execucoes", "fuso", "gerado_em", "schema_version", "supabase"}
SENSIVEL = re.compile(r"access_token|authorization|bearer\s|secret|password|https?://|\bEAA[A-Za-z0-9]{8,}|\bghp_|\bgithub_pat_", re.I)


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


def validar(pasta):
    pasta = Path(pasta)
    if not pasta.is_dir() or pasta.is_symlink():
        raise ValueError("pasta_invalida")
    if sorted(p.name for p in pasta.iterdir()) != ["catalogo.json"]:
        raise ValueError("arquivos_inesperados")
    arq = pasta / "catalogo.json"
    if not arq.is_file() or arq.is_symlink():
        raise ValueError("arquivo_invalido")
    bruto = arq.read_bytes()
    if not 0 < len(bruto) <= MAX_BYTES:
        raise ValueError("tamanho")
    doc = json.loads(bruto.decode("utf-8"))
    if not isinstance(doc, dict) or doc.get("schema_version") != 1 or not set(doc) <= CHAVES:
        raise ValueError("esquema")
    for t in textos(doc):
        if len(t) > 400 or SENSIVEL.search(t):
            raise ValueError("conteudo")
    return doc


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] != "validar":
        print("uso: catalogo_artefato.py validar DIR", file=sys.stderr)
        return 2
    try:
        validar(argv[1])
    except Exception as e:
        print("catalogo: artefato rejeitado (" + type(e).__name__ + ": " + str(e) + ")", file=sys.stderr)
        return 1
    print("catalogo: artefato valido")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
