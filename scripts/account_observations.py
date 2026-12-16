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

def metric_entry(doc,name):
    if not isinstance(doc,dict) or not isinstance(doc.get("data"),list):
        return None
    matches=[r for r in doc["data"] if isinstance(r,dict) and r.get("name")==name]
    return matches[0] if len(matches)==1 and not doc.get("paging",{}).get("next") else None

def total_value(doc,name):
    r=metric_entry(doc,name)
    total=r.get("total_value") if r else None
    return counter(total.get("value")) if r and r.get("period")=="day" and isinstance(total,dict) else None

def fb_window(doc,name,since,until):
    r=metric_entry(doc,name)
    values=r.get("values") if r else None
    if not r or r.get("period")!="day" or not isinstance(values,list) or len(values)!=1 or not isinstance(values[0],dict):
        return None
    item=values[0]
    v=counter(item.get("value"))
    try:
        end=timestamp(item["end_time"])
    except (KeyError,ValueError,TypeError,AttributeError,RuntimeError):
        return None
    # Preserve native end time; do not equate it to the publication date.
    if v is None or end.astimezone(BRT).date().isoformat() not in (since,until):
        return None
    return {"value":v,"end_time":end.isoformat()}

def ig_flow(doc):
    r=metric_entry(doc,"follows_and_unfollows")
    total=r.get("total_value") if r else None
    if r and r.get("period")!="day":
        return {}
    breakdowns=total.get("breakdowns") if isinstance(total,dict) else None
    if not isinstance(breakdowns,list) or len(breakdowns)!=1:
        return {}
    b=breakdowns[0]
    if not isinstance(b,dict) or b.get("dimension_keys")!=["follow_type"] or not isinstance(b.get("results"),list):
        return {}
    values={}
    for item in b["results"]:
        if not isinstance(item,dict):
            return {}
        keys=item.get("dimension_values")
        if not isinstance(keys,list) or len(keys)!=1 or keys[0] not in ("FOLLOW","UNFOLLOW","FOLLOWER","NON_FOLLOWER","UNKNOWN"):
            print("instagram follows_and_unfollows: unrecognized breakdown label")
            return {}
        label=keys[0]
        v=counter(item.get("value"))
        if label in values or v is None:
            return {}
        values[label]=v
    print("instagram follows_and_unfollows: labels="+",".join(sorted(values)))
    # Audience classifications are not proven events.
    return {"follows":values["FOLLOW"],"unfollows":values["UNFOLLOW"]} if set(values)=={"FOLLOW","UNFOLLOW"} else {}

def collect(session,version,base,page,token,now):
    used=0
    since=(now.astimezone(BRT).date()-dt.timedelta(days=1)).isoformat()
    until=now.astimezone(BRT).date().isoformat()
    obs={"date":until,"captured_at":now.isoformat(),"api_version":version,
         "requested_since":since,"requested_until":until,"networks":{}}
    def get(label,path,**params):
        nonlocal used
        if used>=20:
            raise RuntimeError("request_budget")
        used+=1
        try:
            r=session.get(base+"/"+path,params=params,headers={"Authorization":"Bearer "+token},timeout=(5,15),allow_redirects=False)
            data=r.json()
            if r.status_code!=200 or not isinstance(data,dict) or "error" in data:
                print(label+": unavailable")
                return None
            return data
        except Exception:
            print(label+": transport_or_json_error")
            return None
    account=get("facebook.account",page,fields="followers_count,instagram_business_account") or {}
    fb={"insights":{}}
    v=counter(account.get("followers_count"))
    if v is not None: fb["followers_count"]=v
    for m in FB_METRICS:
        row=fb_window(get("facebook."+m,page+"/insights",metric=m,period="day",since=since,until=until),m,since,until)
        if row is not None: fb["insights"][m]=row
    if "followers_count" in fb or fb["insights"]: obs["networks"]["facebook"]=fb
    ig=account.get("instagram_business_account")
    ig=ig.get("id") if isinstance(ig,dict) else None
    if isinstance(ig,str) and ID.fullmatch(ig):
        profile=get("instagram.account",ig,fields="followers_count") or {}
        ins={"insights":{}}
        v=counter(profile.get("followers_count"))
        if v is not None: ins["followers_count"]=v
        for m in IG_METRICS:
            v=total_value(get("instagram."+m,ig+"/insights",metric=m,period="day",metric_type="total_value",since=since,until=until),m)
            if v is not None: ins["insights"][m]={"value":v}
        flow=ig_flow(get("instagram.follows_and_unfollows",ig+"/insights",metric="follows_and_unfollows",period="day",metric_type="total_value",breakdown="follow_type",since=since,until=until))
        if flow: ins["flows"]=flow
        if "followers_count" in ins or ins["insights"] or flow: obs["networks"]["instagram"]=ins
    print("account observation: requests="+str(used))
    for net in NETWORKS:
        r=obs["networks"].get(net,{})
        print(net+": followers_count="+("observed" if "followers_count" in r else "unavailable")+"; insights="+str(len(r.get("insights",{})))+"; flows="+str(bool(r.get("flows"))))
    return obs

def validate(doc):
    require(set(doc)=={"schema_version","source","observations"} and doc["schema_version"]==1 and doc["source"]=="Meta Graph API" and isinstance(doc["observations"],list),"account_document")
    last=""
    for o in doc["observations"]:
        require(set(o)=={"date","captured_at","api_version","requested_since","requested_until","networks"},"observation_keys")
        day=o["date"]
        require(dt.date.fromisoformat(day).isoformat()==day and day>last and timestamp(o["captured_at"]).astimezone(BRT).date().isoformat()==day and valid_version(o["api_version"]),"observation_date")
        require(o["requested_until"]==day and o["requested_since"]==(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat(),"observation_window")
        last=day
        require(isinstance(o["networks"],dict) and bool(o["networks"]) and set(o["networks"])<=set(NETWORKS),"network_scope")
        for net,r in o["networks"].items():
            require(isinstance(r,dict) and "insights" in r and set(r)<=({"insights","followers_count"}|({"flows"} if net=="instagram" else set())),"network_keys")
            require("followers_count" not in r or counter(r["followers_count"]) is not None,"followers_counter")
            ins=r["insights"]
            require(isinstance(ins,dict) and set(ins)<=set(FB_METRICS if net=="facebook" else IG_METRICS),"metric_scope")
            for m,v in ins.items():
                require(isinstance(v,dict) and set(v)==({"value","end_time"} if net=="facebook" else {"value"}) and counter(v["value"]) is not None,"metric_counter")
                if net=="facebook":
                    require(timestamp(v["end_time"]).astimezone(BRT).date().isoformat() in (o["requested_since"],day),"native_end_time")
            if "flows" in r:
                require(set(r["flows"])=={"follows","unfollows"} and all(counter(v) is not None for v in r["flows"].values()),"flow_counter")
            require("followers_count" in r or bool(ins) or bool(r.get("flows")),"empty_network")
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
