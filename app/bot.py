import logging
from datetime import datetime
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as M, Update
from telegram.constants import ParseMode
from telegram.ext import (Application, CommandHandler, CallbackQueryHandler, MessageHandler,
                          ContextTypes, filters)
from . import config, epg, render
log = logging.getLogger("bot")
PAGE = 8
H = dict(parse_mode=ParseMode.HTML, disable_web_page_preview=True)

def allowed(u: Update) -> bool:
    return not config.ALLOWED or (u.effective_user and u.effective_user.id in config.ALLOWED)

def guard(fn):
    async def w(u: Update, c: ContextTypes.DEFAULT_TYPE):
        if not allowed(u):
            if u.effective_message: await u.effective_message.reply_text("Kein Zugriff.")
            return
        return await fn(u, c)
    return w

def main_kb():
    return M([[B("Jetzt", callback_data="t:now"), B("20:15", callback_data="t:2015"), B("22:15", callback_data="t:2215")],
              [B("Freie Zeitwahl", callback_data="t:free")],
              [B("Senderliste", callback_data="l:0"), B("Favoriten", callback_data="f:show")],
              [B("EPG-Status", callback_data="s:show")]])

def time_kb(): return M([[B("Jetzt", callback_data="t:now"), B("20:15", callback_data="t:2015"),
                           B("22:15", callback_data="t:2215")], [B("Menü", callback_data="m")]])

def ts_of(code):
    return {"now": lambda: int(datetime.now(epg.TZ).timestamp()),
            "2015": lambda: epg.today_at(20, 15), "2215": lambda: epg.today_at(22, 15)}[code]()

async def send(u: Update, text, kb=None):
    if u.callback_query:
        try: await u.callback_query.edit_message_text(text[:4000], reply_markup=kb, **H); return
        except Exception: pass
    await u.effective_message.reply_text(text[:4000], reply_markup=kb, **H)

async def show_fav(u, ts):
    rows = epg.favorites()
    if not rows: return await send(u, "Noch keine Favoriten. Über /sender hinzufügen.", main_kb())
    await send(u, render.block(rows, ts, render.when_label(ts)), time_kb())

async def show_one(u, key, name, ts):
    cur, nxt = epg.at(key, ts)
    fav = epg.is_favorite(key)
    kb = M([[B("Jetzt", callback_data=f"c:{key}:now"), B("20:15", callback_data=f"c:{key}:2015"),
             B("22:15", callback_data=f"c:{key}:2215")],
            [B("Tagesprogramm", callback_data=f"c:{key}:day")],
            [B("★ Aus Favoriten" if fav else "☆ Zu Favoriten", callback_data=f"f:tog:{key}")],
            [B("Senderliste", callback_data="l:0"), B("Menü", callback_data="m")]])
    await send(u, f"{render.line(name, cur, nxt, ts)}\n<i>{render.when_label(ts)}</i>", kb)

async def query_text(u, arg, ts):
    if not arg: return await show_fav(u, ts)
    m = epg.find_channels(arg)
    if not m: return await send(u, f"Kein Sender zu „{arg}“ gefunden.", main_kb())
    if len(m) == 1: return await show_one(u, m[0]["key"], m[0]["name"], ts)
    await send(u, f"Mehrere Treffer für „{arg}“:", M([[B(r["name"], callback_data=f"c:{r['key']}:now")] for r in m[:12]]))

@guard
async def start(u, c): await send(u, "<b>hAI.EPG</b> – Hauptmenü", main_kb())

@guard
async def jetzt(u, c): await query_text(u, " ".join(c.args), ts_of("now"))
@guard
async def t2015(u, c): await query_text(u, " ".join(c.args), ts_of("2015"))
@guard
async def t2215(u, c): await query_text(u, " ".join(c.args), ts_of("2215"))

@guard
async def zeit(u, c):
    if not c.args: return await ask_time(u, c)
    for n in (2, 1):
        ts = epg.parse_when(" ".join(c.args[:n]))
        if ts: return await query_text(u, " ".join(c.args[n:]), ts)
    await send(u, "Format: /zeit 21:30 [sender] oder /zeit 17.12.2026 20:15 [sender]")

async def ask_time(u, c):
    c.user_data["await_time"] = True
    await send(u, "Uhrzeit senden: <code>21:30</code> oder <code>17.12. 20:15</code>\n/abbrechen zum Abbruch")

@guard
async def free_text(u, c):
    if not c.user_data.pop("await_time", False): return
    ts = epg.parse_when(u.message.text)
    if not ts: c.user_data["await_time"] = True; return await send(u, "Nicht erkannt. Beispiel: 21:30")
    await show_fav(u, ts)

@guard
async def abbrechen(u, c): c.user_data.clear(); await send(u, "Abgebrochen.", main_kb())

@guard
async def sender(u, c):
    c.user_data["q"] = " ".join(c.args); await list_page(u, c, 0)

async def list_page(u, c, page):
    qs = c.user_data.get("q", "")
    rows = epg.find_channels(qs) if qs else epg.channels()
    fav = {r["key"] for r in epg.favorites()}
    part = rows[page * PAGE:(page + 1) * PAGE]
    kb = [[B(("★ " if r["key"] in fav else "") + r["name"], callback_data=f"c:{r['key']}:now")] for r in part]
    nav = []
    if page > 0: nav.append(B("‹ Zurück", callback_data=f"l:{page-1}"))
    if (page + 1) * PAGE < len(rows): nav.append(B("Weiter ›", callback_data=f"l:{page+1}"))
    if nav: kb.append(nav)
    kb.append([B("Menü", callback_data="m")])
    pages = max(1, -(-len(rows) // PAGE))
    await send(u, f"<b>Senderliste</b> · Seite {page+1}/{pages} · {len(rows)} Sender" + (f" · Filter: {qs}" if qs else ""), M(kb))

@guard
async def favoriten(u, c): await fav_menu(u)

async def fav_menu(u):
    rows = epg.favorites()
    txt = "<b>Deine Favoriten</b>\n\n" + ("\n".join(f"{i+1}. {r['name']}" for i, r in enumerate(rows)) or "Noch keine.")
    kb = [[B("Jetzt auf Favoriten", callback_data="t:now"), B("20:15", callback_data="t:2015"), B("22:15", callback_data="t:2215")]]
    kb += [[B(f"{r['name']}", callback_data=f"c:{r['key']}:now"), B("↑", callback_data=f"f:up:{r['key']}"),
            B("↓", callback_data=f"f:dn:{r['key']}"), B("✖", callback_data=f"f:del:{r['key']}")] for r in rows]
    kb.append([B("Sender hinzufügen", callback_data="l:0"), B("Menü", callback_data="m")])
    await send(u, txt, M(kb))

@guard
async def fav_add(u, c):
    m = epg.find_channels(" ".join(c.args)) if c.args else []
    if len(m) != 1: return await send(u, "Eindeutigen Sender angeben, z. B. /favorit_add zdf – oder /sender nutzen.")
    epg.add_favorite(m[0]["key"]); await send(u, f"★ {m[0]['name']} hinzugefügt.", M([[B("Favoriten", callback_data="f:show")]]))

@guard
async def fav_del(u, c):
    m = epg.find_channels(" ".join(c.args)) if c.args else []
    if len(m) != 1: return await send(u, "Eindeutigen Sender angeben, z. B. /favorit_del zdf.")
    epg.del_favorite(m[0]["key"]); await send(u, f"{m[0]['name']} entfernt.", M([[B("Favoriten", callback_data="f:show")]]))

def status_text():
    out = "<b>EPG-Status</b>\n"
    for s in epg.status():
        ts = datetime.fromtimestamp(s["ts"], epg.TZ).strftime("%d.%m. %H:%M")
        if s["error"]: out += f"\n{s['source']}: ❌ {s['error'][:80]} (Versuch {ts})"
        else:
            rng = f"{datetime.fromtimestamp(s['first'], epg.TZ):%d.%m. %H:%M}–{datetime.fromtimestamp(s['last'], epg.TZ):%d.%m. %H:%M}" if s["first"] else "-"
            out += f"\n{s['source']}: {s['channels']} Sender, {s['programmes']} Sendungen\nStand {ts}, Zeitraum {rng}"
    return out if epg.status() else out + "\nNoch kein Import."

@guard
async def status(u, c): await send(u, status_text(), M([[B("Menü", callback_data="m")]]))

@guard
async def hilfe(u, c):
    await send(u, "<b>Befehle</b>\n/jetzt [sender]\n/2015 [sender]\n/2215 [sender]\n/zeit 21:30 [sender]\n"
        "/zeit 17.12. 20:15 [sender]\n/sender [suche]\n/favoriten\n/favorit_add sender\n/favorit_del sender\n"
        "/status\n/menue", main_kb())

@guard
async def cb(u, c):
    q = u.callback_query; await q.answer(); p = q.data.split(":")
    if p[0] == "m": return await send(u, "<b>hAI.EPG</b> – Hauptmenü", main_kb())
    if p[0] == "t":
        if p[1] == "free": return await ask_time(u, c)
        return await show_fav(u, ts_of(p[1]))
    if p[0] == "l": return await list_page(u, c, int(p[1]))
    if p[0] == "s": return await send(u, status_text(), M([[B("Menü", callback_data="m")]]))
    if p[0] == "c":
        key, what = p[1], p[2]; name = (epg.find_channels(key) or [{"name": key}])[0]["name"]
        if what == "day":
            rows = epg.day(key, ts_of("now"))
            txt = f"<b>{name}</b> – heute\n" + "\n".join(f"{epg.hm(r['start'])} {r['title']}" for r in rows[:40])
            return await send(u, txt or "Keine Daten.", M([[B("Zurück", callback_data=f"c:{key}:now")]]))
        return await show_one(u, key, name, ts_of(what))
    if p[0] == "f":
        if p[1] == "show": return await fav_menu(u)
        if p[1] == "tog":
            (epg.del_favorite if epg.is_favorite(p[2]) else epg.add_favorite)(p[2])
            name = (epg.find_channels(p[2]) or [{"name": p[2]}])[0]["name"]
            return await show_one(u, p[2], name, ts_of("now"))
        if p[1] == "del": epg.del_favorite(p[2])
        if p[1] == "up": epg.move_favorite(p[2], -1)
        if p[1] == "dn": epg.move_favorite(p[2], 1)
        return await fav_menu(u)

def build() -> Application:
    app = Application.builder().token(config.BOT_TOKEN).build()
    for n, f in [("start", start), ("menue", start), ("jetzt", jetzt), ("2015", t2015), ("2215", t2215),
                 ("zeit", zeit), ("sender", sender), ("favoriten", favoriten), ("favorit_add", fav_add),
                 ("favorit_del", fav_del), ("status", status), ("hilfe", hilfe), ("abbrechen", abbrechen)]:
        app.add_handler(CommandHandler(n, f))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, free_text))
    return app
