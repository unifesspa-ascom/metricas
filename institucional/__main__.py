"""CLI: python -m institucional {migrar|importar|manifesto|verificar} — somente banco local/teste por padrão."""
import argparse
import datetime as dt
import json
import pathlib
import sys

from . import db, importadores as imp, integridade


def main(argv=None):
    ap = argparse.ArgumentParser(prog="institucional")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("migrar", "importar"):
        p = sub.add_parser(c); p.add_argument("--dsn", required=True)
    sub.choices["importar"].add_argument("--raiz", default=".")
    sub.choices["importar"].add_argument("--insights-dir", help="pasta com os CSV do Meta Insights (privada)")
    sub.choices["importar"].add_argument("--observado-em", default="2026-12-18")
    mp = sub.add_parser("mensal-pendente"); mp.add_argument("--existentes", required=True, help="arquivo com os nomes mensais já registrados"); mp.add_argument("--agora")
    mo = sub.add_parser("backup-monitor"); mo.add_argument("--estado", required=True, help="JSON com o estado coletado pelo workflow de monitoramento")
    bk = sub.add_parser("backup"); bk.add_argument("--saida", required=True); bk.add_argument("--destinatario", required=True, help="chave PÚBLICA age (age1...)"); bk.add_argument("--validar-em", help="conninfo de um servidor PostgreSQL local DESCARTÁVEL para a restauração de prova")
    bk.add_argument("--agora", help="ISO-8601 UTC (testes)")
    pl = sub.add_parser("planilha"); pl.add_argument("--dsn", required=True); pl.add_argument("--saida", required=True); pl.add_argument("--variante", default="interna", choices=["interna", "publica"])
    sm = sub.add_parser("semear"); sm.add_argument("--dsn", required=True)
    m = sub.add_parser("manifesto"); m.add_argument("--raiz", default="."); m.add_argument("--saida", default=f"{integridade.PRIVATE_DIR}/manifesto.json")
    v = sub.add_parser("verificar"); v.add_argument("--raiz", default="."); v.add_argument("--manifesto", default=f"{integridade.PRIVATE_DIR}/manifesto.json")
    a = ap.parse_args(argv)
    if a.cmd in ("migrar", "importar", "planilha", "semear"):
        db.guard_production(a.dsn)
    if a.cmd == "mensal-pendente":
        agora = dt.datetime.fromisoformat(a.agora) if a.agora else dt.datetime.now(dt.timezone.utc)
        from . import backup
        print("sim" if backup.mensal_pendente(pathlib.Path(a.existentes).read_text().split(), agora) else "nao")
        return 0
    if a.cmd == "backup-monitor":
        from . import backup
        alertas = backup.avaliar_estado(json.loads(pathlib.Path(a.estado).read_text()))
        print("\n".join(alertas)); return 1 if alertas else 0
    if a.cmd == "backup":
        from . import backup  # conexão exclusivamente por variáveis PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE do ambiente (nunca por argumento)
        agora = dt.datetime.fromisoformat(a.agora) if a.agora else None
        validar = None
        if a.validar_em:
            import psycopg2
            origem = psycopg2.connect(""); origem.set_session(readonly=True, autocommit=True)   # variáveis PG* do ambiente
            validar = backup.criar_validador(origem.cursor(), a.validar_em, (pathlib.Path(__file__).parent / "recuperacao" / "papeis.sql").read_text(encoding="utf-8"))
        for tentativa in (1, 2, 3):       # a origem pode receber escrita durante o dump: uma divergência isolada é repetida
            try:
                m = backup.executar(a.saida, a.destinatario, agora=agora, validar=validar); break
            except RuntimeError as exc:
                if tentativa == 3 or "divergente" not in str(exc):
                    raise
        print(json.dumps({k: m[k] for k in ("arquivo", "bytes", "objetos_no_dump", "gerado_em_utc")}))
        return 0
    if a.cmd == "manifesto":
        mf = integridade.build_manifest(a.raiz, ["historico/data/*.json", "dados/*.json"])
        print(integridade.write_manifest(mf, a.saida), len(mf["files"]), "arquivos")
    elif a.cmd == "verificar":
        r = integridade.verify_manifest(a.raiz, json.loads(pathlib.Path(a.manifesto).read_text()))
        print(json.dumps(r, ensure_ascii=False)); return 0 if r["ok"] else 1
    elif a.cmd == "planilha":
        from . import planilha
        if a.variante == "interna":
            integridade.assert_private_path(a.saida)  # a versão interna nunca vai para o repositório público
        conn = db.connect(a.dsn); print(planilha.generate(conn.cursor(), a.saida, a.variante))
    elif a.cmd == "semear":
        from . import ocorrencias
        conn = db.connect(a.dsn); n = ocorrencias.seed(conn.cursor()); conn.commit(); print(n, "ocorrências registradas")
    elif a.cmd == "migrar":
        print(db.apply_migrations(db.connect(a.dsn)))
    else:
        conn = db.connect(a.dsn); cur = conn.cursor(); root = pathlib.Path(a.raiz)
        obs = dt.datetime.fromisoformat(a.observado_em).replace(tzinfo=dt.timezone.utc)
        out = {}
        for f, net, kind in (("facebook.json", "facebook", "feed"), ("instagram-posts.json", "instagram", "feed"), ("instagram-stories.json", "instagram", "story")):
            out[f] = imp.import_workbook_json(cur, root / "historico/data" / f, net, kind, dt.datetime(2026, 11, 14, tzinfo=dt.timezone.utc))
        out["metricool-publicacoes"] = imp.import_metricool_publications(cur, root / "historico/data/metricool-publicacoes-2026-q4.json", obs)
        for q in (1, 2, 3, 4):
            out[f"collabs-q{q}"] = imp.import_metricool_collabs(cur, root / f"historico/data/metricool-collabs-2026-q{q}.json", obs)
        out["graph-posts"] = imp.import_graph_posts(cur, root / "dados/posts.json", obs)
        if a.insights_dir:
            for p in sorted(pathlib.Path(a.insights_dir).glob("insights_*.csv")):
                out[p.name] = imp.import_insights_csv(cur, p, "facebook" if "facebook" in p.name else "instagram", obs)
        conn.commit(); print(json.dumps(out, ensure_ascii=False, default=str, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
