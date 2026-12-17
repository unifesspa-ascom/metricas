#!/usr/bin/env python3
"""Read-only audit of observed Graph/Metricool/Supermetrics snapshots.

No keys, network requests, or writes to any source. Threshold is descriptive,
not a policy to choose a value. Future Insights CSVs need explicit mapping.
"""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from account_metric_quality import counter

ROOT=pathlib.Path(__file__).resolve().parents[1]
ZONE=ZoneInfo("America/Sao_Paulo")
FIELDS={
 "instagram":{"views":"views","reach":"alc","saved":"salv","likes":"curt","comments":"com","shares":"comp"},
 "facebook":{"views":"views","viewers":"viewers","reach":"alc","reactions":"reac","comments":"com","shares":"comp"}
}
def read(root,path):
    p=root/path
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

def date(s):
    try:
        if not isinstance(s,str):return None
        v=dt.date.fromisoformat(s)
        return v if str(v)==s else None
    except ValueError:return None

def stamp(s):
    try:
        t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        return t if t.tzinfo is not None else None
    except (TypeError,ValueError,AttributeError):return None

def in_period(s,start,end):
    v=date(s)
    return v is not None and start<=v<end

def key(row,network):
    if not isinstance(row,dict):return None
    if network=="instagram":
        try:
            u=urlparse(row.get("url") or "")
            if u.scheme in ("http","https") and u.hostname in ("instagram.com","www.instagram.com"):
                m=re.fullmatch(r"/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)/?",u.path)
                if m:return "ig:"+m.group(1)
        except (ValueError,TypeError,AttributeError):pass
    id=row.get("id")
    if isinstance(id,str) and re.fullmatch(r"\d+_\d+",id) and network=="facebook":return "fb:"+id
    # Instagram provider IDs are not interchangeable; a missing permalink
    # cannot be assumed to identify the same media on another provider.
    return None

def unique(rows,network):
    grouped=collections.defaultdict(list)
    invalid=0
    for row in rows:
        k=key(row,network)
        if k:grouped[k].append(row)
        else:invalid+=1
    return {k:v[0] for k,v in grouped.items() if len(v)==1},sum(len(v) for v in grouped.values() if len(v)>1),invalid

def count_pairs(pairs):
    pairs=[(a,b) for a,b in pairs if counter(a) is not None and counter(b) is not None]
    return dict(pairs=len(pairs),exact=sum(a==b for a,b in pairs),
                within_tolerance=sum(abs(a-b)<=max(1,a*.05) for a,b in pairs),
                source_b_zero_source_a_positive=sum(a>0 and b==0 for a,b in pairs),
                source_a_zero_source_b_positive=sum(a==0 and b>0 for a,b in pairs))

def posts_audit(meta,mc,network,start,end):
    a=[r for r in (meta or {}).get(network,[]) if in_period(r.get("data"),start,end)]
    group="instagram-posts" if network=="instagram" else "facebook"
    b=[r for r in (mc or {}).get("records",{}).get(group,[]) if in_period(r.get("date"),start,end)]
    am,ad,ai=unique(a,network); bm,bd,bi=unique(b,network)
    common=am.keys()&bm.keys()
    comparable=[k for k in common if am[k]["data"]==bm[k]["date"]]
    return dict(graph_records=len(a) if meta is not None else None,metricool_records=len(b) if mc is not None else None,
                shared_identity=len(common),same_date=len(comparable),different_date=len(common)-len(comparable),
                graph_only=len(am.keys()-bm.keys()),metricool_only=len(bm.keys()-am.keys()),
                graph_ambiguous=ad,metricool_ambiguous=bd,graph_unmatchable=ai,metricool_unmatchable=bi,
                metrics={k:count_pairs([(am[x].get(m),bm[x].get("metrics",{}).get(k)) for x in comparable])
                         for k,m in FIELDS[network].items()})

def latest_reach(story):
    candidates=[]
    for snap in story.get("snapshots",[]):
        metric=snap.get("metrics",{}).get("reach",{})
        capture=stamp(snap.get("collected_at"))
        if capture is not None and metric.get("status")=="confirmed" and counter(metric.get("value")) is not None:
            candidates.append((capture,metric["value"]))
    return max(candidates,key=lambda x:x[0]) if candidates else None

def story_audit(meta,mc,start,end):
    inventory=(meta or {}).get("stories",{})
    a={id:s for id,s in inventory.items() if isinstance(id,str) and re.fullmatch(r"\d+",id) and id==s.get("id")
       and in_period(s.get("publication_date_brt"),start,end)}
    grouped=collections.defaultdict(list)
    for s in (mc or {}).get("rows",[]):
        id=s.get("id")
        try: day=dt.datetime.strptime(s["timestamp_utc"],"%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc).astimezone(ZONE).date()
        except (ValueError,TypeError,KeyError):continue
        if isinstance(id,str) and re.fullmatch(r"\d+",id) and (id in a or start<=day<end):grouped[id].append(s)
    b={id:list_[0] for id,list_ in grouped.items() if len(list_)==1}
    common=a.keys()&b.keys(); pairs=[]; ages=collections.Counter(); up=0; zero_by_day=collections.Counter()
    for id in sorted(common):
        reach=latest_reach(a[id]); value=counter(b[id].get("organic_reach"))
        if reach is None or value is None:continue
        captured,av=reach; pairs.append((av,value));up+=value>av
        pub=stamp(a[id].get("published_at"))
        hours=(captured-pub).total_seconds()/3600 if pub else None
        bucket=("unknown" if hours is None or hours<0 else "<6h" if hours<6 else "6–12h" if hours<12 else "12–18h" if hours<18 else "18–24h" if hours<24 else ">=24h")
        ages[bucket]+=1
        if av>0 and value==0:zero_by_day[a[id]["publication_date_brt"]]+=1
    runs=(meta or {}).get("runs",[])
    return dict(graph_records=len(a) if meta is not None else None,metricool_records=len(b) if mc is not None else None,
                shared_id=len(common),graph_only=len(a.keys()-b.keys()),metricool_only=len(b.keys()-a.keys()),
                metricool_ambiguous=sum(len(v) for v in grouped.values() if len(v)>1),
                reach=count_pairs(pairs),metricool_higher=up,graph_capture_age=dict(ages),
                suspicious_zero_dates=dict(sorted(zero_by_day.items())),
                latest_graph_run=runs[-1].get("finished_at") if runs else None,
                latest_graph_status=runs[-1].get("status") if runs else None,
                scope_note="Graph reach at observed age vs Metricool organic reach; no lifetime equivalence. Impressions and views not compared.")

def indexed(rows,field,start,end,metric_map=False):
    out=collections.defaultdict(list)
    for r in rows:
        if in_period(r.get("date"),start,end):
            value=counter((r.get("metrics",{}) if metric_map else r).get(field))
            if value is not None:out[r["date"]].append(value)
    return {d:v[0] for d,v in out.items() if len(v)==1}

def account_audit(recovery,strategy,start,end):
    sets={d.get("id"):d.get("records",[]) for d in (recovery or {}).get("datasets",[])}
    metrics=(strategy or {}).get("records",{})
    checks=[("instagram_views","sm-ig-account","profile_views","igDaily","IGEV05"),
            ("instagram_daily_reach","sm-ig-account","reach","igDaily","IGEV06"),
            ("facebook_content_views","sm-fb-account","page_media_view","fbDaily","FBEV49"),
            ("facebook_page_views","sm-fb-account","page_views_total","fbDaily","FBEV03"),
            ("instagram_gains","sm-ig-new","follower_count","mc-instagram","IGEV43"),
            ("facebook_followers","sm-fb-followers","page_followers","mc-facebook","FBEV17")]
    out={}
    for name,dataset,ka,group,kb in checks:
        a=indexed(sets.get(dataset,[]),ka,start,end)
        b=indexed(sets.get(group,[]) if group.startswith("mc-") else metrics.get(group,[]),kb,start,end,not group.startswith("mc-"))
        common=a.keys()&b.keys()
        out[name]={**count_pairs([(a[k],b[k]) for k in common]),"source_a_days":len(a),"source_b_days":len(b)}
    return out

def audit(root,year,quarter):
    start=dt.date(year,quarter*3-2,1)
    end=dt.date(year+1,1,1) if quarter==4 else dt.date(year,quarter*3+1,1)
    p=f"historico/data/metricool-publicacoes-{year}-q{quarter}.json"
    s=f"historico/data/metricool-stories-{year}-q{quarter}.json"
    st=f"historico/data/metricool-strategy-{year}-q{quarter}.json"
    paths={"graph_posts":"dados/posts.json","metricool_posts":p,"graph_stories":"dados/stories.json",
           "metricool_stories":s,"supermetrics_recovery":"historico/data/account-recovery-2024-2026.json","metricool_strategy":st}
    d={name:read(root,path) for name,path in paths.items()}
    return {"schema_version":1,"period":f"{year} Q{quarter}","generated_at":dt.datetime.now(dt.timezone.utc).isoformat(),
            "threshold":"max(1 unit, 5% of source A); descriptive only",
            "available_files":{k:v is not None for k,v in d.items()},
            "source_dates":{"graph_posts":(d["graph_posts"] or {}).get("atualizado"),
                            "metricool_posts":(d["metricool_posts"] or {}).get("collected_on"),
                            "metricool_stories":(d["metricool_stories"] or {}).get("collected_on"),
                            "metricool_strategy":(d["metricool_strategy"] or {}).get("collected_on"),
                            "supermetrics_recovery":(d["supermetrics_recovery"] or {}).get("collected_on")},
            "posts":{n:posts_audit(d["graph_posts"],d["metricool_posts"],n,start,end) for n in FIELDS},
            "stories":story_audit(d["graph_stories"],d["metricool_stories"],start,end),
            "account_daily_supermetrics_vs_metricool":account_audit(d["supermetrics_recovery"],d["metricool_strategy"],start,end)}

def markdown(report):
    fmt=lambda v:"n/d" if v is None else str(v)
    lines=[f"## Auditoria de fontes — {report['period']}","",
           "Somente leitura. Diferenças podem ser escopo, disponibilidade ou momento de captura; não substituem dados.",
           "Tolerância descritiva: máximo de 1 unidade ou 5% da fonte A.",
           "", "### Feed/reels", "", "| Rede | Graph | Metricool | Identidade comum | Mesma data | Datas divergentes |", "|---|---:|---:|---:|---:|---:|"]
    for net,p in report["posts"].items():
        lines.append(f"| {net} | {fmt(p['graph_records'])} | {fmt(p['metricool_records'])} | {p['shared_identity']} | {p['same_date']} | {p['different_date']} |")
    lines.extend(["","| Rede / métrica | Pares | Iguais | Dentro tolerância | B zero/A positivo |","|---|---:|---:|---:|---:|"])
    for net,p in report["posts"].items():
        for k,r in p["metrics"].items():lines.append(f"| {net} / {k} | {r['pairs']} | {r['exact']} | {r['within_tolerance']} | {r['source_b_zero_source_a_positive']} |")
    s=report["stories"];r=s["reach"]
    lines.extend(["","### Stories Instagram",f"- Graph: {fmt(s['graph_records'])}; Metricool: {fmt(s['metricool_records'])}; IDs comuns: {s['shared_id']}.",
                  f"- Pares de alcance: {r['pairs']}; iguais: {r['exact']}; dentro da tolerância: {r['within_tolerance']}.",
                  f"- Zero Metricool / positivo Graph: {r['source_b_zero_source_a_positive']}.",
                  f"- Idade da captura Graph: {json.dumps(s['graph_capture_age'],ensure_ascii=False)}.",
                  "- Alcance observado Meta e alcance orgânico Metricool não são necessariamente equivalentes; impressões não foram comparadas a views.",
                  "","### Séries diárias — recuperação Supermetrics x Metricool","", "| Métrica | Pares | Iguais | Dentro tolerância |","|---|---:|---:|---:|"])
    for k,r in report["account_daily_supermetrics_vs_metricool"].items():lines.append(f"| {k} | {r['pairs']} | {r['exact']} | {r['within_tolerance']} |")
    lines.extend(["","### Datas das fontes","", "| Fonte | Data registrada |", "|---|---|"])
    for k,v in report["source_dates"].items():lines.append(f"| {k} | {fmt(v)} |")
    missing=[k for k,v in report["available_files"].items() if not v]
    if missing:lines.append("\nArquivos ausentes: "+", ".join(missing)+".")
    lines.extend(["","Fontes ausentes ou pares zero significam ausência de comparação, não igualdade.",""])
    return "\n".join(lines)
def main():
    today=dt.datetime.now(ZONE).date()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path,default=ROOT)
    p.add_argument("--year",type=int,default=today.year)
    p.add_argument("--quarter",type=int,choices=range(1,5),default=(today.month-1)//3+1)
    p.add_argument("--format",choices=("json","markdown"),default="json")
    a=p.parse_args()
    r=audit(a.root,a.year,a.quarter)
    print(markdown(r) if a.format=="markdown" else json.dumps(r,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
