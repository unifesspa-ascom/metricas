"""Schema and validation of dados/contas.json (account observations).

Shared by the collector and its tests. Fields added after schema_version 1 are
OPTIONAL and strictly validated: observations written before them stay valid,
and a collector that does not emit them (for example after a rollback of the
collector) keeps working on a history that already contains them. Reasons are
short fixed codes, never payload text, identifiers, URLs, tokens or headers."""
import datetime as dt
import re
from zoneinfo import ZoneInfo
from account_metric_quality import counter
from meta_graph_config import valid_version
from posts_workflow_guard import require

NETWORKS=("facebook","instagram")
FB_METRICS=("page_daily_follows_unique","page_daily_unfollows_unique","page_media_view","page_total_media_view_unique","page_post_engagements","page_views_total")
IG_METRICS=("reach","views","accounts_engaged","profile_links_taps","total_interactions")
BRT=ZoneInfo("America/Sao_Paulo")

OK="ok"
NO_DATA="no_data_available"            # the API answered without a value for the requested period
UNSUPPORTED="unsupported_metric"       # evidence that the metric itself is not offered
PERMISSION="insufficient_permission"
REQUEST_ERROR="request_error"          # rejected request (e.g. code 100) without proof of the cause
VALIDATION="validation_error"          # answered, but failed the integrity checks
COMMUNICATION="communication_failure"
ACCOUNT_UNAVAILABLE="account_unavailable"
NOT_EXECUTED="not_executed"
PROBLEMS=(NO_DATA,UNSUPPORTED,PERMISSION,REQUEST_ERROR,VALIDATION,COMMUNICATION,ACCOUNT_UNAVAILABLE,NOT_EXECUTED)
STATUSES=(OK,)+PROBLEMS
FLOW_KEY="follows_and_unfollows"       # provisional definition: not part of the completeness count
NETWORK_KEY="network"                  # network-level diagnosis, only when no value was obtained
REASON=re.compile(r"[a-z0-9_]{1,40}\Z")
INSTAGRAM_BASIS="requested_window_unconfirmed"

def timestamp(value):
    result=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    require(result.tzinfo is not None,"timestamp_timezone")
    return result

def brt_date(value):
    return timestamp(value).astimezone(BRT).date().isoformat()

def expected_metrics(net):
    return FB_METRICS if net=="facebook" else IG_METRICS

def stored(net,rec,key):
    if key=="followers_count": return "followers_count" in rec
    if key==FLOW_KEY: return bool(rec.get("flows"))
    return key in rec["insights"]

def summarize(net,rec):
    """Completeness of one network record, derived from the stored values."""
    expected=1+len(expected_metrics(net))
    observed=int("followers_count" in rec)+len(rec["insights"])
    if observed==expected: status="complete"
    elif rec["insights"]: status="partial"
    else: status="no_data_available"      # e.g. followers only: Insights were not collected
    return {"status":status,"expected":expected,"observed":observed}

def summarize_all(networks):
    nets={n:summarize(n,r) for n,r in networks.items()}
    if set(nets)==set(NETWORKS) and all(v["status"]=="complete" for v in nets.values()): status="complete"
    elif any(v["status"] in ("complete","partial") for v in nets.values()): status="partial"
    else: status="no_data_available"
    return {"status":status,"networks":nets}

def _last_valid(net,entry,obs):
    lv=entry["last_valid"]
    require(net=="facebook" and isinstance(lv,dict) and set(lv)=={"value","end_time","lag_days"},"last_valid_shape")
    end=timestamp(lv["end_time"])
    require(counter(lv["value"]) is not None and end<=timestamp(obs["captured_at"]),"last_valid_value")
    lag=(dt.date.fromisoformat(obs["requested_until"])-end.astimezone(BRT).date()).days
    require(type(lv["lag_days"]) is int and lv["lag_days"]==lag>=1,"last_valid_lag")

def validate_coverage(net,rec,obs):
    cov=rec["coverage"]
    names={"followers_count",NETWORK_KEY,*expected_metrics(net)}|({FLOW_KEY} if net=="instagram" else set())
    require(isinstance(cov,dict) and set(cov)<=names,"coverage_scope")
    for key,c in cov.items():
        require(isinstance(c,dict) and c.get("status") in STATUSES,"coverage_entry")
        if c["status"]==OK:
            require(set(c)=={"status"} and key!=NETWORK_KEY,"coverage_entry")
        else:
            require(set(c)<={"status","reason","last_valid"} and isinstance(c.get("reason"),str) and REASON.fullmatch(c["reason"]),"coverage_reason")
            if "last_valid" in c: _last_valid(net,c,obs)
        if key!=NETWORK_KEY:
            # "ok" coincides with a stored value; a problem never coexists with one.
            require(stored(net,rec,key)==(c["status"]==OK),"coverage_consistency")
    for key in ("followers_count",*expected_metrics(net)):
        # Every expected item is either stored or explained: no silent absence.
        require(key in cov,"coverage_missing")
    has_value="followers_count" in rec or bool(rec["insights"]) or bool(rec.get("flows"))
    require((NETWORK_KEY in cov)==(not has_value),"network_diagnosis")

def validate_reference(ref,obs):
    require(isinstance(ref,dict) and set(ref)=={"facebook","instagram","instagram_window"} and ref["facebook"]=="native_end_time" and ref["instagram"]==INSTAGRAM_BASIS,"reference_shape")
    w=ref["instagram_window"]
    require(isinstance(w,dict) and set(w)=={"since","until"},"reference_window")
    since,until=timestamp(w["since"]),timestamp(w["until"])
    require(since<until and since.astimezone(BRT).date().isoformat()==until.astimezone(BRT).date().isoformat()==obs["requested_since"],"reference_window")

def validate(doc):
    require(set(doc)=={"schema_version","source","observations"} and doc["schema_version"]==1 and doc["source"]=="Meta Graph API" and isinstance(doc["observations"],list),"account_document")
    last=""
    for o in doc["observations"]:
        # "collection", "reference" and per-network "coverage" are optional: observations
        # written without them stay valid and are never rewritten.
        require(set(o)-{"collection","reference"}=={"date","captured_at","api_version","requested_since","requested_until","networks"},"observation_keys")
        day=o["date"]
        require(dt.date.fromisoformat(day).isoformat()==day and day>last and brt_date(o["captured_at"])==day and valid_version(o["api_version"]),"observation_date")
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
                    require(brt_date(v["end_time"]) in (o["requested_since"],day) and end<=timestamp(o["captured_at"]),"native_end_time")
                    # With coverage, a stored value must refer to the requested period, never an earlier bucket.
                    require("coverage" not in r or brt_date(v["end_time"])==day,"stale_value_stored")
            if "flows" in r:
                require(set(r["flows"])=={"follows","unfollows"} and all(counter(v) is not None for v in r["flows"].values()),"flow_counter")
            if "coverage" in r:
                validate_coverage(net,r,o)
            else:
                require("followers_count" in r or bool(ins) or bool(r.get("flows")),"empty_network")
        if "collection" in o:
            require(all("coverage" in r for r in o["networks"].values()) and o["collection"]==summarize_all(o["networks"]),"collection_summary")
            require(any("followers_count" in r or r["insights"] or r.get("flows") for r in o["networks"].values()),"no_value_observation")
        if "reference" in o:
            validate_reference(o["reference"],o)
    return doc
