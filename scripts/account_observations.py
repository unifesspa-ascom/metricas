#!/usr/bin/env python3
"""Bounded account snapshots, preserving legacy data. Never log API payloads."""
import argparse
import datetime as dt
import os
from pathlib import Path
import re
import tempfile
from account_metric_quality import counter
from account_schema import (ACCOUNT_UNAVAILABLE, BRT, COMMUNICATION, FB_METRICS, FLOW_KEY, IG_METRICS, INSTAGRAM_BASIS, NETWORKS, NETWORK_KEY,
                            NO_DATA, NOT_EXECUTED, OK, PERMISSION, REQUEST_ERROR, UNSUPPORTED, VALIDATION, expected_metrics, summarize_all, timestamp, validate)
from meta_graph_config import graph_config
from posts_workflow_guard import auth_environment, canonical, decode, git, text_git, require

TARGET="dados/contas.json"
ID=re.compile(r"[0-9]+\Z")

PERMISSION_CODES={10,102,190}
TRANSIENT_CODES={1,2,4,17,32,341,613,80001,80002,80004,80006}
INVALID_METRIC_MESSAGE=re.compile(r"valid insights metric",re.I)
STATUS_ORDER=(PERMISSION,COMMUNICATION,ACCOUNT_UNAVAILABLE,REQUEST_ERROR,VALIDATION,UNSUPPORTED,NO_DATA,NOT_EXECUTED)

def outcome(value=None,status=OK,reason=None,**extra):
    return {"value":value,"status":status,"reason":reason,**extra}

def problem(status,reason,**extra):
    return outcome(None,status,reason,**extra)

def classify_error(http,data):
    """Map an HTTP/Meta error to a status using numeric codes only.

    Documented families: 190/102 (token/session), 10 and 200-299 (permissions),
    1/2/4/17/32/341/613/800xx (transient or rate limits). Code 100 and HTTP 400 mean a
    rejected request and are NOT attributed to an unsupported metric unless the
    message names an invalid insights metric. The message is only matched, never stored."""
    err=data.get("error") if isinstance(data,dict) else None
    err=err if isinstance(err,dict) else {}
    code=err.get("code") if type(err.get("code")) is int else None
    sub=err.get("error_subcode") if type(err.get("error_subcode")) is int and 0<=err["error_subcode"]<10**9 else None
    tag=("meta_"+str(code) if code is not None else "http_"+str(http))+("_sub_"+str(sub) if sub is not None else "")
    if code in PERMISSION_CODES or (code is not None and 200<=code<=299) or http in (401,403):
        return problem(PERMISSION,tag)
    if code in TRANSIENT_CODES or http==429 or (type(http) is int and http>=500):
        return problem(COMMUNICATION,tag)
    message=err.get("message")
    if code==100 and isinstance(message,str) and INVALID_METRIC_MESSAGE.search(message):
        return problem(UNSUPPORTED,"invalid_metric_"+tag)
    return problem(REQUEST_ERROR,tag)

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
    aggregate; the entry is still required to be unique, daily and a counter.
    The response carries no window, so the period it covers is not verifiable here."""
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
    """Daily series: only the bucket of the REQUESTED period is a current value.

    The requested period is the bucket that ends on the civil date `until` (BRT) and is
    already closed at capture time (end_time <= now). Earlier buckets are never presented as
    current: they are returned as `last_valid` (value, end_time, lag in days) of a
    no_data_available outcome. Rejected: duplicate timestamps, invalid timestamps or
    values, buckets outside the window, and a paged response whose newest bucket is not
    the window's last day (a later page could hold the requested bucket)."""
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
    day=lambda e:e.astimezone(BRT).date().isoformat()
    closed={e:v for e,v in buckets.items() if (now is None or e<=now) and since<=day(e)<=until}
    if not closed:
        outside=[e for e in buckets if now is None or e<=now]
        return problem(NO_DATA,"only_open_bucket") if not outside else problem(VALIDATION,"outside_window")
    paging=doc.get("paging")
    newest=max(closed)
    if isinstance(paging,dict) and paging.get("next") and day(newest)!=until:
        return problem(VALIDATION,"paging_incomplete")
    def lagged(reason):
        valid={e:v for e,v in closed.items() if v is not None and day(e)!=until}
        if not valid: return problem(NO_DATA,reason)
        e=max(valid)
        lag=(dt.date.fromisoformat(until)-dt.date.fromisoformat(day(e))).days
        return problem(NO_DATA,reason,last_valid={"value":valid[e],"end_time":e.isoformat(),"lag_days":lag})
    if day(newest)!=until:
        return lagged("requested_period_missing")    # the period asked for was not returned
    if closed[newest] is None:
        return lagged("latest_bucket_null")          # an older value must not stand in for it
    # Preserve native end time; do not equate it to the publication date.
    return outcome({"value":closed[newest],"end_time":newest.isoformat()})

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

def ig_window(now):
    """One completed civil day (BRT) as Unix timestamps. Meta documents since/until as an
    inclusive range of timestamps, so the day is closed explicitly instead of passing two
    dates that could span two days with the current one still open."""
    day=now.astimezone(BRT).date()-dt.timedelta(days=1)
    start=dt.datetime.combine(day,dt.time(0,0),tzinfo=BRT)
    end=start+dt.timedelta(days=1)-dt.timedelta(seconds=1)
    return start,end

def diagnose(coverage):
    """Network-level reason when no value at all was obtained."""
    states={c["status"] for k,c in coverage.items() if k!=FLOW_KEY}
    if len(states)==1:
        return {"status":next(iter(states)),"reason":"all_items"}
    return {"status":next(s for s in STATUS_ORDER if s in states),"reason":"mixed_items"}

def has_value(networks):
    return any("followers_count" in r or r["insights"] or r.get("flows") for r in networks.values())

def collect(session,version,base,page,token,now):
    used=0
    since=(now.astimezone(BRT).date()-dt.timedelta(days=1)).isoformat()
    until=now.astimezone(BRT).date().isoformat()
    ig_start,ig_end=ig_window(now)
    obs={"date":until,"captured_at":now.isoformat(),"api_version":version,
         "requested_since":since,"requested_until":until,"networks":{},
         "reference":{"facebook":"native_end_time","instagram":INSTAGRAM_BASIS,
                      "instagram_window":{"since":ig_start.isoformat(),"until":ig_end.isoformat()}}}
    def get(label,path,**params):
        """Return (document, None) or (None, problem). Logs label, status and reason only."""
        nonlocal used
        if used>=20:
            print(label+": "+NOT_EXECUTED+" (request_budget)")
            return None,problem(NOT_EXECUTED,"request_budget")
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
    def record(coverage,key,res):
        entry={"status":res["status"]}
        if res["status"]!=OK:
            entry["reason"]=res["reason"]
            if res.get("last_valid"): entry["last_valid"]=res["last_valid"]
        coverage[key]=entry
        return res["value"] if res["status"]==OK else None
    def run(label,metric,doc,bad,parse,coverage):
        """Judge one response and record its coverage; log structure only."""
        res=bad or parse(doc)
        if res["status"]!=OK and not bad:
            print(label+": "+res["status"]+" ("+res["reason"]+") "+shape(doc,metric))
        return record(coverage,metric,res)
    def followers(doc,bad,coverage):
        def parse(d):
            raw=d.get("followers_count")
            v=counter(raw)
            if v is not None: return outcome(v)
            return problem(NO_DATA,"followers_absent") if raw is None else problem(VALIDATION,"followers_not_counter")
        return run("followers","followers_count",doc,bad,parse,coverage)
    def finish(net,rec,cov):
        if not has_value({net:rec}): cov[NETWORK_KEY]=diagnose(cov)
        rec["coverage"]=cov
        obs["networks"][net]=rec
    account,bad_account=get("facebook.account",page,fields="followers_count,instagram_business_account")
    fb,cov={"insights":{}},{}
    v=followers(account or {},bad_account,cov)
    if v is not None: fb["followers_count"]=v
    for m in FB_METRICS:
        d,bad=get("facebook."+m,page+"/insights",metric=m,period="day",since=since,until=until)
        v=run("facebook."+m,m,d,bad,lambda x,m=m:fb_outcome(x,m,since,until,now),cov)
        if v is not None: fb["insights"][m]=v
    finish("facebook",fb,cov)
    ig_id=(account or {}).get("instagram_business_account")
    ig_id=ig_id.get("id") if isinstance(ig_id,dict) else None
    ins,cov={"insights":{}},{}
    if bad_account is not None or not (isinstance(ig_id,str) and ID.fullmatch(ig_id)):
        # Distinguish a lookup that failed from an account that is not linked.
        lookup=bad_account is not None
        reason="account_lookup_failed" if lookup else "account_id_unavailable"
        for key in ("followers_count",*IG_METRICS,FLOW_KEY):
            cov[key]={"status":NOT_EXECUTED,"reason":reason}
        cov[NETWORK_KEY]={"status":bad_account["status"] if lookup else ACCOUNT_UNAVAILABLE,"reason":reason if lookup else "no_instagram_account"}
        print("instagram: "+cov[NETWORK_KEY]["status"]+" ("+cov[NETWORK_KEY]["reason"]+")")
        ins["coverage"]=cov
        obs["networks"]["instagram"]=ins
    else:
        profile,bad=get("instagram.account",ig_id,fields="followers_count")
        v=followers(profile or {},bad,cov)
        if v is not None: ins["followers_count"]=v
        window=dict(since=int(ig_start.timestamp()),until=int(ig_end.timestamp()))
        for m in IG_METRICS:
            d,bad=get("instagram."+m,ig_id+"/insights",metric=m,period="day",metric_type="total_value",**window)
            v=run("instagram."+m,m,d,bad,lambda x,m=m:total_outcome(x,m),cov)
            if v is not None: ins["insights"][m]={"value":v}
        d,bad=get("instagram."+FLOW_KEY,ig_id+"/insights",metric=FLOW_KEY,period="day",metric_type="total_value",breakdown="follow_type",**window)
        flow=run("instagram."+FLOW_KEY,FLOW_KEY,d,bad,flow_outcome,cov)
        if flow: ins["flows"]=flow
        finish("instagram",ins,cov)
    obs["collection"]=summarize_all(obs["networks"])
    print("account observation: requests="+str(used))
    for net in NETWORKS:
        r=obs["networks"][net]
        s=obs["collection"]["networks"][net]
        d=r["coverage"].get(NETWORK_KEY)
        print(net+": followers_count="+("observed" if "followers_count" in r else "unavailable")+"; insights="+str(len(r["insights"]))+"/"+str(len(expected_metrics(net)))+"; flows="+str(bool(r.get("flows")))+"; status="+s["status"]+("; diagnosis="+d["status"]+"/"+d["reason"] if d else ""))
    print("account collection: "+obs["collection"]["status"])
    if obs["collection"]["status"]!="complete":
        print("::warning::account collection is "+obs["collection"]["status"]+"; see per-metric lines above")
    return obs

def merge(before,obs):
    validate(before)
    if not has_value(obs["networks"]) or (before["observations"] and obs["date"]<=before["observations"][-1]["date"]): return before
    return validate({**before,"observations":[*before["observations"],obs]})

def already_observed(before,now):
    """One observation per day: a second run on the same day must not spend requests."""
    obs=before["observations"]
    return bool(obs) and obs[-1]["date"]==now.astimezone(BRT).date().isoformat()

MAX_CANDIDATE_BYTES=2097152   # teto absoluto (~3 anos de observacoes completas; ver docs)
MAX_GROWTH_BYTES=16384        # uma observacao nova nunca deve acrescentar mais que isso ao arquivo atual
WARN_BYTES=MAX_CANDIDATE_BYTES//2
SENSITIVE=(re.compile(r"access_token|authorization|bearer\s|secret|password|https?://|\bEAA[A-Za-z0-9]{8,}",re.I),)
def strings(value):
    if isinstance(value,str):
        yield value
    elif isinstance(value,dict):
        for k,v in value.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(value,list):
        for v in value:
            yield from strings(v)

def agora(): return dt.datetime.now(BRT)

def inspect(work,secret="",base_bytes=None):
    """Valida o artefato intermediario: so candidate.json, tamanho limitado, esquema valido, sem credenciais nem URLs."""
    require(work.is_dir() and not work.is_symlink(),"inspect_dir")
    entries=sorted(p.name for p in work.iterdir())
    require(entries==["candidate.json"],"inspect_files")
    path=work/"candidate.json"
    require(path.is_file() and not path.is_symlink(),"inspect_file")
    raw=path.read_bytes()
    require(0<len(raw)<=MAX_CANDIDATE_BYTES,"inspect_size")
    require(base_bytes is None or len(raw)<=base_bytes+MAX_GROWTH_BYTES,"inspect_growth")
    if len(raw)>=WARN_BYTES: print("account: AVISO candidate.json com %d bytes (>=50%% do teto de %d); planejar arquivamento por ano"%(len(raw),MAX_CANDIDATE_BYTES))
    require(not (len(secret)>=8 and secret.encode() in raw),"inspect_secret")
    doc=validate(decode(raw))
    for text in strings(doc):
        require(len(text)<=240 and not any(r.search(text) for r in SENSITIVE),"inspect_content")
    return doc

def publish(repo,work):
    if not (work/"candidate.json").exists():
        print("account: no candidate (collection skipped); nothing published")
        return
    before=validate(decode((repo/TARGET).read_bytes()))
    after=validate(decode((work/"candidate.json").read_bytes()))
    require(after["observations"][:len(before["observations"])]==before["observations"] and len(after["observations"])<=len(before["observations"])+1,"account_history_changed")
    if after==before:
        print("account: no new observation; nothing published")
        return
    require(after["observations"][-1]["date"]==agora().date().isoformat(),"current_observation")
    require(not text_git(repo,"status","--porcelain"),"clean_main")
    auth=auth_environment(os.environ)
    head=text_git(repo,"rev-parse","HEAD")
    git(repo,"fetch","--no-tags","origin","refs/heads/main",env=auth)
    remote=text_git(repo,"rev-parse","FETCH_HEAD")
    git(repo,"merge-base","--is-ancestor",head,remote)
    protected=(TARGET,"scripts/account_observations.py","scripts/account_schema.py","scripts/account_metric_quality.py","scripts/meta_graph_config.py","scripts/posts_workflow_guard.py",".github/workflows/update-account-observations.yml")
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
    p.add_argument("mode",choices=["collect","inspect","publish"])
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
            now=dt.datetime.now(BRT)
            if already_observed(before,now):
                print("account: today already has an observation; no requests made")
                return
            with requests.Session() as session:
                obs=collect(session,version,base,page,token,now)
            require(has_value(obs["networks"]),"account_no_observations")
            args.work.mkdir(parents=True,exist_ok=False)
            (args.work/"candidate.json").write_bytes(canonical(merge(before,obs)))
        elif args.mode=="inspect":
            doc=inspect(args.work,os.environ.get("FB_PAGE_ACCESS_TOKEN",""),(args.repo/TARGET).stat().st_size)
            print("account: candidate valid (%d observations)"%len(doc["observations"]))
        else:
            if (args.work/"candidate.json").exists():
                inspect(args.work,os.environ.get("FB_PAGE_ACCESS_TOKEN",""),(args.repo/TARGET).stat().st_size)
            publish(args.repo,args.work)
    except Exception as e:
        print("account observations failed: "+type(e).__name__)
        raise SystemExit(1) from None
if __name__=="__main__":
    main()
