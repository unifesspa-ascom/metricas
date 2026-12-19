"""Regressões da revisão da Entrega 1: IDs do Facebook, bruto das duas redes, zeros e estados de coleta."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional import normalize as N, importadores as I  # noqa: E402
from institucional_pg import PgTestCase  # noqa: E402

OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)
PAGE = "447748898661292"
IDS7 = ["1513924024114632", "1516308757209492", "1516593270514374", "1521029663404068",
        "1522136999960001", "1523616999812001", "1527852339388467"]


def tmp_json(obj):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(obj, f)
    f.close()
    return f.name


class Identificadores(unittest.TestCase):
    def test_split_somente_formato_composto_do_facebook(self):
        self.assertEqual(N.split_external_id("facebook", f"{PAGE}_123"), (PAGE, "123"))
        self.assertEqual(N.split_external_id("facebook", "123"), (None, "123"))
        self.assertEqual(N.split_external_id("instagram", "17_18"), (None, "17_18"))   # nunca em outras redes
        self.assertEqual(N.split_external_id("facebook", "abc_123"), (None, "abc_123"))


class FacebookIds(PgTestCase):
    def _hist(self, ids):
        for i in ids:
            I.upsert_publication(self.cur, "facebook", "feed", i, date_only=dt.date(2026, 8, 1), origin="Metricool (histórico)", seen_at=OBS)

    def test_sete_ids_historicos_casam_com_prefixo_da_pagina(self):
        self._hist(IDS7)
        for i in IDS7:
            pid, created = I.upsert_publication(self.cur, "facebook", "feed", f"{PAGE}_{i}", permalink=f"https://www.facebook.com/x/posts/{i}",
                                                date_only=dt.date(2026, 8, 1), authorship="own_api", origin="Graph API", seen_at=OBS)
            self.assertFalse(created, i)
        self.cur.execute("select count(*) from inst_core.publication where network='facebook'")
        self.assertEqual(self.cur.fetchone()[0], 7)
        # ambos os identificadores originais preservados
        self.cur.execute("select count(*) from inst_core.external_identifier where network='facebook' and account_id=%s", (PAGE,))
        self.assertEqual(self.cur.fetchone()[0], 7)
        self.cur.execute("select count(distinct raw_id) from inst_core.external_identifier where network='facebook' and entity_type not in ('link','component')")
        self.assertEqual(self.cur.fetchone()[0], 14)

    def test_ordem_inversa_prefixado_primeiro(self):
        pid, c1 = I.upsert_publication(self.cur, "facebook", "feed", f"{PAGE}_555", origin="Graph API", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        pid2, c2 = I.upsert_publication(self.cur, "facebook", "feed", "555", origin="Metricool", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(pid, pid2)

    def test_pagina_diferente_nao_e_unificada(self):
        I.upsert_publication(self.cur, "facebook", "feed", "777", origin="Metricool", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        _, created = I.upsert_publication(self.cur, "facebook", "feed", "999999999999999_777", origin="Graph API", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        self.assertTrue(created)   # prefixo de conta não institucional: nada de remover prefixo às cegas
        self.cur.execute("select count(*) from inst_core.publication where network='facebook'")
        self.assertEqual(self.cur.fetchone()[0], 2)

    def test_mesmo_numero_em_redes_diferentes_nao_une(self):
        I.upsert_publication(self.cur, "instagram", "feed", "777", origin="x", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        _, created = I.upsert_publication(self.cur, "facebook", "feed", f"{PAGE}_777", origin="x", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        self.assertTrue(created)

    def test_confirmacao_de_autoria_aceita_as_duas_formas(self):
        self._hist(IDS7[:2])
        ok, miss = I.confirm_api_authorship(self.cur, "facebook", [f"{PAGE}_{IDS7[0]}", IDS7[1], f"{PAGE}_000"], "Graph API", OBS)
        self.assertEqual((ok, miss), (2, 1))


class BrutoEZeros(PgTestCase):
    POSTS = {"atualizado": "2026-12-18", "facebook": [
        {"id": f"{PAGE}_1", "data": "2026-09-14", "url": "https://www.facebook.com/1572051858301848/posts/1", "views": 10, "viewers": 5, "comp": 2},
        {"id": f"{PAGE}_2", "data": "2026-09-15", "url": "https://www.facebook.com/1572051858301848/posts/2", "views": 0, "viewers": 0, "comp": 0}],
        "instagram": [
        {"id": "i1", "data": "2026-09-25", "tipo": "IMAGE", "url": "https://www.instagram.com/p/AAA/", "alc": 0, "views": None, "salv": 0, "curt": 3196, "com": 0},
        {"id": "i2", "data": "2026-09-26", "tipo": "IMAGE", "url": "https://www.instagram.com/p/BBB/", "alc": 0, "views": 0, "salv": 0, "curt": 0, "com": 0},
        {"id": "i3", "data": "2026-09-27", "tipo": "IMAGE", "url": "https://www.instagram.com/p/CCC/", "alc": 50, "curt": 3}]}

    def setUp(self):
        super().setUp()
        self.f = tmp_json(self.POSTS)
        self.res = I.import_graph_posts(self.cur, self.f, OBS)

    def test_bruto_das_duas_redes_e_contagem_igual(self):
        self.cur.execute("""select b.network, count(*) from inst_raw.raw_record r join inst_raw.import_batch b on b.id=r.batch_id group by 1""")
        self.assertEqual(self.cur.fetchone()[1], 5)
        self.cur.execute("select count(*) from inst_raw.raw_record where payload->>'_net'='instagram'")
        self.assertEqual(self.cur.fetchone()[0], 3)
        self.cur.execute("select count(*) from inst_raw.raw_record where payload->>'_net'='facebook'")
        self.assertEqual(self.cur.fetchone()[0], 2)
        self.cur.execute("select count(*) from inst_raw.raw_record where row_sha256 is null or length(row_sha256)<>64")
        self.assertEqual(self.cur.fetchone()[0], 0)
        self.cur.execute("select count(*) from inst_raw.raw_record where payload::text ~* '(token|secret|senha|password)'")
        self.assertEqual(self.cur.fetchone()[0], 0)
        self.cur.execute("select source, extracted_at, file_sha256 from inst_raw.import_batch")
        src, ext, sha = self.cur.fetchone()
        self.assertEqual(src, "graph_api")
        self.assertIsNotNone(ext)
        self.assertEqual(len(sha), 64)

    def _m(self, ext, metric):
        self.cur.execute("""select m.value, m.availability, m.quality from inst_core.measurement m join inst_core.publication p on p.id=m.publication_id
                            where p.external_id=%s and m.metric=%s""", (ext, metric))
        return self.cur.fetchone()

    def test_zero_informado_permanece_zero(self):
        self.assertEqual(self._m(f"{PAGE}_2", "views"), (0, "observed", "confirmed"))
        self.assertEqual(self._m("i2", "reach"), (0, "observed", "confirmed"))
        self.assertEqual(self._m("i1", "comments"), (0, "observed", "confirmed"))   # comentário 0 nunca é afetado

    def test_zero_ambiguo_recebe_indicacao_de_investigacao_sem_perder_valor(self):
        self.assertEqual(self._m("i1", "reach"), (0, "observed", "zero_under_investigation"))
        self.cur.execute("select count(*) from inst_core.measurement_under_investigation")
        self.assertEqual(self.cur.fetchone()[0], 1)

    def test_campo_ausente_ou_nulo_fica_indisponivel(self):
        self.assertEqual(self._m("i1", "views"), (None, "unavailable", "confirmed"))   # null
        self.assertEqual(self._m("i3", "views"), (None, "unavailable", "confirmed"))   # ausente

    def test_story_estados_separados(self):
        self.assertEqual(N.story_metric({"status": "confirmed", "value": 0})["availability"], "observed")
        self.assertEqual(N.story_metric({"status": "confirmed", "value": 0})["value"], 0)
        self.assertEqual(N.story_metric({"status": "unavailable", "category": "network_stopped"})["availability"], "collection_error")
        self.assertEqual(N.story_metric({"status": "unavailable", "category": "metric_incompatible"})["availability"], "unsupported")
        self.assertEqual(N.story_metric({"status": "unavailable", "category": "expired"})["availability"], "unavailable")
        self.assertEqual(N.story_metric(None)["availability"], "unavailable")


class HierarquiaFontes(PgTestCase):
    def _lv(self, pid):
        self.cur.execute("select value, source from inst_core.last_valid_measurement where publication_id=%s and metric='reach'", (pid,))
        return self.cur.fetchone()

    def test_fonte_oficial_prevalece_e_incompleta_nao_elimina_outras(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "h1", permalink="https://www.instagram.com/p/HHH/", date_only=dt.date(2026, 9, 1), origin="t", seen_at=OBS)
        I.add_measurements(self.cur, pid, OBS, "metricool", None, {"reach": 10})
        self.assertEqual(self._lv(pid), (10, "metricool"))
        I.add_measurements(self.cur, pid, OBS - dt.timedelta(days=1), "graph_api", None, {"reach": 12})
        self.assertEqual(self._lv(pid), (12, "graph_api"))            # nível 1 prevalece mesmo sendo observação mais antiga
        I.add_measurements(self.cur, pid, OBS + dt.timedelta(days=1), "graph_api", None, {"reach": None})
        self.assertEqual(self._lv(pid), (12, "graph_api"))            # ausência nunca substitui valor válido
        pid2, _ = I.upsert_publication(self.cur, "instagram", "feed", "h2", permalink="https://www.instagram.com/p/HH2/", date_only=dt.date(2026, 9, 1), origin="t", seen_at=OBS)
        I.add_measurements(self.cur, pid2, OBS, "graph_api", None, {"reach": None})
        I.add_measurements(self.cur, pid2, OBS, "metricool", None, {"reach": 7})
        self.assertEqual(self._lv(pid2), (7, "metricool"))            # fonte oficial incompleta não elimina o valor válido de outra fonte

    def test_matriz_de_hierarquia_semeada_por_indicador_e_perspectiva(self):
        self.cur.execute("select count(distinct perspective), count(distinct level), count(distinct indicator) from inst_core.source_hierarchy")
        self.assertEqual(self.cur.fetchone(), (2, 4, 14))
        self.cur.execute("select source from inst_core.source_hierarchy where indicator='alcance_conta' and level=1 order by 1")
        self.assertEqual([r[0] for r in self.cur.fetchall()], ["Meta Graph API", "Meta Insights"])


class ComentariosEstados(PgTestCase):
    def test_is_comment_enabled_tres_estados_com_data_de_observacao(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "c1", origin="t", date_only=dt.date(2026, 9, 1), seen_at=OBS)
        for st in ("enabled", "disabled", "unavailable", "unknown"):
            self.cur.execute("update inst_core.publication set comments_state=%s, comments_observed_at=%s where id=%s", (st, OBS, pid))
        self.fails("update inst_core.publication set comments_state='talvez' where id=%s", (pid,))


if __name__ == "__main__":
    unittest.main()
