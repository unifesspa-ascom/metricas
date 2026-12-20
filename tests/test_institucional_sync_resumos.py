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
                c.execute(f"GRANT SELECT, INSERT, UPDATE(resumo,sincronizado_em) ON {table} TO metricas_sync")
        cls.conn = psycopg2.connect(dsn, user=s.ROLE)
        cls.addClassCleanup(cls.conn.close)

    def setUp(self):
        with self.admin.cursor() as c:
            c.execute("TRUNCATE " + ",".join(s.TABLES))

    def test_real_roundtrip(self):
        docs = s.build()
        self.assertEqual(s.sync(self.conn, docs), len(docs))
        self.assertEqual(s.sync(self.conn, docs, True), len(docs))
        self.assertEqual(s.sync(self.conn, docs, True), 0)
        self.assertEqual(s.sync(self.conn, docs), 0)

    def test_rollback_third_table(self):
        docs = batch()
        s.sync(self.conn, docs, True)
        for key in (IG, FB):
            docs[key]["records"][0]["metrics"]["views"] = 11
        docs[RGI]["registros"].pop()
        with self.assertRaisesRegex(s.CheckError, "rgi_reduction"):
            s.sync(self.conn, docs, True)
        self.assertEqual(s.sync(self.conn, batch()), 0)

    def test_source_absent(self):
        docs = batch()
        s.sync(self.conn, docs, True)
        del docs[FB]
        with self.assertRaisesRegex(s.CheckError, "missing_source"):
            s.sync(self.conn, docs, True)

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
                    s.sync(self.conn, batch(), True)
            finally:
                c.execute("SELECT pg_advisory_unlock(52001201)")
