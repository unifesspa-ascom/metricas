import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional import normalize as N, integridade  # noqa: E402
from institucional_pg import PgTestCase  # noqa: E402

FX = ROOT / "tests/fixtures/institucional"
OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)


class Normalizacao(unittest.TestCase):
    def test_simbolos_indisponiveis_nao_viram_zero(self):
        for tok in ("--", "//", "..", "", None, "n/d"):
            self.assertEqual(N.metric_value(tok)[:2], (None, "unavailable"), tok)
        self.assertEqual(N.metric_value(0)[:2], (0, "observed"))
        self.assertEqual(N.metric_value("-20")[:2], (-20, "observed"))   # negativos preservados
        self.assertEqual(N.metric_value("1.234")[:2], (1234, "observed"))

    def test_fuso_pacifico_para_belem(self):
        utc, bel = N.to_belem("2025-06-30T18:47", "America/Los_Angeles")
        self.assertEqual(utc.isoformat(), "2025-07-01T01:47:00+00:00")
        self.assertEqual(bel.isoformat(), "2025-06-30T22:47:00")   # continua em T2
        self.assertEqual(N.to_belem("2026-11-11T20:39:40", "UTC")[1].isoformat(), "2026-11-11T17:39:40")

    def test_shortcode_e_aliases(self):
        self.assertEqual(N.shortcode("https://www.instagram.com/reel/XyZ_1/?x=1"), "XyZ_1")
        self.assertEqual(N.metric_name("Curtidas"), "likes")
        self.assertEqual(N.metric_name("impressions"), "impressions")   # impressões nunca viram visualizações
        self.assertEqual(N.metric_name("reactions"), "reactions_export")  # reações da planilha não são curtidas


class Integridade(unittest.TestCase):
    def test_manifesto_detecta_alteracao_e_ausencia(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d); (root / "a.json").write_text("{}"); (root / "b.json").write_text("[]")
            mf = integridade.build_manifest(root, ["*.json"])
            self.assertTrue(integridade.verify_manifest(root, mf)["ok"])
            (root / "a.json").write_text('{"x":1}'); (root / "b.json").unlink()
            r = integridade.verify_manifest(root, mf)
            self.assertFalse(r["ok"]); self.assertEqual(r["alterados"], ["a.json"]); self.assertEqual(r["ausentes"], ["b.json"])

    def test_material_privado_so_fora_do_versionamento(self):
        integridade.assert_private_path("/tmp/x/manifesto.json")
        with self.assertRaises(ValueError):
            integridade.assert_private_path(str(ROOT / "docs/manifesto.json"))
        self.assertIn(".institucional-privado/", (ROOT / ".gitignore").read_text())


class Importacao(PgTestCase):
    def test_insights_csv_vazios_negativos_duplicata_e_lacuna(self):
        from institucional import importadores as imp
        r = imp.import_insights_csv(self.cur, FX / "insights_instagram_fixture.csv", "instagram", OBS)
        self.assertTrue(r["new"]); self.assertEqual(r["gaps"], ["2025-01-03"])  # dia ausente detectado
        self.cur.execute("select value, availability from inst_core.daily_activity where metric='interactions_platform' and activity_date='2025-01-01'")
        self.assertEqual(self.cur.fetchone(), (-20, "observed"))
        self.cur.execute("select availability, value from inst_core.daily_activity where metric='followers_flow' and activity_date='2025-01-01'")
        self.assertEqual(self.cur.fetchone(), ("unavailable", None))
        self.cur.execute("select count(*) from inst_raw.batch_event where event='incomplete_detected'"); self.assertEqual(self.cur.fetchone()[0], 1)
        again = imp.import_insights_csv(self.cur, FX / "insights_instagram_fixture.csv", "instagram", OBS)
        self.assertFalse(again["new"])   # mesmo arquivo => duplicado
        self.cur.execute("select count(*) from inst_core.daily_activity"); self.assertEqual(self.cur.fetchone()[0], 18)

    def test_periodo_sobreposto_com_conteudo_diferente_e_registrado(self):
        from institucional import importadores as imp
        imp.import_insights_csv(self.cur, FX / "insights_instagram_fixture.csv", "instagram", OBS)
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "outro.csv"
            p.write_text("data,Visualizações,Alcance,Interações com o conteúdo,Cliques no link,Visitas,Seguidores\n2025-01-02,0,121,3,0,6,2\n")
            r = imp.import_insights_csv(self.cur, p, "instagram", OBS)
        self.assertTrue(r["new"])
        self.cur.execute("select count(*) from inst_raw.batch_event where event='overlap_detected'"); self.assertEqual(self.cur.fetchone()[0], 1)
        # a série vigente usa o lote mais recente, sem apagar o anterior
        self.cur.execute("select value from inst_core.daily_activity_current where activity_date='2025-01-02' and metric='reach'"); self.assertEqual(int(self.cur.fetchone()[0]), 121)
        self.cur.execute("select count(*) from inst_core.daily_activity where activity_date='2025-01-02' and metric='reach'"); self.assertEqual(self.cur.fetchone()[0], 2)

    def test_planilha_historica_fuso_filtro_ano_e_indisponiveis(self):
        from institucional import importadores as imp
        r = imp.import_workbook_json(self.cur, FX / "workbook_fixture.json", "instagram", "feed", OBS)
        self.assertEqual(r["created"], 2)   # 2024 fora do recorte
        self.cur.execute("select published_date_belem, time_basis from inst_core.publication where external_id='111'")
        self.assertEqual(self.cur.fetchone(), (dt.date(2025, 6, 30), "proven"))
        self.cur.execute("select p.external_id, m.metric, m.availability, m.value from inst_core.measurement m join inst_core.publication p on p.id=m.publication_id where p.external_id='222' and m.metric in ('likes','reach','views')  order by 2")
        self.assertEqual(self.cur.fetchall(), [("222", "likes", "unavailable", None), ("222", "reach", "unavailable", None), ("222", "views", "observed", 300)])
        self.assertFalse(imp.import_workbook_json(self.cur, FX / "workbook_fixture.json", "instagram", "feed", OBS)["new"])

    def test_colaboracoes_dedup_por_shortcode_e_mesmo_dia_nao_e_duplicidade(self):
        from institucional import importadores as imp
        imp.import_workbook_json(self.cur, FX / "workbook_fixture.json", "instagram", "feed", OBS)
        r = imp.import_metricool_collabs(self.cur, FX / "collabs_fixture.json", OBS)
        self.assertEqual(r["created"], 2)   # c3 reaproveita AAA111 (não duplica)
        self.cur.execute("select count(*) from inst_core.publication where shortcode='AAA111'"); self.assertEqual(self.cur.fetchone()[0], 1)
        self.cur.execute("select authorship_class, collaborator from inst_core.publication where shortcode='AAA111'"); self.assertEqual(self.cur.fetchone(), ("collab_third_party", "perfil.b"))
        # c1 e c2: mesmo colaborador/data/formato, IDs e links distintos => 2 publicações distintas, ambas contadas
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status='included' and collaborator='perfil.a'"); self.assertEqual(self.cur.fetchone()[0], 2)
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status<>'included'"); self.assertEqual(self.cur.fetchone()[0], 0)
        self.cur.execute("select count(*) from inst_core.publication where collaborator='perfil.a' and inclusion_note is not null"); self.assertEqual(self.cur.fetchone()[0], 2)
        self.cur.execute("select count(*) from inst_core.measurement m join inst_core.publication p on p.id=m.publication_id where p.external_id='c1' and metric='shares'"); self.assertEqual(self.cur.fetchone()[0], 1)
        self.cur.execute("select availability from inst_core.measurement m join inst_core.publication p on p.id=m.publication_id where p.external_id='c1' and metric='shares'"); self.assertEqual(self.cur.fetchone()[0], "unavailable")

    def test_confirmacao_pela_api_nao_cria_nem_apaga(self):
        from institucional import importadores as imp
        imp.import_workbook_json(self.cur, FX / "workbook_fixture.json", "instagram", "feed", OBS)
        ok, miss = imp.confirm_api_authorship(self.cur, "instagram", ["111", "999"], "Supermetrics", OBS)
        self.assertEqual((ok, miss), (1, 1))
        self.cur.execute("select authorship_class, availability_state, availability_evidence from inst_core.publication where external_id='111'")
        a, b, c = self.cur.fetchone()
        self.assertEqual((a, b), ("own_api", "found_in_source")); self.assertIn("na data da consulta", c)
        self.cur.execute("select authorship_class, availability_state from inst_core.publication where external_id='222'"); self.assertEqual(self.cur.fetchone(), ("unconfirmed", "unknown"))


if __name__ == "__main__":
    unittest.main()
