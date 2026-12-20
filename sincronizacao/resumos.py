"""Conciliação dos resumos públicos. Padrão local, sem conexão ou efeitos externos."""
import argparse
from collections import Counter
import datetime as dt
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from stories_snapshot import compile_stories
from facebook_stories_snapshot import compile_facebook_stories
from rgi_snapshot import compile_all
from gerar_catalogo import ler_config_supabase

IG = "metricas_stories_resumos"
FB = "metricas_facebook_stories_resumos"
RGI = "metricas_rgi_resumos"
TABLES = (IG, FB, RGI)
ROLE = "metricas_sync"
ZONE = ZoneInfo("America/Belem")


class CheckError(ValueError):
    """Código fixo, sem conteúdo de registros."""


def check(condition, code):
    if not condition:
        raise CheckError(code)


def index_records(doc):
    records = doc["records"]
    indexed = {row["id"]: row for row in records}
    check(records and len(indexed) == len(records), "empty_or_duplicate")
    return indexed


def counts(doc):
    # A atribuição por fonte pode mudar quando a Meta reconhece um ID do Metricool.
    totals = Counter()
    for row in doc["registros"]:
        n = row["quantidade"]
        check(type(n) is int and n > 0, "invalid_count")
        totals[row["trimestre"], row["rede"], row["formato"]] += n
    check(totals, "empty_rgi")
    return totals


def preserve(table, old, new):
    check(new["schema_version"] == old["schema_version"] == 1, "schema")
    if table == RGI:
        before, after = counts(old), counts(new)
        check(not (before - after), "rgi_reduction")
        def closed(doc):
            return {r["trimestre"] for r in doc["cobertura"] if r["fonte"] == "historico"}
        check(closed(old) <= closed(new), "reopened_quarter")
        for q in closed(new):
            def totals(values):
                return {k: n for k, n in values.items() if k[0] == q}
            check(totals(before) == totals(after), "closed_quarter_changed")
        dates = {(r["trimestre"], r["fonte"]): r.get("coleta") for r in new["cobertura"]}
        for r in old["cobertura"]:
            if r.get("coleta"):
                check((dates.get((r["trimestre"], r["fonte"])) or "") >= r["coleta"], "rgi_source_regressed")
        return
    for field in ("metricool_coleta", "meta_coleta"):
        if old.get(field):
            check((new.get(field) or "") >= old[field], "older_source")
    after = index_records(new)
    for key, row in index_records(old).items():
        check(key in after, "lost_story")
        current = after[key]
        for field in ("date", "published_at", "format", "network", "group", "year", "quarter", "period"):
            check(current.get(field) == row.get(field), "story_identity_changed")
        for field in ("metrics", "navigation_available"):
            prev, nxt = (r if field == "metrics" else r.get("provenance", {}) for r in (row, current))
            for name, value in (prev.get(field) or {}).items():
                if value is not None:
                    candidate = (nxt.get(field) or {}).get(name)
                    check(candidate is not None, "lost_metric")
                    if type(value) in (int, float) and value > 0:
                        check(candidate != 0, "metric_reset")


def build(root=ROOT):
    manifest = json.loads((root / "historico/data/manifest.json").read_text())
    periods = set(manifest["periods"])
    docs = {}
    for table, source in ((IG, compile_stories), (FB, compile_facebook_stories), (RGI, compile_all)):
        for doc in source(root):
            year, q = doc["ano"], doc.get("trimestre")
            if year < 2025:
                continue
            # Exercícios históricos inteiramente consolidados não são regravados.
            if table == RGI and all(f"{year} Q{i}" in periods for i in range(1, 5)):
                continue
            key = table, year, q
            check(key not in docs and doc["schema_version"] == 1, "duplicate_period")
            docs[key] = doc
    check(docs, "empty_batch")
    for (table, year, q), doc in docs.items():
        if table == RGI:
            for (quarter, network, fmt), n in counts(doc).items():
                if fmt == "story" and f"{year} Q{quarter}" not in periods:
                    check((IG if network == "instagram" else FB, year, quarter) in docs, "missing_snapshot")
            continue
        network = "instagram" if table == IG else "facebook"
        n = len(index_records(doc))
        expected = counts(docs[RGI, year, None])[q, network, "story"]
        check(n == expected, "rgi_mismatch")
    return docs


def active_batch(docs, now):
    now = now.astimezone(ZONE)
    years = {now.year}
    if now.month == 1 and now.day <= 7:
        years.add(now.year - 1)
    docs = {k: v for k, v in docs.items() if k[1] in years and k[1] >= 2025}
    check(docs and all((RGI, y, None) in docs for _, y, _ in docs), "current_year_absent")
    for (table, _, _), doc in docs.items():
        if table == IG:
            check(doc.get("meta_estado") == "complete", "meta_incomplete")
            if doc.get("meta_coleta"):
                check(dt.datetime.fromisoformat(doc["meta_coleta"]) <= now, "future_meta")
        if doc.get("metricool_coleta"):
            check(dt.date.fromisoformat(doc["metricool_coleta"]) <= now.date(), "future_metricool")
        for r in doc.get("cobertura", []):
            if r.get("coleta"):
                stamp = r["coleta"]
                if len(stamp) == 10:
                    check(dt.date.fromisoformat(stamp) <= now.date(), "future_source")
                else:
                    check(dt.datetime.fromisoformat(stamp) <= now, "future_source")
    return docs


def freshness(docs, now):
    """Alerta por origem mesmo quando o banco reflete fielmente um arquivo parado."""
    local = now.astimezone(ZONE)
    year, q = local.year, (local.month - 1) // 3 + 1
    if local.month == 1 and local.day <= 7 and (RGI, year, None) not in docs:
        # Nenhum registro no novo exercício. Avaliar a última janela disponível.
        year, q = year - 1, 4
    issues = []
    for t in (IG, FB):
        row = docs.get((t, year, q), {})
        stamp = row.get("metricool_coleta")
        if not stamp or not 0 <= (local.date() - dt.date.fromisoformat(stamp)).days <= 1:
            issues.append(t + ": conferir coleta Metricool")
    meta = docs.get((IG, year, q), {}).get("meta_coleta")
    if not meta or not dt.timedelta() <= local - dt.datetime.fromisoformat(meta) <= dt.timedelta(hours=6):
        issues.append("Instagram: conferir coleta Meta")
    feeds = docs.get((RGI, year, None), {}).get("cobertura", [])
    if not any(r["trimestre"] == q and r["fonte"] == "metricool" and r.get("coleta") and
               0 <= (local.date() - dt.date.fromisoformat(r["coleta"])).days <= 1 for r in feeds):
        issues.append("RGI: conferir arquivo de publicações Metricool")
    return issues


def check_access(cur, apply):
    # Uma SELECT com RLS sem política retorna zero linhas, mesmo com dados.
    cur.execute("""SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
                   FROM pg_roles WHERE rolname=current_user""")
    check(cur.fetchone() == (True,), "unsafe_role")
    cur.execute("""SELECT 1 FROM pg_auth_members WHERE current_user::regrole::oid IN (member,roleid)""")
    check(cur.fetchone() is None, "role_membership")
    for table in TABLES:
        cur.execute("SELECT has_table_privilege(%s, 'DELETE, TRUNCATE, TRIGGER')", ("public." + table,))
        check(cur.fetchone() == (False,), "unsafe_privileges")
        if apply:
            cur.execute("""SELECT 1 FROM pg_trigger WHERE tgrelid=%s::regclass
                           AND tgname='resumos_gravador' AND tgenabled IN ('O','A')
                           AND tgtype=62 AND tgfoid=to_regprocedure('public.resumos_exigir_gravador()')
                           AND tgqual IS NULL AND current_setting('session_replication_role')='origin'""",
                        ("public." + table,))
            check(cur.fetchone() == (1,), "writer_guard_missing")
        cur.execute("""SELECT row_security_active(%s::regclass), cmd, policyname
                       FROM pg_policies WHERE schemaname='public' AND tablename=%s
                       AND roles=ARRAY[current_user] AND permissive='PERMISSIVE'""",
                    ("public." + table, table))
        check(set(cur.fetchall()) == {(True, "SELECT", "sync_ler"), (True, "INSERT", "sync_inserir"),
                                      (True, "UPDATE", "sync_atualizar")}, "rls_missing")


def archived_changes(conn, archived):
    """Compara conteúdo, sem confundir a hora da última consulta global com uma retificação."""
    if not archived:
        return []
    changes = []
    with conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SELECT current_user")
        check(cur.fetchone() == (ROLE,), "wrong_role")
        check_access(cur, False)
        for (table, year, q), doc in archived.items():
            check(table in TABLES, "scope")
            cur.execute(f"SELECT resumo FROM public.{table} WHERE ano=%s" +
                        (" AND trimestre=%s" if q else ""), (year, q) if q else (year,))
            row = cur.fetchone()
            field = "registros" if table == RGI else "records"
            if not row or row[0].get(field) != doc[field]:
                changes.append(f"{table} {year} Q{q or '-'}: conferir divergência fora da janela")
    return changes


def sync(conn, docs, apply=False):
    from psycopg2.extras import Json
    with conn, conn.cursor() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        if not apply:
            cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SET LOCAL lock_timeout='5s'")
        cur.execute("SET LOCAL statement_timeout='25s'")
        cur.execute("SELECT current_user, pg_try_advisory_xact_lock(52001201)")
        check(cur.fetchone() == (ROLE, True), "wrong_role_or_busy")
        check_access(cur, apply)
        # Só o exercício em processamento pode receber alterações. Uma fonte
        # inteira ausente também deve ser detectada antes de qualquer INSERT.
        years = sorted({y for _, y, _ in docs})
        for table in (IG, FB):
            cur.execute(f"SELECT ano, trimestre FROM public.{table} WHERE ano = ANY(%s)", (years,))
            for y, q in cur.fetchall():
                consolidated = any(r["trimestre"] == q and r["fonte"] == "historico"
                                   for r in docs[RGI, y, None]["cobertura"])
                check(consolidated or (table, y, q) in docs, "missing_source")
        changed = 0
        for (table, year, quarter), doc in docs.items():
            check(table in TABLES and type(year) is int and year >= 2025, "scope")
            keys = {"ano": year}
            if table != RGI:
                check(quarter in (1, 2, 3, 4), "quarter")
                keys["trimestre"] = quarter
            where = " AND ".join(k + "=%s" for k in keys)
            params = tuple(keys.values())
            read = f"SELECT resumo FROM public.{table} WHERE {where}"
            cur.execute(read + (" FOR UPDATE" if apply else ""), params)
            row = cur.fetchone()
            if row and row[0] == doc:
                if apply:
                    cur.execute(f"UPDATE public.{table} SET sincronizado_em=now() WHERE {where}", params)
                    check(cur.rowcount == 1, "check_not_recorded")
                print(table, year, quarter, "idêntico")
                continue
            if row:
                preserve(table, row[0], doc)
            changed += 1
            if apply:
                if row:
                    cur.execute(f"UPDATE public.{table} SET resumo=%s,sincronizado_em=now(),alterado_em=now() WHERE {where}",
                                (Json(doc), *params))
                else:
                    columns = ", ".join(keys)
                    slots = ", ".join(["%s"] * len(keys))
                    cur.execute(f"INSERT INTO public.{table} ({columns},resumo,sincronizado_em,alterado_em) VALUES ({slots},%s,now(),now())",
                                (*params, Json(doc)))
            print(table, year, quarter, "alteração na transação" if apply else "diferença")
        if apply:
            for (table, year, q), doc in docs.items():
                cur.execute(f"SELECT resumo FROM public.{table} WHERE ano=%s" +
                            (" AND trimestre=%s" if table != RGI else ""),
                            (year, q) if table != RGI else (year,))
                check(cur.fetchone() == (doc,), "readback")
    return changed


def verify_public(docs, fetch=urlopen):
    url, key = ler_config_supabase(ROOT / "historico/interface/rgi-config.js")
    for (table, year, q), doc in docs.items():
        path = f"{url}/rest/v1/{table}?select=resumo&ano=eq.{year}"
        if q:
            path += f"&trimestre=eq.{q}"
        req = Request(path, headers={"apikey": key, "Cache-Control": "no-cache"})
        with fetch(req, timeout=20) as response:
            check(json.load(response) == [{"resumo": doc}], "public_mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["local", "compare", "apply"], default="local")
    mode = parser.parse_args().mode
    docs = build()
    for (table, year, q), doc in docs.items():
        print(table, year, q, sum(counts(doc).values()) if table == RGI else len(doc["records"]))
    if mode == "local":
        return
    check(os.environ.get("GITHUB_REPOSITORY") == "unifesspa-ascom/metricas"
          and os.environ.get("GITHUB_REF") == "refs/heads/main"
          and os.environ.get("SYNC_MODE") == mode, "disabled")
    check(mode != "apply" or os.environ.get("WRITE_ALLOWED") == "sim", "write_disabled")
    now = dt.datetime.now(ZONE)
    # O recálculo histórico pertence a outro processo.
    inventory = docs
    docs = active_batch(inventory, now)
    archived = {k: v for k, v in inventory.items() if k[1] < now.year and k not in docs}
    alerts = freshness(docs, now)
    for alert in alerts:
        print("::warning::" + alert)
    import psycopg2
    from psycopg2.extensions import parse_dsn
    url, _ = ler_config_supabase(ROOT / "historico/interface/rgi-config.js")
    project = url.split("//")[1].split(".")[0]
    opts = parse_dsn(os.environ["SYNC_DSN"])
    host = opts.get("host", "")
    direct = host == f"db.{project}.supabase.co" and opts.get("user") == ROLE
    pool = host.endswith(".pooler.supabase.com") and opts.get("user") == f"{ROLE}.{project}"
    check((direct or pool) and "," not in host and opts.get("port", "5432") == "5432"
          and opts.get("dbname") == "postgres", "wrong_destination")
    conn = psycopg2.connect(host=host, dbname="postgres", port=5432, user=opts["user"],
                            password=opts["password"], sslmode="verify-full", connect_timeout=12)
    try:
        for message in archived_changes(conn, archived):
            alerts.append(message)
            print("::warning::" + message)
        changed = sync(conn, docs, apply=mode == "apply")
    finally:
        conn.close()
    print("Transação concluída. Diferenças:", changed)
    check(mode != "compare" or not changed, "pending_changes")
    verify_public(docs)
    print("Leitura pública conferida")
    check(not alerts, "check_source_freshness")


if __name__ == "__main__":
    try:
        main()
    except CheckError as exc:
        print("::error::Verificação interrompida:", exc)
        sys.exit(1)
    except Exception as exc:
        # Erros de conexão, SQL e validação podem conter URLs ou dados.
        print("::error::Falha na sincronização:", type(exc).__name__)
        sys.exit(1)
