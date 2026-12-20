"""Testes isolados da Frente B, inclusive no job PostgreSQL 17."""
import copy
import datetime as dt
import io
import json
from pathlib import Path
import sys
import unittest

import yaml
from institucional_pg import TempPostgres, available

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sincronizacao"))
import resumos as s

IG, FB, RGI = (s.IG, 2026, 4), (s.FB, 2026, 4), (s.RGI, 2026, None)


def batch():
    result = {}
    rows = []
    for key, net in ((IG, "instagram"), (FB, "facebook")):
        result[key] = dict(schema_version=1, ano=2026, trimestre=4,
                           metricool_coleta="2026-12-20",
                           records=[dict(id=net, metrics={"views": 0}, provenance={})])
        rows.append(dict(rede=net, trimestre=4, formato="story", quantidade=1, fonte="metricool"))
    result[IG]["meta_coleta"] = "2026-12-20T12:00:00Z"
    result[RGI] = dict(schema_version=1, ano=2026, registros=rows, cobertura=[
        dict(trimestre=4, fonte="metricool", coleta="2026-12-20")])
    return result


class Rules(unittest.TestCase):
    def test_dry_default(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/sincronizar-resumos.yml").read_text())
        events = workflow.get("on", workflow.get(True))
        self.assertEqual(list(events), ["workflow_dispatch"])
        self.assertEqual(events["workflow_dispatch"]["inputs"]["mode"]["default"], "compare")
        job = workflow["jobs"]["sync"]
        self.assertEqual(job["environment"], "resumos-producao")
        self.assertEqual(job["permissions"], {"contents": "read"})
        for rule in ("refs/heads/main", "RESUMOS_HABILITADOS", "unifesspa-ascom/metricas"):
            self.assertIn(rule, job["if"])
        self.assertIn("RESUMOS_GRAVAR", str(job["steps"]))
        self.assertNotIn("secrets.", str(workflow["jobs"]["alert"]))

    def test_inventory(self):
        docs = s.build()
        self.assertTrue(all(k[1] >= 2025 for k in docs))
        for (table, y, q), v in docs.items():
            if table != s.RGI:
                network = "instagram" if table == s.IG else "facebook"
                self.assertEqual(len(v["records"]), s.counts(docs[s.RGI, y, None])[q, network, "story"])

    def test_preserve(self):
        old = batch()[IG]
        for field, value in (("id", "other"), ("metrics", {"views": None})):
            new = copy.deepcopy(old)
            new["records"][0][field] = value
            with self.assertRaises(s.CheckError):
                s.preserve(s.IG, old, new)
        with self.assertRaisesRegex(s.CheckError, "older_source"):
            s.preserve(s.IG, old, dict(old, metricool_coleta="2026-12-19"))
        with self.assertRaisesRegex(s.CheckError, "duplicate"):
            s.index_records(dict(old, records=old["records"] * 2))

    def test_reclassification(self):
        old = batch()[RGI]
        new = copy.deepcopy(old)
        new["registros"][0]["fonte"] = "meta"
        s.preserve(s.RGI, old, new)
        new["registros"].pop()
        with self.assertRaisesRegex(s.CheckError, "rgi_reduction"):
            s.preserve(s.RGI, old, new)

    def test_closed_quarter(self):
        old = batch()[RGI]
        old["cobertura"][0].update(fonte="historico")
        new = copy.deepcopy(old)
        new["registros"][0]["quantidade"] += 5
        with self.assertRaisesRegex(s.CheckError, "closed_quarter_changed"):
            s.preserve(s.RGI, old, new)
        with self.assertRaisesRegex(s.CheckError, "reopened_quarter"):
            s.preserve(s.RGI, old, batch()[RGI])

    def test_identity_and_reset(self):
        for key in (FB, IG):
            old = batch()[key]
            old["records"][0]["metrics"]["views"] = 7
            for field in ("date", "published_at", "format", "network", "group", "year", "quarter", "period"):
                new = copy.deepcopy(old)
                new["records"][0][field] = "changed"
                with self.assertRaisesRegex(s.CheckError, "story_identity_changed"):
                    s.preserve(key[0], old, new)
            with self.assertRaisesRegex(s.CheckError, "metric_reset"):
                s.preserve(key[0], old, batch()[key])

    def test_stale(self):
        now = dt.datetime(2026, 12, 20, 12, tzinfo=s.ZONE)
        self.assertFalse(s.freshness(batch(), now))
        self.assertEqual(len(s.freshness(batch(), now + dt.timedelta(days=3))), 4)

    def test_incomplete_and_future(self):
        now = dt.datetime(2026, 12, 20, 12, tzinfo=s.ZONE)
        docs = batch()
        docs[IG]["meta_estado"] = "partial"
        with self.assertRaisesRegex(s.CheckError, "meta_incomplete"):
            s.active_batch(docs, now)
        docs[IG]["meta_estado"] = "complete"
        docs[FB]["metricool_coleta"] = "2026-12-21"
        with self.assertRaisesRegex(s.CheckError, "future_metricool"):
            s.active_batch(docs, now)

    def test_year_boundary(self):
        new_year = dt.datetime(2027, 1, 1, 12, tzinfo=s.ZONE)
        docs = batch()
        docs[IG].update(meta_estado="complete", meta_coleta="2027-01-01T14:00:00Z")
        for key in (IG, FB):
            docs[key]["metricool_coleta"] = "2026-12-31"
        docs[RGI]["cobertura"][0]["coleta"] = "2026-12-31"
        self.assertEqual(s.active_batch(docs, new_year), docs)
        self.assertFalse(s.freshness(docs, new_year))
        with self.assertRaisesRegex(s.CheckError, "current_year_absent"):
            s.active_batch(docs, new_year.replace(day=8))
        key = (s.RGI, 2027, None)
        docs[key] = dict(docs[RGI], ano=2027)
        self.assertEqual(len(s.active_batch(docs, new_year.replace(day=7))), 4)
        self.assertEqual(list(s.active_batch(docs, new_year.replace(day=8))), [key])
        self.assertEqual(len(s.active_batch(docs, dt.datetime(2027,1,8,2,tzinfo=dt.timezone.utc))), 4)

    def test_missing_date(self):
        docs = batch()
        docs[RGI]["cobertura"][0]["coleta"] = None
        self.assertEqual(len(s.freshness(docs, dt.datetime(2026,12,20,12,tzinfo=s.ZONE))), 1)

    def test_public(self):
        docs = batch()
        replies = iter(docs.values())
        s.verify_public(docs, lambda req, timeout: io.BytesIO(json.dumps([{"resumo": next(replies)}]).encode()))
        with self.assertRaisesRegex(s.CheckError, "public_mismatch"):
            s.verify_public(docs, lambda req, timeout: io.BytesIO(b"[]"))


@unittest.skipUnless(available(), "PostgreSQL temporário indisponível")
class LocalDatabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg2
        pg = TempPostgres()
        dsn = pg.start()
        cls.addClassCleanup(pg.stop)
        cls.admin = psycopg2.connect(dsn)
        cls.addClassCleanup(cls.admin.close)
        cls.admin.autocommit = True
        with cls.admin.cursor() as c:
            c.execute("CREATE ROLE metricas_sync LOGIN")
            c.execute("CREATE TABLE editorial (id int)")
            for table in s.TABLES:
                tri = ", trimestre int" if table != s.RGI else ""
                pk = "ano,trimestre" if tri else "ano"
                c.execute(f"CREATE TABLE {table} (ano int{tri}, resumo jsonb NOT NULL, sincronizado_em timestamptz, PRIMARY KEY ({pk}))")
                c.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            c.execute((ROOT / "sincronizacao/preparar.sql").read_text())
            c.execute((ROOT / "sincronizacao/exclusividade.sql").read_text())
            c.execute("SELECT extract(year from now() at time zone 'America/Belem')::int")
            cls.year = c.fetchone()[0]
        cls.conn = psycopg2.connect(dsn, user=s.ROLE)
        cls.addClassCleanup(cls.conn.close)

    def setUp(self):
        with self.admin.cursor() as c:
            with self.admin:
                c.execute("SET LOCAL session_replication_role = replica")
                c.execute("TRUNCATE " + ",".join(s.TABLES))

    def run_sync(self, docs, apply=False):
        # Exercício de teste móvel para exercitar a política em qualquer ano.
        scoped = {(t,self.year,q):dict(doc,ano=self.year)
                  for (t,y,q),doc in docs.items() if y == max(k[1] for k in docs)}
        return s.sync(self.conn, scoped, apply)

    def test_missing_policy(self):
        self.run_sync(batch(), True)
        for policy in ("sync_ler", "sync_inserir", "sync_atualizar"):
            with self.admin.cursor() as c:
                c.execute(f"ALTER POLICY {policy} ON {s.FB} TO postgres")
                try:
                    for write in (False, True):
                        with self.assertRaisesRegex(s.CheckError, "rls_missing"):
                            self.run_sync(batch(), write)
                finally:
                    c.execute(f"ALTER POLICY {policy} ON {s.FB} TO metricas_sync")

    def test_check_vs_change(self):
        def times():
            with self.admin.cursor() as c:
                c.execute(f"SELECT sincronizado_em,alterado_em FROM {s.IG}")
                return c.fetchone()
        docs = batch()
        self.run_sync(docs, True)
        first = times()
        self.assertEqual(first[0], first[1])
        self.assertEqual(self.run_sync(docs), 0)
        self.assertEqual(first, times())
        self.assertEqual(self.run_sync(docs, True), 0)
        second = times()
        self.assertGreater(second[0], first[0])
        self.assertEqual(second[1], first[1])
        docs[IG]["records"][0]["metrics"]["views"] = 7
        self.assertEqual(self.run_sync(docs, True), 1)
        self.assertGreater(times()[1], second[1])

    def test_rls_old_year(self):
        import psycopg2
        with self.assertRaises(psycopg2.errors.InsufficientPrivilege), self.conn, self.conn.cursor() as c:
            c.execute(f"INSERT INTO {s.RGI}(ano,resumo) VALUES (2024,'{{}}')")

    def test_writer_exclusive(self):
        import psycopg2
        with self.admin.cursor() as c:
            for table in s.TABLES:
                with self.assertRaises(psycopg2.errors.InsufficientPrivilege):
                    c.execute(f"UPDATE {table} SET sincronizado_em=now()")
            c.execute((ROOT / "sincronizacao/retirar_exclusividade.sql").read_text())
            try:
                self.assertEqual(self.run_sync(batch()), 3)
                with self.assertRaisesRegex(s.CheckError, "writer_guard_missing"):
                    self.run_sync(batch(), True)
                c.execute(f"UPDATE {s.FB} SET sincronizado_em=now()")
            finally:
                c.execute((ROOT / "sincronizacao/exclusividade.sql").read_text())

    def test_excess_grants(self):
        with self.admin.cursor() as c:
            c.execute(f"GRANT DELETE ON {s.FB} TO metricas_sync")
            try:
                with self.assertRaisesRegex(s.CheckError, "unsafe_privileges"):
                    self.run_sync(batch())
            finally:
                c.execute(f"REVOKE DELETE ON {s.FB} FROM metricas_sync")

    def test_archived_compare(self):
        self.run_sync(batch(), True)
        old = {(t,self.year,q):v for (t,y,q),v in batch().items()}
        old[s.IG,self.year,4]["meta_coleta"] = "2027-02-02T12:00:00Z"
        self.assertEqual(s.archived_changes(self.conn, old), [])
        old[s.IG,self.year,4]["records"][0]["metrics"]["views"] = 5
        self.assertEqual(len(s.archived_changes(self.conn, old)), 1)
        self.assertEqual(self.run_sync(batch()), 0)

    def test_rls_update_outside_window(self):
        with self.admin.cursor() as c, self.admin:
            c.execute("SET LOCAL session_replication_role = replica")
            c.execute(f"INSERT INTO {s.RGI}(ano,resumo) VALUES (%s,'{{}}')", (self.year+1,))
        with self.conn, self.conn.cursor() as c:
            c.execute(f"UPDATE {s.RGI} SET sincronizado_em=now() WHERE ano=%s", (self.year+1,))
            self.assertEqual(c.rowcount, 0)

    def test_real_roundtrip(self):
        docs = s.build()
        docs = {k:v for k,v in docs.items() if k[1] == max(key[1] for key in docs)}
        self.assertEqual(self.run_sync(docs), len(docs))
        self.assertEqual(self.run_sync(docs, True), len(docs))
        self.assertEqual(self.run_sync(docs, True), 0)
        self.assertEqual(self.run_sync(docs), 0)

    def test_rollback_third_table(self):
        docs = batch()
        self.run_sync(docs, True)
        for key in (IG, FB):
            docs[key]["records"][0]["metrics"]["views"] = 11
        docs[RGI]["registros"].pop()
        with self.assertRaisesRegex(s.CheckError, "rgi_reduction"):
            self.run_sync(docs, True)
        self.assertEqual(self.run_sync(batch()), 0)

    def test_source_absent(self):
        docs = batch()
        self.run_sync(docs, True)
        del docs[FB]
        with self.assertRaisesRegex(s.CheckError, "missing_source"):
            self.run_sync(docs, True)

    def test_restricted(self):
        import psycopg2
        for query in ("DELETE FROM metricas_rgi_resumos", "TRUNCATE metricas_stories_resumos",
                      "SELECT * FROM editorial", "UPDATE editorial SET id=1"):
            with self.assertRaises(psycopg2.errors.InsufficientPrivilege), self.conn, self.conn.cursor() as c:
                c.execute(query)

    def test_exclusive(self):
        with self.admin.cursor() as c:
            c.execute("SELECT pg_advisory_lock(52001201)")
            try:
                with self.assertRaisesRegex(s.CheckError, "busy"):
                    self.run_sync(batch(), True)
            finally:
                c.execute("SELECT pg_advisory_unlock(52001201)")
