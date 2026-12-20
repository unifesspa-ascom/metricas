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
                  "Hierarquia de fontes", "Comparação anterior"):
            self.assertIn(n, names)
        self.assertTrue(all(len(n) <= 31 for n in names))
        planilha.generate(self.cur, f"{d}/p.xlsx", "publica")
        self.assertEqual(openpyxl.load_workbook(f"{d}/p.xlsx").sheetnames, ["Resumo", "Ocorrências", "Homologação"])


HOM = """insert into inst_hom.homologation(indicator,network,period_type,period_label,value,technical_status,institutional_status,approved_by,approved_at,source,coverage,
          metric_key,aggregation_method,method_evidence,institutional_treatment,unique_criterion,coverage_status)
          values (%(ind)s,%(net)s,%(pt)s,%(pl)s,%(v)s,%(ts)s,%(st)s,%(ap)s,%(at)s,%(src)s,%(cov)s,%(mk)s,%(am)s,%(ev)s,%(tr)s,%(uc)s,%(cs)s) returning id"""
UNICO = "Publicação única por rede e identificador externo; duplicadas comprovadas excluídas"


def hom(cur, **kw):
    base = dict(ind="indicador", net="instagram", pt="year", pl="2026", v=1, ts="provisional", st="homologated", ap="Ascom", at="2026-12-19", src=None, cov=None,
                mk=None, am=None, ev=None, tr=None, uc=None, cs=None)
    base.update(kw)
    cur.execute(HOM, base)
    return cur.fetchone()[0]


class HomologacaoMetodologia(PgTestCase):
    def test_novas_homologacoes_exigem_metodo(self):
        self.fails("""insert into inst_hom.homologation(indicator,period_type,period_label,technical_status,institutional_status,approved_by,approved_at)
                      values ('x','year','2026','validated','homologated','Ascom',now())""", contains="exige método")

    def test_proposta_sem_metodo_existe_mas_nao_pode_ser_homologada(self):
        self.cur.execute("insert into inst_hom.homologation(indicator,period_type,period_label,technical_status) values ('x','year','2026','provisional') returning id")
        hid = self.cur.fetchone()[0]
        self.cur.execute("select institutional_status, methodology_status from inst_hom.homologation where id=%s", (hid,))
        self.assertEqual(self.cur.fetchone(), ("pending", "pendente"))
        self.fails("update inst_hom.homologation set institutional_status='homologated', approved_by='A', approved_at=now() where id=%s", (hid,), contains="exige método")

    def test_proposta_com_metodo_valido_homologa_na_transicao(self):
        self.cur.execute("""insert into inst_hom.homologation(indicator,period_type,period_label,technical_status,aggregation_method,unique_criterion,coverage_status)
                            values ('x','year','2026','validated','contagem',%s,'completo') returning id""", (UNICO,))
        hid = self.cur.fetchone()[0]
        self.cur.execute("update inst_hom.homologation set institutional_status='homologated', approved_by='A', approved_at=now() where id=%s", (hid,))
        self.cur.execute("select methodology_status from inst_hom.homologation where id=%s", (hid,)); self.assertEqual(self.cur.fetchone()[0], "validada")

    def test_somas_proibidas_sao_recusadas(self):
        for metodo, metrica in (("soma_no_tempo", "account_reach_unique"), ("soma_entre_publicacoes", "reach"), ("soma_entre_redes", "followers_stock"),
                                ("soma_entre_fontes", "views"), ("soma_de_snapshots", "likes"), ("media_de_taxas", "engagement_rate")):
            self.fails(HOM, dict(ind="x", net="instagram", pt="month", pl="2026-01", v=1, ts="provisional", st="homologated", ap="A", at="2026-12-19", src=None, cov=None,
                                 mk=metrica, am=metodo, ev=None, tr=None, uc=None, cs="completo"), contains="Agregação não permitida")
        self.fails(HOM, dict(ind="x", net=None, pt="month", pl="2026-01", v=1, ts="provisional", st="homologated", ap="A", at="2026-12-19", src=None, cov=None,
                             mk=None, am="soma_no_tempo", ev=None, tr=None, uc=None, cs="completo"), contains="exige a métrica")
        self.fails(HOM, dict(ind="x", net=None, pt="month", pl="2026-01", v=1, ts="provisional", st="homologated", ap="A", at="2026-12-19", src=None, cov=None,
                             mk=None, am="metodo_inventado", ev=None, tr=None, uc=None, cs="completo"), contains="desconhecido")

    def test_soma_permitida_com_cobertura_completa(self):
        hom(self.cur, ind="visualizacoes", pt="month", pl="2026-01", mk="views_account", am="soma_no_tempo", cs="completo", ts="validated")

    def test_manual_exige_evidencia_e_tratamento_para_metrica_nao_aditiva(self):
        base = dict(ind="x", pt="month", pl="2026-01", mk="account_reach_unique", am="manual")
        for extra in (dict(), dict(ev="planilha conferida pela equipe"), dict(tr="só tratamento institucional descrito aqui")):
            self.cur.execute("savepoint s")
            with self.assertRaises(Exception):
                hom(self.cur, **base, **extra)
            self.cur.execute("rollback to savepoint s")
        hom(self.cur, **base, ev="planilha conferida pela equipe", tr="tratamento institucional: valor informado pela Meta para a janela")
        hom(self.cur, ind="y", pt="month", pl="2026-02", am="manual", ev="levantamento manual conferido")      # sem métrica de dicionário: só evidência

    def test_contagem_exige_criterio_de_unicidade(self):
        self.fails(HOM, dict(ind="x", net="instagram", pt="year", pl="2026", v=1, ts="provisional", st="homologated", ap="A", at="2026-12-19", src=None, cov=None,
                             mk=None, am="contagem", ev=None, tr=None, uc=None, cs="completo"), contains="critério de unicidade")
        hom(self.cur, am="contagem", uc=UNICO, cs="completo")

    def test_valor_oficial_exige_procedencia_e_periodo_compativeis(self):
        kw = dict(ind="alcance", net="instagram", pt="month", pl="2026-01", v=5000, mk="account_reach_unique", am="valor_oficial_da_janela", src="graph_api", cs=None)
        self.fails(HOM, dict(ind="alcance", net="instagram", pt="month", pl="2026-01", v=5000, ts="provisional", st="homologated", ap="A", at="2026-12-19", src="graph_api", cov=None,
                             mk="account_reach_unique", am="valor_oficial_da_janela", ev=None, tr=None, uc=None, cs=None), contains="sem procedência compatível")
        self.cur.execute("""insert into inst_core.period_metric(network,metric_key,period_start,period_end,window_kind,value,availability,source,observed_at)
                            values ('instagram','account_reach_unique','2026-01-01','2026-01-31','periodo_livre',5000,'observed','graph_api',now())""")
        hom(self.cur, **kw)
        for troca in (dict(pl="2026-02"), dict(src="metricool"), dict(v=6000), dict(net="facebook"), dict(pt="quarter", pl="T1/2026")):
            self.cur.execute("savepoint s")
            with self.assertRaises(Exception):
                hom(self.cur, **{**kw, **troca})
            self.cur.execute("rollback to savepoint s")

    def test_resultado_parcial_nao_vira_total_validado(self):
        kw = dict(ind="views", net="instagram", pt="year", pl="2026", mk="views", am="soma_entre_publicacoes")
        for extra in (dict(), dict(cs="parcial", ts="validated", cov="10% das publicações"), dict(cs="parcial", ts="provisional", cov=None)):
            self.cur.execute("savepoint s")
            with self.assertRaises(Exception):
                hom(self.cur, **{**kw, **extra})
            self.cur.execute("rollback to savepoint s")
        hid = hom(self.cur, **kw, cs="parcial", ts="provisional", cov="Parcial: 10 de 100 publicações com visualizações (10%)")
        self.assertIsNotNone(hid)

    def test_metrica_com_definicao_provisoria_nunca_homologa(self):
        for metodo, extra in (("soma_no_tempo", {}), ("manual", dict(ev="conferência da equipe", tr="tratamento institucional específico")), ("contagem", dict(uc=UNICO)),
                              ("valor_oficial_da_janela", dict(src="meta_insights_csv"))):
            self.cur.execute("savepoint s")
            with self.assertRaises(Exception) as ctx:
                hom(self.cur, ind="seg", pt="month", pl="2026-01", mk="followers_flow_provisional", am=metodo, cs="completo", **extra)
            self.assertIn("provisória", str(ctx.exception))
            self.cur.execute("rollback to savepoint s")

    def test_retificacao_revalida_metodologia(self):
        hid = hom(self.cur, ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated")
        novo = None
        self.cur.execute("select inst_hom.rectify(%s, 2, 'correção', 'a', 'b')", (hid,)); novo = self.cur.fetchone()[0]
        self.cur.execute("select aggregation_method, unique_criterion, methodology_status from inst_hom.homologation where id=%s", (novo,))
        self.assertEqual(self.cur.fetchone(), ("contagem", UNICO, "validada"))
        self.cur.execute("savepoint s")
        with self.assertRaises(Exception) as ctx:
            self.cur.execute("select inst_hom.rectify(%s, 3, 'trocar para soma proibida', 'a', 'b', 'homologated', 'account_reach_unique', 'soma_no_tempo')", (novo,))
        self.assertIn("Agregação não permitida", str(ctx.exception))
        self.cur.execute("rollback to savepoint s")

    def test_decisao_de_publicacao_exige_metodologia(self):
        hid = hom(self.cur, ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated")
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom')", (hid,))
        self.cur.execute("select count(*) from inst_hom.public_indicator"); self.assertEqual(self.cur.fetchone()[0], 1)

    def test_publico_ve_cobertura_parcial_junto_do_valor(self):
        hid = hom(self.cur, ind="views", am="soma_entre_publicacoes", mk="views", cs="parcial", cov="Parcial: 10 de 100 publicações (10%)", ts="provisional")
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom')", (hid,))
        self.cur.execute("set role inst_publico"); self.cur.execute("select coverage, technical_status from inst_hom.public_indicator"); r = self.cur.fetchone(); self.cur.execute("reset role")
        self.assertIn("Parcial", r[0]); self.assertEqual(r[1], "provisional")


class SeguidoresProvisorios(PgTestCase):
    def test_coluna_original_preservada_como_definicao_provisoria(self):
        self.cur.execute("select definition_status, aggregation_rule, store_metric from inst_core.metric_definition where metric_key='followers_flow_provisional'")
        self.assertEqual(self.cur.fetchone(), ("provisoria", "definicao_provisoria", "followers_flow"))
        self.cur.execute("select count(*) from inst_core.metric_definition where store_metric='followers_flow'"); self.assertEqual(self.cur.fetchone()[0], 1)   # nenhum 'saldo' nem 'conquistados' reivindica a coluna
        self.cur.execute("select store_metric from inst_core.metric_definition where metric_key in ('followers_net','followers_gained') order by 1 nulls first")
        self.assertEqual([r[0] for r in self.cur.fetchall()], [None, "followers_gained"])

    def test_nenhuma_agregacao_e_permitida(self):
        for dim in ("tempo", "publicacao", "rede", "fonte", "snapshot", "taxa"):
            self.cur.execute("select inst_core.can_aggregate('followers_flow_provisional',%s)", (dim,)); self.assertFalse(self.cur.fetchone()[0], dim)
        for d in range(1, 4):
            day(self.cur, "instagram", "followers_flow", dt.date(2026, 3, d), 40 + d)
        r = A.conta(self.cur, "instagram", "followers_flow_provisional", dt.date(2026, 3, 1), dt.date(2026, 3, 3))
        self.assertIsNone(r["valor"]); self.assertEqual(r["status"], "definicao_provisoria")

    def test_valor_bruto_preservado_e_carimbado(self):
        day(self.cur, "facebook", "followers_flow", dt.date(2026, 3, 1), 2)
        self.cur.execute("select value, definition_version, window_kind from inst_core.daily_activity where metric='followers_flow'")
        self.assertEqual(self.cur.fetchone(), (2, 1, "dia"))

    def test_disponibilidade_separada_do_significado(self):
        self.cur.execute("select availability, meaning_status from inst_core.metric_availability where metric_key='followers_flow_provisional' order by network")
        self.assertEqual(self.cur.fetchall(), [("confirmada_nos_dados", "provisorio")] * 2)
        self.cur.execute("select count(*), sum(comparable_days), sum(matches_gained), sum(matches_net) from inst_core.definition_evidence where metric_key='followers_flow_provisional'")
        n, dias, ganh, saldo = self.cur.fetchone()
        self.assertGreaterEqual(n, 7); self.assertGreater(dias, 100); self.assertLessEqual(ganh, dias); self.assertLess(saldo, ganh)

    def test_periodo_oficial_recusado_para_definicao_provisoria(self):
        self.fails("""insert into inst_core.period_metric(network,metric_key,period_start,period_end,window_kind,value,availability,source,observed_at)
                      values ('instagram','followers_flow_provisional','2026-01-01','2026-01-31','periodo_livre',9,'observed','meta_insights_csv',now())""", contains="provisória")

    def test_evidencia_e_imutavel(self):
        self.fails("update inst_core.definition_evidence set matches_gained=0", contains="somente inclusão")


class Cobertura(PgTestCase):
    def _pubs(self, n, com_views=None, net="instagram", ano=2026, valores=None, estado="observed"):
        ids = []
        for i in range(n):
            pid, _ = I.upsert_publication(self.cur, net, "feed", f"c{net}{ano}{i}{estado}", origin="Graph API", date_only=dt.date(ano, 3, 1 + i % 20), seen_at=OBS)
            ids.append(pid)
        for i, pid in enumerate(ids[: (n if com_views is None else com_views)]):
            v = (valores[i] if valores else 1000)
            I.add_measurements(self.cur, pid, OBS, "graph_api", None, {"views": {"value": v, "availability": estado, "token": str(v)}} if estado == "observed"
                               else {"views": {"value": None, "availability": estado, "token": "x"}})
        return ids

    def test_cobertura_integral(self):
        self._pubs(3)
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual((r["status"], r["elegiveis"], r["com_medicao"], r["sem_medicao"], float(r["cobertura_pct"]), r["valor"]), ("completo", 3, 3, 0, 100.0, 3000))
        self.assertEqual(A.exigir_completo(r), 3000)

    def test_cobertura_parcial_exemplo_do_enunciado(self):
        self._pubs(100, com_views=10, valores=[5000] * 10)
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual((r["status"], r["elegiveis"], r["com_medicao"], r["sem_medicao"], float(r["cobertura_pct"]), r["valor"]), ("parcial", 100, 10, 90, 10.0, 50000))
        self.assertIn("Resultado parcial", r["motivo"])
        with self.assertRaises(A.ResultadoParcial):
            A.exigir_completo(r)

    def test_ausencia_total_nao_vira_zero_e_traz_motivo(self):
        self._pubs(2, estado="unsupported")
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual(r["status"], "indisponivel"); self.assertIsNone(r["valor"]); self.assertEqual(r["com_medicao"], 0); self.assertIn("unsupported", r["motivo"])
        with self.assertRaises(A.ResultadoParcial):
            A.exigir_completo(r)

    def test_ausencia_sem_registro_algum(self):
        self._pubs(2, com_views=0)
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual(r["status"], "indisponivel"); self.assertIsNone(r["valor"]); self.assertEqual(r["sem_medicao"], 2)

    def test_zero_legitimo_e_valor_observado(self):
        self._pubs(3, valores=[0, 0, 0])
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual((r["status"], r["valor"], r["com_medicao"]), ("completo", 0, 3))

    def test_inventario_vazio_nao_e_zero(self):
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual((r["status"], r["valor"], r["elegiveis"]), ("inventario_vazio", None, 0))

    def test_cobertura_da_metrica_difere_da_completude_do_inventario(self):
        self._pubs(3, ano=2024)                    # medição completa...
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2024, 3, 1), dt.date(2024, 3, 31))
        self.assertEqual(r["status"], "completo"); self.assertEqual(r["inventario"], "desconhecido")   # ...mas período sem declaração de inventário
        self.cur.execute("""insert into inst_core.inventory_status(network,kind_family,period_start,period_end,status,basis) values ('instagram','feed_reel','2024-01-01','2024-12-31','parcial','teste')""")
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2024, 3, 1), dt.date(2024, 3, 31))
        self.assertEqual((r["status"], r["inventario"]), ("completo", "parcial"))
        self._pubs(3, ano=2026)
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual((r["status"], r["inventario"]), ("completo", "parcial"))      # decisão institucional: IG 2026 parcial

    def test_nao_aditiva_continua_nd_mesmo_com_cobertura(self):
        self._pubs(3)
        r = A.publicacoes(self.cur, "instagram", "reach", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual(r["status"], "nd"); self.assertIsNone(r["valor"])

    def test_duplicata_e_nao_elegivel_e_publicacao_fora_de_stories(self):
        ids = self._pubs(2)
        I.upsert_publication(self.cur, "instagram", "story", "st1", origin="Graph API", date_only=dt.date(2026, 3, 2), seen_at=OBS)
        r = A.publicacoes(self.cur, "instagram", "views", dt.date(2026, 3, 1), dt.date(2026, 3, 31))
        self.assertEqual(r["elegiveis"], 2)


class HistoricoDeDefinicoes(PgTestCase):
    def _v2(self):
        self.cur.execute("update inst_core.metric_definition set valid_to=date '2026-12-31' where metric_key='views_account'")
        self.cur.execute("""insert into inst_core.metric_definition(metric_key,version,institutional_name,definition,network,measured_object,granularity,window_kind,aggregation_rule,
                            add_over_time,add_across_publications,add_across_networks,store_metric,valid_from)
                            values ('views_account',2,'Visualizações v2','nova definição Meta','ambas','conta','dia','dia','aditiva',true,false,true,'views',date '2027-01-01')""")

    def test_janela_que_cruza_mudanca_de_definicao_nao_e_somada(self):
        self._v2()
        for d in (dt.date(2026, 12, 30), dt.date(2026, 12, 31), dt.date(2027, 1, 1), dt.date(2027, 1, 2)):
            day(self.cur, "instagram", "views", d, 10)
        r = A.conta(self.cur, "instagram", "views_account", dt.date(2026, 12, 30), dt.date(2027, 1, 2))
        self.assertEqual(r["status"], "definicao_mista"); self.assertIsNone(r["valor"]); self.assertEqual(r["versoes"], [1, 2])

    def test_cada_versao_e_consolidada_na_sua_vigencia(self):
        self._v2()
        for d in (dt.date(2026, 12, 30), dt.date(2026, 12, 31), dt.date(2027, 1, 1), dt.date(2027, 1, 2)):
            day(self.cur, "instagram", "views", d, 10)
        a = A.conta(self.cur, "instagram", "views_account", dt.date(2026, 12, 30), dt.date(2026, 12, 31))
        b = A.conta(self.cur, "instagram", "views_account", dt.date(2027, 1, 1), dt.date(2027, 1, 2))
        self.assertEqual((a["valor"], a["versoes"]), (20, [1])); self.assertEqual((b["valor"], b["versoes"]), (20, [2]))

    def test_valores_de_versao_antiga_nao_sao_reinterpretados_pela_nova(self):
        self._v2()
        day(self.cur, "instagram", "views", dt.date(2026, 12, 31), 10)       # carimbado v1
        self.cur.execute("select definition_version from inst_core.daily_activity where activity_date='2026-12-31'"); self.assertEqual(self.cur.fetchone()[0], 1)
        day(self.cur, "instagram", "views", dt.date(2027, 1, 1), 10)
        self.cur.execute("select definition_version from inst_core.daily_activity where activity_date='2027-01-01'"); self.assertEqual(self.cur.fetchone()[0], 2)

    def test_registro_sem_definicao_comprovada_mantem_ressalva(self):
        self.cur.execute("alter table inst_core.daily_activity disable trigger stamp_definition")
        for d in range(1, 4):
            day(self.cur, "instagram", "views", dt.date(2026, 5, d), 10)
        self.cur.execute("alter table inst_core.daily_activity enable trigger stamp_definition")
        r = A.conta(self.cur, "instagram", "views_account", dt.date(2026, 5, 1), dt.date(2026, 5, 3))
        self.assertEqual(r["valor"], 30); self.assertIn("sem definição original comprovada", r["ressalva"])

    def test_medicoes_antigas_de_publicacao_mantem_ressalva(self):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", "h1", origin="Graph API", date_only=dt.date(2026, 5, 1), seen_at=OBS)
        self.cur.execute("alter table inst_core.measurement disable trigger stamp_definition")
        I.add_measurements(self.cur, pid, OBS, "graph_api", None, {"likes": {"value": 4, "availability": "observed", "token": "4"}})
        self.cur.execute("alter table inst_core.measurement enable trigger stamp_definition")
        r = A.publicacoes(self.cur, "instagram", "likes", dt.date(2026, 5, 1), dt.date(2026, 5, 31))
        self.assertEqual(r["valor"], 4); self.assertIn("sem definição original comprovada", r["ressalva"])


class LegadoPre006(unittest.TestCase):
    def test_homologacao_anterior_a_006_e_preservada_sem_ser_revalidada_automaticamente(self):
        from institucional_pg import TempPostgres, available
        from institucional import db
        if not available():
            self.skipTest("Postgres indisponível")
        pg = TempPostgres()
        try:
            dsn = pg.start()
        except Exception as exc:
            self.skipTest(str(exc))
        try:
            c = db.connect(dsn); cur = c.cursor()
            for f in db.sql_files():
                if f.name < "006":
                    cur.execute(f.read_text(encoding="utf-8"))
            cur.execute("insert into inst_hom.homologation(indicator,period_type,period_label,technical_status,institutional_status,approved_by,approved_at) values ('antigo','year','2025','validated','homologated','Ascom',now()) returning id")
            h1 = cur.fetchone()[0]
            cur.execute("insert into inst_hom.homologation(indicator,period_type,period_label,technical_status) values ('antigo-pendente','year','2025','provisional') returning id")
            h2 = cur.fetchone()[0]
            c.commit()
            db.apply_migrations(c)
            cur = c.cursor()
            cur.execute("select id, institutional_status, methodology_status from inst_hom.homologation order by id")
            self.assertEqual(cur.fetchall(), [(h1, "homologated", "legado"), (h2, "pending", "legado")])   # nada foi homologado ou alterado
            cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom')", (h1,))   # decisão sobre legado homologado continua possível
            c.commit()
            import psycopg2
            with self.assertRaises(psycopg2.Error):                      # legado pendente não pode ser homologado sem metodologia
                cur.execute("update inst_hom.homologation set institutional_status='homologated', approved_by='A', approved_at=now() where id=%s", (h2,))
            c.rollback()
            c.close()
        finally:
            pg.stop()


class DuplicidadeDecisoes(PgTestCase):
    def _trio(self):
        ids = []
        for n in ("801", "802", "803"):
            pid, _ = I.upsert_publication(self.cur, "facebook", "feed", n, permalink=f"https://www.facebook.com/x/posts/pfbid{n}", origin="Graph API",
                                          published_original="2025-06-02T10:18:00", origin_tz="America/Belem", seen_at=OBS)
            ids.append(pid)
        return ids

    def test_horario_isolado_e_evidencia_fraca_e_trio_vira_um_grupo(self):
        ids = self._trio()
        self.assertEqual(D.detect(self.cur)["possivel"], 3)               # três pares...
        self.cur.execute("select count(*) from inst_core.duplicate_finding where evidence like %s", ("evidência fraca (horário isolado)%",)); self.assertEqual(self.cur.fetchone()[0], 3)
        g = D.agrupar(self.cur)
        self.assertEqual(len(g), 1); self.assertEqual(g[0]["publicacoes"], sorted(ids)); self.assertEqual(g[0]["prioridade"], "baixa")   # ...uma pendência de baixa prioridade

    def test_outro_sinal_preserva_a_investigacao_com_prioridade_alta(self):
        ids = self._trio(); D.detect(self.cur)
        D.registrar_sinal(self.cur, ids[0], ids[1], "legenda e mídia idênticas conferidas por pessoa")
        g = D.agrupar(self.cur)
        self.assertEqual(g[0]["prioridade"], "alta")

    def test_decisao_falso_positivo_preserva_historico_e_nao_altera_totais(self):
        ids = self._trio(); D.detect(self.cur)
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status='included'"); antes = self.cur.fetchone()[0]
        r = D.aplicar_decisoes(self.cur, [{"rede": "facebook", "ids": ["801", "802", "803"], "decisao": "falso_positivo", "decidido_em": "2026-12-19", "motivo": "conferência independente: IDs, links, legendas e métricas distintos"}])
        self.assertEqual(r["descartados"], 3)
        self.cur.execute("select status, evidence from inst_core.duplicate_finding order by id")
        for st, ev in self.cur.fetchall():
            self.assertEqual(st, "descartada"); self.assertIn("evidência fraca (horário isolado)", ev); self.assertIn("falso positivo", ev)   # análise original preservada
        self.assertEqual(D.agrupar(self.cur), [])
        self.assertEqual(D.detect(self.cur)["possivel"], 0)                 # nova detecção não reabre a decisão
        self.cur.execute("select count(*) from inst_core.duplicate_finding"); self.assertEqual(self.cur.fetchone()[0], 3)
        self.cur.execute("select count(*) from inst_core.publication where inclusion_status='included'"); self.assertEqual(self.cur.fetchone()[0], antes)
        self.assertEqual(D.aplicar_decisoes(self.cur, [{"rede": "facebook", "ids": ["801", "802"], "decisao": "falso_positivo", "decidido_em": "2026-12-19", "motivo": "x"}])["descartados"], 0)   # idempotente

    def test_decisao_com_id_inexistente_falha_em_modo_estrito(self):
        self._trio(); D.detect(self.cur)
        with self.assertRaises(LookupError):
            D.aplicar_decisoes(self.cur, [{"rede": "facebook", "ids": ["801", "999"], "decisao": "falso_positivo", "decidido_em": "2026-12-19", "motivo": "x"}])
        with self.assertRaises(ValueError):
            D.aplicar_decisoes(self.cur, [{"rede": "facebook", "ids": ["801"], "decisao": "excluir", "decidido_em": "2026-12-19", "motivo": "x"}])

    def test_importador_nao_aplica_decisoes(self):
        self._trio(); D.detect(self.cur)
        self.cur.execute("set role inst_importador")
        self.fails("update inst_core.duplicate_finding set status='descartada'", contains="permission denied")
        self.cur.execute("reset role")


class NormalizacaoLinks(unittest.TestCase):
    def test_link_key(self):
        self.assertEqual(N.link_key("instagram", "https://www.instagram.com/p/AbC/"), N.link_key("instagram", "https://instagram.com/reel/AbC/?igsh=1"))
        self.assertEqual(N.link_key("facebook", "https://www.facebook.com/x/posts/55?a=1"), N.link_key("facebook", "https://m.facebook.com/y/posts/55/"))
        self.assertIsNone(N.link_key("facebook", "https://www.facebook.com/x/"))
        self.assertEqual(N.kind_family("story"), ["story"]); self.assertEqual(N.kind_family("reel"), ["feed", "reel"])


if __name__ == "__main__":
    unittest.main()
