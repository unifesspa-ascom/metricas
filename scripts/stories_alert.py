#!/usr/bin/env python3
"""Relatório somente leitura do último ciclo de coleta de stories (sem rede, sem credenciais).

- Identifica a versão da Graph API EFETIVAMENTE usada (execuções e métricas), sem alterar o
  cabeçalho do inventário, que continua sendo a versão do contrato inicial do arquivo.
- Alerta coleta parcial ou falha e sequências de execuções não completas.
- Informa quantos stories mantêm valores confirmados, que uma coleta incompleta nunca substitui.
Uso: python scripts/stories_alert.py [dados/stories.json]
"""
import json
import os
import pathlib
import sys

STREAK_ERROR = 3
ROOT = pathlib.Path(__file__).resolve().parents[1]


def effective_versions(data):
    """Versões vistas nas execuções e nas evidências, em ordem de primeira aparição."""
    seen = []
    for run in data.get("runs", []):
        v = run.get("api_version")
        if v and v not in seen:
            seen.append(v)
    for story in data.get("stories", {}).values():
        for snapshot in story.get("snapshots", []):
            for item in snapshot.get("metrics", {}).values():
                v = item.get("api_version")
                if v and v not in seen:
                    seen.append(v)
    return seen


def non_complete_streak(runs):
    streak = 0
    for run in reversed(runs):
        if run.get("status") == "complete":
            break
        streak += 1
    return streak


def confirmed_stories(data, metric):
    n = 0
    for story in data.get("stories", {}).values():
        if any(s.get("metrics", {}).get(metric, {}).get("status") == "confirmed" for s in story.get("snapshots", [])):
            n += 1
    return n


def report(data):
    runs = data.get("runs", [])
    if not runs:
        return {"level": "notice", "lines": ["Nenhuma execução registrada."], "summary": "Sem execuções."}
    last = runs[-1]
    versions = effective_versions(data)
    issues = {}
    for item in last.get("issues", []):
        key = f"{item.get('stage')}/{item.get('metric')}/{item.get('category')}"
        issues[key] = issues.get(key, 0) + int(item.get("count") or 1)
    streak = non_complete_streak(runs)
    level = "notice"
    lines = []
    if last.get("status") == "failed":
        level = "error"
        lines.append("Última coleta de stories FALHOU; histórico preservado, nenhum valor foi substituído.")
    elif last.get("status") == "partial":
        level = "warning"
        lines.append("Última coleta de stories PARCIAL; valores confirmados anteriores foram mantidos.")
    if streak >= STREAK_ERROR:
        level = "error"
        lines.append(f"{streak} execuções consecutivas sem coleta completa; verifique token, permissões e limites da API.")
    if len(versions) > 1:
        lines.append("Inventário com mais de uma versão da Graph API: " + ", ".join(versions) + ".")
    total = len(data.get("stories", {}))
    views, reach = confirmed_stories(data, "views"), confirmed_stories(data, "reach")
    md = [
        "### Qualidade da coleta de stories",
        f"- Última execução: **{last.get('status')}** (listagem: {last.get('listing_status')}, insights: {last.get('insights_status')}).",
        f"- Versão da Graph API na última execução: **{last.get('api_version')}**; versões presentes no inventário: {', '.join(versions) or 'n/d'}.",
        f"- Cabeçalho `source.api_version` (legado) / `api_version_initial`: {data.get('source', {}).get('api_version')} / {data.get('source', {}).get('api_version_initial', 'n/d (arquivo anterior à migração)')}. A versão efetiva de cada coleta está em `runs[].api_version`.",
        f"- Execuções consecutivas sem coleta completa: **{streak}**.",
        f"- Stories com visualizações confirmadas: {views}/{total}; com alcance confirmado: {reach}/{total}. "
        "Uma coleta incompleta não substitui valores confirmados.",
    ]
    if issues:
        md.append("- Ocorrências da última execução: " + "; ".join(f"{k} ×{v}" for k, v in sorted(issues.items())) + ".")
    return {"level": level, "lines": lines, "summary": "\n".join(md), "streak": streak, "versions": versions}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = pathlib.Path(argv[0]) if argv else ROOT / "dados/stories.json"
    result = report(json.loads(path.read_text(encoding="utf-8")))
    for line in result["lines"]:
        print(f"::{result['level'] if result['level'] != 'notice' else 'notice'}::{line}")
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(result["summary"] + "\n")
    else:
        print(result["summary"])
    return 0  # somente informativo: não altera o resultado do job


if __name__ == "__main__":
    sys.exit(main())
