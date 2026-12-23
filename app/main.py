import asyncio, hashlib, hmac, logging, threading, time
from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from urllib.parse import urlparse
from . import config, db, epg, info

logging.basicConfig(level=logging.INFO)
for _n in ("httpx", "httpcore"): logging.getLogger(_n).setLevel(logging.WARNING)  # keine URLs mit Bot-Token im Log
bot_app = None

async def refresher():
    while True:
        db.prune([n for n, _ in config.SOURCES])
        await asyncio.to_thread(epg.refresh_all)
        failed = any(s["error"] for s in epg.status())
        await asyncio.sleep(1800 if failed else config.REFRESH_HOURS * 3600)

@asynccontextmanager
async def lifespan(app):
    global bot_app
    db.conn()
    tasks = [asyncio.create_task(refresher())]
    if config.BOT_TOKEN:
        from . import bot, bot_info
        bot_app = bot.build(); bot_info.register(bot_app); await bot_app.initialize(); await bot_app.start()
        await bot_app.updater.start_polling()
    yield
    for t in tasks: t.cancel()
    if bot_app:
        await bot_app.updater.stop(); await bot_app.stop(); await bot_app.shutdown()

app = FastAPI(title="hAI.EPG", lifespan=lifespan)

COOKIE, SESSION_DAYS = "hai_session", 30

def _sig(exp): return hmac.new(config.WEB_TOKEN.encode(), str(exp).encode(), hashlib.sha256).hexdigest()

def _valid(v):
    try:
        exp, sig = v.split(".")
        return int(exp) > time.time() and hmac.compare_digest(sig, _sig(int(exp)))
    except Exception: return False

def auth(request: Request, authorization: str = Header(default="")):
    if not config.WEB_TOKEN: return
    b = authorization.removeprefix("Bearer ").strip()
    if (b and hmac.compare_digest(b.encode(), config.WEB_TOKEN.encode())) or _valid(request.cookies.get(COOKIE, "")): return
    raise HTTPException(401, "Nicht angemeldet")

_fail = {}

@app.post("/login")
async def login(request: Request):
    if not config.WEB_TOKEN: return {"ok": True}
    ip = request.client.host if request.client else "?"
    n, until = _fail.get(ip, (0, 0))
    if until > time.time(): raise HTTPException(429, "Zu viele Versuche")
    try: pw = str((await request.json()).get("password", ""))
    except Exception: pw = ""
    if not hmac.compare_digest(pw.encode(), config.WEB_TOKEN.encode()):
        n += 1; _fail[ip] = (0, time.time() + 60) if n >= 5 else (n, 0)
        raise HTTPException(401, "Passwort falsch")
    _fail.pop(ip, None)
    exp = int(time.time()) + SESSION_DAYS * 86400
    r = JSONResponse({"ok": True})
    r.set_cookie(COOKIE, f"{exp}.{_sig(exp)}", max_age=SESSION_DAYS * 86400, httponly=True, samesite="strict",
                 secure=request.headers.get("x-forwarded-proto", request.url.scheme) == "https")
    return r

@app.post("/logout")
def logout():
    r = JSONResponse({"ok": True}); r.delete_cookie(COOKIE); return r

@app.get("/api/session")
def session(request: Request, authorization: str = Header(default="")):
    try: auth(request, authorization); ok = True
    except HTTPException: ok = False
    return {"auth": ok, "login_required": bool(config.WEB_TOKEN)}

def ts_param(when: str):
    now = int(datetime.now(epg.TZ).timestamp())
    if when in ("now", ""): return now
    if when in ("2015", "20:15"): return epg.today_at(20, 15)
    if when in ("2215", "22:15"): return epg.today_at(22, 15)
    ts = epg.parse_when(when.replace("T", " "))
    if not ts: raise HTTPException(400, "Zeitformat: now | 2015 | 2215 | HH:MM | TT.MM. HH:MM")
    return ts

def item(r, ts):
    cur, nxt = epg.at(r["key"], ts)
    f = lambda p: p and {"start": p["start"], "stop": p["stop"], "title": p["title"], "sub": p["sub"], "desc": p["descr"], "source": p["source"]}
    return {"key": r["key"], "name": r["name"], "current": f(cur), "next": f(nxt)}

@app.get("/health")
def health(): return {"ok": True, "imports": epg.status()}

@app.get("/api/program", dependencies=[Depends(auth)])
def program(when: str = "now", channel: str = ""):
    ts = ts_param(when)
    rows = epg.find_channels(channel) if channel else epg.favorites()
    return {"ts": ts, "label": epg.hm(ts), "items": [item(r, ts) for r in rows[:30]]}

@app.get("/api/channels", dependencies=[Depends(auth)])
def channels(q: str = ""):
    fav = {r["key"] for r in epg.favorites()}
    rows = epg.find_channels(q) if q else epg.channels()
    return [{"key": r["key"], "name": r["name"], "favorite": r["key"] in fav} for r in rows]

@app.get("/api/favorites", dependencies=[Depends(auth)])
def favs(): return [{"key": r["key"], "name": r["name"]} for r in epg.favorites()]

@app.post("/api/favorites/{key}", dependencies=[Depends(auth)])
def fav_add(key: str): epg.add_favorite(key); return {"ok": True}

@app.delete("/api/favorites/{key}", dependencies=[Depends(auth)])
def fav_del(key: str): epg.del_favorite(key); return {"ok": True}

@app.post("/api/favorites/{key}/move", dependencies=[Depends(auth)])
def fav_move(key: str, delta: int): epg.move_favorite(key, -1 if delta < 0 else 1); return {"ok": True}

@app.get("/api/status", dependencies=[Depends(auth)])
def st(): return epg.status()

@app.get("/api/info", dependencies=[Depends(auth)])
def api_info(title: str):
    return {"enabled": info.enabled(), "info": info.lookup(title) if info.enabled() else None}

@app.get("/api/sources", dependencies=[Depends(auth)])
def sources():
    st = {s["source"]: s for s in epg.status()}
    return [{"name": n, "host": urlparse(u).hostname, "status": st.get(n)} for n, u in config.SOURCES]

@app.post("/api/refresh", dependencies=[Depends(auth)])
def refresh():
    threading.Thread(target=epg.refresh_all, daemon=True).start(); return {"started": True}

@app.get("/")
def index(): return FileResponse("app/static/index.html")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
