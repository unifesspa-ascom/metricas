"""Acesso ao banco e aplicação dos scripts SQL (somente ambiente local/teste por padrão)."""
import glob
import os
import pathlib

SQL_DIR = pathlib.Path(__file__).resolve().parent / "sql"


def sql_files():
    return sorted(SQL_DIR.glob("[0-9][0-9][0-9]_*.sql"))


def connect(dsn=None):
    import psycopg2  # importação tardia: testes sem banco não exigem o driver
    return psycopg2.connect(dsn or os.environ["INSTITUCIONAL_DSN"])


def apply_migrations(conn):
    """Aplica os scripts em ordem. Idempotente (create if not exists / create or replace)."""
    with conn.cursor() as cur:
        for f in sql_files():
            cur.execute(f.read_text(encoding="utf-8"))
    conn.commit()
    return [f.name for f in sql_files()]


def guard_production(dsn):
    """Recusa DSN que aparente ser o projeto de produção (exige autorização expressa)."""
    if os.environ.get("INSTITUCIONAL_PERMITIR_PRODUCAO") == "SIM-AUTORIZADO":
        return
    host = dsn.split("@")[-1] if "@" in dsn else dsn
    if "supabase.co" in host or "supabase.com" in host:
        raise SystemExit("Recusado: DSN aponta para o Supabase de produção. Use banco local/teste ou autorização expressa.")
