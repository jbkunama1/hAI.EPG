import asyncio
from html import escape as e
from telegram.constants import ParseMode
from telegram.ext import CommandHandler
from . import bot, config, epg, info

def fmt(i):
    s = f"<b>{e(i['title'])}</b>" + (f" ({i['year']})" if i["year"] else "")
    if i["rating"]: s += f"\n⭐ {i['rating']}/10 ({i['votes']} Stimmen)"
    if i["overview"]: s += "\n" + e(i["overview"][:600])
    return s + f"\n<a href=\"{i['url']}\">TMDB</a>"

@bot.guard
async def info_cmd(u, c):
    if not info.enabled():
        return await bot.send(u, "Zusatzinfos aus: TMDB_API_KEY oder TMDB_READ_TOKEN setzen.")
    arg = " ".join(c.args); ts = bot.ts_of("now")
    rows = list(epg.find_channels(arg)) if arg else list(epg.favorites())[:5]
    if arg and len(rows) != 1:
        return await bot.send(u, "Eindeutigen Sender angeben, z. B. /info zdf")
    out, poster = [], ""
    for r in rows:
        cur, _ = epg.at(r["key"], ts)
        if not cur: continue
        i = await asyncio.to_thread(info.lookup, cur["title"])
        out.append(f"<b>{e(r['name'])}</b> · {e(cur['title'])}\n" + (fmt(i) if i else "Keine Zusatzinfos gefunden."))
        if i and len(rows) == 1: poster = i["poster"]
    txt = "\n\n".join(out) or "Keine laufende Sendung gefunden."
    if poster:
        try:
            return await u.effective_message.reply_photo(poster, caption=txt[:1000], parse_mode=ParseMode.HTML)
        except Exception: pass
    await bot.send(u, txt)

@bot.guard
async def quellen_cmd(u, c):
    st = {s["source"]: s for s in epg.status()}
    lines = []
    for n, (name, url) in enumerate(config.SOURCES, 1):
        s = st.get(name)
        stat = "noch kein Import" if not s else ("❌ " + s["error"][:60] if s["error"] else f"{s['channels']} Sender")
        lines.append(f"{n}. {e(name)} – {stat}")
    await bot.send(u, f"<b>EPG-Quellen</b> ({len(lines)}/{config.MAX_SOURCES})\n" + "\n".join(lines))

def register(app):
    app.add_handler(CommandHandler("info", info_cmd))
    app.add_handler(CommandHandler("quellen", quellen_cmd))
