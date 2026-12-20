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
    "shares": "shares", "compartilhamentos": "shares", "viewers": "viewers", "visualizadores": "viewers",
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


_FB_LINK = [re.compile(p) for p in (r"/posts/(\d+)", r"/reel/(\d+)", r"/reels/(\d+)", r"/videos/(\d+)", r"[?&]story_fbid=(\d+)", r"[?&]v=(\d+)")]


def link_key(network, url):
    """Chave normalizada do link permanente (sem consulta, sem barra final, sem www/m.). Instagram: shortcode (igual para /p/ e /reel/);
    Facebook: ID da publicação/vídeo/reel quando presente no link. Devolve None se o link não identifica a publicação."""
    if not url:
        return None
    if network == "instagram":
        sc = shortcode(url)
        return f"instagram:link:{sc}" if sc else None
    if network == "facebook":
        for pat in _FB_LINK:
            m = pat.search(url)
            if m:
                return f"facebook:link:{m.group(1)}"
    return None


def kind_family(kind):
    """Feed e reel são o mesmo universo de conteúdo; story é separado."""
    return ["story"] if kind == "story" else ["feed", "reel"]


def quarter_of(d):
    return (d.month - 1) // 3 + 1


# ------------------------------------------------------------------------------ identificadores externos
import re as _re
_FB_COMPOSITE = _re.compile(r"^(\d+)_(\d+)$")


def split_external_id(network, raw):
    """Separa (conta, publicacao) de um ID externo sem alterá-lo. Só o formato composto <conta>_<publicacao> do
    Facebook é separado; qualquer outro ID é devolvido inteiro e sem conta. O ID bruto nunca é descartado."""
    raw = str(raw).strip()
    if network == "facebook":
        m = _FB_COMPOSITE.match(raw)
        if m:
            return m.group(1), m.group(2)
    return None, raw


# Categorias controladas do coletor de stories (scripts/update_stories.py, CATEGORIES). Só 'metric_incompatible' é métrica não suportada.
STORY_UNSUPPORTED = {"metric_incompatible"}
STORY_ERRORS = {"authentication", "permission", "service", "connection", "redirect_rejected", "api_error", "invalid_response", "invalid_listing",
                "invalid_pagination", "pagination_cycle", "page_limit", "budget_exhausted", "invalid_timestamp", "conflicting_timestamp", "invalid_id",
                "invalid_account", "account_mismatch", "empty_response", "invalid_structure", "invalid_value", "unexpected_period",
                "insights_pagination_unresolved", "network_stopped", "storage", "concurrent_change", "locked", "invalid_document",
                "timezone_unavailable", "invalid_environment", "internal"}


def story_metric(m):
    """Métrica de story da Graph API -> valor/estado. 'confirmed' mantém o valor (inclusive zero); erro de coleta e métrica não
    suportada são separados de 'indisponível' (categoria desconhecida/ausente); o motivo original fica em raw_token."""
    if not isinstance(m, dict):
        return {"value": None, "availability": "unavailable", "token": None}
    st, cat = m.get("status"), m.get("category") or ""
    if st == "confirmed" and m.get("value") is not None:
        return {"value": m["value"], "availability": "observed", "token": str(m["value"])}
    if cat in STORY_UNSUPPORTED:
        av = "unsupported"
    elif cat in STORY_ERRORS or st == "invalid":
        av = "collection_error"
    else:
        av = "unavailable"
    return {"value": None, "availability": av, "token": cat or st}
