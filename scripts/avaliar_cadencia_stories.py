#!/usr/bin/env python3
"""Avaliacao (somente leitura) da cadencia da coleta de stories do Instagram.

Compara uma janela de observacao (ex.: 7 dias apos a mudanca para execucao horaria) com o criterio objetivo definido em
docs/modernizacao/PROPOSTA-STORIES-CRON-HORARIO.md. Nao coleta, nao grava dados e nao chama a Graph API: usa o historico de
execucoes do GitHub (opcional, via GITHUB_TOKEN de leitura ou arquivo JSON) e os arquivos ja versionados."""
import argparse
import datetime as dt
import glob
import json
import os
import statistics
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = "update-stories.yml"

# Criterios objetivos (limite, comparador). 'base' = valor medido no periodo anterior (3 h), quando indicado.
CRITERIOS = [
    ("cobertura_agendada", "Execucoes agendadas concluidas / previstas", ">=", 0.70, "razao"),
    ("intervalo_maximo_h", "Maior intervalo entre execucoes", "<=", 6.0, "h"),
    ("intervalos_acima_12h", "Intervalos acima de 12 h", "<=", 0, "n"),
    ("intervalos_acima_24h", "Intervalos acima de 24 h (risco de perda)", "<=", 0, "n"),
    ("intervalo_p95_h", "Intervalo p95 entre execucoes", "<=", 3.0, "h"),
    ("falhas", "Execucoes com falha", "<=", 0, "n"),
    ("latencia_p90_h", "Atraso p90 entre publicar e a 1a observacao", "<=", 6.0, "h"),
    ("latencia_max_h", "Maior atraso ate a 1a observacao (limite duro de 24 h)", "<=", 12.0, "h"),
    ("ausentes_metricool_taxa", "Stories do Metricool ausentes do inventario Meta", "<=", 0.014, "razao"),
    ("requisicoes_por_dia_p95", "Requisicoes/dia (p95) sobre o orcamento diario", "<=", 0.5, "razao"),
    ("execucoes_no_orcamento", "Execucoes que atingiram o orcamento por execucao", "<=", 0, "n"),
    ("historico_preservado", "Snapshots/execucoes anteriores preservados", "==", True, "bool"),
    ("snapshots_por_story_execucao", "Maximo de snapshots por story por execucao", "<=", 1, "n"),
]
ROLLBACK = ("falhas >= 2 em 24 h, ou qualquer intervalo > 24 h, ou historico_preservado = falso, ou requisicoes_por_dia_p95 > 0,8; "
            "nesses casos voltar o cron para '17 0,3,6,9,12,15,18,21 * * *'.")


def instante(v):
    return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def percentil(valores, p):
    v = sorted(valores)
    if not v:
        return None
    k = (len(v) - 1) * p
    i = int(k)
    return v[i] if i == k else v[i] + (v[i + 1] - v[i]) * (k - i)


def analisar_execucoes(runs, inicio, fim, previstas_por_dia):
    janela = [r for r in runs if inicio <= instante(r.get("run_started_at") or r["created_at"]) < fim]
    concl = [r for r in janela if r.get("status") == "completed"]
    agend = sorted(instante(r.get("run_started_at") or r["created_at"]) for r in concl if r.get("event") == "schedule")
    gaps = [(b - a).total_seconds() / 3600 for a, b in zip(agend, agend[1:])]
    dias = max((fim - inicio).total_seconds() / 86400, 1e-9)
    previstas = previstas_por_dia * dias
    return {
        "dias": round(dias, 2), "previstas": round(previstas, 1), "agendadas": len(agend), "execucoes": len(concl),
        "cobertura_agendada": round(len(agend) / previstas, 3) if previstas else None,
        "intervalo_mediano_h": round(statistics.median(gaps), 2) if gaps else None,
        "intervalo_p95_h": round(percentil(gaps, .95), 2) if gaps else None,
        "intervalo_maximo_h": round(max(gaps), 2) if gaps else None,
        "intervalos_acima_12h": sum(g > 12 for g in gaps), "intervalos_acima_24h": sum(g > 24 for g in gaps),
        "falhas": sum(r.get("conclusion") == "failure" for r in concl),
        "cancelamentos": sum(r.get("conclusion") == "cancelled" for r in concl),
        "execucoes_por_dia_media": round(len(concl) / dias, 2),
    }


def analisar_inventario(doc, inicio, fim, orcamento_execucao=100):
    runs = [r for r in doc["runs"] if inicio <= instante(r["started_at"]) < fim]
    req = [r["requests_used"] for r in runs]
    por_dia = {}
    for r in runs:
        d = (instante(r["started_at"]) - dt.timedelta(hours=3)).date().isoformat()
        por_dia[d] = por_dia.get(d, 0) + r["requests_used"]
    ids = {r["id"] for r in runs}
    max_snap = 0
    lat = []
    for s in doc["stories"].values():
        por_run = {}
        for sn in s["snapshots"]:
            por_run[sn["run_id"]] = por_run.get(sn["run_id"], 0) + 1
        max_snap = max([max_snap] + list(por_run.values()))
        if inicio <= instante(s["first_seen_at"]) < fim:
            lat.append((instante(s["first_seen_at"]) - instante(s["published_at"])).total_seconds() / 3600)
    orcamento_dia = orcamento_execucao * 24
    return {
        "execucoes_no_arquivo": len(runs), "requisicoes_por_execucao_media": round(statistics.mean(req), 1) if req else None,
        "requisicoes_por_execucao_max": max(req) if req else None,
        "requisicoes_por_dia_p95": round(percentil(list(por_dia.values()), .95) / orcamento_dia, 3) if por_dia else None,
        "requisicoes_dia_max": max(por_dia.values()) if por_dia else None,
        "execucoes_no_orcamento": sum(r["requests_used"] >= r["request_limit"] for r in runs),
        "execucoes_parciais": sum(r["status"] != "complete" for r in runs),
        "snapshots_por_story_execucao": max_snap, "stories_novos": len(lat),
        "latencia_mediana_h": round(statistics.median(lat), 2) if lat else None,
        "latencia_p90_h": round(percentil(lat, .9), 2) if lat else None,
        "latencia_max_h": round(max(lat), 2) if lat else None,
        "ids_execucoes": len(ids),
    }


def conciliar(inventario, linhas_metricool, inicio, fim):
    """Stories do Metricool publicados na janela e ausentes do inventario Meta (conciliacao por ID)."""
    meta = set(inventario["stories"])
    na_janela = []
    for r in linhas_metricool:
        t = dt.datetime.strptime(r["timestamp_utc"], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
        if inicio <= t < fim:
            na_janela.append(r["id"])
    ausentes = [i for i in na_janela if i not in meta]
    return {"metricool_na_janela": len(na_janela), "ausentes_no_inventario_meta": len(ausentes), "ids_ausentes": ausentes,
            "ausentes_metricool_taxa": round(len(ausentes) / len(na_janela), 3) if na_janela else None}


def historico_preservado(antes, depois):
    """O documento posterior preserva tudo do anterior: runs em prefixo, stories e snapshots em prefixo."""
    if depois["runs"][:len(antes["runs"])] != antes["runs"]:
        return False
    for k, s in antes["stories"].items():
        n = depois["stories"].get(k)
        if n is None or n["snapshots"][:len(s["snapshots"])] != s["snapshots"]:
            return False
    return True


def avaliar(metricas):
    saida = []
    for chave, rotulo, op, limite, unidade in CRITERIOS:
        v = metricas.get(chave)
        if v is None:
            ok, estado = None, "sem dados"
        else:
            ok = {">=": v >= limite, "<=": v <= limite, "==": v == limite}[op]
            estado = "atende" if ok else "NAO atende"
        saida.append({"criterio": chave, "descricao": rotulo, "regra": f"{op} {limite}", "valor": v, "unidade": unidade, "estado": estado})
    return saida


def buscar_execucoes(repo, token, dias=40, paginas=4):
    cab = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    saida = []
    for p in range(1, paginas + 1):
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/runs?per_page=100&page={p}&branch=main", headers=cab)
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 (host fixo)
            lote = json.loads(r.read().decode("utf-8")).get("workflow_runs", [])
        saida += lote
        if len(lote) < 100:
            break
    return saida


def relatorio(metricas, criterios):
    linhas = ["| Criterio | Regra | Valor | Estado |", "|---|---|---|---|"]
    linhas += [f"| {c['descricao']} | {c['regra']} | {c['valor']} | {c['estado']} |" for c in criterios]
    return "\n".join(linhas)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inicio", required=True, help="inicio da janela (ISO, UTC)")
    ap.add_argument("--fim", default=None, help="fim da janela (padrao: agora)")
    ap.add_argument("--previstas-por-dia", type=float, default=24)
    ap.add_argument("--execucoes", help="arquivo JSON com a lista de execucoes (senao usa GITHUB_TOKEN)")
    ap.add_argument("--inventario", default=str(ROOT / "dados/stories.json"))
    ap.add_argument("--inventario-anterior", help="copia do inventario antes da janela (para verificar preservacao)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    ini = instante(a.inicio)
    fim = instante(a.fim) if a.fim else dt.datetime.now(dt.timezone.utc)
    if a.execucoes:
        runs = json.loads(Path(a.execucoes).read_text(encoding="utf-8"))
    else:
        token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY", "unifesspa-ascom/metricas")
        if not token:
            print("Sem --execucoes e sem GITHUB_TOKEN: avaliando apenas o inventario.", file=sys.stderr)
            runs = []
        else:
            runs = buscar_execucoes(repo, token)
    inv = json.loads(Path(a.inventario).read_text(encoding="utf-8"))
    linhas = []
    for f in sorted(glob.glob(str(ROOT / "historico/data/metricool-stories-*-q*.json"))):
        linhas += json.loads(Path(f).read_text(encoding="utf-8"))["rows"]
    m = {}
    if runs:
        m.update(analisar_execucoes(runs, ini, fim, a.previstas_por_dia))
    m.update(analisar_inventario(inv, ini, fim))
    m.update(conciliar(inv, linhas, ini, fim))
    if a.inventario_anterior:
        m["historico_preservado"] = historico_preservado(json.loads(Path(a.inventario_anterior).read_text(encoding="utf-8")), inv)
    crit = avaliar(m)
    if a.json:
        print(json.dumps({"metricas": m, "criterios": crit, "rollback": ROLLBACK}, ensure_ascii=False, indent=1))
    else:
        print(relatorio(m, crit)); print("\nReversao:", ROLLBACK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
