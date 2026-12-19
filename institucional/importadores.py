"""Importadores das fontes existentes para a base institucional.

Regras: o lote bruto é preservado (hash, registros); duplicatas e sobreposições são detectadas e registradas;
métricas indisponíveis não viram zero; a classificação de autoria é conservadora; nada é apagado.
"""
import csv
import datetime as dt
import io
import json
import pathlib

from . import normalize as N

ORIGIN_TZ_WORKBOOK = "America/Los_Angeles"   # comprovado: IG 343/343 exatos vs Graph (auditoria 2026-12)


# --------------------------------------------------------------------------------------------- lotes
def register_batch(cur, source, network, path=None, data=None, file_name=None, period=(None, None), kind=None, extracted_at=None, quality=None):
    """Registra o lote. Retorna (batch_id, novo?). Hash repetido => 'duplicate_skipped' e nenhum dado novo."""
    if data is None:
        data = pathlib.Path(path).read_bytes()
    sha = N.sha256_bytes(data)
    cur.execute("select id from inst_raw.import_batch where source=%s and network is not distinct from %s and file_sha256=%s", (source, network, sha))
    row = cur.fetchone()
    if row:
        cur.execute("insert into inst_raw.batch_event(batch_id, event, detail) values (%s,'duplicate_skipped',%s)", (row[0], json.dumps({"file": file_name or str(path)})))
        return row[0], False
    status = "imported"
    cur.execute("""insert into inst_raw.import_batch(source, network, kind, file_name, file_sha256, byte_size, period_start, period_end, extracted_at, status, quality)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                (source, network, kind, file_name or (pathlib.Path(path).name if path else None), sha, len(data), period[0], period[1], extracted_at, status, json.dumps(quality or {})))
    bid = cur.fetchone()[0]
    if period[0] and period[1]:
        cur.execute("""select id, file_sha256 from inst_raw.import_batch where source=%s and network is not distinct from %s and id<>%s
                       and period_start is not null and daterange(period_start, period_end, '[]') && daterange(%s,%s,'[]')""", (source, network, bid, period[0], period[1]))
        for oid, osha in cur.fetchall():
            cur.execute("insert into inst_raw.batch_event(batch_id, event, detail) values (%s,'overlap_detected',%s)", (bid, json.dumps({"with_batch": oid, "with_sha256": osha})))
    return bid, True


def store_raw(cur, bid, rows):
    for i, r in enumerate(rows, 1):
        blob = json.dumps(r, ensure_ascii=False, sort_keys=True, default=str)
        cur.execute("insert into inst_raw.raw_record(batch_id, ordinal, payload, row_sha256) values (%s,%s,%s,%s)", (bid, i, blob, N.sha256_bytes(blob.encode())))


# --------------------------------------------------------------------------------------- publicações
def upsert_publication(cur, network, kind, external_id, *, permalink=None, fmt=None, published_original=None, origin_tz=None,
                       date_only=None, authorship="unconfirmed", collaborator=None, origin=None, seen_at=None, found=True):
    """Cria ou atualiza (sem apagar nem degradar). Casa por shortcode antes do ID externo, para não duplicar entre fontes."""
    sc = N.shortcode(permalink)
    pid = None
    if sc:
        cur.execute("select id from inst_core.publication where network=%s and kind=%s and shortcode=%s", (network, kind, sc))
        r = cur.fetchone()
        pid = r[0] if r else None
    if pid is None:
        cur.execute("select id from inst_core.publication where network=%s and kind=%s and external_id=%s", (network, kind, str(external_id)))
        r = cur.fetchone()
        pid = r[0] if r else None
    f = dict(permalink=permalink, shortcode=sc, format=fmt)
    if published_original and origin_tz:
        utc, bel = N.to_belem(published_original, origin_tz)
        f.update(published_at_original=published_original, origin_tz=origin_tz, published_at_utc=utc, published_at_belem=bel,
                 published_date_belem=bel.date(), time_basis="proven")
    elif date_only:
        f.update(published_date_belem=date_only, time_basis="date_only")
    seen = seen_at or dt.datetime.now(dt.timezone.utc)
    if pid is None:
        cols = ["network", "kind", "external_id", "authorship_class", "collaborator", "origin", "first_seen_at", "last_seen_at"] + [k for k, v in f.items() if v is not None]
        vals = [network, kind, str(external_id), authorship, collaborator, origin, seen, seen] + [v for v in f.values() if v is not None]
        cur.execute(f"insert into inst_core.publication({','.join(cols)}) values ({','.join(['%s'] * len(cols))}) returning id", vals)
        pid = cur.fetchone()[0]
        created = True
    else:
        created = False
        sets, vals = ["last_seen_at = greatest(last_seen_at, %s)", "first_seen_at = least(first_seen_at, %s)"], [seen, seen]
        for k, v in f.items():
            if v is not None and k not in ("published_at_original",):
                if k == "published_date_belem" and f.get("time_basis") == "date_only":
                    continue  # data sem hora não substitui horário comprovado
                if k == "time_basis" and v == "date_only":
                    continue
                sets.append(f"{k} = coalesce({k}, %s)" if k in ("shortcode", "permalink", "format") else f"{k} = %s")
                vals.append(v)
        if authorship != "unconfirmed":
            sets.append("authorship_class = case when authorship_class = 'unconfirmed' then %s else authorship_class end"); vals.append(authorship)
        if collaborator:
            sets.append("collaborator = coalesce(collaborator, %s)"); vals.append(collaborator)
        if found:
            sets.append("availability_state = case when availability_state = 'unknown' then 'found_in_source' else availability_state end, availability_evidence = case when availability_state = 'unknown' then %s else availability_evidence end")
            vals.append("localizada na fonte " + (origin or "") + " na data da consulta")
        vals.append(pid)
        cur.execute(f"update inst_core.publication set {', '.join(sets)} where id=%s", vals)
    if created and found:
        cur.execute("update inst_core.publication set availability_state='found_in_source', availability_evidence=%s where id=%s", ("localizada na fonte " + (origin or "") + " na data da consulta", pid))
    return pid, created


def add_measurements(cur, pid, observed_at, source, batch_id, metrics):
    """metrics: dict nome->valor bruto. Insere somente observações novas; indisponível fica indisponível (não zero)."""
    n = 0
    for name, raw in metrics.items():
        m = N.metric_name(name)
        if not m:
            continue
        val, av, tok = N.metric_value(raw)
        cur.execute("""insert into inst_core.measurement(publication_id, observed_at, source, batch_id, metric, value, availability, raw_token)
                       values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict (publication_id, source, metric, observed_at) do nothing""",
                    (pid, observed_at, source, batch_id, m, val, av, tok))
        n += cur.rowcount
    return n


# -------------------------------------------------------------------------------------- Meta Insights
def import_insights_csv(cur, path, network, extracted_at=None):
    data = pathlib.Path(path).read_bytes()
    text = data.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    datas = [r["data"][:10] for r in rows if r.get("data")]
    period = (min(datas), max(datas)) if datas else (None, None)
    cols = [c for c in rows[0].keys() if c != "data"] if rows else []
    d_objs = sorted({dt.date.fromisoformat(d) for d in datas})
    gaps = [str(d_objs[i] + dt.timedelta(1)) for i in range(len(d_objs) - 1) if (d_objs[i + 1] - d_objs[i]).days > 1] if d_objs else []
    blank = {c: sum(1 for r in rows if (r.get(c) or "").strip() == "") for c in cols}
    neg = {c: sum(1 for r in rows if (r.get(c) or "").strip().lstrip().startswith("-")) for c in cols}
    q = {"rows": len(rows), "blank_cells": blank, "negative_cells": neg, "date_gaps_after": gaps}
    bid, new = register_batch(cur, "meta_insights_csv", network, data=data, file_name=pathlib.Path(path).name, period=period, kind="daily_activity", extracted_at=extracted_at, quality=q)
    if not new:
        return {"batch_id": bid, "new": False, "rows": 0}
    store_raw(cur, bid, rows)
    if gaps:
        cur.execute("insert into inst_raw.batch_event(batch_id, event, detail) values (%s,'incomplete_detected',%s)", (bid, json.dumps({"gaps_after": gaps})))
    n = 0
    metric_map = {"Visualizações": "views", "Visualizadores": "viewers", "Alcance": "reach", "Interações com o conteúdo": "interactions_platform",
                  "Cliques no link": "link_clicks", "Visitas": "profile_visits", "Seguidores": "followers_flow"}
    for r in rows:
        if not r.get("data"):
            continue
        for col in cols:
            m = metric_map.get(col.strip())
            if not m:
                continue
            val, av, tok = N.metric_value(r[col])
            cur.execute("""insert into inst_core.daily_activity(network, activity_date, metric, value, availability, raw_token, source, batch_id)
                           values (%s,%s,%s,%s,%s,%s,'meta_insights_csv',%s) on conflict do nothing""", (network, r["data"][:10], m, val, av, tok, bid))
            n += cur.rowcount
    return {"batch_id": bid, "new": True, "rows": len(rows), "daily_values": n, "gaps": gaps}


# ------------------------------------------------------------------------------------- planilha histórica
def import_workbook_json(cur, path, network, kind, observed_at, since_year=2025):
    """facebook.json / instagram-posts.json / instagram-stories.json derivados da planilha. Horários do Pacífico (comprovado)."""
    data = pathlib.Path(path).read_bytes()
    recs = [r for r in json.loads(data)["records"] if r.get("year", 0) >= since_year]
    bid, new = register_batch(cur, "historical_workbook", network, data=data, file_name=pathlib.Path(path).name, kind=kind, extracted_at=observed_at,
                              period=(min(r["published_at"][:10] for r in recs), max(r["published_at"][:10] for r in recs)) if recs else (None, None),
                              quality={"records_since": since_year, "n": len(recs)})
    if not new:
        return {"batch_id": bid, "new": False, "created": 0}
    store_raw(cur, bid, recs)
    created = 0
    for r in recs:
        # fuso comprovado apenas para posts; stories: "not_specified_in_workbook" -> só a data, sem conversão
        proven = kind != "story"
        pid, c = upsert_publication(cur, network, kind, r["id"], permalink=r.get("url"), fmt=r.get("format"),
                                    published_original=r["published_at"] if proven else None, origin_tz=ORIGIN_TZ_WORKBOOK if proven else None,
                                    date_only=None if proven else dt.date.fromisoformat(r["published_at"][:10]), origin="planilha histórica",
                                    seen_at=observed_at, found=False)
        created += c
        add_measurements(cur, pid, observed_at, "historical_workbook", bid, r.get("metrics") or {})
    return {"batch_id": bid, "new": True, "created": created, "records": len(recs)}


# ------------------------------------------------------------------------------- Metricool / Graph (JSON)
def import_metricool_publications(cur, path, observed_at):
    data = pathlib.Path(path).read_bytes()
    j = json.loads(data)["records"]
    bid, new = register_batch(cur, "metricool", None, data=data, file_name=pathlib.Path(path).name, kind="publications", extracted_at=observed_at)
    if not new:
        return {"batch_id": bid, "new": False, "created": 0}
    store_raw(cur, bid, [dict(r, _net=n) for n, rs in j.items() for r in rs])
    created = 0
    for net_key, rs in j.items():
        if net_key not in ("facebook", "instagram-posts"):
            continue
        net = "facebook" if net_key == "facebook" else "instagram"
        for r in rs:
            pid, c = upsert_publication(cur, net, "feed", r["id"], permalink=r.get("url"), fmt=r.get("format"), date_only=r["date"], authorship="own_api",
                                        origin="Metricool", seen_at=observed_at)
            created += c
            add_measurements(cur, pid, observed_at, "metricool", bid, r.get("metrics") or {})
    return {"batch_id": bid, "new": True, "created": created}


def import_metricool_collabs(cur, path, observed_at):
    """Colaborações aceitas (conector do Metricool). Classificação: iniciada por terceiros e aceita, derivada (evidência provisória)."""
    data = pathlib.Path(path).read_bytes()
    recs = json.loads(data)["records"]
    if not recs:
        return {"batch_id": None, "new": False, "created": 0, "empty": True}
    bid, new = register_batch(cur, "metricool", "instagram", data=data, file_name=pathlib.Path(path).name, kind="collabs", extracted_at=observed_at)
    if not new:
        return {"batch_id": bid, "new": False, "created": 0}
    store_raw(cur, bid, recs)
    created = 0
    from collections import Counter
    grupos = Counter((r.get("collaborator"), r["date"], r.get("type")) for r in recs)
    for r in recs:
        pid, c = upsert_publication(cur, "instagram", "feed", r["id"], permalink=r.get("url"), fmt=r.get("type"), date_only=r["date"],
                                    authorship="collab_third_party", collaborator=r.get("collaborator"), origin="Metricool (colaborações)", seen_at=observed_at)
        if grupos[(r.get("collaborator"), r["date"], r.get("type"))] > 1:  # mesmo colaborador, data e tipo: possível duplicidade
            cur.execute("update inst_core.publication set inclusion_status='under_review', inclusion_note=%s where id=%s and inclusion_status='included'",
                        ("mesmo colaborador, data e tipo de outra colaboração (IDs distintos): confirmar duplicidade", pid))
        created += c
        add_measurements(cur, pid, observed_at, "metricool", bid, r.get("metrics") or {})
    return {"batch_id": bid, "new": True, "created": created}


def import_graph_posts(cur, path, observed_at):
    data = pathlib.Path(path).read_bytes()
    j = json.loads(data)
    bid, new = register_batch(cur, "graph_api", None, data=data, file_name=pathlib.Path(path).name, kind="posts", extracted_at=observed_at)
    if not new:
        return {"batch_id": bid, "new": False, "created": 0}
    created = 0
    for net in ("facebook", "instagram"):
        store_raw(cur, bid, [dict(p, _net=net) for p in j.get(net, [])]) if net == "facebook" else None
    for net in ("facebook", "instagram"):
        for p in j.get(net, []):
            pid, c = upsert_publication(cur, net, "feed", p["id"], permalink=p.get("url"), fmt=p.get("tipo"), date_only=p["data"], authorship="own_api",
                                        origin="Graph API", seen_at=observed_at)
            created += c
            m = {"reach": p.get("alc"), "saves": p.get("salv"), "views": p.get("views"), "likes": p.get("curt"), "comments": p.get("com")}
            # alcance/visualizações 0 do coletor = não coletado (revisão D1): registrados como indisponíveis
            for k in ("reach", "views"):
                if m.get(k) == 0:
                    m[k] = None
            add_measurements(cur, pid, observed_at, "graph_api", bid, m)
    return {"batch_id": bid, "new": True, "created": created}


def import_graph_stories(cur, path, observed_at):
    """Stories da Graph API: horário em UTC (comprovado) convertido para America/Belem; todos os snapshots viram histórico de medições."""
    data = pathlib.Path(path).read_bytes()
    j = json.loads(data).get("stories", {})
    bid, new = register_batch(cur, "graph_api", "instagram", data=data, file_name=pathlib.Path(path).name, kind="stories", extracted_at=observed_at)
    if not new:
        return {"batch_id": bid, "new": False, "created": 0}
    store_raw(cur, bid, [v for v in j.values() if isinstance(v, dict)])
    created = measures = 0
    for sid, v in j.items():
        if not isinstance(v, dict):
            continue
        ts = (v.get("published_at") or "")[:19]
        pid, c = upsert_publication(cur, "instagram", "story", sid, published_original=ts or None, origin_tz="UTC" if ts else None,
                                    date_only=None if ts else v.get("publication_date_brt"), authorship="own_api", origin="Graph API (stories)", seen_at=observed_at)
        created += c
        for snap in v.get("snapshots", []):
            when = snap.get("collected_at")
            ms = {}
            for k, m in (snap.get("metrics") or {}).items():
                ms[k] = m.get("value") if isinstance(m, dict) and m.get("status") == "confirmed" else None
            if when and ms:
                measures += add_measurements(cur, pid, when, "graph_api", bid, ms)
    return {"batch_id": bid, "new": True, "created": created, "measurements": measures}


def confirm_api_authorship(cur, network, items, source, observed_at):
    """Marca como autoria própria confirmada pela API as publicações já inventariadas e retornadas pela consulta.
    items: iterável de ids externos ou links. Não cria publicações nem rebaixa classificação; devolve (confirmadas, sem_correspondencia)."""
    ok = miss = 0
    for it in items:
        it = str(it).split("_")[-1] if str(it).isdigit() is False and "_" in str(it) and "/" not in str(it) else str(it)
        sc = N.shortcode(it) if "/" in it else None
        if sc:
            cur.execute("select id from inst_core.publication where network=%s and shortcode=%s", (network, sc))
        else:
            cur.execute("select id from inst_core.publication where network=%s and external_id=%s", (network, it))
        r = cur.fetchone()
        if not r:
            miss += 1
            continue
        cur.execute("""update inst_core.publication set authorship_class = case when authorship_class in ('unconfirmed') then 'own_api' else authorship_class end,
                       availability_state = case when availability_state='unknown' then 'found_in_source' else availability_state end,
                       availability_evidence = case when availability_state='unknown' then %s else availability_evidence end,
                       last_seen_at = greatest(last_seen_at, %s) where id=%s""", ("localizada na fonte " + source + " na data da consulta", observed_at, r[0]))
        ok += 1
    return ok, miss
