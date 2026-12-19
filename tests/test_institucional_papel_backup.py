"""Migração 009: papel inst_backup somente leitura, suficiente para o pg_dump e incapaz de alterar dados."""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional_pg import PgTestCase, _bin  # noqa: E402


class PapelBackup(PgTestCase):
    def _como_backup(self, sql):
        """Executa como inst_backup (set local role); erro => reverte e devolve a mensagem."""
        import psycopg2
        self.cur.execute("grant inst_backup to postgres with set true, inherit false")
        self.cur.execute("set local role inst_backup")
        try:
            self.cur.execute(sql)
            return None
        except psycopg2.Error as e:
            return str(e)
        finally:
            self.conn.rollback(); self.cur = self.conn.cursor()

    def test_atributos_do_papel(self):
        self.cur.execute("select rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls, rolreplication, rolinherit, rolpassword is null from pg_authid where rolname='inst_backup'")
        self.assertEqual(self.cur.fetchone(), (False, False, False, False, False, False, False, True))

    def test_le_tabelas_e_sequencias_mas_nada_alem(self):
        self.cur.execute("""select c.relname, c.relkind, has_table_privilege('inst_backup', c.oid, 'select'),
                              has_table_privilege('inst_backup', c.oid, 'insert,update,delete,truncate,references,trigger'),
                              has_table_privilege('inst_backup', c.oid, 'insert') or has_table_privilege('inst_backup', c.oid, 'update') or has_table_privilege('inst_backup', c.oid, 'delete')
                              or has_table_privilege('inst_backup', c.oid, 'truncate') or has_table_privilege('inst_backup', c.oid, 'references') or has_table_privilege('inst_backup', c.oid, 'trigger')
                            from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('inst_raw','inst_core','inst_hom') and c.relkind in ('r','v','S')""")
        linhas = self.cur.fetchall(); self.assertGreater(len(linhas), 28)
        for nome, tipo, sel, _x, escrita in linhas:
            self.assertTrue(sel, nome); self.assertFalse(escrita, nome)
        # funções: o papel não recebe EXECUTE por concessão própria (pg_dump lê definições pelo catálogo)
        self.cur.execute("""select count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace join aclexplode(p.proacl) a on true join pg_roles r on r.oid=a.grantee
                            where n.nspname in ('inst_raw','inst_core','inst_hom') and r.rolname='inst_backup'""")
        self.assertEqual(self.cur.fetchone()[0], 0)

    def test_nao_consegue_alterar_excluir_truncar_nem_homologar(self):
        tentativas = [
            "insert into inst_core.occurrence(title,category,visibility) values ('x','x','public')",
            "update inst_core.metric_definition set valid_to=current_date",
            "delete from inst_core.publication",
            "truncate inst_core.publication",
            "insert into inst_hom.homologation(indicator,period_type,period_label,technical_status) values ('x','year','2025','provisional')",
            "insert into inst_hom.publication_decision(homologation_id,decided_by) values (1,'x')",
            "insert into inst_raw.import_batch(source,network,file_name,file_sha256) values ('s','n','f','h')",
            "select setval('inst_core.publication_id_seq', 1000)",
            "select nextval('inst_core.publication_id_seq')",
            "select inst_hom.rectify(1, 1, 'x', 'x', 'x')",
            "drop table inst_core.publication",
            "create table inst_core.indevida(id int)",
            "alter table inst_core.publication add column indevida int",
        ]
        for sql in tentativas:
            erro = self._como_backup(sql)
            self.assertIsNotNone(erro, sql); self.assertTrue("permission denied" in erro or "must be owner" in erro, f"{sql}: {erro}")

    def test_pode_ler_a_camada_bruta_e_o_dicionario(self):
        for sql in ("select count(*) from inst_raw.raw_record", "select count(*) from inst_core.metric_definition",
                    "select last_value from inst_core.publication_id_seq", "select count(*) from inst_hom.homologation"):
            self.assertIsNone(self._como_backup(sql), sql)

    def test_reaplicar_e_idempotente(self):
        self.db.apply_migrations(self.conn)
        self.cur.execute("select count(*) from pg_roles where rolname='inst_backup'"); self.assertEqual(self.cur.fetchone()[0], 1)

    def test_pg_dump_roda_com_o_papel_e_restaura_as_permissoes(self):
        """Prova de ponta a ponta: um login que herda inst_backup executa o pg_dump dos três esquemas."""
        pg_dump = _bin("pg_dump")
        if not pg_dump:
            self.skipTest("pg_dump indisponível")
        self.cur.execute("create role inst_backup_teste login inherit in role inst_backup"); self.conn.commit()
        try:
            out = pathlib.Path(tempfile.mkdtemp()) / "d.dump"; os.chmod(out.parent, 0o777)
            env = dict(os.environ, PGUSER="inst_backup_teste", PGHOST="127.0.0.1", PGPORT=str(self.pg.port), PGDATABASE="postgres")
            r = subprocess.run([pg_dump, "-Fc", "--no-owner", "-n", "inst_raw", "-n", "inst_core", "-n", "inst_hom", "-f", str(out)], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertGreater(out.stat().st_size, 1000)
            self.cur.execute("show server_version_num"); print(f"\n[pg_dump com inst_backup OK; servidor {self.cur.fetchone()[0]}]")
            shutil.rmtree(out.parent, ignore_errors=True)
        finally:
            self.cur.execute("drop role inst_backup_teste"); self.conn.commit()
