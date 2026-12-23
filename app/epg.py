import gzip, io, re, time, unicodedata, logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
import httpx
from . import config, db
log = logging.getLogger("epg")
TZ = ZoneInfo(config.TZ)

def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(hd|uhd|fhd|sd)\b", "", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s

_alias = {norm(k): norm(v) for k, v in config.ALIASES.items()}
def key_of(name): n = norm(name); return _alias.get(n, n)

def parse_ts(s: str) -> int:
    s = s.strip(); m = re.match(r"(\d{14})\s*([+-]\d{4})?", s)
    dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    off = m.group(2)
    tz = timezone.utc if not off else timezone(
        (1 if off[0] == "+" else -1) * timedelta(hours=int(off[1:3]), minutes=int(off[3:5])))
    return int(dt.replace(tzinfo=tz).timestamp())

def import_xmltv(source: str, prio: int, fileobj) -> dict:
    ids, names = {}, {}
    rows, first, last = [], None, None
    now = int(time.time()) - 6 * 3600
    for ev, el in ET.iterparse(fileobj, events=("end",)):
        if el.tag == "channel":
            dn = el.findtext("display-name") or el.get("id")
            ids[el.get("id")] = key_of(dn); names[key_of(dn)] = dn; el.clear()
        elif el.tag == "programme":
            cid = el.get("channel"); k = ids.get(cid) or key_of(cid or "")
            try: st, sp = parse_ts(el.get("start")), parse_ts(el.get("stop"))
            except Exception: el.clear(); continue
            if sp >= now:
                rows.append((k, source, prio, st, sp, (el.findtext("title") or "").strip(),
                             (el.findtext("sub-title") or "").strip(), (el.findtext("desc") or "").strip()))
                first = st if first is None else min(first, st); last = sp if last is None else max(last, sp)
            el.clear()
    keys = {r[0] for r in rows}
    with db._lock:
        c = db.conn()
        c.execute("DELETE FROM programmes WHERE source=?", (source,))
        c.execute("DELETE FROM channels WHERE source=?", (source,))
        c.executemany("INSERT INTO programmes VALUES(?,?,?,?,?,?,?,?)", rows)
        c.executemany("INSERT OR REPLACE INTO channels VALUES(?,?,?)",
                      [(k, source, names.get(k, k)) for k in keys])
        c.execute("INSERT OR REPLACE INTO imports VALUES(?,?,?,?,?,?,NULL)",
                  (source, int(time.time()), len(keys), len(rows), first, last))
        c.commit()
    return {"channels": len(keys), "programmes": len(rows)}

UA = "Mozilla/5.0 (compatible; hAI.EPG/1.0; +https://github.com/jbkunama1/hAI.EPG)"

def download(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as h:
                return h.get(url).raise_for_status().content
        except Exception as e:
            last = e; log.warning("Download-Versuch %d/%d fehlgeschlagen: %s", i + 1, tries, type(e).__name__)
            if i < tries - 1: time.sleep(5 * (i + 1))
    raise last

def refresh_all():
    for prio, (name, url) in enumerate(config.SOURCES):
        try:
            data = download(url)
            f = io.BytesIO(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
            r = import_xmltv(name, prio, f); log.info("Import %s: %s", name, r)
        except Exception as e:
            err = f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else f"{type(e).__name__}: {str(e)[:80]}"
            log.error("Import %s fehlgeschlagen: %s", name, err)
            db.x("INSERT OR REPLACE INTO imports(source,ts,channels,programmes,first,last,error) "
                 "VALUES(?,?,0,0,NULL,NULL,?)", (name, int(time.time()), err))
    seed_favorites()

# ---------- Abfragen ----------
def channels():
    return db.q("SELECT key, MIN(name) name FROM channels GROUP BY key ORDER BY name COLLATE NOCASE")

def find_channels(text: str):
    n = key_of(text); allc = channels()
    exact = [c for c in allc if c["key"] == n]
    return exact or [c for c in allc if n in c["key"] or n in norm(c["name"])]

def seed_favorites():
    if db.q("SELECT 1 FROM favorites LIMIT 1"): return
    for n in config.DEFAULT_FAVORITES:
        m = find_channels(n)
        if m: add_favorite(m[0]["key"])

def favorites():
    return db.q("SELECT f.key, (SELECT MIN(name) FROM channels c WHERE c.key=f.key) name "
                "FROM favorites f ORDER BY pos")

def add_favorite(key):
    pos = (db.q("SELECT COALESCE(MAX(pos),0)+1 p FROM favorites")[0]["p"])
    db.x("INSERT OR IGNORE INTO favorites VALUES(?,?)", (key, pos))

def del_favorite(key): db.x("DELETE FROM favorites WHERE key=?", (key,))
def is_favorite(key): return bool(db.q("SELECT 1 FROM favorites WHERE key=?", (key,)))

def move_favorite(key, delta):
    fav = [r["key"] for r in favorites()]
    if key not in fav: return
    i = fav.index(key); j = i + delta
    if 0 <= j < len(fav):
        fav[i], fav[j] = fav[j], fav[i]
        for p, k in enumerate(fav): db.x("UPDATE favorites SET pos=? WHERE key=?", (p, k))

def at(key: str, ts: int):
    cur = db.q("SELECT * FROM programmes WHERE key=? AND start<=? AND stop>? ORDER BY prio, start DESC LIMIT 1",
               (key, ts, ts))
    cur = cur[0] if cur else None
    nxt = db.q("SELECT * FROM programmes WHERE key=? AND start>=? ORDER BY start, prio LIMIT 1",
               (key, cur["stop"] if cur else ts))
    return cur, (nxt[0] if nxt else None)

def day(key: str, ts: int):
    d = datetime.fromtimestamp(ts, TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    a, b = int(d.timestamp()), int((d + timedelta(days=1)).timestamp())
    return db.q("SELECT * FROM programmes WHERE key=? AND stop>? AND start<? ORDER BY start, prio", (key, a, b))

def status():
    return [dict(r) for r in db.q("SELECT * FROM imports ORDER BY source")]

# ---------- Zeit ----------
def today_at(h, m, base=None):
    d = (base or datetime.now(TZ)).replace(hour=h, minute=m, second=0, microsecond=0)
    return int(d.timestamp())

def parse_when(text: str):
    t = text.strip(); now = datetime.now(TZ)
    m = re.fullmatch(r"(?:(\d{1,2})\.(\d{1,2})\.(\d{4})?\s+)?(\d{1,2})[:.](\d{2})", t)
    if m:
        dd, mm, yy, h, mi = m.groups()
        d = now if not dd else now.replace(year=int(yy or now.year), month=int(mm), day=int(dd))
        try: return today_at(int(h), int(mi), d)
        except ValueError: return None
    if t.lower() in ("morgen",): return None
    return None

def hm(ts): return datetime.fromtimestamp(ts, TZ).strftime("%H:%M")
