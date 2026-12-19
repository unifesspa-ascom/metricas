"""Permissões efetivas do banco por papel (SET ROLE) e backup/restauração com conferência de integridade."""
import datetime as dt
import os
import pathlib
import shutil
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional_pg import PgTestCase, _bin  # noqa: E402

OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)


def mk_pub(cur, ext, sc="AAA", day="2026-09-01"):
    cur.execute("""insert into inst_core.publication(network, kind, external_id, shortcode, permalink, published_date_belem, time_basis, origin)
                   values ('instagram','feed',%s,%s,%s,%s,'date_only','teste') returning id""", (ext, sc, f"https://www.instagram.com/p/{sc}/", day))
    return cur.fetchone()[0]


def mk_meas(cur, pid, metric="likes", value=3, source="t"):
    cur.execute("insert into inst_core.measurement(publication_id, observed_at, source, metric, value, availability, raw_token) values (%s,%s,%s,%s,%s,'observed',%s)",
                (pid, OBS, source, metric, value, str(value)))


def mk_occ(cur, title, vis):
    cur.execute("insert into inst_core.occurrence(title, category, visibility, confirmation, dates_status, description) values (%s,'teste',%s,'confirmed','unknown','x')", (title, vis))


def mk_hom(cur, homologated):
    cur.execute("insert into inst_hom.homologation(indicator, period_type, period_label, technical_status, aggregation_method, unique_criterion, coverage_status) values ('i','year','2026','validated','contagem','Publicação única por rede e identificador externo','completo') returning id")
    hid = cur.fetchone()[0]
    if homologated:
        cur.execute("update inst_hom.homologation set institutional_status='homologated', approved_by='Ascom (teste)', approved_at=now() where id=%s", (hid,))
    return hid


class Papeis(PgTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cur = cls.conn.cursor()
        mk_occ(cur, "PUBLICA-OK", "public")
        mk_occ(cur, "ADMIN-SECRETO", "administrative")
        pid = mk_pub(cur, "1")
        mk_meas(cur, pid)
        cls.hid = mk_hom(cur, True)
        cls.conn.commit()

    def as_role(self, role):
        self.conn.rollback()
        self.cur = self.conn.cursor()
        self.cur.execute(f"set role {role}")

    def tearDown(self):
        self.conn.rollback()
        c = self.conn.cursor(); c.execute("reset role"); self.conn.commit()

    def denied(self, sql, args=None):
        self.fails(sql, args, contains="permission denied")
        self.cur.execute("reset role")

    # ------------------------------------------------------------------ público
    def test_publico_ve_so_ocorrencias_publicas_confirmadas(self):
        self.as_role("inst_publico")
        self.cur.execute("select title from inst_core.public_occurrence")
        titulos = [r[0] for r in self.cur.fetchall()]
        self.assertTrue(titulos)
        self.assertNotIn("ADMIN-SECRETO", titulos)

    def test_publico_sem_acesso_a_tabelas_e_sem_escrita(self):
        self.as_role("inst_publico")
        for sql in ("select * from inst_raw.raw_record", "select * from inst_core.publication", "select * from inst_core.occurrence",
                    "select * from inst_hom.homologation", "insert into inst_core.occurrence(title, category, visibility, confirmation, dates_status) values ('x','y','public','confirmed','unknown')",
                    "update inst_core.publication set origin='x'", "delete from inst_core.publication"):
            self.as_role("inst_publico")
            self.denied(sql)

    def test_indicador_so_e_publico_apos_decisao_explicita(self):
        self.as_role("inst_publico")
        self.cur.execute("select count(*) from inst_hom.public_indicator")
        self.assertEqual(self.cur.fetchone()[0], 0)       # homologado, mas sem decisão de publicação
        self.conn.rollback(); self.cur.execute("reset role")
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom (teste)')", (self.hid,))
        self.cur.execute("set role inst_publico")
        self.cur.execute("select count(*) from inst_hom.public_indicator")
        self.assertEqual(self.cur.fetchone()[0], 1)
        self.conn.rollback()

    def test_decisao_exige_homologado_e_nao_se_altera(self):
        hid2 = mk_hom(self.cur, False)
        self.fails("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'a')", (hid2,), contains="homologado")
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'a')", (self.hid,))
        self.fails("update inst_hom.publication_decision set decided_by='b'", contains="somente inclusão")
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'a')", (self.hid,))
        self.fails("delete from inst_hom.publication_decision", contains="somente inclusão")

    # ------------------------------------------------------------------ importação
    def test_importador_escreve_bruto_e_tratado_mas_nao_homologa_nem_apaga(self):
        self.as_role("inst_importador")
        pid = mk_pub(self.cur, "2", "BBB")
        mk_meas(self.cur, pid)
        self.conn.rollback()
        self.as_role("inst_importador")
        self.denied("insert into inst_hom.homologation(indicator, period_type, period_label, technical_status) values ('a','year','2026','validated')")
        self.as_role("inst_importador")
        self.denied("delete from inst_raw.raw_record")
        self.as_role("inst_importador")
        self.fails("delete from inst_core.publication", contains="permission denied")

    # ------------------------------------------------------------------ homologação
    def test_homologador_escreve_so_na_camada_de_homologacao(self):
        self.as_role("inst_homologador")
        self.cur.execute("insert into inst_hom.homologation(indicator, period_type, period_label, technical_status) values ('i','year','2026','provisional')")
        self.conn.rollback()
        for sql in ("insert into inst_core.publication(network,kind,external_id) values ('instagram','feed','zz')", "insert into inst_raw.import_batch(source,file_sha256) values ('a','b')"):
            self.as_role("inst_homologador")
            self.denied(sql)

    def test_leitor_administrativo_le_tudo_e_nao_escreve(self):
        self.as_role("inst_leitor_admin")
        self.cur.execute("select count(*) from inst_core.occurrence where visibility='administrative'")
        self.assertGreaterEqual(self.cur.fetchone()[0], 1)
        self.cur.execute("select count(*) from inst_raw.raw_record")
        self.conn.rollback()
        self.as_role("inst_leitor_admin")
        self.denied("insert into inst_core.occurrence(title, category, visibility, confirmation, dates_status) values ('x','y','public','confirmed','unknown')")

    def test_proprietario_tambem_nao_apaga_historico(self):
        self.fails("delete from inst_core.publication", contains="não pode ser excluída")
        self.fails("update inst_core.measurement set value=1", contains="somente inclusão")

    def test_homologado_imutavel_e_retificacao_versionada(self):
        self.fails("update inst_hom.homologation set value=999 where id=%s", (self.hid,))
        self.cur.execute("select inst_hom.rectify(%s, 5, 'correção de teste', 'a', 'b')", (self.hid,))
        novo = self.cur.fetchone()[0]
        self.cur.execute("select version, supersedes_id, value from inst_hom.homologation where id in (%s,%s) order by id", (self.hid, novo))
        self.assertEqual([r[0] for r in self.cur.fetchall()], [1, 2])
        self.cur.execute("select count(*) from inst_hom.homologation_current where id=%s", (self.hid,))
        self.assertEqual(self.cur.fetchone()[0], 0)      # a versão antiga continua guardada, mas deixa de ser a vigente


@unittest.skipUnless(_bin("pg_dump") and _bin("pg_restore"), "pg_dump/pg_restore indisponíveis")
class BackupRestauracao(PgTestCase):
    def _sh(self, cmd):
        if os.geteuid() == 0:
            return subprocess.run(["su", "postgres", "-c", cmd], check=True, capture_output=True, text=True)
        return subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)

    def test_backup_e_restauracao_com_conferencia(self):
        cur = self.conn.cursor()
        mk_occ(cur, "OC", "public")
        for i in range(5):
            pid = mk_pub(cur, f"b{i}", f"K{i}", f"2026-09-0{1 + i}")
            mk_meas(cur, pid, "likes", i)
        self.conn.commit()
        port, d = self.pg.port, self.pg.dir
        dump = f"{d}/backup.dump"
        self._sh(f"{_bin('pg_dump')} -h 127.0.0.1 -p {port} -U postgres -Fc -f {dump} postgres")
        self._sh(f"{_bin('createdb')} -h 127.0.0.1 -p {port} -U postgres restaurado")
        self._sh(f"{_bin('pg_restore')} -h 127.0.0.1 -p {port} -U postgres -d restaurado {dump}")
        import psycopg2
        r = psycopg2.connect(f"host=127.0.0.1 port={port} user=postgres dbname=restaurado")
        rc = r.cursor()
        tabelas = ["inst_raw.import_batch", "inst_raw.raw_record", "inst_core.publication", "inst_core.measurement", "inst_core.external_identifier",
                   "inst_core.occurrence", "inst_core.availability_history", "inst_core.audit_log",
                   "inst_core.metric_definition", "inst_core.metric_availability", "inst_core.source_provenance", "inst_core.period_metric",
                   "inst_core.duplicate_finding", "inst_core.publication_component", "inst_core.publication_link", "inst_core.manual_audit_finding"]
        for t in tabelas:
            cur.execute(f"select count(*), coalesce(md5(string_agg(x::text, '|' order by x::text)), '') from {t} x")
            a = cur.fetchone()
            rc.execute(f"select count(*), coalesce(md5(string_agg(x::text, '|' order by x::text)), '') from {t} x")
            self.assertEqual(a, rc.fetchone(), t)
        # proteções continuam ativas no banco restaurado
        with self.assertRaises(psycopg2.Error) as ctx:
            rc.execute("delete from inst_core.publication")
        self.assertIn("não pode ser excluída", str(ctx.exception))
        r.rollback()
        rc = r.cursor()
        with self.assertRaises(psycopg2.Error) as c2:
            rc.execute("delete from inst_core.metric_definition")
        self.assertIn("não pode ser excluída", str(c2.exception))
        r.rollback()
        rc = r.cursor()
        with self.assertRaises(psycopg2.Error):
            rc.execute("update inst_core.measurement set value = 99")
        r.close()


if __name__ == "__main__":
    unittest.main()
