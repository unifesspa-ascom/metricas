#!/usr/bin/env python3
"""Migração única e offline do cabeçalho de dados/stories.json (D5).

Acrescenta `source.api_version_initial` (= `source.api_version` já gravado). Nada mais muda:
nenhum run, story ou snapshot é tocado, e `source.api_version` continua existindo (compatibilidade
retroativa). A versão efetiva de cada coleta segue em runs[].api_version / metrics[].api_version;
nenhum registro histórico recebe versão atribuída por este script. Não acessa rede nem credenciais.
"""
import copy, json, sys
from pathlib import Path


def migrate(data):
    if "api_version_initial" in data["source"]:
        raise SystemExit("cabeçalho já migrado")
    out = copy.deepcopy(data)
    source = {}
    for key, value in data["source"].items():
        source[key] = value
        if key == "api_version":
            source["api_version_initial"] = value
    out["source"] = source
    return out


def main(path):
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n" != raw:
        raise SystemExit("serialização inesperada; abortando")
    out = migrate(data)
    rest = lambda d: {k: v for k, v in d.items() if k != "source"}
    assert rest(out) == rest(data) and out["runs"] == data["runs"] and out["stories"] == data["stories"]
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "dados" / "stories.json")
