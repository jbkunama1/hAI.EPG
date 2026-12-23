import json, logging, re, time
import httpx
from . import config, db
log = logging.getLogger("info")
IMG = "https://image.tmdb.org/t/p/w342"

def enabled(): return bool(config.TMDB_API_KEY or config.TMDB_TOKEN)

def clean(title):
    t = re.sub(r"\s*[\(\[].*?[\)\]]", "", title or "")
    return re.sub(r"\s+", " ", t).strip()

def _tmdb(title):
    h = {"Authorization": f"Bearer {config.TMDB_TOKEN}"} if config.TMDB_TOKEN else {}
    p = {"query": title, "language": config.TMDB_LANGUAGE, "include_adult": "false"}
    if config.TMDB_API_KEY and not config.TMDB_TOKEN: p["api_key"] = config.TMDB_API_KEY
    r = httpx.get("https://api.themoviedb.org/3/search/multi", params=p, headers=h, timeout=15)
    r.raise_for_status()
    for x in r.json().get("results", []):
        if x.get("media_type") in ("movie", "tv"):
            d = x.get("release_date") or x.get("first_air_date") or ""
            return {"provider": "tmdb", "type": x["media_type"], "title": x.get("title") or x.get("name"),
                    "year": d[:4], "rating": round(x.get("vote_average") or 0, 1),
                    "votes": x.get("vote_count", 0), "overview": x.get("overview", ""),
                    "poster": IMG + x["poster_path"] if x.get("poster_path") else "",
                    "url": f"https://www.themoviedb.org/{x['media_type']}/{x['id']}"}
    return None

# Weitere Anbieter (z. B. OMDb, TVmaze): Funktion title -> dict|None und hier eintragen.
PROVIDERS = {"tmdb": (enabled, _tmdb)}

def lookup(title):
    t = clean(title)
    if not t: return None
    k, now = t.lower(), int(time.time())
    row = db.q("SELECT data, ts FROM info_cache WHERE k=?", (k,))
    if row:
        ttl = config.INFO_CACHE_DAYS * 86400 if row[0]["data"] != "null" else 86400
        if now - row[0]["ts"] < ttl: return json.loads(row[0]["data"])
    res, tried, failed = None, False, False
    for name, (on, fn) in PROVIDERS.items():
        if not on(): continue
        tried = True
        try: res = fn(t)
        except Exception: log.exception("Info-Anbieter %s fehlgeschlagen", name); failed = True
        if res: break
    if tried and (res or not failed):
        db.x("INSERT OR REPLACE INTO info_cache VALUES(?,?,?)", (k, json.dumps(res), now))
    return res
