import os
TZ = os.getenv("TZ", "Europe/Berlin")
DATA_DIR = os.getenv("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "epg.sqlite")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ALLOWED = {int(x) for x in os.getenv("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x}
WEB_TOKEN = os.getenv("WEB_TOKEN", "")
REFRESH_HOURS = float(os.getenv("REFRESH_HOURS", "6"))
# Format: Name|URL;Name|URL  (Reihenfolge = Prioritaet)
SOURCES = [tuple(s.split("|", 1)) for s in os.getenv(
    "EPG_SOURCES",
    "EPGShare DE|https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz;"
    "EPG.PW DE|https://epg.pw/xmltv/epg_DE.xml.gz").split(";") if "|" in s]
DEFAULT_FAVORITES = [x.strip() for x in os.getenv(
    "DEFAULT_FAVORITES", "Das Erste,ZDF,RTL,SAT.1,ProSieben,VOX,arte,3sat").split(",") if x.strip()]
ALIASES = {"ard": "das erste", "erste": "das erste", "sat1": "sat.1", "pro7": "prosieben",
           "kabel1": "kabel eins", "zdfneo": "zdfneo", "rtl2": "rtl zwei"}
