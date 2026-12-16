#!/usr/bin/env python3
"""Bounded read-only comparison. No raw payload, identifiers, URLs or values logged."""
import datetime as dt
import os
import re
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, parse_qs
import requests
from meta_graph_config import LEGACY_VERSION, CANDIDATE_VERSION

MAX_GETS_PER_VERSION = 32
ID = re.compile(r"[0-9]+(?:_[0-9]+)?\Z")


def describe_lifetime(data, metric, path, version):
    """Log shape only, never values, object IDs, URL or token."""
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        return
    entries = [e for e in data["data"] if isinstance(e, dict) and e.get("name") == metric]
    for e in entries[:3]:
        values = e.get("values")
        values = values if isinstance(values, list) else []
        scalar = sum(isinstance(v, dict) and type(v.get("value")) is int and v["value"] >= 0 for v in values)
        timed = sum(isinstance(v, dict) and "end_time" in v for v in values)
        print(f"{version} {metric} shape: matches={len(entries)} lifetime={e.get('period') == 'lifetime'} "
              f"values={len(values)} scalar={scalar} end_time={timed} "
              f"direct_count={type(e.get('value')) is int} total_value={isinstance(e.get('total_value'), dict)}")
    paging = data.get("paging", {})
    following = paging.get("next") if isinstance(paging, dict) else None
    if isinstance(following, str):
        try:
            u = urlsplit(following)
            params = parse_qs(u.query)
            same = u.scheme == 'https' and u.hostname == 'graph.facebook.com' and u.path == '/' + version + '/' + path
            print(f"{version} {metric} paging: next=True same_edge={same} "
                  f"since={'since' in params} until={'until' in params} "
                  f"cursor={any(k in params for k in ('after','before','__paging_token'))}")
        except ValueError:
            print(f"{version} {metric} paging: invalid")
    else:
        print(f"{version} {metric} paging: next=False")


def run(version, page, token, session):
    base = f"https://graph.facebook.com/{version}"
    used = 0
    def get(label, path, **params):
        nonlocal used
        if used >= MAX_GETS_PER_VERSION:
            print(f"{version} {label}: LIMITE")
            return None
        used += 1
        try:
            response = session.get(base + "/" + path, params=params,
                                   headers={"Authorization": "Bearer " + token},
                                   timeout=(5, 15), allow_redirects=False)
            data = response.json()
            if not isinstance(data, dict):
                print(f"{version} {label}: RESPOSTA_INVALIDA")
                return None
            if response.status_code != 200 or "error" in data:
                error = data.get("error")
                code = error.get("code") if isinstance(error, dict) else None
                print(f"{version} {label}: HTTP {response.status_code}; Meta {code if type(code) is int else '-'}")
                return None
            if "metric" in params:
                entries = data.get("data", [])
                valid = False
                if isinstance(entries, list):
                    for entry in entries:
                        if not isinstance(entry, dict) or entry.get("name") != params["metric"]:
                            continue
                        candidates = [entry.get("value")]
                        if isinstance(entry.get("total_value"), dict):
                            candidates.append(entry["total_value"].get("value"))
                        if isinstance(entry.get("values"), list):
                            candidates.extend(x.get("value") for x in entry["values"] if isinstance(x, dict))
                        valid |= any(type(x) in (int, float) and x >= 0 for x in candidates)
                print(f"{version} {label}: {'VALOR_PRESENTE' if valid else 'SEM_VALOR_ESCALAR'}")
            elif "data" in data:
                print(f"{version} {label}: {'LISTA_COM_REGISTROS' if data['data'] else 'LISTA_VAZIA'}")
            else:
                print(f"{version} {label}: RESPOSTA_OK")
            return data
        except (requests.RequestException, ValueError):
            print(f"{version} {label}: FALHA_TRANSPORTE_OU_JSON")
            return None
    def first_id(doc):
        for row in (doc or {}).get("data", []):
            if isinstance(row, dict) and isinstance(row.get("id"), str) and ID.fullmatch(row["id"]):
                return row["id"]
        return None
    today = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    since = str(today-dt.timedelta(days=3))
    until = str(today-dt.timedelta(days=1))
    account = get("facebook.account", page, fields="instagram_business_account,followers_count")
    for name in ("page_media_view", "page_total_media_view_unique", "page_post_engagements",
                 "page_total_actions", "page_daily_follows_unique", "page_daily_unfollows_unique",
                 "page_views_total", "page_impressions", "page_impressions_unique"):
        get("facebook." + name, page + "/insights", metric=name, period="day", since=since, until=until)
    post = first_id(get("facebook.posts", page + "/published_posts", fields="id,created_time", limit=5))
    if post:
        for name in ("post_media_view", "post_total_media_view_unique", "post_impressions",
                     "post_impressions_unique", "post_engaged_users", "post_reactions_by_type_total"):
            if name in ("post_media_view", "post_total_media_view_unique"):
                result = get("facebook." + name, post + "/insights", metric=name, period="lifetime")
                describe_lifetime(result, name, post + "/insights", version)
            else:
                get("facebook." + name, post + "/insights", metric=name)
    ig = (account or {}).get("instagram_business_account")
    ig = ig.get("id") if isinstance(ig, dict) else None
    if not isinstance(ig, str) or not ID.fullmatch(ig):
        print(f"{version} instagram: CONTA_INDISPONIVEL")
        return
    for name in ("reach", "views", "accounts_engaged", "profile_links_taps", "follows_and_unfollows"):
        get("instagram." + name, ig + "/insights", metric=name, period="day",
            metric_type="total_value", since=since, until=until)
    media = first_id(get("instagram.media", ig + "/media", fields="id,media_type", limit=5))
    if media:
        for name in ("views", "reach", "saved", "impressions"):
            get("instagram.media." + name, media + "/insights", metric=name)
    story = first_id(get("instagram.stories", ig + "/stories", fields="id,timestamp", limit=5))
    if story:
        for name in ("views", "reach"):
            get("instagram.story." + name, story + "/insights", metric=name)
    else:
        print(f"{version} instagram.story: SEM_AMOSTRA_ATIVA")
    print(f"{version}: {used} chamadas GET")


def main():
    page = os.environ.get("FB_PAGE_ID") or "447748898661292"
    token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
    if not token or not ID.fullmatch(page):
        raise SystemExit("Configuração Meta ausente ou inválida")
    with requests.Session() as session:
        for version in dict.fromkeys((LEGACY_VERSION, CANDIDATE_VERSION)):
            run(version, page, token, session)


if __name__ == "__main__":
    main()
