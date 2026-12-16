"""Account-metric counters: explicit observations only; absence is not zero."""
from datetime import datetime, timedelta, timezone

BRT = timezone(timedelta(hours=-3))
TRI_LABELS = {1:"1º tri",2:"2º tri",3:"3º tri",4:"4º tri"}

def counter(value):
    return value if type(value) is int and 0 <= value <= 2**53-1 else None

def timestamp_day(value):
    try:
        ts = datetime.fromisoformat(value.replace("Z","+00:00"))
        return ts.astimezone(BRT).date().isoformat() if ts.tzinfo else None
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None

def series_observations(entries):
    """Match only a timestamp's civil date, never a neighboring value.
    Conflicting duplicate values are ambiguous; omit the date."""
    observations, conflicts = {}, set()
    for entry in entries if isinstance(entries,list) else []:
        if not isinstance(entry,dict):
            continue
        day, value = timestamp_day(entry.get("end_time")), counter(entry.get("value"))
        if day is None or value is None:
            continue
        if day in observations and observations[day] != value:
            conflicts.add(day)
        observations[day] = value
    return {d:v for d,v in observations.items() if d not in conflicts}

def extract_day_value(metric_data, day):
    return series_observations(metric_data.get("values")).get(day)

def merge_series(existing, new):
    count = 0
    for day, value in new.items():
        value = counter(value)
        if value is not None:
            existing[day] = value
            count += 1
    return count

def observed_count(series, year, quarter):
    values = [v for d,v in series.items() if d[:4] == year and (int(d[5:7])-1)//3+1 == quarter and counter(v) is not None]
    return (sum(values), len(values)) if values else (None,0)

def recalculate_content(data, year, quarter):
    # The consolidated workbook is authoritative. Never rewrite its legacy
    # quarter summaries from partial daily account observations.
    if (int(year),quarter) < (2026,4):
        return
    for network in ("facebook","instagram"):
        series = data["series"].get(network,{})
        feed, feed_days = observed_count(series.get("publicacoes") or {},year,quarter)
        stories, story_days = observed_count(series.get("stories") or {},year,quarter)
        if feed is None and stories is None:
            continue
        entries = data.setdefault("conteudo",{}).setdefault(year,{}).setdefault(network,[None]*4)
        while len(entries)<4:
            entries.append(None)
        row = entries[quarter-1]
        if row is None:
            row = entries[quarter-1] = {"t":TRI_LABELS[quarter],"feed":None,"stories":None,
                "alcance":None,"alcanceStories":None,"reacoes":None,"comentarios":None,"compartilhamentos":None}
        if feed is not None:
            row["feed"],row["feed_observed_days"] = feed,feed_days
        if stories is not None:
            row["stories"],row["stories_observed_days"] = stories,story_days
        row["observed_only"] = True
