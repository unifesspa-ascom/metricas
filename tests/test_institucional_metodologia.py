"""Migração 006: dicionário de métricas, proteção contra agregações indevidas, indicadores de conta, duplicidade e procedência."""
import datetime as dt
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional import normalize as N, importadores as I, duplicidades as D, agregacao as A, homologacao as H, planilha  # noqa: E402
from institucional_pg import PgTestCase  # noqa: E402

OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)
D1, D2 = dt.date(2026, 1, 1), dt.date(2026, 1, 3)


def day(cur, net, metric, d, v, src="meta_insights_csv"):
    cur.execute("insert into inst_core.daily_activity(network,activity_date,metric,value,availability,source) values (%s,%s,%s,%s,'observed',%s)", (net, d, metric, v, src))


class Dicionario(PgTestCase):
    def test_campos_exigidos_existem(self):
        self.cur.execute("select column_name from information_schema.columns where table_schema='inst_core' and table_name='metric_definition'")
        cols = {r[0] for r in self.cur.fetchall()}
        for c in ("institutional_name", "platform_name", "definition", "network", "primary_origin", "channel", "measured_object", "unit", "granularity",
                  "window_kind", "aggregation_rule", "collected_at", "version", "valid_from", "valid_to", "coverage", "limitations", "doc_reference"):
            self.assertIn(c, cols)

    def test_definicao_imutavel_e_nova_versao_preserva_historico(self):
        self.fails("delete from inst_core.metric_definition where metric_key='reach'", contains="não pode ser excluída")
        self.fails("update inst_core.metric_definition set definition='x' where metric_key='reach'", contains="imutável")
        self.cur.execute("update inst_core.metric_definition set valid_to=date '2026-12-31' where metric_key='views_account'")   # encerrar vigência pode
        self.cur.execute("""insert into inst_core.metric_definition(metric_key,version,institutional_name,definition,network,measured_object,granularity,window_kind,aggregation_rule,
                            add_over_time,add_across_publications,add_across_networks,store_metric,valid_from)
                            values ('views_account',2,'Visualizações v2','nova definição Meta','ambas','conta','dia','dia','aditiva',true,false,true,'views',date '2027-01-01')""")
        self.cur.execute("select inst_core.definition_version_at('views_account', date '2026-06-01'), inst_core.definition_version_at('views_account', date '2027-02-01')")
        self.assertEqual(self.cur.fetchone(), (1, 2))
        day(self.cur, "instagram", "views", dt.date(2026, 6, 1), 10)
        self.cur.execute("select definition_version, window_kind from inst_core.daily_activity where activity_date='2026-06-01'")
        self.assertEqual(self.cur.fetchone(), (1, "dia"))     # o dado antigo continua ligado à definição vigente à época

    def test_registro_legado_sem_definicao_fica_nao_especificado(self):
        self.cur.execute("select count(*) from inst_core.metric_definition where aggregation_rule='unica_nao_aditiva'")
        self.assertGreaterEqual(self.cur.fetchone()[0], 5)
        day(self.cur, "facebook", "metrica_desconhecida", dt.date(2026, 2, 1), 1)
        self.cur.execute("select window_kind from inst_core.daily_activity where metric='metrica_desconhecida'")
        self.assertEqual(self.cur.fetchone()[0], "nao_especificada")


class Agregacao(PgTestCase):
    def setUp(self):
        super().setUp()
        for i, d in enumerate((D1, D1 + dt.timedelta(1), D2)):
            day(self.cur, "instagram", "reach", d, 100 * (i + 1))
            day(self.cur, "instagram", "views", d, 1000)
            day(self.cur, "facebook", "reach", d, 50)
            day(self.cur, "facebook", "views", d, 200)
            day(self.cur, "instagram", "followers_flow", d, 5)

    def test_soma_de_alcance_diario_vira_nd(self):
        r = A.conta(self.cur, "instagram", "account_reach_unique", D1, D2)
        self.assertIsNone(r["valor"]); self.assertEqual(r["status"], "nd"); self.assertIn("não aditiva", r["motivo"])

    def test_alcance_mensal_nao_vira_trimestral_nem_anual(self):
        for (a, b) in ((dt.date(2026, 1, 1), dt.date(2026, 3, 31)), (dt.date(2026, 1, 1), dt.date(2026, 12, 31))):
            r = A.conta(self.cur, "instagram", "account_reach_unique", a, b)
            self.assertIsNone(r["valor"])

    def test_valor_oficial_da_janela_exata_e_aceito_e_nunca_somado(self):
        self.cur.execute("""insert into inst_core.period_metric(network,metric_key,period_start,period_end,window_kind,value,availability,source,observed_at)
                            values ('instagram','account_reach_unique','2026-01-01','2026-01-31','periodo_livre',9999,'observed','graph_api',now())""")
        r = A.conta(self.cur, "instagram", "account_reach_unique", dt.date(2026, 1, 1), dt.date(2026, 1, 31))
        self.assertEqual(r["valor"], 9999); self.assertIn("valor oficial da janela", r["metodo"])
        self.assertIsNone(A.conta(self.cur, "instagram", "account_reach_unique", dt.date(2026, 1, 1), dt.date(2026, 2, 28))["valor"])

    def test_visualizacoes_somam_no_tempo_so_com_cobertura_completa(self):
        self.assertEqual(A.conta(self.cur, "instagram", "views_account", D1, D2)["valor"], 3000)
        r = A.conta(self.cur, "instagram", "views_account", D1, D2 + dt.timedelta(1))   # falta 1 dia: ausência não é zero
        self.assertIsNone(r["valor"]); self.assertEqual(r["status"], "incompleto")

    def test_alcance_facebook_mais_instagram_nao_e_publico_unico(self):
        r = A.redes(self.cur, "account_reach_unique", D1, D2)
        self.assertIsNone(r["valor"]); self.assertIn("Facebook e Instagram", r["motivo"])
        self.assertEqual(A.redes(self.cur, "views_account", D1, D2)["status"], "ok")

    def test_estoque_de_seguidores_e_taxas_nunca_somam(self):
        for k in ("followers_stock", "engagement_rate"):
            for dim in ("tempo", "publicacao", "rede", "fonte", "snapshot", "taxa"):
                self.assertFalse(self.cur.execute("select inst_core.can_aggregate(%s,%s)", (k, dim)) or self.cur.fetchone()[0], (k, dim))

    def test_mesma_metrica_de_ferramentas_diferentes_nao_soma(self):
        for k in ("views", "likes", "views_account"):
            self.cur.execute("select inst_core.can_aggregate(%s,'fonte')", (k,))
            self.assertFalse(self.cur.fetchone()[0])

    def test_soma_de_alcance_de_publicacoes_nao_e_alcance_da_conta(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "9001", date_only=dt.date(2026, 1, 2), origin="Graph API", seen_at=OBS)
        I.add_measurements(self.cur, pid, OBS, "graph_api", None, {"reach": {"value": 500, "availability": "observed", "token": "500"}, "likes": {"value": 7, "availability": "observed", "token": "7"}})
        r = A.publicacoes(self.cur, "instagram", "reach", D1, D2)
        self.assertIsNone(r["valor"]); self.assertEqual(r["status"], "nd")
        self.assertEqual(A.publicacoes(self.cur, "instagram", "likes", D1, D2)["valor"], 7)

    def test_snapshots_acumulados_nao_somam(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "9002", date_only=dt.date(2026, 1, 2), origin="Graph API", seen_at=OBS)
        for i, v in enumerate((10, 15, 20)):
            I.add_measurements(self.cur, pid, OBS + dt.timedelta(days=i), "graph_api", None, {"likes": {"value": v, "availability": "observed", "token": str(v)}})
        self.assertEqual(A.publicacoes(self.cur, "instagram", "likes", D1, D2)["valor"], 20)   # última válida, não 45

    def test_homologacao_recusa_metodo_de_soma_indevido(self):
        for metodo, metrica in (("soma_no_tempo", "account_reach_unique"), ("soma_entre_publicacoes", "reach"), ("soma_entre_redes", "followers_stock"),
                                ("soma_entre_fontes", "views"), ("soma_de_snapshots", "likes"), ("media_de_taxas", "engagement_rate")):
            self.fails("""insert into inst_hom.homologation(indicator,period_type,period_label,value,technical_status,metric_key,aggregation_method)
                          values ('x','month','2026-01',1,'provisional',%s,%s)""", (metrica, metodo), contains="Agregação não permitida")
        self.fails("""insert into inst_hom.homologation(indicator,period_type,period_label,value,technical_status,metric_key,aggregation_method)
                      values ('x','month','2026-01',1,'provisional',null,'soma_no_tempo')""", contains="exige a métrica")
        self.cur.execute("""insert into inst_hom.homologation(indicator,period_type,period_label,value,technical_status,metric_key,aggregation_method)
                            values ('visualizacoes','month','2026-01',1,'provisional','views_account','soma_no_tempo')""")

    def test_exportacao_recusa_formula_que_soma_alcance_ou_seguidores(self):
        from openpyxl import Workbook
        for head in ("Alcance", "Seguidores (estoque)", "Taxa de engajamento", "Visualizadores"):
            wb = Workbook(); ws = wb.active; ws["A4"] = head; ws["A5"] = 1; ws["A6"] = 2; ws["A8"] = "=SUM(A5:A6)"
            with self.assertRaises(A.AgregacaoIndevida):
                A.verificar_exportacao(wb)
        wb = Workbook(); ws = wb.active; ws["A4"] = "Curtidas"; ws["A5"] = 1; ws["A8"] = "=SUM(A5:A6)"
        self.assertTrue(A.verificar_exportacao(wb))

    def test_valores_brutos_preservados(self):
        self.cur.execute("select value from inst_core.daily_activity where metric='reach' and network='instagram' order by activity_date")
        self.assertEqual([int(r[0]) for r in self.cur.fetchall()], [100, 200, 300])


class IndicadoresDeConta(PgTestCase):
    def test_indicadores_separados_e_estoque_exige_data(self):
        for k in ("account_reach_unique", "accounts_engaged", "views_account", "interactions_account", "profile_visits_account", "link_clicks_account",
                  "followers_gained", "followers_lost", "followers_net", "followers_stock"):
            self.cur.execute("select count(*) from inst_core.metric_definition where metric_key=%s", (k,))
            self.assertEqual(self.cur.fetchone()[0], 1, k)
        self.fails("""insert into inst_core.period_metric(network,metric_key,period_start,period_end,window_kind,value,availability,source,observed_at)
                      values ('instagram','followers_stock','2026-01-01','2026-01-31','periodo_livre',100,'observed','metricool',now())""", contains="Estoque")
        self.cur.execute("""insert into inst_core.period_metric(network,metric_key,period_start,period_end,window_kind,value,availability,source,observed_at)
                            values ('instagram','followers_stock','2026-01-31','2026-01-31','ponto_no_tempo',100,'observed','metricool',now())""")
        self.fails("update inst_core.period_metric set value=1", contains="")

    def test_saldo_liquido_nao_e_conquistados(self):
        self.cur.execute("select definition, limitations from inst_core.metric_definition where metric_key='followers_net'")
        d, lim = self.cur.fetchone()
        self.assertIn("não equivale a conquistados", lim)
        self.cur.execute("select store_metric from inst_core.metric_definition where metric_key in ('followers_net','followers_gained') order by 1")
        self.assertEqual([r[0] for r in self.cur.fetchall()], ["followers_flow", "followers_gained"])

    def test_matriz_de_disponibilidade_nao_inventa_valor(self):
        self.cur.execute("select count(*) from inst_core.metric_availability where availability='nao_disponivel'")
        self.assertGreater(self.cur.fetchone()[0], 5)
        self.cur.execute("select count(*) from inst_core.period_metric")
        self.assertEqual(self.cur.fetchone()[0], 0)


class Duplicidade(PgTestCase):
    def test_mesmo_conteudo_feed_e_reel_com_ids_diferentes_e_a_mesma_publicacao(self):
        a, c1 = I.upsert_publication(self.cur, "instagram", "feed", "111", permalink="https://www.instagram.com/p/AbCdEf/", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        b, c2 = I.upsert_publication(self.cur, "instagram", "reel", "222", permalink="https://www.instagram.com/reel/AbCdEf/?igsh=zz", origin="Metricool", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        self.assertTrue(c1); self.assertFalse(c2); self.assertEqual(a, b)
        self.cur.execute("select count(*) from inst_core.publication where network='instagram'"); self.assertEqual(self.cur.fetchone()[0], 1)
        self.cur.execute("select count(*) from inst_core.external_identifier where publication_id=%s and entity_type in ('media')", (a,)); self.assertEqual(self.cur.fetchone()[0], 2)  # ambos preservados

    def test_mesmo_id_com_tipos_diferentes_nao_duplica(self):
        a, _ = I.upsert_publication(self.cur, "instagram", "feed", "333", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        b, c = I.upsert_publication(self.cur, "instagram", "reel", "333", origin="Metricool", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        self.assertEqual(a, b); self.assertFalse(c)

    def test_link_do_facebook_normalizado(self):
        a, _ = I.upsert_publication(self.cur, "facebook", "feed", "555", permalink="https://www.facebook.com/pagina/posts/777?ref=x", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        b, c = I.upsert_publication(self.cur, "facebook", "reel", "888", permalink="https://m.facebook.com/pagina/posts/777/", origin="Metricool", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        self.assertEqual(a, b)

    def test_story_nunca_se_mistura_com_feed(self):
        a, _ = I.upsert_publication(self.cur, "instagram", "feed", "444", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        b, c = I.upsert_publication(self.cur, "instagram", "story", "444", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        self.assertTrue(c); self.assertNotEqual(a, b)

    def test_semelhanca_de_horario_legenda_ou_metricas_nao_unifica(self):
        a, _ = I.upsert_publication(self.cur, "instagram", "feed", "601", permalink="https://www.instagram.com/p/AAA111/", origin="Graph API", published_original="2026-03-01T10:00:00", origin_tz="America/Belem", seen_at=OBS)
        b, c = I.upsert_publication(self.cur, "instagram", "feed", "602", permalink="https://www.instagram.com/p/BBB222/", origin="Graph API", published_original="2026-03-01T10:00:00", origin_tz="America/Belem", seen_at=OBS, collaborator="Parceiro")
        self.assertTrue(c); self.assertNotEqual(a, b)
        r = D.detect(self.cur)
        self.assertEqual(r["comprovada"], 0); self.assertEqual(r["possivel"], 1)
        self.assertEqual(D.apply_proven(self.cur), 0)
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status='included'"); self.assertEqual(self.cur.fetchone()[0], 2)

    def test_mesma_publicacao_nas_duas_redes_permanece_uma_em_cada_com_vinculo(self):
        f, _ = I.upsert_publication(self.cur, "facebook", "feed", "700", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        i, _ = I.upsert_publication(self.cur, "instagram", "feed", "700", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        self.assertNotEqual(f, i)
        a, b = sorted((f, i))
        self.cur.execute("insert into inst_core.publication_link(publication_a,publication_b,relation,evidence) values (%s,%s,'compartilhada_entre_redes','compartilhamento nativo')", (a, b))
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status='included'"); self.assertEqual(self.cur.fetchone()[0], 2)
        self.fails("insert into inst_core.publication_link(publication_a,publication_b,relation,evidence) values (%s,%s,'compartilhada_entre_redes','x')", (a, a))

    def test_carrossel_e_uma_publicacao_com_componentes_preservados(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "800", permalink="https://www.instagram.com/p/CAR001/", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        I.register_components(self.cur, pid, [{"id": "801", "media_type": "IMAGE"}, {"id": "802", "media_type": "VIDEO"}, "803"], "graph_api")
        self.cur.execute("select count(*) from inst_core.publication_component where publication_id=%s", (pid,)); self.assertEqual(self.cur.fetchone()[0], 3)
        self.assertEqual(I.resolve_publication(self.cur, "instagram", "802"), pid)      # componente resolve para a mãe
        self.cur.execute("select count(*) from inst_core.publication where network='instagram'"); self.assertEqual(self.cur.fetchone()[0], 1)

    def test_duplicidade_comprovada_preservada_e_fora_da_contagem(self):
        a, _ = I.upsert_publication(self.cur, "instagram", "feed", "901", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        # inserção direta simula carga antiga: mesmo shortcode, tipos e IDs diferentes
        self.cur.execute("insert into inst_core.publication(network,kind,external_id,shortcode,origin) values ('instagram','reel','902','XYZ123','Metricool') returning id"); b = self.cur.fetchone()[0]
        self.cur.execute("update inst_core.publication set shortcode='XYZ123' where id=%s", (a,))
        I.add_measurements(self.cur, b, OBS, "metricool", None, {"likes": {"value": 9, "availability": "observed", "token": "9"}})
        self.assertEqual(D.detect(self.cur)["comprovada"], 1)
        self.assertEqual(D.apply_proven(self.cur), 1)
        self.cur.execute("select inclusion_status, duplicate_of from inst_core.publication where id=%s", (b,)); self.assertEqual(self.cur.fetchone(), ("duplicate", a))
        self.cur.execute("select count(*) from inst_core.publication"); self.assertEqual(self.cur.fetchone()[0], 2)         # nada excluído
        self.cur.execute("select value from inst_core.last_valid_measurement where publication_id=%s and metric='likes'", (a,)); self.assertEqual(int(self.cur.fetchone()[0]), 9)
        self.assertEqual(H.count_inventory(self.cur, "instagram", "feed", 2026) + H.count_inventory(self.cur, "instagram", "reel", 2026), 1)

    def test_possivel_duplicidade_nao_pode_ser_marcada(self):
        a, _ = I.upsert_publication(self.cur, "instagram", "feed", "951", published_original="2026-03-01T10:00:00", origin_tz="America/Belem", origin="Graph API", seen_at=OBS)
        b, _ = I.upsert_publication(self.cur, "instagram", "feed", "952", published_original="2026-03-01T10:00:00", origin_tz="America/Belem", origin="Graph API", seen_at=OBS)
        D.detect(self.cur)
        self.fails("select inst_core.mark_duplicate(%s,%s,'tentativa')", (b, a), contains="comprovada")


class Procedencia(PgTestCase):
    def test_metricool_e_supermetrics_nao_sao_confirmacao_independente(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "1001", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        for src in ("metricool", "supermetrics"):
            I.add_measurements(self.cur, pid, OBS, src, None, {"likes": {"value": 5, "availability": "observed", "token": "5"}})
        self.cur.execute("select n_sources, n_independent_groups, values_agree, independently_confirmed from inst_core.measurement_agreement where publication_id=%s", (pid,))
        self.assertEqual(self.cur.fetchone(), (2, 1, True, False))
        I.add_measurements(self.cur, pid, OBS, "manual_planilha", None, {"likes": {"value": 5, "availability": "observed", "token": "5"}})
        self.cur.execute("select independently_confirmed from inst_core.measurement_agreement where publication_id=%s", (pid,))
        self.assertTrue(self.cur.fetchone()[0])

    def test_origem_e_canal_registrados_separadamente(self):
        self.cur.execute("select primary_origin, channel from inst_core.source_provenance where source='supermetrics'")
        self.assertEqual(self.cur.fetchone(), ("meta", "supermetrics"))


class AuditoriaManualFutura(PgTestCase):
    def test_achados_nao_alteram_dados(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "1101", origin="Graph API", date_only=dt.date(2026, 3, 1), seen_at=OBS)
        for f in ("duplicidade_manual", "publicacao_omitida", "formula_incorreta", "alcance_somado", "divergencia_oficial", "colaboracao", "arquivada_desarquivada"):
            self.cur.execute("insert into inst_core.manual_audit_finding(publication_id, finding, detail) values (%s,%s,'teste')", (pid, f))
        self.fails("insert into inst_core.manual_audit_finding(publication_id, finding, detail) values (%s,'outro','x')", (pid,))
        self.cur.execute("select count(*) from inst_core.measurement"); self.assertEqual(self.cur.fetchone()[0], 0)


class SegurancaPapeis(PgTestCase):
    def test_publico_nao_ve_novas_tabelas_e_importador_nao_homologa(self):
        for t in ("inst_core.metric_definition", "inst_core.period_metric", "inst_core.duplicate_finding", "inst_core.manual_audit_finding"):
            self.cur.execute("set role inst_publico"); 
            self.fails(f"select * from {t}", contains="permission denied")
            self.cur.execute("reset role")
        self.cur.execute("set role inst_importador")
        self.fails("insert into inst_hom.homologation(indicator,period_type,period_label,technical_status) values ('x','month','2026-01','provisional')", contains="permission denied")
        self.cur.execute("reset role")

    def test_migracao_reexecutada_sem_duplicar(self):
        self.cur.execute("select count(*) from inst_core.metric_definition"); n = self.cur.fetchone()[0]
        self.conn.commit(); self.db.apply_migrations(self.conn); self.cur = self.conn.cursor()
        self.cur.execute("select count(*) from inst_core.metric_definition"); self.assertEqual(self.cur.fetchone()[0], n)
        self.cur.execute("select count(*) from inst_core.metric_availability"); self.assertGreater(self.cur.fetchone()[0], 30)


class PlanilhaMetodologia(PgTestCase):
    def test_planilha_interna_traz_metodologia_e_publica_nao(self):
        import tempfile, openpyxl
        d = tempfile.mkdtemp()
        planilha.generate(self.cur, f"{d}/i.xlsx", "interna", comparacao=[["Facebook", "Feed/Reels", 2025, 1, 10, 10, 0]])
        names = openpyxl.load_workbook(f"{d}/i.xlsx").sheetnames
        for n in ("Dicionário de indicadores", "Regras de agregação", "Procedência das fontes", "Disponibilidade dos indicadores", "Pendências de conciliação",
                  "Hierarquia de fontes", "Comparação c/ versão anterior"):
            self.assertIn(n, names)
        self.assertTrue(all(len(n) <= 31 for n in names))
        planilha.generate(self.cur, f"{d}/p.xlsx", "publica")
        self.assertEqual(openpyxl.load_workbook(f"{d}/p.xlsx").sheetnames, ["Resumo", "Ocorrências", "Homologação"])


class NormalizacaoLinks(unittest.TestCase):
    def test_link_key(self):
        self.assertEqual(N.link_key("instagram", "https://www.instagram.com/p/AbC/"), N.link_key("instagram", "https://instagram.com/reel/AbC/?igsh=1"))
        self.assertEqual(N.link_key("facebook", "https://www.facebook.com/x/posts/55?a=1"), N.link_key("facebook", "https://m.facebook.com/y/posts/55/"))
        self.assertIsNone(N.link_key("facebook", "https://www.facebook.com/x/"))
        self.assertEqual(N.kind_family("story"), ["story"]); self.assertEqual(N.kind_family("reel"), ["feed", "reel"])


if __name__ == "__main__":
    unittest.main()
