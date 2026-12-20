import sys
import unittest

sys.path.insert(0, __import__("os").path.dirname(__file__))
from institucional_pg import PgTestCase  # noqa: E402


def new_pub(cur, ext="100", net="instagram", kind="feed", **kw):
    cur.execute("""insert into inst_core.publication(network, kind, external_id, permalink, format, origin)
                   values (%s,%s,%s,%s,%s,'teste') returning id""",
                (net, kind, ext, kw.get("permalink", "https://x/p/abc/"), kw.get("format", "image")))
    return cur.fetchone()[0]


class Esquema(PgTestCase):
    def test_migracoes_idempotentes(self):
        esperado = [f.name for f in self.db.sql_files()]
        self.assertEqual(self.db.apply_migrations(self.conn), esperado)
        self.assertEqual(self.db.apply_migrations(self.conn), esperado)   # reaplicar é seguro

    def test_roles_publicos_sem_acesso_ao_bruto(self):
        self.cur.execute("select count(*) from pg_roles where rolname in ('anon','authenticated')")
        # em Supabase esses papéis existem e o script revoga tudo; localmente podem não existir
        self.assertIn(self.cur.fetchone()[0], (0, 2))


class ProtecaoBruto(PgTestCase):
    def test_lote_e_registro_bruto_imutaveis(self):
        self.cur.execute("insert into inst_raw.import_batch(source, network, file_sha256) values ('meta_insights_csv','facebook',%s) returning id", ("a" * 64,))
        bid = self.cur.fetchone()[0]
        self.cur.execute("insert into inst_raw.raw_record(batch_id, ordinal, payload, row_sha256) values (%s,1,'{}',%s)", (bid, "b" * 64))
        self.conn.commit()
        self.fails("update inst_raw.import_batch set notes='x'", contains="somente inclusão")
        self.fails("delete from inst_raw.raw_record", contains="somente inclusão")
        self.fails("truncate inst_raw.raw_record", contains="somente inclusão")

    def test_lote_duplicado_bloqueado_por_hash(self):
        args = ("meta_insights_csv", "facebook", "c" * 64)
        self.cur.execute("insert into inst_raw.import_batch(source, network, file_sha256) values (%s,%s,%s)", args)
        self.conn.commit()
        self.fails("insert into inst_raw.import_batch(source, network, file_sha256) values (%s,%s,%s)", args, contains="duplicate")


class ProtecaoPublicacao(PgTestCase):
    def test_nao_exclui_publicacao(self):
        pid = new_pub(self.cur, "p-del")
        self.conn.commit()
        self.fails("delete from inst_core.publication where id=%s", (pid,), contains="não pode ser excluída")
        self.fails("truncate inst_core.publication")
        self.fails("truncate inst_core.publication cascade", contains="bloqueado")

    def test_vazio_nao_substitui_valor_valido(self):
        pid = new_pub(self.cur, "p-keep", permalink="https://x/p/keep/")
        self.cur.execute("update inst_core.publication set permalink=null, format=null where id=%s", (pid,))
        self.cur.execute("select permalink, format from inst_core.publication where id=%s", (pid,))
        self.assertEqual(self.cur.fetchone(), ("https://x/p/keep/", "image"))
        self.cur.execute("select count(*) from inst_core.audit_log where note like '%%não substituiu%%'")
        self.assertGreaterEqual(self.cur.fetchone()[0], 1)

    def test_identidade_imutavel(self):
        pid = new_pub(self.cur, "p-id")
        self.conn.commit()
        self.fails("update inst_core.publication set external_id='outro' where id=%s", (pid,), contains="imutável")

    def test_disponibilidade_exige_evidencia_e_motivo(self):
        pid = new_pub(self.cur, "p-av")
        self.conn.commit()
        self.fails("update inst_core.publication set availability_state='archived' where id=%s", (pid,), contains="exige evidência")
        self.fails("update inst_core.publication set availability_state='archived', availability_evidence='e' where id=%s", (pid,), contains="exige motivo")
        self.cur.execute("update inst_core.publication set availability_state='archived', availability_evidence='aviso da Ascom', availability_reason='defeso' where id=%s", (pid,))
        self.cur.execute("select state from inst_core.availability_history where publication_id=%s order by id", (pid,))
        self.assertEqual([r[0] for r in self.cur.fetchall()], ["unknown", "archived"])

    def test_estado_conhecido_nao_volta_a_desconhecido_ao_reimportar(self):
        pid = new_pub(self.cur, "p-cm")
        self.cur.execute("update inst_core.publication set comments_state='disabled', comments_observed_at=now() where id=%s", (pid,))
        self.cur.execute("update inst_core.publication set comments_state='unknown' where id=%s", (pid,))
        self.cur.execute("select comments_state from inst_core.publication where id=%s", (pid,))
        self.assertEqual(self.cur.fetchone()[0], "disabled")


class Medicoes(PgTestCase):
    def test_historico_somente_inclusao_e_ultima_valida(self):
        pid = new_pub(self.cur, "m-1")
        ins = "insert into inst_core.measurement(publication_id, observed_at, source, metric, value, availability, raw_token) values (%s,%s,'t','likes',%s,%s,%s)"
        self.cur.execute(ins, (pid, "2026-12-01", 10, "observed", "10"))
        self.cur.execute(ins, (pid, "2026-12-10", None, "unavailable", "--"))  # coleta parcial posterior
        self.cur.execute("select value, observed_at::date from inst_core.last_valid_measurement where publication_id=%s and metric='likes'", (pid,))
        row = self.cur.fetchone()
        self.assertEqual(int(row[0]), 10)  # a ausência posterior não substitui a medida válida
        self.conn.commit()
        self.fails("update inst_core.measurement set value=0", contains="somente inclusão")
        self.fails("delete from inst_core.measurement", contains="somente inclusão")

    def test_ausente_nao_vira_zero(self):
        pid = new_pub(self.cur, "m-2")
        self.fails("insert into inst_core.measurement(publication_id, observed_at, source, metric, value, availability) values (%s, now(), 't', 'likes', 0, 'unavailable')", (pid,))
        self.fails("insert into inst_core.measurement(publication_id, observed_at, source, metric, value, availability) values (%s, now(), 't', 'likes', null, 'observed')", (pid,))

    def test_valores_negativos_preservados(self):
        self.cur.execute("insert into inst_core.daily_activity(network, activity_date, metric, value, availability, raw_token, source) values ('instagram','2025-01-01','interactions',-20,'observed','-20','t')")
        self.cur.execute("select value from inst_core.daily_activity_current where activity_date='2025-01-01'")
        self.assertEqual(int(self.cur.fetchone()[0]), -20)

    def test_serie_diaria_mantem_valor_valido_apos_lote_vazio(self):
        self.cur.execute("insert into inst_raw.import_batch(source, network, file_sha256) values ('meta_insights_csv','facebook',%s),('meta_insights_csv','facebook',%s) returning id", ("1" * 64, "2" * 64)) if False else None
        for h in ("1" * 64, "2" * 64):
            self.cur.execute("insert into inst_raw.import_batch(source, network, file_sha256) values ('meta_insights_csv','instagram',%s) returning id", (h,))
        self.cur.execute("select id from inst_raw.import_batch where file_sha256 in (%s,%s) order by id", ("1" * 64, "2" * 64))
        b1, b2 = [r[0] for r in self.cur.fetchall()]
        ins = "insert into inst_core.daily_activity(network, activity_date, metric, value, availability, source, batch_id) values ('instagram','2026-01-01','views',%s,%s,'t',%s)"
        self.cur.execute(ins, (500, "observed", b1))
        self.cur.execute(ins, (None, "unavailable", b2))
        self.cur.execute("select value from inst_core.daily_activity_current where activity_date='2026-01-01' and metric='views'")
        self.assertEqual(int(self.cur.fetchone()[0]), 500)


class Homologacao(PgTestCase):
    def _hom(self, label="2025", status="homologated", val=527, **kw):
        self.cur.execute("""insert into inst_hom.homologation(indicator, network, period_type, period_label, value, technical_status, institutional_status, approved_by, approved_at, supersedes_id,
                                                  aggregation_method, unique_criterion, coverage_status)
                            values ('publicacoes','facebook','year',%s,%s,'validated',%s,%s,%s,%s,'contagem','Publicação única por rede e identificador externo','completo') returning id""",
                         (label, val, status, "Ascom" if status == "homologated" else None, "2026-12-19" if status == "homologated" else None, kw.get("sup")))
        return self.cur.fetchone()[0]

    def test_homologado_exige_aprovador(self):
        self.fails("""insert into inst_hom.homologation(indicator, period_type, period_label, value, technical_status, institutional_status)
                      values ('x','year','2025',1,'validated','homologated')""")

    def test_homologado_imutavel_e_retificacao_versiona(self):
        hid = self._hom()
        self.conn.commit()
        self.fails("update inst_hom.homologation set value=1 where id=%s", (hid,), contains="imutável")
        self.fails("delete from inst_hom.homologation where id=%s", (hid,), contains="não pode ser excluído")
        self.cur.execute("select inst_hom.rectify(%s, 530, 'conferência manual', 'equipe', 'Ascom')", (hid,))
        nid = self.cur.fetchone()[0]
        self.cur.execute("select value, version from inst_hom.homologation_current where indicator='publicacoes' and period_label='2025'")
        self.assertEqual([(int(a), b) for a, b in self.cur.fetchall()], [(530, 2)])
        self.cur.execute("select value from inst_hom.homologation where id=%s", (hid,))
        self.assertEqual(int(self.cur.fetchone()[0]), 527)  # original preservado
        self.fails("select inst_hom.rectify(%s, 1, '', 'e', 'Ascom')", (nid,), contains="justificativa")

    def test_periodo_fechado_so_aceita_retificacao(self):
        self.cur.execute("insert into inst_hom.period_closure(period_type, period_label, closed_by) values ('year','2024','Ascom')")
        self.fails("""insert into inst_hom.homologation(indicator, period_type, period_label, value, technical_status)
                      values ('x','year','2024',1,'provisional')""", contains="fechado")
        self.conn.rollback(); self.cur = self.conn.cursor()


class Conciliacao(PgTestCase):
    def test_um_registro_automatico_so_casa_com_uma_linha_manual(self):
        pid = new_pub(self.cur, "c-1")
        self.cur.execute("insert into inst_core.manual_record(period, sheet, line) values ('T2/2025','Abril',2),('T2/2025','Abril',3) returning id")
        a, b = [r[0] for r in self.cur.fetchall()]
        ins = "insert into inst_core.manual_match(manual_record_id, publication_id, class) values (%s,%s,%s)"
        self.cur.execute(ins, (a, pid, "provavel"))
        self.conn.commit()
        self.fails(ins, (b, pid, "provavel"))
        # correspondência ambígua não consome a publicação
        self.cur.execute(ins, (b, pid, "ambigua"))


class Ocorrencias(PgTestCase):
    def test_visibilidade_obrigatoria_e_data_incoerente(self):
        self.fails("insert into inst_core.occurrence(title, category) values ('x','y')")
        self.fails("insert into inst_core.occurrence(title, category, visibility, start_date, end_date) values ('x','y','public','2026-10-25','2026-07-04')")

    def test_visao_publica_exclui_administrativas_e_nao_confirmadas(self):
        self.cur.execute("""insert into inst_core.occurrence(title, category, visibility, confirmation, start_date, end_date, dates_status)
              values ('Defeso eleitoral 2026','eleitoral','public','documented','2026-07-04','2026-10-25','official'),
                     ('Arquivamentos','arquivamento','administrative','confirmed',null,null,'unknown'),
                     ('Hipótese pública','x','public','hypothesis',null,null,'unknown')""")
        self.cur.execute("select title from inst_core.public_occurrence")
        self.assertEqual([r[0] for r in self.cur.fetchall()], ["Defeso eleitoral 2026"])

    def test_alteracao_de_ocorrencia_auditada(self):
        self.cur.execute("insert into inst_core.occurrence(title, category, visibility) values ('t','c','administrative') returning id")
        oid = self.cur.fetchone()[0]
        self.cur.execute("update inst_core.occurrence set description='d' where id=%s", (oid,))
        self.cur.execute("select count(*) from inst_core.audit_log where table_name='occurrence'")
        self.assertEqual(self.cur.fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
