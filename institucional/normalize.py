"""Normalização: fusos, símbolos de indisponível, identificadores e hashes."""
import datetime as dt
import hashlib
import re
from zoneinfo import ZoneInfo

BELEM = ZoneInfo("America/Belem")
UNAVAILABLE_TOKENS = {"--", "//", "..", "-", "n/d", "nd", "n/a", ""}
METRIC_ALIASES = {
    "reach": "reach", "alcance": "reach", "contas alcançadas": "reach",
    "views": "views", "visualizações": "views", "impressions": "impressions",
    "likes": "likes", "curtidas": "likes", "reactions": "reactions_export",
    "comments": "comments", "comentários": "comments",
    "shares": "shares", "compartilhamentos": "shares",
    "saved": "saves", "saves": "saves", "salvos": "saves",
    "follows": "follows", "clicks": "clicks", "replies": "replies", "navigation": "navigation", "profile_visits": "profile_visits",
}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def metric_value(raw):
    """Devolve (valor|None, disponibilidade, token). Símbolos e vazios NUNCA viram zero; negativos são preservados."""
    if raw is None:
        return None, "unavailable", None
    if isinstance(raw, bool):
        return None, "unavailable", str(raw)
    if isinstance(raw, (int, float)):
        return raw, "observed", str(raw)
    txt = str(raw).strip()
    if txt.lower() in UNAVAILABLE_TOKENS:
        return None, "unavailable", txt or None
    try:
        t = txt.replace(" ", "")
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", t):
            t = t.replace(".", "").replace(",", ".")
        elif "," in t and "." not in t:
            t = t.replace(",", ".")
        return float(t) if ("." in t) else int(t), "observed", txt
    except ValueError:
        return None, "unavailable", txt


def metric_name(name):
    return METRIC_ALIASES.get(str(name).strip().lower())


def to_belem(naive_iso, origin_tz):
    """Converte horário sem fuso de `origin_tz` para America/Belem. Retorna (utc, belem_naive)."""
    d = dt.datetime.fromisoformat(naive_iso)
    aware = d.replace(tzinfo=ZoneInfo(origin_tz))
    utc = aware.astimezone(dt.timezone.utc)
    return utc, aware.astimezone(BELEM).replace(tzinfo=None)


_SC = re.compile(r"/(?:p|reel|reels|tv)/([^/?#]+)")


def shortcode(url):
    m = _SC.search(url or "")
    return m.group(1) if m else None


def quarter_of(d):
    return (d.month - 1) // 3 + 1
