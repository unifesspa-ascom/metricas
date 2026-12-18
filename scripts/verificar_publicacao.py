#!/usr/bin/env python3
"""Confere se o catálogo publicado no GitHub Pages acompanha o gerado na main (E6).

Somente leitura de um arquivo público. Não usa credenciais. Não falha o workflow: o painel funciona
sem o catálogo, e um atraso do Pages não deve gerar commits nem novas execuções. Registra um aviso.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CATALOGO = "historico/data/catalogo.json"


def url_publica(repositorio):
    dono, nome = repositorio.split("/", 1)
    return f"https://{dono.lower()}.github.io/{nome}/{CATALOGO}"


def baixar(url, timeout=20):
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + "conferencia=" + str(int(time.time())), headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (host fixo do GitHub Pages)
        return json.loads(resp.read().decode("utf-8"))


def verificar(url, esperado, buscar=baixar, tentativas=15, espera=20, dormir=time.sleep):
    """Devolve (ok, motivo, gerado_em_visto). O site acompanha quando serve o mesmo `gerado_em` (ou mais novo)."""
    visto = None
    for n in range(tentativas):
        try:
            visto = buscar(url).get("gerado_em")
            if visto and visto >= esperado:
                return True, "publicado", visto
            motivo = "versao_anterior"
        except (urllib.error.URLError, OSError, ValueError, AttributeError):
            motivo = "site_indisponivel"
        if n < tentativas - 1:
            dormir(espera)
    return False, motivo, visto


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repositorio", default=os.environ.get("GITHUB_REPOSITORY", ""))
    ap.add_argument("--arquivo", default=CATALOGO)
    ap.add_argument("--tentativas", type=int, default=15)
    ap.add_argument("--espera", type=int, default=20)
    args = ap.parse_args(argv)
    esperado = json.loads(Path(args.arquivo).read_text(encoding="utf-8"))["gerado_em"]
    ok, motivo, visto = verificar(url_publica(args.repositorio), esperado, tentativas=args.tentativas, espera=args.espera)
    if ok:
        print(f"publicacao: o site serve o catalogo gerado em {visto}")
    else:
        print(f"::warning::O catalogo publicado ainda nao acompanha a main (esperado {esperado}, visto {visto}, motivo {motivo}). "
              "O painel segue funcionando; a proxima geracao tentara de novo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
