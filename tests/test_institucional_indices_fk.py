"""Migração 008: índices de cobertura para chaves estrangeiras."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional_pg import PgTestCase  # noqa: E402

# Chaves deliberadamente sem índice (tabelas pequenas) — ver docs/institucional/MIGRACAO_008.md
ADIADAS = {
    ("inst_core.manual_audit_finding", "manual_record_id"), ("inst_core.manual_audit_finding", "publication_id"),
    ("inst_hom.rectification", "old_id"), ("inst_hom.rectification", "new_id"),
    ("inst_hom.homologation", "supersedes_id"), ("inst_raw.batch_event", "batch_id"),
}
SQL = """select c.conrelid::regclass::text, a.attname
         from pg_constraint c join pg_namespace n on n.oid=c.connamespace
         join pg_attribute a on a.attrelid=c.conrelid and a.attnum=c.conkey[1]
         where c.contype='f' and n.nspname like 'inst\\_%%'
         and not exists (select 1 from pg_index i where i.indrelid=c.conrelid and i.indisvalid
                         and (i.indkey::int2[])[0:cardinality(c.conkey)-1] = c.conkey)"""


class IndicesFk(PgTestCase):
    def test_fks_sem_indice_sao_apenas_as_adiadas(self):
        self.cur.execute(SQL)
        self.assertEqual(set(self.cur.fetchall()), ADIADAS)

    def test_reaplicar_e_idempotente_e_so_cria_indices(self):
        self.cur.execute("select count(*) from pg_indexes where schemaname like 'inst\\_%'"); antes = self.cur.fetchone()[0]
        self.db.apply_migrations(self.conn)
        self.cur.execute("select count(*) from pg_indexes where schemaname like 'inst\\_%'"); self.assertEqual(antes, self.cur.fetchone()[0])

    def test_indice_parcial_de_duplicidade(self):
        self.cur.execute("select indexdef from pg_indexes where indexname='publication_duplicate_of_idx'")
        self.assertIn("WHERE (duplicate_of IS NOT NULL)", self.cur.fetchone()[0])
