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

# Criterios objetivos (chave, descricao, operador, limite, unidade, decisivo).
# 'decisivo' = a reprovacao conta para a decisao de aprovacao; os demais sao informativos/de ajuste.
CRITERIOS = [
    ("cobertura_efetiva", "Disponibilidade EFETIVA dos dados (horas previstas com coleta completa publicada, de qualquer origem / previstas)", ">=", 0.70, "razao", True),
    ("cobertura_agendamento", "Cobertura de AGENDAMENTO (execucoes agendadas iniciadas / previstas; so informa o GitHub)", ">=", 0.70, "razao", False),
    ("sucesso_agendamento", "Sucesso do agendamento automatico (horas previstas com coleta completa VINCULADA a execucao agendada / previstas)", ">=", 0.70, "razao", False),
    ("maior_intervalo_sem_coleta_valida_h", "Maior intervalo sem coleta valida (inclui bordas da janela)", "<=", 6.0, "h", True),
    ("intervalos_acima_12h", "Intervalos sem coleta valida acima de 12 h", "<=", 0, "n", True),
    ("intervalos_acima_24h", "Intervalos sem coleta valida acima de 24 h (risco de perda)", "<=", 0, "n", True),
    ("intervalo_p95_h", "Intervalo p95 entre coletas validas", "<=", 3.0, "h", False),
    ("falhas", "Execucoes com falha", "<=", 0, "n", True),
    ("cancelamentos", "Execucoes canceladas ou interrompidas", "<=", 3, "n", False),
    ("sem_publicacao_valida", "Execucoes 'success' sem publicacao valida no inventario", "<=", 0, "n", True),
    ("parciais_taxa", "Coletas parciais / execucoes publicadas (base: 5,9%)", "<=", 0.10, "razao", False),
    ("erros_categoria_servico", "Erros Graph da categoria 'service' (429/5xx/codigos de limite)", "<=", 0, "n", True),
    ("execucoes_no_orcamento", "Execucoes que atingiram o orcamento INTERNO por execucao", "<=", 0, "n", True),
    ("latencia_p90_h", "Atraso p90 entre publicar e a 1a observacao", "<=", 6.0, "h", False),
    ("latencia_max_h", "Maior atraso ate a 1a observacao (limite duro de 24 h)", "<=", 12.0, "h", True),
    ("ausentes_metricool_taxa", "Stories do Metricool ausentes do inventario Meta", "<=", 0.014, "razao", False),
    ("crescimento_stories_json_kb_dia", "Crescimento medio de dados/stories.json (KB/dia)", "<=", 150, "KB/dia", False),
    ("historico_preservado", "Snapshots/execucoes anteriores preservados", "==", True, "bool", True),
    ("snapshots_por_story_execucao", "Maximo de snapshots por story por execucao", "<=", 1, "n", True),
]
ROLLBACK = ("REVERSAO (voltar o cron para '17 0,3,6,9,12,15,18,21 * * *'): 2 ou mais falhas em 24 h; qualquer intervalo sem coleta valida > 24 h; "
            "historico_preservado = falso; snapshots/story/execucao > 1; qualquer erro 'service' persistente (2 ou mais execucoes seguidas); "
            "ou aviso de limite recebido da Meta. AJUSTE (ex.: cron a cada 2 h): cobertura efetiva entre 50% e 70%, crescimento de stories.json "
            "acima do limite, ou intervalo > 12 h isolado. APROVACAO: todos os criterios decisivos atendidos durante 7 dias corridos.")
JANELA_PAREAMENTO_S = 60


def instante(v):
    return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def percentil(valores, p):
    v = sorted(valores)
    if not v:
        return None
    k = (len(v) - 1) * p
    i = int(k)
    return v[i] if i == k else v[i] + (v[i + 1] - v[i]) * (k - i)


def _inicio_run(r):
    return instante(r.get("run_started_at") or r["created_at"])


def _lacunas_h(validas, inicio, fim):
    """Intervalos (h) sem coleta valida: inicio->1a valida, entre validas e ultima valida->fim. Sem validas = janela inteira."""
    pontos = [inicio] + sorted(v for v in validas if inicio <= v <= fim) + [fim]
    return [(b - a).total_seconds() / 3600 for a, b in zip(pontos, pontos[1:])]


def analisar_execucoes(runs, inicio, fim, previstas_por_dia, inventario_runs=None):
    """Classifica cada execucao do GitHub na janela e mede cobertura de agendamento x cobertura efetiva.

    runs: execucoes do GitHub Actions (status/conclusion/event/run_started_at/updated_at).
    inventario_runs: lista 'runs' de dados/stories.json; so uma execucao 'success' PAREADA com uma coleta completa do
    inventario conta como coleta valida. Sem inventario_runs (so o GitHub), 'success' vale como valida (menos rigoroso).
    """
    dias = max((fim - inicio).total_seconds() / 86400, 1e-9)
    previstas = previstas_por_dia * dias
    janela = [r for r in runs if inicio <= _inicio_run(r) < fim and r.get("conclusion") != "skipped"]
    inv = [(instante(x["started_at"]), x) for x in (inventario_runs or [])]
    usados = set()
    c = {"agendadas_iniciadas": 0, "manuais_iniciadas": 0, "iniciadas": len(janela), "bem_sucedidas": 0, "falhas": 0, "cancelamentos": 0,
         "interrompidas": 0, "sem_publicacao_valida": 0, "parciais": 0, "validas": 0, "completas_agendadas_vinculadas": 0,
         "completas_manuais_vinculadas": 0, "completas_so_inventario": 0}
    validas = []          # toda coleta completa (disponibilidade dos dados)
    validas_agendadas = []  # somente as vinculadas, com prova, a uma execucao agendada do GitHub (sucesso do agendamento)
    for r in janela:
        ini = _inicio_run(r)
        if r.get("event") == "schedule":
            c["agendadas_iniciadas"] += 1
        else:
            c["manuais_iniciadas"] += 1
        if r.get("status") != "completed":
            c["interrompidas"] += 1
            continue
        concl = r.get("conclusion")
        if concl == "cancelled":
            c["cancelamentos"] += 1
        elif concl != "success":
            c["falhas"] += 1
        else:
            c["bem_sucedidas"] += 1
            if inventario_runs is None:      # sem inventario nao ha como provar a publicacao: nao conta como coleta valida
                c["sem_publicacao_valida"] += 1
                continue
            fim_run = instante(r["updated_at"]) if r.get("updated_at") else ini + dt.timedelta(hours=1)
            par = next((i for i, (t, _) in enumerate(inv) if i not in usados
                        and ini - dt.timedelta(seconds=JANELA_PAREAMENTO_S) <= t <= fim_run + dt.timedelta(seconds=JANELA_PAREAMENTO_S)), None)
            if par is None:
                c["sem_publicacao_valida"] += 1
                continue
            usados.add(par)
            reg = inv[par][1]
            if reg.get("status") == "complete":
                c["validas"] += 1
                t = instante(reg.get("finished_at") or reg["started_at"])
                validas.append(t)
                if r.get("event") == "schedule":
                    c["completas_agendadas_vinculadas"] += 1
                    validas_agendadas.append(t)
                else:
                    c["completas_manuais_vinculadas"] += 1
            else:
                c["parciais"] += 1
    # coletas completas SO no inventario (sem execucao correspondente comprovada): contam para a disponibilidade dos dados,
    # mas NUNCA para o sucesso do agendamento automatico
    for i, (t, reg) in enumerate(inv):
        if i not in usados and inicio <= t < fim and reg.get("status") == "complete":
            validas.append(instante(reg.get("finished_at") or reg["started_at"]))
            c["validas"] += 1
            c["completas_so_inventario"] += 1
    gaps = _lacunas_h(validas, inicio, fim)
    # cobertura efetiva: horas distintas da janela (em fatias de 24/previstas_por_dia h) com ao menos uma coleta valida
    passo = 24 / previstas_por_dia
    fatias = {int((v - inicio).total_seconds() // 3600 // passo) for v in validas if inicio <= v < fim}
    fatias_agend = {int((v - inicio).total_seconds() // 3600 // passo) for v in validas_agendadas if inicio <= v < fim}
    entre = [(b - a).total_seconds() / 3600 for a, b in zip(sorted(validas), sorted(validas)[1:])]
    return {
        "dias": round(dias, 2), "previstas": round(previstas, 1), **c,
        "cobertura_agendamento": round(c["agendadas_iniciadas"] / previstas, 3) if previstas else None,
        "sucesso_agendamento": round(len(fatias_agend) / previstas, 3) if previstas else None,
        "cobertura_efetiva": round(len(fatias) / previstas, 3) if previstas else None,
        "maior_intervalo_sem_coleta_valida_h": round(max(gaps), 2),
        "intervalos_acima_12h": sum(g > 12 for g in gaps), "intervalos_acima_24h": sum(g > 24 for g in gaps),
        "intervalo_mediano_h": round(statistics.median(entre), 2) if entre else None,
        "intervalo_p95_h": round(percentil(gaps, .95), 2),
        "parciais_taxa": round(c["parciais"] / (c["validas"] + c["parciais"]), 3) if (c["validas"] + c["parciais"]) else None,
    }


def analisar_inventario(doc, inicio, fim, previstas_por_dia=24):
    """Consumo OBSERVADO (requisicoes registradas por execucao). Nao inclui os limites reais da Meta: o coletor nao grava
    cabecalhos X-App-Usage/X-Business-Use-Case-Usage. O orcamento por execucao (request_limit) e apenas um teto interno."""
    runs = [r for r in doc["runs"] if inicio <= instante(r["started_at"]) < fim]
    req = [r["requests_used"] for r in runs]
    por_dia = {}
    for r in runs:
        d = (instante(r["started_at"]) - dt.timedelta(hours=3)).date().isoformat()
        por_dia[d] = por_dia.get(d, 0) + r["requests_used"]
    max_snap = 0
    lat = []
    for s in doc["stories"].values():
        por_run = {}
        for sn in s["snapshots"]:
            por_run[sn["run_id"]] = por_run.get(sn["run_id"], 0) + 1
        max_snap = max([max_snap] + list(por_run.values()))
        if inicio <= instante(s["first_seen_at"]) < fim:
            lat.append((instante(s["first_seen_at"]) - instante(s["published_at"])).total_seconds() / 3600)
    issues = [i for r in runs for i in (r.get("issues") or [])]
    servico = sum(1 for i in issues if i.get("category") == "service")
    return {
        "execucoes_no_arquivo": len(runs),
        "orcamento_interno_por_execucao": max([r["request_limit"] for r in runs], default=None),
        "requisicoes_por_execucao_media": round(statistics.mean(req), 1) if req else None,
        "requisicoes_por_execucao_max": max(req) if req else None,
        "requisicoes_observadas_total": sum(req),
        "requisicoes_observadas_dia_media": round(sum(por_dia.values()) / len(por_dia), 1) if por_dia else None,
        "requisicoes_observadas_dia_max": max(por_dia.values()) if por_dia else None,
        "execucoes_no_orcamento": sum(r["requests_used"] >= r["request_limit"] for r in runs),
        "erros_categoria_servico": servico,
        "uso_dos_limites_da_meta": "indisponivel nos dados (cabecalhos de uso da Meta nao sao gravados); conferir no painel do app Meta",
        "snapshots_por_story_execucao": max_snap, "stories_novos": len(lat),
        "latencia_mediana_h": round(statistics.median(lat), 2) if lat else None,
        "latencia_p90_h": round(percentil(lat, .9), 2) if lat else None,
        "latencia_max_h": round(max(lat), 2) if lat else None,
    }


def crescimento(bytes_antes, bytes_depois, dias):
    """Crescimento de dados/stories.json entre duas copias (bytes)."""
    delta = bytes_depois - bytes_antes
    return {"stories_json_bytes_antes": bytes_antes, "stories_json_bytes_depois": bytes_depois, "stories_json_crescimento_bytes": delta,
            "crescimento_stories_json_kb_dia": round(delta / 1024 / max(dias, 1e-9), 1)}


def conciliar(inventario, linhas_metricool, inicio, fim):
    """Stories do Metricool publicados na janela e ausentes do inventario Meta (conciliacao por ID)."""
    meta = set(inventario["stories"])
    na_janela = []
    for r in linhas_metricool:
        t = dt.datetime.strptime(r["timestamp_utc"], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
        if inicio <= t < fim:
            na_janela.append(r["id"])
    ausentes = [i for i in na_janela if i not in meta]
    todos_metricool = {r["id"] for r in linhas_metricool}
    so_meta = [k for k, s in inventario["stories"].items()
               if k not in todos_metricool and inicio <= instante(s["published_at"]) < fim]
    return {"metricool_na_janela": len(na_janela), "ausentes_no_inventario_meta": len(ausentes), "ids_ausentes": ausentes,
            "novos_ids_exclusivos_metricool": len(ausentes), "novos_ids_exclusivos_meta": len(so_meta),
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
    for chave, rotulo, op, limite, unidade, decisivo in CRITERIOS:
        v = metricas.get(chave)
        if v is None:
            ok, estado = None, "sem dados"
        else:
            ok = {">=": v >= limite, "<=": v <= limite, "==": v == limite}[op]
            estado = "atende" if ok else "NAO atende"
        saida.append({"criterio": chave, "descricao": rotulo, "regra": f"{op} {limite}", "valor": v, "unidade": unidade, "decisivo": decisivo, "estado": estado})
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
    ordem = [("previstas", "Execucoes agendadas previstas"), ("agendadas_iniciadas", "Execucoes agendadas efetivamente iniciadas"),
             ("manuais_iniciadas", "Execucoes manuais iniciadas"), ("iniciadas", "Execucoes iniciadas (total)"),
             ("bem_sucedidas", "Concluidas com sucesso (GitHub)"),
             ("completas_agendadas_vinculadas", "Coletas completas vinculadas a execucao agendada"),
             ("completas_manuais_vinculadas", "Coletas completas manuais vinculadas ao GitHub"),
             ("completas_so_inventario", "Coletas completas existentes apenas no inventario (sem correspondencia)"),
             ("validas", "Coletas completas publicadas (total, disponibilidade)"), ("parciais", "Coletas parciais"), ("sem_publicacao_valida", "Concluidas sem publicacao valida"),
             ("falhas", "Falhas"), ("cancelamentos", "Cancelamentos"), ("interrompidas", "Interrompidas/em andamento"),
             ("maior_intervalo_sem_coleta_valida_h", "Maior intervalo sem coleta valida (h)"), ("cobertura_efetiva", "Disponibilidade efetiva dos dados"),
             ("sucesso_agendamento", "Sucesso do agendamento automatico (so coletas vinculadas)"),
             ("cobertura_agendamento", "Cobertura de agendamento (iniciadas / previstas)"),
             ("orcamento_interno_por_execucao", "Orcamento INTERNO por execucao (req)"), ("requisicoes_por_execucao_media", "Requisicoes por execucao, media (observado)"),
             ("requisicoes_observadas_dia_media", "Requisicoes por dia, media (observado)"), ("requisicoes_observadas_dia_max", "Requisicoes por dia, maximo (observado)"),
             ("uso_dos_limites_da_meta", "Uso dos limites reais da Meta"),
             ("stories_json_bytes_antes", "stories.json antes (bytes)"), ("stories_json_bytes_depois", "stories.json depois (bytes)"),
             ("crescimento_stories_json_kb_dia", "Crescimento (KB/dia)"),
             ("novos_ids_exclusivos_meta", "Novos IDs exclusivos da Meta"), ("novos_ids_exclusivos_metricool", "Novos IDs exclusivos do Metricool"),
             ("historico_preservado", "Historico anterior preservado integralmente")]
    linhas = ["## Resumo da janela", "", "| Medida | Valor |", "|---|---|"]
    linhas += [f"| {rot} | {metricas.get(ch, 'n/d')} |" for ch, rot in ordem]
    linhas += ["", "## Criterios", "", "| Criterio | Regra | Valor | Decisivo | Estado |", "|---|---|---|---|---|"]
    linhas += [f"| {c['descricao']} | {c['regra']} | {c['valor']} | {'sim' if c['decisivo'] else 'nao'} | {c['estado']} |" for c in criterios]
    dec = [c for c in criterios if c["decisivo"]]
    if any(c["estado"] == "NAO atende" for c in dec):
        veredito = "NAO APROVADO (ha criterio decisivo reprovado; ver regras de ajuste/reversao)"
    elif any(c["estado"] == "sem dados" for c in dec):
        veredito = "INCONCLUSIVO (criterios decisivos sem dados)"
    else:
        veredito = "APROVADO NA JANELA (criterios decisivos atendidos)"
    return "\n".join(linhas) + "\n\nVeredito: " + veredito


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
            print("Sem --execucoes e sem GITHUB_TOKEN: avaliando apenas o inventario (falhas/cancelamentos nao serao vistos).", file=sys.stderr)
            runs = []
        else:
            runs = buscar_execucoes(repo, token)
    inv = json.loads(Path(a.inventario).read_text(encoding="utf-8"))
    linhas = []
    for f in sorted(glob.glob(str(ROOT / "historico/data/metricool-stories-*-q*.json"))):
        linhas += json.loads(Path(f).read_text(encoding="utf-8"))["rows"]
    m = {}
    m.update(analisar_execucoes(runs, ini, fim, a.previstas_por_dia, inv["runs"]))
    m.update(analisar_inventario(inv, ini, fim))
    m.update(conciliar(inv, linhas, ini, fim))
    if a.inventario_anterior:
        ant = Path(a.inventario_anterior)
        m["historico_preservado"] = historico_preservado(json.loads(ant.read_text(encoding="utf-8")), inv)
        m.update(crescimento(ant.stat().st_size, Path(a.inventario).stat().st_size, m["dias"]))
    crit = avaliar(m)
    if a.json:
        print(json.dumps({"metricas": m, "criterios": crit, "rollback": ROLLBACK}, ensure_ascii=False, indent=1))
    else:
        print(relatorio(m, crit)); print("\nReversao:", ROLLBACK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
