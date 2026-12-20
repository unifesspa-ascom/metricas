"""Conciliação dos levantamentos manuais (planilhas da estagiária) com o inventário.

Correspondência é por data (±1 dia, em Belém ou na data original) + métricas com tolerância, atribuição um-para-um
(guloso global por menor distância). Aproximação NÃO é identificação comprovada: só "comprovada" quando todas as métricas
disponíveis (>=4) são idênticas. Símbolos de indisponível (--, //, ..) ficam como indisponíveis.
"""
import datetime as dt
import json

from . import normalize as N

METRICS = (("reach", "reach"), ("likes", "likes"), ("comments", "comments"), ("shares", "shares"))


def read_manual_workbook(path, period, date_fixes=None):
    """Lê as abas (uma por mês). Data só na primeira linha do dia. `date_fixes`: {(aba, 'AAAA-MM-DD'): 'AAAA-MM-DD'} documentado."""
    import openpyxl
    out = []
    for ws in openpyxl.load_workbook(path, data_only=True):
        d = None
        for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
            if all(x is None for x in r):
                continue
            if r[0] is not None:
                d = r[0].date() if hasattr(r[0], "date") else dt.date.fromisoformat(str(r[0])[:10])
            toks, vals = {}, {}
            for name, raw in zip(("reach", "likes", "comments", "shares"), r[2:6]):
                v, av, tok = N.metric_value(raw)
                vals[name] = v
                if av == "unavailable":
                    toks[name] = tok if tok is not None else "(vazio)"
            fixed = (date_fixes or {}).get((ws.title, d.isoformat()))
            out.append(dict(period=period, sheet=ws.title, line=i, date=d, date_corrected=dt.date.fromisoformat(fixed) if fixed else d, tokens=toks, **vals))
    return out


def store_manual(cur, rows, batch_id=None):
    ids = []
    for r in rows:
        cur.execute("""insert into inst_core.manual_record(period, sheet, line, record_date, record_date_corrected, reach, likes, comments, shares, tokens, batch_id)
                       values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict (period, sheet, line) do update set period = excluded.period returning id""",
                    (r["period"], r["sheet"], r["line"], r["date"], r["date_corrected"], r["reach"], r["likes"], r["comments"], r["shares"], json.dumps(r["tokens"]), batch_id))
        ids.append(cur.fetchone()[0])
    return ids


def _candidates(cur, d0, d1):
    cur.execute("""select p.id, p.published_date_belem, p.published_at_original::date, p.external_id, p.shortcode,
                          max(case when l.metric='reach' then l.value end), max(case when l.metric='likes' then l.value end),
                          max(case when l.metric='comments' then l.value end), max(case when l.metric='shares' then l.value end)
                   from inst_core.publication p left join inst_core.last_valid_measurement l on l.publication_id = p.id
                   where p.network='instagram' and p.kind='feed' and p.inclusion_status <> 'excluded'
                     and (p.published_date_belem between %s and %s or p.published_at_original::date between %s and %s)
                   group by p.id""", (d0 - dt.timedelta(1), d1 + dt.timedelta(1), d0 - dt.timedelta(1), d1 + dt.timedelta(1)))
    return [dict(id=a, belem=b, orig=c, external_id=x, shortcode=sc, reach=d, likes=e, comments=f, shares=g) for a, b, c, x, sc, d, e, f, g in cur.fetchall()]


def _cost(m, p):
    tot, n, ex = 0.0, 0, 0
    for k, _ in METRICS:
        v, w = m[k], p[k]
        if v is None or w is None:
            continue
        w = float(w); v = float(v); n += 1
        if v == w:
            ex += 1; continue
        d = abs(v - w); rel = d / max(v, w, 1)
        if (k in ("reach", "likes") and rel > 0.30) or (k in ("comments", "shares") and d > max(3, 0.3 * max(v, w))):
            return None
        tot += rel
    return (tot, n, ex) if n >= 2 else None


def match(cur, manual_ids_rows):
    """manual_ids_rows: [(manual_record_id, row_dict)]. Grava manual_match. Retorna contagem por classe."""
    ds = [r["date_corrected"] for _, r in manual_ids_rows]
    cands = _candidates(cur, min(ds), max(ds))
    pairs = []
    for i, (mid, m) in enumerate(manual_ids_rows):
        for j, p in enumerate(cands):
            gap = min(abs((p["belem"] - m["date_corrected"]).days) if p["belem"] else 9, abs((p["orig"] - m["date_corrected"]).days) if p["orig"] else 9)
            if gap <= 1:
                c = _cost(m, p)
                if c:
                    pairs.append((c[0] + (0 if p["belem"] == m["date_corrected"] else 0.2), i, j, c))
    pairs.sort()
    used_m, used_p, asg = set(), set(), {}
    for cost, i, j, c in pairs:
        if i in used_m or j in used_p:
            continue
        used_m.add(i); used_p.add(j); asg[i] = (j, cost, c)
    n_by_m, n_by_p = {}, {}
    for _, i, j, _ in pairs:
        n_by_m[i] = n_by_m.get(i, 0) + 1; n_by_p[j] = n_by_p.get(j, 0) + 1
    res = {}
    for i, (mid, m) in enumerate(manual_ids_rows):
        comp = sum(m[k] is not None for k, _ in METRICS)
        if i in asg:
            j, cost, (tot, n, ex) = asg[i]
            others_m, others_p = n_by_m[i] - 1, n_by_p[j] - 1
            link = (m.get("url") or m.get("id") or "")
            sc = N.shortcode(str(link)) if link else None
            if link and (str(link) == str(cands[j].get("external_id")) or (sc and sc == cands[j].get("shortcode"))):
                cls = "identidade_comprovada"          # ID ou link do levantamento == publicação do banco
            elif n == 4 and ex == 4:
                cls = "metricas_exatas"                # métricas idênticas; NÃO prova identidade (sem ID/link)
            elif n >= 3 and others_m == 0 and others_p == 0:
                cls = "provavel"
            elif n >= 3 and tot <= 0.15 and (others_m == 0 or others_p == 0):
                cls = "provavel"
            else:
                cls = "ambigua"
            pid = cands[j]["id"] if cls in ("identidade_comprovada", "metricas_exatas", "provavel") else None
            note = f"candidatos concorrentes: {others_m}/{others_p}; candidato_publicacao={cands[j]['id']}"
        else:
            cls, pid, cost, note = ("informacao_insuficiente" if comp < 2 else "sem_correspondencia"), None, None, None
        cur.execute("insert into inst_core.manual_match(manual_record_id, publication_id, class, cost, note) values (%s,%s,%s,%s,%s)", (mid, pid, cls, cost, note))
        res[cls] = res.get(cls, 0) + 1
    return res
