#!/usr/bin/env python3
"""Read-only audit of published account and quarter records. No token required."""
import argparse,json
from datetime import datetime
from pathlib import Path
from account_metric_quality import counter,BRT

EXPECTED={"facebook":["views","viewers","reach","impressions","reactions","comments","shares"],
          "instagram-posts":["views","reach","impressions","likes","comments","shares","saved"]}

def inspect_values(values):
    return {"known":sum(counter(v) is not None for v in values),
            "zero":sum(counter(v)==0 for v in values),
            "missing":sum(v is None for v in values),
            "invalid":sum(v is not None and counter(v) is None for v in values)}

def read(root,path):
    f=root/path
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

def audit(root,year,quarter):
    start=f"{year}-{3*quarter-2:02d}-01"
    end=f"{year+1}-01-01" if quarter==4 else f"{year}-{quarter*3+1:02d}-01"
    account=read(root,"dados/metricas.json") or {}
    q=read(root,f"historico/data/metricool-publicacoes-{year}-q{quarter}.json")
    posts=read(root,"dados/posts.json") or {}
    out={"period":f"{year} Q{quarter}","account_published_date":account.get("atualizado"),
         "account_series":{},"metricool_inventory":None,"direct_meta_inventory_date":posts.get("atualizado")}
    for net,metrics in account.get("series",{}).items():
        out["account_series"][net]={}
        for metric,values in metrics.items():
            rows={d:v for d,v in values.items() if start<=d<end}
            out["account_series"][net][metric]={"observed_dates":len(rows),**inspect_values(list(rows.values()))}
    if q is not None:
        out["metricool_inventory"]={"collected_on":q.get("collected_on"),"groups":{}}
        for group,metrics in EXPECTED.items():
            rows=q.get("records",{}).get(group,[])
            out["metricool_inventory"]["groups"][group]={"records":len(rows),
                 "metrics":{m:inspect_values([r.get("metrics",{}).get(m) for r in rows]) for m in metrics}}
        # Only compare exact ID and date; never merge Instagram identifiers.
        direct={(r.get("id"),r.get("data")):r for r in posts.get("facebook",[])}
        fb=q.get("records",{}).get("facebook",[])
        out["metricool_inventory"]["facebook_direct_matches"]={m:sum(
             counter(direct.get((r.get("id"),r.get("date")),{}).get(m)) is not None for r in fb)
             for m in ("views","viewers")}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    today=datetime.now(BRT)
    p.add_argument("--year",type=int,default=today.year)
    p.add_argument("--quarter",type=int,choices=range(1,5),default=(today.month-1)//3+1)
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    a=p.parse_args()
    print(json.dumps(audit(a.root,a.year,a.quarter),ensure_ascii=False,indent=2))
if __name__=="__main__": main()
