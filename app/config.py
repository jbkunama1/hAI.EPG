import os
from urllib.parse import urlparse
TZ = os.getenv("TZ", "Europe/Berlin")
DATA_DIR = os.getenv("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "epg.sqlite")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ALLOWED = {int(x) for x in os.getenv("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x}
WEB_TOKEN = os.getenv("WEB_TOKEN", "")
REFRESH_HOURS = float(os.getenv("REFRESH_HOURS", "6"))

# --- EPG-Quellen: bis zu 10, Reihenfolge = Prioritaet ---
MAX_SOURCES = 10
DEFAULT_SOURCES = [
    ("xmltv.ch (CH/DACH)", "https://xmltv.ch/xmltv/xmltv-tvsd.xml.gz"),
    ("EPGShare DE", "https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz"),
    ("EPG.PW DE", "https://epg.pw/xmltv/epg_DE.xml.gz"),
]

def _item(s):
    s = s.strip()
    if not s: return None
    name, sep, url = s.partition("|")
    if not sep or s.lower().startswith("http"):
        url, name = s, urlparse(s).hostname or "Quelle"
    return name.strip(), url.strip()

def _load():
    raw = os.getenv("EPG_SOURCES", "").split(";")
    raw += [os.getenv(f"EPG_SOURCE_{i}", "") for i in range(1, MAX_SOURCES + 1)]
    items = [i for i in map(_item, raw) if i]
    if os.getenv("EPG_USE_DEFAULTS", "1") != "0": items += DEFAULT_SOURCES
    out, urls, names = [], set(), set()
    for n, u in items:
        if not u.startswith("http") or u in urls: continue
        base, k = n, 2
        while n in names: n = f"{base} ({k})"; k += 1
        urls.add(u); names.add(n); out.append((n, u))
    return out[:MAX_SOURCES]
SOURCES = _load()

# --- Zusatzinfos (TMDB) ---
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_TOKEN = os.getenv("TMDB_READ_TOKEN", "")
TMDB_LANGUAGE = os.getenv("TMDB_LANGUAGE", "de-DE")
INFO_CACHE_DAYS = int(os.getenv("INFO_CACHE_DAYS", "30"))

DEFAULT_FAVORITES = [x.strip() for x in os.getenv(
    "DEFAULT_FAVORITES", "Das Erste,ZDF,RTL,SAT.1,ProSieben,VOX,arte,3sat").split(",") if x.strip()]
ALIASES = {"ard": "das erste", "erste": "das erste", "sat1": "sat.1", "pro7": "prosieben",
           "kabel1": "kabel eins", "zdfneo": "zdfneo", "rtl2": "rtl zwei"}
