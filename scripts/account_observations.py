#!/usr/bin/env python3
"""Bounded account snapshots, preserving legacy data. Never log API payloads."""
import argparse
import datetime as dt
import os
from pathlib import Path
import re
import tempfile
from zoneinfo import ZoneInfo
from account_metric_quality import counter
from meta_graph_config import graph_config, valid_version
from posts_workflow_guard import auth_environment, canonical, decode, git, text_git, require

TARGET="dados/contas.json"
NETWORKS=("facebook","instagram")
FB_METRICS=("page_daily_follows_unique","page_daily_unfollows_unique","page_media_view","page_total_media_view_unique","page_post_engagements","page_views_total")
IG_METRICS=("reach","views","accounts_engaged","profile_links_taps","total_interactions")
BRT=ZoneInfo("America/Sao_Paulo")
ID=re.compile(r"[0-9]+\Z")

def timestamp(value):
    result=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    require(result.tzinfo is not None,"timestamp_timezone")
    return result

# Outcome vocabulary persisted in dados/contas.json. Reasons are short fixed
# codes: never payload text, identifiers, URLs, tokens or headers.
OK="ok"
NO_DATA="no_data_available"
UNSUPPORTED="unsupported_metric"
PERMISSION="insufficient_permission"
VALIDATION="validation_error"
COMMUNICATION="communication_failure"
PROBLEMS=(NO_DATA,UNSUPPORTED,PERMISSION,VALIDATION,COMMUNICATION)
STATUSES=(OK,)+PROBLEMS
COLLECTION=("complete","partial","no_data_available")
FLOW_KEY="follows_and_unfollows"  # known provisional: not part of the completeness count
REASON=re.compile(r"[a-z0-9_]{1,40}\Z")
PERMISSION_CODES={10,190}
TRANSIENT_CODES={1,2,4,17,32,341,613,80001,80002,80004,80006}

def expected_metrics(net):
    return FB_METRICS if net=="facebook" else IG_METRICS

def outcome(value=None,status=OK,reason=None):
    return {"value":value,"status":status,"reason":reason}

def problem(status,reason):
    return outcome(None,status,reason)

def classify_error(http,data):
    """Map an HTTP/Meta error to a status using only numeric codes."""
    err=data.get("error") if isinstance(data,dict) else None
    code=err.get("code") if isinstance(err,dict) and type(err.get("code")) is int else None
    if code in PERMISSION_CODES or (code is not None and 200<=code<=299) or http in (401,403):
        return problem(PERMISSION,"meta_"+str(code) if code is not None else "http_"+str(http))
    if code in TRANSIENT_CODES or http==429 or (type(http) is int and http>=500):
        return problem(COMMUNICATION,"meta_"+str(code) if code is not None else "http_"+str(http))
    if code==100 or http==400:
        return problem(UNSUPPORTED,"meta_"+str(code) if code is not None else "http_400")
    return problem(VALIDATION,"http_"+str(http) if type(http) is int else "unexpected_error")

def shape(doc,name):
    """Structure only (counts and key names), never values, IDs or URLs."""
    if not isinstance(doc,dict) or not isinstance(doc.get("data"),list):
        return "shape=not_a_data_list"
    rows=[r for r in doc["data"] if isinstance(r,dict) and r.get("name")==name]
    first=rows[0] if rows else {}
    values=first.get("values")
    paging=doc.get("paging")
    return ("shape=entries:%d period:%s total_value:%s values:%s paging_next:%s"%(
        len(rows),first.get("period") if first.get("period") in ("day","week","days_28","lifetime") else "other",
        isinstance(first.get("total_value"),dict),len(values) if isinstance(values,list) else "-",
        bool(isinstance(paging,dict) and paging.get("next"))))

def metric_entry(doc,name):
    """Return (entry, None) or (None, problem). One entry per metric name is required."""
    if not isinstance(doc,dict) or not isinstance(doc.get("data"),list):
        return None,problem(VALIDATION,"malformed_document")
    if not doc["data"]:
        return None,problem(NO_DATA,"empty_data")
    matches=[r for r in doc["data"] if isinstance(r,dict) and r.get("name")==name]
    if not matches:
        return None,problem(VALIDATION,"metric_not_in_response")
    if len(matches)>1:
        return None,problem(VALIDATION,"multiple_entries")
    return matches[0],None

def total_outcome(doc,name):
    """Aggregated scalar (Instagram total_value). Paging is irrelevant to a single
    aggregate; the entry is still required to be unique, daily and a counter."""
    r,bad=metric_entry(doc,name)
    if bad: return bad
    if r.get("period")!="day":
        return problem(VALIDATION,"period_mismatch")
    total=r.get("total_value")
    if not isinstance(total,dict):
        return problem(VALIDATION,"no_total_value")
    if total.get("value") is None:
        return problem(NO_DATA,"value_absent")
    v=counter(total["value"])
    return outcome(v) if v is not None else problem(VALIDATION,"value_not_counter")

def total_value(doc,name):
    o=total_outcome(doc,name)
    return o["value"] if o["status"]==OK else None

def fb_outcome(doc,name,since,until,now=None):
    """Select the latest *complete* daily bucket inside the requested window.

    The API returns one bucket per day, so multiple values are expected. Rejected
    instead of guessed: duplicate timestamps, invalid values/timestamps, buckets
    still open at capture time (end_time later than now), values outside the
    window, and a paged response whose newest bucket is not the window's last day
    (a later page could hold a newer complete bucket)."""
    r,bad=metric_entry(doc,name)
    if bad: return bad
    values=r.get("values")
    if r.get("period")!="day":
        return problem(VALIDATION,"period_mismatch")
    if not isinstance(values,list):
        return problem(VALIDATION,"no_values")
    if not values:
        return problem(NO_DATA,"no_values")
    buckets={}
    for item in values:
        if not isinstance(item,dict):
            return problem(VALIDATION,"malformed_value")
        try:
            end=timestamp(item["end_time"])
        except (KeyError,ValueError,TypeError,AttributeError,RuntimeError):
            return problem(VALIDATION,"invalid_end_time")
        if end in buckets:
            return problem(VALIDATION,"duplicate_end_time")
        if item.get("value") is None:
            buckets[end]=None   # bucket without a value is absence, never zero
            continue
        v=counter(item["value"])
        if v is None:
            return problem(VALIDATION,"value_not_counter")
        buckets[end]=v
    present={e:v for e,v in buckets.items() if v is not None}
    if not present:
        return problem(NO_DATA,"value_absent")
    complete={e:v for e,v in present.items() if now is None or e<=now}
    if not complete:
        return problem(NO_DATA,"only_open_bucket")
    inside={e:v for e,v in complete.items() if since<=e.astimezone(BRT).date().isoformat()<=until}
    if not inside:
        return problem(VALIDATION,"outside_window")
    end=max(inside)
    paging=doc.get("paging")
    if isinstance(paging,dict) and paging.get("next") and end.astimezone(BRT).date().isoformat()!=until:
        return problem(VALIDATION,"paging_incomplete")
    # Preserve native end time; do not equate it to the publication date.
    return outcome({"value":inside[end],"end_time":end.isoformat()})

def fb_window(doc,name,since,until,now=None):
    o=fb_outcome(doc,name,since,until,now)
    return o["value"] if o["status"]==OK else None

def flow_outcome(doc):
    r,bad=metric_entry(doc,FLOW_KEY)
    if bad: return bad
    total=r.get("total_value")
    if r.get("period")!="day":
        return problem(VALIDATION,"period_mismatch")
    breakdowns=total.get("breakdowns") if isinstance(total,dict) else None
    if not isinstance(breakdowns,list) or len(breakdowns)!=1:
        return problem(NO_DATA,"no_breakdown")
    b=breakdowns[0]
    if not isinstance(b,dict) or b.get("dimension_keys")!=["follow_type"] or not isinstance(b.get("results"),list):
        return problem(VALIDATION,"breakdown_shape")
    values={}
    for item in b["results"]:
        if not isinstance(item,dict):
            return problem(VALIDATION,"breakdown_shape")
        keys=item.get("dimension_values")
        if not isinstance(keys,list) or len(keys)!=1 or keys[0] not in ("FOLLOW","UNFOLLOW","FOLLOWER","NON_FOLLOWER","UNKNOWN"):
            return problem(VALIDATION,"unrecognized_label")
        label=keys[0]
        v=counter(item.get("value"))
        if label in values or v is None:
            return problem(VALIDATION,"breakdown_value")
        values[label]=v
    # Audience classifications (FOLLOWER/NON_FOLLOWER) are not proven events.
    if set(values)=={"FOLLOW","UNFOLLOW"}:
        return outcome({"follows":values["FOLLOW"],"unfollows":values["UNFOLLOW"]})
    return problem(UNSUPPORTED,"labels_not_events")

def ig_flow(doc):
    o=flow_outcome(doc)
    return o["value"] if o["status"]==OK else {}

def summarize(net,rec):
    """Completeness of one network record, derived from coverage."""
    expected=1+len(expected_metrics(net))
    observed=int("followers_count" in rec)+len(rec["insights"])
    if observed==expected:
        status="complete"
    elif rec["insights"]:
        status="partial"
    else:
        status="no_data_available"   # e.g. followers only: Insights were not collected
    return {"status":status,"expected":expected,"observed":observed}

def summarize_all(networks):
    nets={n:summarize(n,r) for n,r in networks.items()}
    if set(nets)==set(NETWORKS) and all(v["status"]=="complete" for v in nets.values()):
        status="complete"
    elif any(v["status"] in ("complete","partial") for v in nets.values()):
        status="partial"
    else:
        status="no_data_available"
    return {"status":status,"networks":nets}

def collect(session,version,base,page,token,now):
    used=0
    since=(now.astimezone(BRT).date()-dt.timedelta(days=1)).isoformat()
    until=now.astimezone(BRT).date().isoformat()
    obs={"date":until,"captured_at":now.isoformat(),"api_version":version,
         "requested_since":since,"requested_until":until,"networks":{}}
    def get(label,path,**params):
        """Return (document, None) or (None, problem). Logs label, status and reason only."""
        nonlocal used
        if used>=20:
            raise RuntimeError("request_budget")
        used+=1
        try:
            r=session.get(base+"/"+path,params=params,headers={"Authorization":"Bearer "+token},timeout=(5,15),allow_redirects=False)
            data=r.json()
        except Exception:
            print(label+": "+COMMUNICATION+" (transport_or_json_error)")
            return None,problem(COMMUNICATION,"transport_or_json")
        if not isinstance(data,dict):
            print(label+": "+VALIDATION+" (response_not_object)")
            return None,problem(VALIDATION,"response_not_object")
        if r.status_code!=200 or "error" in data:
            bad=classify_error(r.status_code,data)
            print(label+": "+bad["status"]+" ("+bad["reason"]+")")
            return None,bad
        return data,None
    def run(label,metric,doc,bad,parse,coverage):
        """Judge one response and record its coverage; log structure only."""
        res=bad or parse(doc)
        if res["status"]!=OK and not bad:
            print(label+": "+res["status"]+" ("+res["reason"]+") "+shape(doc,metric))
        coverage[metric]={"status":res["status"]} if res["status"]==OK else {"status":res["status"],"reason":res["reason"]}
        return res["value"] if res["status"]==OK else None
    def followers(doc,bad,coverage):
        def parse(d):
            raw=d.get("followers_count")
            v=counter(raw)
            if v is not None: return outcome(v)
            return problem(NO_DATA,"followers_absent") if raw is None else problem(VALIDATION,"followers_not_counter")
        return run("followers","followers_count",doc,bad,parse,coverage)
    doc,bad=get("facebook.account",page,fields="followers_count,instagram_business_account")
    account=doc or {}
    fb={"insights":{}}
    cov={}
    v=followers(account,bad,cov)
    if v is not None: fb["followers_count"]=v
    for m in FB_METRICS:
        d,bad=get("facebook."+m,page+"/insights",metric=m,period="day",since=since,until=until)
        v=run("facebook."+m,m,d,bad,lambda x,m=m:fb_outcome(x,m,since,until,now),cov)
        if v is not None: fb["insights"][m]=v
    fb["coverage"]=cov
    if "followers_count" in fb or fb["insights"]: obs["networks"]["facebook"]=fb
    ig=account.get("instagram_business_account")
    ig=ig.get("id") if isinstance(ig,dict) else None
    if isinstance(ig,str) and ID.fullmatch(ig):
        profile,bad=get("instagram.account",ig,fields="followers_count")
        ins={"insights":{}}
        cov={}
        v=followers(profile or {},bad,cov)
        if v is not None: ins["followers_count"]=v
        for m in IG_METRICS:
            d,bad=get("instagram."+m,ig+"/insights",metric=m,period="day",metric_type="total_value",since=since,until=until)
            v=run("instagram."+m,m,d,bad,lambda x,m=m:total_outcome(x,m),cov)
            if v is not None: ins["insights"][m]={"value":v}
        d,bad=get("instagram."+FLOW_KEY,ig+"/insights",metric=FLOW_KEY,period="day",metric_type="total_value",breakdown="follow_type",since=since,until=until)
        flow=run("instagram."+FLOW_KEY,FLOW_KEY,d,bad,flow_outcome,cov)
        if flow: ins["flows"]=flow
        ins["coverage"]=cov
        if "followers_count" in ins or ins["insights"] or ins.get("flows"): obs["networks"]["instagram"]=ins
    obs["collection"]=summarize_all(obs["networks"])
    print("account observation: requests="+str(used))
    for net in NETWORKS:
        r=obs["networks"].get(net,{})
        s=obs["collection"]["networks"].get(net,{"status":"no_data_available","observed":0,"expected":1+len(expected_metrics(net))})
        print(net+": followers_count="+("observed" if "followers_count" in r else "unavailable")+"; insights="+str(len(r.get("insights",{})))+"/"+str(len(expected_metrics(net)))+"; flows="+str(bool(r.get("flows")))+"; status="+s["status"])
    print("account collection: "+obs["collection"]["status"])
    if obs["collection"]["status"]!="complete":
        print("::warning::account collection is "+obs["collection"]["status"]+"; see per-metric lines above")
    return obs

def validate_coverage(net,r):
    cov=r["coverage"]
    names={"followers_count",FLOW_KEY}|set(expected_metrics(net)) if net=="instagram" else {"followers_count"}|set(expected_metrics(net))
    require(isinstance(cov,dict) and set(cov)<=names,"coverage_scope")
    for key,c in cov.items():
        require(isinstance(c,dict) and c.get("status") in STATUSES and set(c)<=({"status"} if c.get("status")==OK else {"status","reason"}),"coverage_entry")
        if c["status"]!=OK:
            require(isinstance(c.get("reason"),str) and REASON.fullmatch(c["reason"]),"coverage_reason")
        # "ok" must coincide with a stored value; a problem never coexists with one.
        stored=("followers_count" in r) if key=="followers_count" else (bool(r.get("flows")) if key==FLOW_KEY else key in r["insights"])
        require(stored==(c["status"]==OK),"coverage_consistency")
    for key in ["followers_count",*expected_metrics(net)]:
        stored=("followers_count" in r) if key=="followers_count" else key in r["insights"]
        require(key in cov or not stored,"coverage_missing")

def validate(doc):
    require(set(doc)=={"schema_version","source","observations"} and doc["schema_version"]==1 and doc["source"]=="Meta Graph API" and isinstance(doc["observations"],list),"account_document")
    last=""
    for o in doc["observations"]:
        # "collection" and per-network "coverage" are optional: observations
        # written before completeness tracking stay valid and are never rewritten.
        require(set(o)-{"collection"}=={"date","captured_at","api_version","requested_since","requested_until","networks"},"observation_keys")
        day=o["date"]
        require(dt.date.fromisoformat(day).isoformat()==day and day>last and timestamp(o["captured_at"]).astimezone(BRT).date().isoformat()==day and valid_version(o["api_version"]),"observation_date")
        require(o["requested_until"]==day and o["requested_since"]==(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat(),"observation_window")
        last=day
        require(isinstance(o["networks"],dict) and bool(o["networks"]) and set(o["networks"])<=set(NETWORKS),"network_scope")
        for net,r in o["networks"].items():
            require(isinstance(r,dict) and "insights" in r and set(r)<=({"insights","followers_count","coverage"}|({"flows"} if net=="instagram" else set())),"network_keys")
            require("followers_count" not in r or counter(r["followers_count"]) is not None,"followers_counter")
            ins=r["insights"]
            require(isinstance(ins,dict) and set(ins)<=set(expected_metrics(net)),"metric_scope")
            for m,v in ins.items():
                require(isinstance(v,dict) and set(v)==({"value","end_time"} if net=="facebook" else {"value"}) and counter(v["value"]) is not None,"metric_counter")
                if net=="facebook":
                    end=timestamp(v["end_time"])
                    require(end.astimezone(BRT).date().isoformat() in (o["requested_since"],day) and end<=timestamp(o["captured_at"]),"native_end_time")
            if "flows" in r:
                require(set(r["flows"])=={"follows","unfollows"} and all(counter(v) is not None for v in r["flows"].values()),"flow_counter")
            require("followers_count" in r or bool(ins) or bool(r.get("flows")),"empty_network")
            if "coverage" in r:
                validate_coverage(net,r)
        if "collection" in o:
            require(all("coverage" in r for r in o["networks"].values()) and o["collection"]==summarize_all(o["networks"]),"collection_summary")
    return doc

def merge(before,obs):
    validate(before)
    if not obs["networks"] or (before["observations"] and obs["date"]<=before["observations"][-1]["date"]): return before
    return validate({**before,"observations":[*before["observations"],obs]})

def publish(repo,work):
    before=validate(decode((repo/TARGET).read_bytes()))
    after=validate(decode((work/"candidate.json").read_bytes()))
    require(after["observations"][:len(before["observations"])]==before["observations"] and len(after["observations"])<=len(before["observations"])+1,"account_history_changed")
    if after==before:
        print("account: no new observation; nothing published")
        return
    require(after["observations"][-1]["date"]==dt.datetime.now(BRT).date().isoformat(),"current_observation")
    require(not text_git(repo,"status","--porcelain"),"clean_main")
    auth=auth_environment(os.environ)
    head=text_git(repo,"rev-parse","HEAD")
    git(repo,"fetch","--no-tags","origin","refs/heads/main",env=auth)
    remote=text_git(repo,"rev-parse","FETCH_HEAD")
    git(repo,"merge-base","--is-ancestor",head,remote)
    protected=(TARGET,"scripts/account_observations.py","scripts/account_metric_quality.py","scripts/meta_graph_config.py","scripts/posts_workflow_guard.py",".github/workflows/update-account-observations.yml")
    require(not text_git(repo,"log","--format=%H",head+".."+remote,"--",*protected),"remote_account_changed")
    raw=canonical(after)+b"\n"
    with tempfile.TemporaryDirectory(dir=work) as indexdir:
        env={**auth,"GIT_INDEX_FILE":str(Path(indexdir)/"index"),
            "GIT_AUTHOR_NAME":"github-actions[bot]","GIT_COMMITTER_NAME":"github-actions[bot]",
            "GIT_AUTHOR_EMAIL":"41898282+github-actions[bot]@users.noreply.github.com",
            "GIT_COMMITTER_EMAIL":"41898282+github-actions[bot]@users.noreply.github.com"}
        git(repo,"read-tree",remote,env=env)
        blob=text_git(repo,"hash-object","-w","--stdin",input=raw,env=env)
        git(repo,"update-index","--add","--cacheinfo","100644",blob,TARGET,env=env)
        require(text_git(repo,"diff","--cached","--name-only",remote,env=env).splitlines()==[TARGET],"commit_scope")
        tree=text_git(repo,"write-tree",env=env)
        commit=text_git(repo,"commit-tree",tree,"-p",remote,"-m","chore: account observation",env=env)
        git(repo,"push","origin",commit+":refs/heads/main",env=env)
    print("account: published only dados/contas.json")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["collect","publish"])
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--repo",type=Path,default=Path.cwd())
    args=p.parse_args()
    try:
        require(not args.work.resolve().is_relative_to(args.repo.resolve()),"isolated_work")
        if args.mode=="collect":
            import requests
            version,base=graph_config()
            page=os.environ.get("FB_PAGE_ID") or "447748898661292"
            token=os.environ.get("FB_PAGE_ACCESS_TOKEN","")
            require(ID.fullmatch(page) and token,"account_credentials")
            before=validate(decode((args.repo/TARGET).read_bytes()))
            with requests.Session() as session:
                obs=collect(session,version,base,page,token,dt.datetime.now(BRT))
            require(bool(obs["networks"]),"account_no_observations")
            args.work.mkdir(parents=True,exist_ok=False)
            (args.work/"candidate.json").write_bytes(canonical(merge(before,obs)))
        else:
            publish(args.repo,args.work)
    except Exception as e:
        print("account observations failed: "+type(e).__name__)
        raise SystemExit(1) from None
if __name__=="__main__":
    main()
