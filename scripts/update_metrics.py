#!/usr/bin/env python3
"""
Coleta metricas diarias do Facebook e Instagram via Meta Graph API
e atualiza o arquivo dados/metricas.json.

Variaveis de ambiente necessarias:
  FB_PAGE_ACCESS_TOKEN  -- Token de acesso permanente da pagina
  FB_PAGE_ID            -- ID da pagina do Facebook (padrao: 447748898661292)
"""

import argparse
import os
import json
import sys
import requests
from datetime import date, timedelta, datetime, timezone

from pathlib import Path as _ConfigPath
# Also support importlib loads by workflow guards and offline tests.
sys.path.insert(0, str(_ConfigPath(__file__).resolve().parent))
from meta_graph_config import graph_config, valid_version
from account_metric_quality import counter, extract_day_value, merge_series, recalculate_content, timestamp_day

API_VERSION, BASE_URL = graph_config()

PAGE_ID = os.environ.get("FB_PAGE_ID", "447748898661292")
TOKEN   = os.environ["FB_PAGE_ACCESS_TOKEN"]

# Horário de Brasília (UTC-3) — corrige atribuição de datas em posts noturnos
# (ex: post às 21h BRT = 00h UTC do dia seguinte → seria contado no dia errado)
BRT = timezone(timedelta(hours=-3))
now_brt   = datetime.now(BRT)
yesterday = (now_brt - timedelta(days=1)).date().isoformat()
since     = yesterday
until_    = now_brt.date().isoformat()

# --- Facebook Page Insights ---
# NOTA: alguns nomes de métricas foram alterados na Graph API v18.0+.
# O script tenta o nome principal; se falhar, registra aviso com o nome que falhou
# para facilitar diagnóstico. Nomes alternativos conhecidos estão nos comentários.
FB_METRICS = {
    # viewers únicos
    "visualizadores": "page_total_media_view_unique",
    # visualizações totais
    "visualizacoes":  "page_media_view",
    # engajamentos — se falhar, tentar page_actions_post_reactions_total
    "interacoes":     "page_post_engagements",
    # ações totais no perfil
    "cliques":        "page_total_actions",
    # novos seguidores
    "seguidores":     "page_daily_follows_unique",
    # visitas ao perfil
    "visitas":        "page_views_total",
}

# Nomes alternativos para métricas FB potencialmente depreciadas (v18.0+).
# Se a métrica principal falhar, tenta o alternativo (quando disponível).
FB_METRICS_FALLBACK = {}  # No substitution of retired impressions for media views.

# --- Instagram User Insights ---
# Métricas com série diária nativa (period=day retorna values[{end_time, value}]).
# impressions, profile_views, website_clicks e follower_count foram removidas:
# impressions e follower_count não aceitam period=day em v21;
# profile_views foi renomeada/instabilizada em v20+;
# website_clicks foi substituída por profile_links_taps (ver IG_TOTAL_VALUE_METRICS).
IG_DIRECT_METRICS = {
    "alcance": "reach",
}

# Métricas que exigem metric_type=total_value em v21 — retornam um inteiro
# por janela solicitada. Para granularidade diária, chamamos com since=D, until=D+1.
# ATENÇÃO: "cliques" representa profile_links_taps (toques no link da bio).
# Dados históricos de "cliques" anteriores a esta mudança podem representar
# website_clicks — métrica diferente; não compare os dois períodos diretamente.
IG_TOTAL_VALUE_METRICS = {
    "interacoes": "accounts_engaged",
    "cliques":    "profile_links_taps",
}


def api_get(url, params):
    r = requests.get(url, params=params, timeout=30)
    if not r.ok:
        try:
            err = r.json()
            print(f"  Erro Meta API {r.status_code}: {err}", file=sys.stderr)
        except Exception:
            print(f"  Erro Meta API {r.status_code}: {r.text[:400]}", file=sys.stderr)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(f"API error: {data['error']}")
    return data


def observed_feed_count(url, params, timestamp_key, target_day):
    """Positive observations only; empty/partial inventory cannot prove zero."""
    ids = set()
    seen_pages = set()
    while url:
        if url in seen_pages or len(seen_pages) >= 50:
            return None
        seen_pages.add(url)
        data = api_get(url, params)
        items = data.get("data")
        if not isinstance(items, list):
            return None
        for item in items:
            if not isinstance(item,dict) or not isinstance(item.get("id"),str) or timestamp_day(item.get(timestamp_key)) is None:
                return None
            if timestamp_day(item[timestamp_key]) == target_day and item.get("media_type") != "STORY":
                ids.add(item["id"])
        url = data.get("paging",{}).get("next")
        params = {}
    return len(ids) if ids else None


# ===== FACEBOOK =====

def fetch_facebook_metrics():
    result = {}
    for json_key, metric_name in FB_METRICS.items():
        value = None
        # Tenta o nome principal; em caso de erro, tenta o alternativo (se houver)
        for name in [metric_name, FB_METRICS_FALLBACK.get(metric_name)]:
            if name is None:
                continue
            try:
                data = api_get(
                    f"{BASE_URL}/{PAGE_ID}/insights/{name}/day",
                    params={"since": since, "until": until_, "access_token": TOKEN},
                )
                value = extract_day_value(data["data"][0], yesterday) if data.get("data") else None
                if value is None:
                    continue
                if name != metric_name:
                    print(f"  AVISO FB {json_key}: '{metric_name}' falhou, usando '{name}'",
                          file=sys.stderr)
                break
            except Exception as e:
                print(f"  AVISO FB {json_key} ({name}): {e}", file=sys.stderr)

        if value is None:
            print(f"  AVISO FB {json_key}: todas as tentativas falharam, dia nao gravado",
                  file=sys.stderr)
            continue  # nao inclui no resultado — falha nao vira zero
        result[json_key] = value
        print(f"  FB {json_key}: {value}")

    # Feed inventory is observational; stories use the dedicated collector.
    try:
        count = observed_feed_count(f"{BASE_URL}/{PAGE_ID}/published_posts",
            {"since":since,"until":until_,"access_token":TOKEN,"fields":"id,created_time","limit":100},
            "created_time",yesterday)
        if count is not None:
            result["publicacoes"] = count
    except Exception:
        print("  AVISO FB feed: inventário indisponível",file=sys.stderr)

    return result


# ===== INSTAGRAM =====

def get_ig_user_id():
    data = api_get(
        f"{BASE_URL}/{PAGE_ID}",
        params={"fields": "instagram_business_account", "access_token": TOKEN},
    )
    ig = data.get("instagram_business_account")
    if not ig:
        raise RuntimeError("Pagina sem conta Instagram Business vinculada.")
    return ig["id"]


def fetch_ig_insights_reach(ig_user_id):
    """Coleta reach (série diária nativa) para ontem."""
    return api_get(
        f"{BASE_URL}/{ig_user_id}/insights",
        params={
            "metric": "reach",
            "period": "day",
            "since":  since,
            "until":  until_,
            "access_token": TOKEN,
        },
    )


def fetch_ig_total_value(ig_user_id, metric_name, day_since, day_until):
    """
    Coleta métrica que exige metric_type=total_value para uma janela de exatamente
    um dia (since=D, until=D+1). Retorna o inteiro ou None se indisponível.
    Nunca retorna 0 por falha — somente retorna 0 se a API explicitamente informar 0.
    """
    data = api_get(
        f"{BASE_URL}/{ig_user_id}/insights",
        params={
            "metric":      metric_name,
            "period":      "day",
            "metric_type": "total_value",
            "since":       day_since,
            "until":       day_until,
            "access_token": TOKEN,
        },
    )
    entries = data.get("data", [])
    if not entries:
        return None
    tv = entries[0].get("total_value", {})
    return counter(tv.get("value")) if isinstance(tv,dict) else None


def fetch_instagram_metrics():
    ig_user_id = get_ig_user_id()
    result     = {}

    # --- reach: série diária nativa ---
    try:
        data = fetch_ig_insights_reach(ig_user_id)
        for entry in data.get("data", []):
            if entry.get("name") == "reach":
                value = extract_day_value(entry, yesterday)
                if value is not None:
                    result["alcance"] = value
                    print(f"  IG alcance (reach): {value}")
    except Exception as e:
        print(f"  AVISO IG alcance (reach): {e}", file=sys.stderr)

    # --- accounts_engaged e profile_links_taps: total_value, janela de 1 dia ---
    for json_key, metric_name in IG_TOTAL_VALUE_METRICS.items():
        try:
            value = fetch_ig_total_value(ig_user_id, metric_name, since, until_)
            if value is not None:
                result[json_key] = value
                print(f"  IG {json_key} ({metric_name}): {value}")
            else:
                print(f"  AVISO IG {json_key} ({metric_name}): resposta vazia, dia não gravado",
                      file=sys.stderr)
        except Exception as e:
            print(f"  AVISO IG {json_key} ({metric_name}): {e}", file=sys.stderr)
            # Não grava — falha não vira zero

    # /media is not a historical stories inventory; never infer story zeros.
    try:
        count = observed_feed_count(f"{BASE_URL}/{ig_user_id}/media",
            {"fields":"id,media_type,timestamp","since":since,"until":until_,"access_token":TOKEN,"limit":100},
            "timestamp",yesterday)
        if count is not None:
            result["publicacoes"] = count
    except Exception:
        print("  AVISO IG feed: inventário indisponível",file=sys.stderr)

    return result


# ===== ATUALIZA JSON =====

TRI_LABELS = {1: "1º tri", 2: "2º tri", 3: "3º tri", 4: "4º tri"}


def quarter_of(day_str):
    return (int(day_str[5:7]) - 1) // 3 + 1


def recalcular_conteudo(data, year_str, q):
    recalculate_content(data, year_str, q)


def update_json(fb_metrics, ig_metrics, dry_run=False):
    path = "dados/metricas.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for key, value in fb_metrics.items():
        if counter(value) is not None:
            merge_series(data["series"]["facebook"].setdefault(key, {}), {yesterday:value})

    for key, value in ig_metrics.items():
        if counter(value) is not None:
            merge_series(data["series"]["instagram"].setdefault(key, {}), {yesterday:value})

    if any(counter(v) is not None for v in (*fb_metrics.values(), *ig_metrics.values())):
        data["atualizado"] = max(data.get("atualizado",""), yesterday)

    # Recalcula o resumo trimestral (conteudo) a partir das séries acumuladas
    year_str = yesterday[:4]
    q        = quarter_of(yesterday)
    recalcular_conteudo(data, year_str, q)
    print(f"  Conteudo {year_str} {TRI_LABELS[q]} atualizado.")

    if dry_run:
        print(f"\n[dry-run] registros que seriam gravados em {yesterday}:")
        print("  Facebook:")
        for k, v in fb_metrics.items():
            print(f"    {k}: {v}")
        print("  Instagram:")
        for k, v in ig_metrics.items():
            print(f"    {k}: {v}")
        print("\n[dry-run] metricas.json NAO foi modificado.")
        return

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    print(f"\nmetricas.json atualizado para {yesterday}")


def main():
    parser = argparse.ArgumentParser(
        description="Coleta métricas diárias de Facebook e Instagram e atualiza metricas.json."
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Faz as consultas à API mas não grava no metricas.json.")
    args = parser.parse_args()

    if args.dry_run:
        print("MODO DRY-RUN: nenhum dado sera gravado.\n")

    print(f"Coletando metricas de {yesterday}...\n")
    print("Facebook:")
    fb = fetch_facebook_metrics()

    print("\nInstagram:")
    try:
        ig = fetch_instagram_metrics()
    except Exception as e:
        print(f"  ERRO Instagram: {e}", file=sys.stderr)
        ig = {}

    update_json(fb, ig, dry_run=args.dry_run)


if __name__ == "__main__":
    main()

