#!/usr/bin/env python3
"""Gera historico/data/catalogo.json (E6): inventário dos arquivos de dados e evidências de execução.

Somente leitura sobre os dados: não altera coletores, arquivos de dados, banco nem credenciais.
Evidências usadas (nenhuma depende apenas da data de commits):
  - arquivos: metadados lidos do próprio JSON (data de coleta, contagem, validade);
  - execuções: resultado das últimas execuções dos workflows (API do GitHub, só campos públicos de status);
  - Supabase: contagem e última sincronização dos resumos (leitura anônima, a mesma que o painel faz).
O catálogo nunca contém segredos, tokens, URLs de logs ou identificadores internos de execução.
Se uma evidência estiver indisponível, preserva a anterior marcando-a como desatualizada (nunca inventa).
"""
import argparse
import collections
import datetime as dt
import fnmatch
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "historico/interface/status-config.json"
SAIDA = ROOT / "historico/data/catalogo.json"
BRT = dt.timezone(dt.timedelta(hours=-3))  # America/Sao_Paulo (sem horário de verão desde 2019)
SCHEMA = 1
DIRETORIOS = ("historico/data", "dados")
CAMPOS_DATA = ("collected_on", "collectedOn", "atualizado", "imported_at", "generated_at")
FAMILIAS_OPCIONAIS = {  # padrões de arquivo do front e primeiro período esperado
    "metricool-publicacoes": ("tri", (2026, 4)),
    "metricool-stories": ("tri", (2026, 4)),
    "metricool-facebook-stories": ("tri", (2026, 4)),
    "metricool-account": ("tri", (2026, 4)),
    "metricool-collabs": ("tri", (2026, 1)),
    "metricool-strategy": ("tri", (2026, 1)),
    "metricool-demographics": ("mes", (2026, 1)),
}


def agora_utc():
    return dt.datetime.now(dt.timezone.utc)


def iso(d):
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def carregar_config(caminho=CONFIG):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def normalizar_data(valor):
    """Devolve (iso, precisao) ou (None, None). Só data => precisão 'dia' (não inventa horário)."""
    if not isinstance(valor, str) or not valor:
        return None, None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        return valor, "dia"
    try:
        d = dt.datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        return None, None
    if d.tzinfo is None:
        d = d.replace(tzinfo=BRT)
    return iso(d), "hora"


def periodo_do_nome(nome):
    m = re.search(r"-(\d{4})-q([1-4])\.json$", nome)
    if m:
        return {"tipo": "trimestre", "ano": int(m.group(1)), "trimestre": int(m.group(2))}
    m = re.search(r"-(\d{4})-(0[1-9]|1[0-2])\.json$", nome)
    if m:
        return {"tipo": "mes", "ano": int(m.group(1)), "mes": int(m.group(2))}
    return None


def extrair_data(nome, dados):
    """Procura a data de coleta no conteúdo. Retorna (valor, campo)."""
    if nome == "dados/contas.json" and isinstance(dados, dict):
        obs = dados.get("observations")
        if isinstance(obs, list) and obs and isinstance(obs[-1], dict):
            return obs[-1].get("captured_at"), "observations[-1].captured_at"
    if nome == "dados/stories.json" and isinstance(dados, dict):
        runs = dados.get("runs")
        if isinstance(runs, list) and runs and isinstance(runs[-1], dict):
            return runs[-1].get("finished_at"), "runs[-1].finished_at"
    if isinstance(dados, dict):
        for campo in CAMPOS_DATA:
            if isinstance(dados.get(campo), str):
                return dados[campo], campo
    return None, None


def contar_registros(dados):
    if isinstance(dados, list):
        return len(dados)
    if not isinstance(dados, dict):
        return None
    for chave in ("records", "rows", "stories", "observations"):
        v = dados.get(chave)
        if isinstance(v, list):
            return len(v)
        if isinstance(v, dict):  # ex.: records por rede; senão, número de chaves (ex.: stories por id)
            listas = [x for x in v.values() if isinstance(x, list)]
            return sum(len(x) for x in listas) if listas else len(v)
    return None


# Itens esperados por observação de conta (seguidores + Insights). Espelha scripts/account_observations.py;
# tests/test_catalogo.py confere que as listas não divergem.
CONTAS_ESPERADAS = {
    "facebook": ("page_daily_follows_unique", "page_daily_unfollows_unique", "page_media_view",
                 "page_total_media_view_unique", "page_post_engagements", "page_views_total"),
    "instagram": ("reach", "views", "accounts_engaged", "profile_links_taps", "total_interactions"),
}
CONTAS_PROBLEMAS = ("no_data_available", "unsupported_metric", "insufficient_permission", "request_error", "validation_error",
                    "communication_failure", "account_unavailable", "not_executed")
CONTAS_MAX = 2 ** 53 - 1


def _contador(v):
    """Contador observado: inteiro >= 0. Booleanos, textos, decimais, negativos e null não são valores."""
    return type(v) is int and 0 <= v <= CONTAS_MAX


def _dia_brt(valor):
    try:
        d = dt.datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return d.astimezone(BRT).date().isoformat() if d.tzinfo else None


def _estado_item(rede, chave, r, dia, com_cobertura):
    """('valido'|'ausente'|'invalido'|'defasado', None) conforme o CONTEÚDO gravado, não a presença da chave."""
    if chave == "followers_count":
        v = r.get("followers_count")
        return ("ausente" if v is None else "valido" if _contador(v) else "invalido")
    ins = r.get("insights") if isinstance(r.get("insights"), dict) else {}
    if chave not in ins or ins[chave] in (None, {}, ""):
        return "ausente"
    item = ins[chave]
    if not isinstance(item, dict):
        return "invalido"
    if rede == "facebook":
        if set(item) != {"value", "end_time"}:
            return "ausente" if item.get("value") is None and set(item) <= {"value", "end_time"} else "invalido"
        if item["value"] is None:
            return "ausente"
        if not _contador(item["value"]) or _dia_brt(item["end_time"]) is None:
            return "invalido"
        # Valor de bucket anterior não é medição do período da observação.
        fim = _dia_brt(item["end_time"])
        return "valido" if fim == dia or (not com_cobertura and fim == _dia_anterior(dia)) else "defasado"
    if set(item) != {"value"}:
        return "invalido"
    return "ausente" if item["value"] is None else "valido" if _contador(item["value"]) else "invalido"


def _codigo_item(estado, registrado):
    """None quando o item conta como coletado; senão o código do problema (sem confiar só na cobertura gravada)."""
    if estado == "valido":
        return None if registrado in (None, "ok") else "inconsistente"   # valor presente, cobertura diz que faltou
    if registrado == "ok" or estado == "defasado":
        return "inconsistente"                                           # cobertura diz ok sem valor atual válido
    if estado == "invalido":
        return "validation_error"
    return registrado if registrado in CONTAS_PROBLEMAS else "sem_registro"


def _dia_anterior(dia):
    try:
        return (dt.date.fromisoformat(dia) - dt.timedelta(days=1)).isoformat()
    except (TypeError, ValueError):
        return None


def cobertura_contas(dados):
    """Completude da última observação de conta, só com contagens, códigos fixos e nomes de métricas.

    A classificação vem do CONTEÚDO (zero legítimo é valor; null, vazio, estrutura inválida, booleano, negativo,
    decimal e bucket defasado não são) e é conferida com a cobertura e o resumo gravados pelo coletor: qualquer
    divergência vira `inconsistente` e impede "complete". Observações anteriores (sem cobertura) são derivadas e o
    motivo fica "sem_registro". Ausência nunca é tratada como valor."""
    obs = dados.get("observations") if isinstance(dados, dict) else None
    if not isinstance(obs, list) or not obs or not isinstance(obs[-1], dict):
        return None
    ultima = obs[-1]
    dia = ultima.get("date")
    redes_obs = ultima.get("networks") if isinstance(ultima.get("networks"), dict) else {}
    redes, algum_valor, inconsistencias = {}, False, []
    for rede, metricas in CONTAS_ESPERADAS.items():
        r = redes_obs.get(rede) if isinstance(redes_obs.get(rede), dict) else {}
        cobertura = r.get("coverage") if isinstance(r.get("coverage"), dict) else None
        problemas, diagnostico, insights_validos = {}, None, 0
        if cobertura and isinstance(cobertura.get("network"), dict) and cobertura["network"].get("status") in CONTAS_PROBLEMAS:
            diagnostico = cobertura["network"]["status"]
        for chave in ("followers_count", *metricas):
            estado = _estado_item(rede, chave, r, dia, cobertura is not None)
            registrado = (cobertura.get(chave) or {}).get("status") if cobertura else None
            codigo = _codigo_item(estado, registrado)
            if codigo is None:
                if chave != "followers_count":
                    insights_validos += 1
                continue
            if codigo == "inconsistente":
                inconsistencias.append(rede + ":" + chave)
            problemas.setdefault(codigo, []).append(chave)
        esperados = 1 + len(metricas)
        observados = esperados - sum(len(v) for v in problemas.values())
        estado_rede = "complete" if observados == esperados else "partial" if insights_validos else "no_data_available"
        algum_valor = algum_valor or observados > 0
        redes[rede] = {"status": estado_rede, "observados": observados, "esperados": esperados, "problemas": problemas}
        if diagnostico:
            redes[rede]["diagnostico"] = diagnostico
    if all(v["status"] == "complete" for v in redes.values()):
        status = "complete"
    elif any(v["status"] in ("complete", "partial") for v in redes.values()):
        status = "partial"
    else:
        status = "no_data_available"
    gravado = ultima.get("collection")
    if isinstance(gravado, dict) and gravado.get("status") != status:
        inconsistencias.append("collection")
    if inconsistencias and status == "complete":
        status = "partial"
    resultado = {"status": status, "data": dia, "origem": "registrada" if isinstance(gravado, dict) else "derivada", "redes": redes}
    if inconsistencias:
        resultado["inconsistencias"] = sorted(set(inconsistencias))
    return resultado


def relatorio_coleta(nome, dados):
    """Resultado da última execução registrada no próprio arquivo (stories) ou cobertura das contas."""
    if nome == "dados/contas.json":
        return cobertura_contas(dados)
    if nome == "dados/stories.json" and isinstance(dados, dict):
        runs = dados.get("runs")
        if isinstance(runs, list) and runs and isinstance(runs[-1], dict):
            r = runs[-1]
            return {k: r.get(k) for k in ("status", "listing_status", "insights_status") if k in r}
    return None


JANELA_USO_API_H = 24
METRICAS_USO = ("call_count_max", "total_cputime_max", "total_time_max")


def _max_uso(atual, novo):
    return novo if isinstance(novo, (int, float)) and not isinstance(novo, bool) and (atual is None or novo > atual) else atual


def resumo_uso_api(dados):
    """Consumo observado da Graph API (runs[].meta_usage de dados/stories.json) nas ultimas 24 h de execucoes.
    So agregados; N/D = None (nunca zero). Janela relativa a ultima execucao registrada (deterministico, sem relogio)."""
    if not isinstance(dados, dict) or not isinstance(dados.get("runs"), list):
        return None
    runs = [r for r in dados["runs"] if isinstance(r, dict) and isinstance(r.get("finished_at"), str)]
    if not runs:
        return None
    try:
        fim = max(dt.datetime.fromisoformat(r["finished_at"].replace("Z", "+00:00")) for r in runs)
        na_janela = [r for r in runs if (fim - dt.datetime.fromisoformat(r["finished_at"].replace("Z", "+00:00"))).total_seconds() <= JANELA_USO_API_H * 3600]
    except ValueError:
        return None
    cat = {"app": None, "page": None, "business_use_case": None}
    medidas, ultima, resp_total, resp_valid = 0, None, 0, 0
    for r in na_janela:
        u = r.get("meta_usage")
        if not isinstance(u, dict) or not isinstance(u.get("respostas_com_cabecalho"), int) or isinstance(u.get("respostas_com_cabecalho"), bool) or u["respostas_com_cabecalho"] <= 0:
            if isinstance(u, dict) and isinstance(u.get("respostas"), int) and not isinstance(u.get("respostas"), bool) and u["respostas"] > 0:
                resp_total += u["respostas"]       # respostas recebidas sem nenhum cabecalho legivel: entram no denominador
            continue
        medidas += 1
        if isinstance(u.get("respostas"), int) and u["respostas"] >= u["respostas_com_cabecalho"]:
            resp_total += u["respostas"]
            resp_valid += u["respostas_com_cabecalho"]
        else:
            resp_total += u["respostas_com_cabecalho"]   # contagem inconsistente: nao inventa cobertura alem do observado
            resp_valid += u["respostas_com_cabecalho"]
        ultima = max([x for x in (ultima, u.get("observado_em")) if isinstance(x, str)], default=None)
        for nome in ("app", "page"):
            b = u.get(nome)
            if isinstance(b, dict):
                cat[nome] = cat[nome] or {m: None for m in METRICAS_USO}
                for m in METRICAS_USO:
                    cat[nome][m] = _max_uso(cat[nome][m], b.get(m))
        bus = u.get("business_use_case")
        if isinstance(bus, dict) and isinstance(bus.get("tipos"), dict):
            cat["business_use_case"] = cat["business_use_case"] or {}
            for tipo, b in bus["tipos"].items():
                if not isinstance(b, dict) or not isinstance(tipo, str):
                    continue
                alvo = cat["business_use_case"].setdefault(tipo, {**{m: None for m in METRICAS_USO}, "tempo_recuperacao_max_min": None})
                for m in METRICAS_USO + ("tempo_recuperacao_max_min",):
                    alvo[m] = _max_uso(alvo[m], b.get(m))
    return {"janela_horas": JANELA_USO_API_H, "execucoes_janela": len(na_janela), "execucoes_com_medicao": medidas,
            "ultima_medicao": ultima, "ultima_execucao": fim.astimezone(dt.timezone.utc).isoformat(),
            "respostas_total": resp_total, "respostas_com_cabecalho": resp_valid,
            "cobertura": cobertura_uso(medidas, len(na_janela), resp_total, resp_valid),
            **classificar_uso(cat), "categorias": cat}


def cobertura_uso(medidas, execucoes, resp_total, resp_valid):
    """'nenhuma' (nenhum cabecalho valido), 'parcial' (parte das respostas/execucoes sem cabecalho valido) ou 'integral'."""
    if resp_valid <= 0 or medidas <= 0:
        return "nenhuma"
    return "integral" if resp_valid == resp_total and medidas == execucoes else "parcial"


def limites_uso():
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8")).get("consumo_api", {})
        a, k = c.get("atencao_percentual"), c.get("critico_percentual")
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, k)) and 0 < a < k:
            return a, k
    except (OSError, ValueError):
        pass
    return 50, 80


def classificar_uso(cat):
    """Maior percentual observado entre TODAS as dimensoes disponiveis (app, pagina, cada caso de uso x 3 metricas).
    nivel: nd | normal (< atencao) | atencao | critico. Limites internos preventivos (status-config.json), nao oficiais da Meta."""
    valores = []
    for nome in ("app", "page"):
        if isinstance(cat.get(nome), dict):
            valores += [cat[nome].get(m) for m in METRICAS_USO]
    for b in (cat.get("business_use_case") or {}).values():
        if isinstance(b, dict):
            valores += [b.get(m) for m in METRICAS_USO]
    validos = [v for v in valores if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not validos:
        return {"maior_percentual": None, "nivel": "nd"}
    maior, (atencao, critico) = max(validos), limites_uso()
    return {"maior_percentual": maior, "nivel": "critico" if maior >= critico else "atencao" if maior >= atencao else "normal"}


TIPOS = {"str": str, "list": list, "dict": dict, "int": int}


def validar_estrutura(rel, dados, esquemas, data_extraida=None):
    """Verifica estrutura mínima, metadados obrigatórios e compatibilidade do conteúdo.
    Devolve None quando não há esquema para o arquivo, ou {"valida": bool, "problemas": [códigos]}."""
    regra = next((e for e in esquemas if fnmatch.fnmatch(rel, e["caminho"])), None)
    if regra is None:
        return None
    problemas = []
    if not isinstance(dados, dict):
        return {"valida": False, "problemas": ["raiz_nao_e_objeto"]}
    for chave, tipo in regra.get("chaves", {}).items():
        if chave not in dados:
            problemas.append("chave_ausente:" + chave)
        elif not isinstance(dados[chave], TIPOS[tipo]) or (tipo == "int" and isinstance(dados[chave], bool)):
            problemas.append("tipo_incompativel:" + chave)
    if "schema_version" in dados and dados.get("schema_version") != 1 and "schema_version" in regra.get("chaves", {}):
        problemas.append("schema_version_desconhecido")
    if regra.get("fonte") and dados.get("source") != regra["fonte"]:
        problemas.append("fonte_incompativel")
    if regra.get("exige_data") and not data_extraida:
        problemas.append("data_de_coleta_ausente_ou_invalida")
    if regra.get("periodo_compativel"):
        per = periodo_do_nome(rel.rsplit("/", 1)[-1])
        ini, fim = dados.get("start"), dados.get("end")
        if per and per["tipo"] == "trimestre" and isinstance(ini, str) and isinstance(fim, str):
            m0 = (per["trimestre"] - 1) * 3 + 1
            primeiro = f"{per['ano']}-{m0:02d}-01"
            ultimo = (dt.date(per["ano"] + (m0 + 3 > 12), (m0 + 3 - 1) % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
            if not (primeiro <= ini <= ultimo and primeiro <= fim <= ultimo and ini <= fim):
                problemas.append("periodo_incompativel_com_o_nome")
    return {"valida": not problemas, "problemas": problemas}


def inventariar_arquivos(raiz=ROOT, excluir=("historico/data/catalogo.json",), esquemas=()):
    saida = []
    for diretorio in DIRETORIOS:
        for caminho in sorted((Path(raiz) / diretorio).glob("*.json")):
            rel = f"{diretorio}/{caminho.name}"
            if rel in excluir:
                continue
            bruto = caminho.read_bytes()
            item = {"nome": caminho.name, "caminho": rel, "bytes": len(bruto), "json_valido": True}
            try:
                dados = json.loads(bruto.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                item.update(json_valido=False, registros=None, coletado_em=None, precisao=None, campo_data=None)
                saida.append(item)
                continue
            valor, campo = extrair_data(rel, dados)
            data, precisao = normalizar_data(valor)
            item.update(registros=contar_registros(dados), coletado_em=data, precisao=precisao, campo_data=campo if data else None)
            estrutura = validar_estrutura(rel, dados, esquemas, data)
            if estrutura is not None:
                item["estrutura"] = estrutura
            if isinstance(dados, dict) and isinstance(dados.get("records"), list) and dados["records"] and isinstance(dados["records"][0], dict) and "period" in dados["records"][0]:
                item["por_periodo"] = dict(sorted(collections.Counter(r.get("period") for r in dados["records"]).items()))
            periodo = periodo_do_nome(caminho.name)
            if periodo and diretorio == "historico/data":
                item["periodo"] = periodo
            coleta = relatorio_coleta(rel, dados)
            if coleta:
                item["coleta"] = coleta
            if rel == "dados/stories.json":
                item["uso_api"] = resumo_uso_api(dados)
            saida.append(item)
    return saida


def periodo_atual(hoje):
    return hoje.year, (hoje.month - 1) // 3 + 1, hoje.month


def ausentes_esperados(arquivos, hoje):
    """Arquivos opcionais que o painel poderia pedir e que não existem (ausência esperada, não é falha)."""
    existentes = {a["nome"] for a in arquivos}
    ano_atual, _, _ = periodo_atual(hoje)
    ausentes = []
    for base, (tipo, (ano0, p0)) in FAMILIAS_OPCIONAIS.items():
        for ano in range(ano0, ano_atual + 1):
            if tipo == "tri":
                for t in range(p0 if ano == ano0 else 1, 5):
                    if (ano, t) > (hoje.year, (hoje.month - 1) // 3 + 1):
                        break
                    nome = f"{base}-{ano}-q{t}.json"
                    if nome not in existentes:
                        ausentes.append(nome)
            else:
                for m in range(p0 if ano == ano0 else 1, 13):
                    if (ano, m) > (hoje.year, hoje.month):
                        break
                    nome = f"{base}-{ano}-{m:02d}.json"
                    if nome not in existentes:
                        ausentes.append(nome)
    return sorted(ausentes)


# ---------- Evidências de execução (GitHub Actions) ----------

def _resumo_execucao(run):
    return {
        "conclusao": run.get("conclusion"),
        "evento": run.get("event"),
        "iniciada_em": run.get("run_started_at") or run.get("created_at"),
        "concluida_em": run.get("updated_at"),
    }


def resumir_execucoes(runs):
    """Reduz a lista de execuções (mais recente primeiro) ao necessário. Cancelada/ignorada não é falha."""
    concluidas = [r for r in runs if r.get("status") == "completed"]
    conclusivas = [r for r in concluidas if r.get("conclusion") in ("success", "failure", "timed_out", "startup_failure")]
    resumo = {"ultima": _resumo_execucao(concluidas[0]) if concluidas else None,
              "ultima_conclusiva": _resumo_execucao(conclusivas[0]) if conclusivas else None}
    sucesso = next((r for r in conclusivas if r["conclusion"] == "success"), None)
    resumo["ultimo_sucesso"] = _resumo_execucao(sucesso) if sucesso else None
    resumo["falhas_recentes"] = sum(1 for r in conclusivas[:10] if r["conclusion"] != "success")
    return resumo


def cadencia_e_ocorrencias(runs, agora, dias=30):
    """Evidências reais do período: execuções agendadas observadas, intervalos e ocorrências (não-sucesso)."""
    limite = agora - dt.timedelta(days=dias)

    def quando(r):
        return dt.datetime.fromisoformat((r.get("run_started_at") or r.get("created_at")).replace("Z", "+00:00"))

    recentes = [r for r in runs if r.get("status") == "completed" and quando(r) >= limite]
    agendadas = sorted(quando(r) for r in recentes if r.get("event") == "schedule")
    intervalos = [(b - a).total_seconds() / 3600 for a, b in zip(agendadas, agendadas[1:])]
    meio = sorted(intervalos)[len(intervalos) // 2] if intervalos else None
    ocorrencias = [{"conclusao": r.get("conclusion"), "evento": r.get("event"), "concluida_em": r.get("updated_at")}
                   for r in recentes if r.get("conclusion") not in ("success", "skipped", None)][:30]
    return {"janela_dias": dias, "execucoes": len(recentes), "agendadas": len(agendadas),
            "intervalo_mediano_horas": round(meio, 1) if meio is not None else None,
            "intervalo_maximo_horas": round(max(intervalos), 1) if intervalos else None}, ocorrencias


def http_json(url, cabecalhos, timeout=20):
    req = urllib.request.Request(url, headers=cabecalhos)
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (hosts fixos)
        return json.loads(resp.read().decode("utf-8"))


def coletar_execucoes(workflows, repo, token, buscar=http_json, agora=None):
    if not (repo and token):
        return None, "sem_credencial_de_leitura"
    cab = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    base = f"https://api.github.com/repos/{repo}/actions/workflows/"
    saida = {}
    try:
        for arquivo in workflows:
            meta = buscar(base + urllib.parse.quote(arquivo), cab)
            runs = buscar(base + urllib.parse.quote(arquivo) + "/runs?per_page=100&branch=main&exclude_pull_requests=true", cab)
            lista = runs.get("workflow_runs", [])
            item = {"estado": meta.get("state")}
            item.update(resumir_execucoes(lista))
            item["cadencia"], item["ocorrencias"] = cadencia_e_ocorrencias(lista, agora or agora_utc())
            saida[arquivo] = item
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return None, "api_indisponivel"
    return saida, None


# ---------- Supabase (leitura anônima, a mesma do painel) ----------

def ler_config_supabase(caminho=ROOT / "historico/interface/rgi-config.js"):
    texto = Path(caminho).read_text(encoding="utf-8")
    url = re.search(r"RGI_SUPABASE_URL\s*=\s*'([^']+)'", texto)
    chave = re.search(r"RGI_SUPABASE_KEY\s*=\s*'([^']+)'", texto)
    return (url.group(1), chave.group(1)) if url and chave else (None, None)


def coletar_supabase(tabelas, url, chave, buscar=http_json):
    """tabelas: {nome: colunas}. Só lê ano/trimestre/sincronizado_em (resumos já públicos para o painel)."""
    if not (url and chave):
        return None, "configuracao_ausente"
    cab = {"apikey": chave, "Accept": "application/json"}
    saida = {}
    try:
        for tabela, colunas in tabelas.items():
            linhas = buscar(f"{url}/rest/v1/{urllib.parse.quote(tabela)}?select={urllib.parse.quote(colunas, safe=',')}", cab)
            datas, periodos = [], []
            for r in linhas:
                valor, _ = normalizar_data(r.get("sincronizado_em"))
                if valor:
                    datas.append(valor)
                if isinstance(r.get("ano"), int):
                    periodos.append(f"{r['ano']}-Q{r['trimestre']}" if isinstance(r.get("trimestre"), int) else str(r["ano"]))
            saida[tabela] = {"linhas": len(linhas), "ultima_sincronizacao": max(datas) if datas else None, "periodos": sorted(set(periodos))}
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return None, "supabase_indisponivel"
    return saida, None


# ---------- Cobertura histórica (só evidências reais) ----------

def periodos_desde(inicio, hoje):
    ano, tri = int(inicio[:4]), int(inicio[-1])
    atual = (hoje.year, (hoje.month - 1) // 3 + 1)
    saida = []
    while (ano, tri) <= atual:
        saida.append(f"{ano}-Q{tri}")
        ano, tri = (ano + 1, 1) if tri == 4 else (ano, tri + 1)
    return saida


def montar_cobertura(cfg, arquivos, supabase_tabelas, hoje):
    """Matriz fonte × trimestre. 'sem-arquivo' = nenhuma evidência (não prova falha nem ausência de atividade);
    'vazio' = arquivo/período existe com zero registros (resultado legítimo)."""
    cols = periodos_desde(cfg["cobertura"]["desde"], hoje)
    por_caminho = {a["caminho"]: a for a in arquivos}
    por_nome = {a["nome"]: a for a in arquivos if a["caminho"].startswith("historico/data/")}
    linhas = []
    for linha in cfg["cobertura"]["linhas"]:
        cel = {c: {"estado": "sem-arquivo"} for c in cols}
        if linha["tipo"] == "planilha":
            a = por_caminho.get(linha["arquivo"], {})
            for per, n in (a.get("por_periodo") or {}).items():
                m = re.fullmatch(r"(\d{4}) Q([1-4])", per)
                if m and f"{m.group(1)}-Q{m.group(2)}" in cel:
                    cel[f"{m.group(1)}-Q{m.group(2)}"] = {"estado": "coberto" if n else "vazio", "registros": n}
        elif linha["tipo"] == "trimestral":
            for c in cols:
                ano, tri = c.split("-Q")
                a = por_nome.get(linha["familia"].format(ano=ano, tri=tri))
                if a and a.get("json_valido"):
                    n = a.get("registros")
                    cel[c] = {"estado": "vazio" if n == 0 else "coberto", "registros": n}
        elif linha["tipo"] == "mensal":
            for c in cols:
                ano, tri = c.split("-Q")
                meses = [a for m in range((int(tri) - 1) * 3 + 1, int(tri) * 3 + 1)
                         for a in [por_nome.get(linha["familia"].format(ano=ano, mes=f"{m:02d}"))] if a and a.get("json_valido")]
                if meses:
                    cel[c] = {"estado": "coberto", "registros": sum(a.get("registros") or 0 for a in meses), "meses": len(meses)}
        elif linha["tipo"] == "supabase":
            for per in (supabase_tabelas or {}).get(linha["tabela"], {}).get("periodos", []):
                alvo = [per] if "-Q" in per else [f"{per}-Q{t}" for t in range(1, 5)]
                for c in alvo:
                    if c in cel:
                        cel[c] = {"estado": "coberto"}
        linhas.append({"id": linha["id"], "nome": linha["nome"], "celulas": cel})
    return {"desde": cfg["cobertura"]["desde"], "periodos": cols, "linhas": linhas,
            "aviso": "Mostra o que existe. Não prova que o inventário de cada período está completo."}


# ---------- Montagem ----------

def montar(cfg, hoje=None, anterior=None, repo=None, token=None, supabase=None, raiz=ROOT,
           buscar_gh=http_json, buscar_sb=http_json):
    hoje_utc = hoje or agora_utc()
    hoje_brt = hoje_utc.astimezone(BRT)
    arquivos = inventariar_arquivos(raiz, esquemas=cfg.get("esquemas", ()))
    workflows = sorted({e["workflow"] for f in cfg["fontes"] for e in [f["evidencia"]] if e.get("workflow")} |
                       {w for f in cfg["fontes"] for w in f["evidencia"].get("workflows", [])})
    tabelas = {f["evidencia"]["tabela"]: f["evidencia"].get("colunas", "sincronizado_em")
               for f in cfg["fontes"] if f["evidencia"].get("tipo") == "supabase"}
    anterior = anterior or {}

    exec_novo, motivo_exec = coletar_execucoes(workflows, repo, token, buscar_gh, hoje_utc)
    if exec_novo is not None:
        execucoes = {"disponivel": True, "obtido_em": iso(hoje_utc), "workflows": exec_novo}
    else:
        previa = anterior.get("execucoes", {})
        execucoes = {"disponivel": False, "motivo": motivo_exec, "obtido_em": previa.get("obtido_em"),
                     "workflows": previa.get("workflows", {})}

    url, chave = supabase if supabase else ler_config_supabase(raiz / "historico/interface/rgi-config.js")
    sb_novo, motivo_sb = coletar_supabase(tabelas, url, chave, buscar_sb)
    if sb_novo is not None:
        sb = {"disponivel": True, "obtido_em": iso(hoje_utc), "tabelas": sb_novo}
    else:
        previa = anterior.get("supabase", {})
        sb = {"disponivel": False, "motivo": motivo_sb, "obtido_em": previa.get("obtido_em"), "tabelas": previa.get("tabelas", {})}

    return {
        "schema_version": SCHEMA,
        "gerado_em": iso(hoje_utc),
        "fuso": "America/Sao_Paulo",
        "arquivos": arquivos,
        "ausentes_esperados": ausentes_esperados(arquivos, hoje_brt),
        "execucoes": execucoes,
        "supabase": sb,
        "cobertura": montar_cobertura(cfg, arquivos, sb.get("tabelas"), hoje_brt),
    }


def sem_volateis(catalogo):
    c = json.loads(json.dumps(catalogo))
    c.pop("gerado_em", None)
    for bloco in ("execucoes", "supabase"):
        if isinstance(c.get(bloco), dict):
            c[bloco].pop("obtido_em", None)
    return c


def escrever(catalogo, destino=SAIDA):
    """Escreve só quando o conteúdo muda além dos carimbos de geração (evita commits vazios e ciclos)."""
    destino = Path(destino)
    if destino.exists():
        try:
            if sem_volateis(json.loads(destino.read_text(encoding="utf-8"))) == sem_volateis(catalogo):
                return False
        except ValueError:
            pass
    destino.write_text(json.dumps(catalogo, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--saida", default=str(SAIDA))
    ap.add_argument("--sem-rede", action="store_true", help="não consulta GitHub nem Supabase (usa evidências anteriores)")
    args = ap.parse_args(argv)
    destino = Path(args.saida)
    anterior = {}
    if destino.exists():
        try:
            anterior = json.loads(destino.read_text(encoding="utf-8"))
        except ValueError:
            anterior = {}
    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN")
    if args.sem_rede:
        repo = token = None
    cat = montar(carregar_config(), anterior=anterior, repo=repo, token=token,
                 supabase=(None, None) if args.sem_rede else None)
    alterou = escrever(cat, destino)
    print("catalogo: " + ("atualizado" if alterou else "sem mudanças relevantes; arquivo preservado"))
    print(f"catalogo: {len(cat['arquivos'])} arquivos; execuções={'ok' if cat['execucoes']['disponivel'] else cat['execucoes']['motivo']};"
          f" supabase={'ok' if cat['supabase']['disponivel'] else cat['supabase']['motivo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
