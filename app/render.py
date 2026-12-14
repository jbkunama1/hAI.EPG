from html import escape as e
from datetime import datetime
from . import epg

def line(name, cur, nxt, ts, compact=False):
    out = f"<b>{e(name)}</b>\n"
    if cur:
        out += f"{epg.hm(cur['start'])}–{epg.hm(cur['stop'])} · {e(cur['title'])}"
        if cur["sub"]: out += f" – {e(cur['sub'])}"
        if cur["start"] > ts: out += " <i>(beginnt später)</i>"
        out += "\n"
        if not compact and cur["descr"]:
            d = cur["descr"]; out += f"<i>{e(d[:220] + ('…' if len(d) > 220 else ''))}</i>\n"
    else:
        out += "Keine Programmdaten für diesen Zeitpunkt.\n"
    if nxt: out += f"Danach: {epg.hm(nxt['start'])} · {e(nxt['title'])}\n"
    return out

def when_label(ts):
    d = datetime.fromtimestamp(ts, epg.TZ); today = datetime.now(epg.TZ).date()
    lab = "heute" if d.date() == today else d.strftime("%d.%m.%Y")
    return f"{lab}, {d.strftime('%H:%M')} Uhr"

def block(rows, ts, label):
    head = f"📺 <b>{label}</b>\n\n"
    body = "\n".join(line(r["name"], *epg.at(r["key"], ts)[:2], ts) for r in rows)
    return head + (body or "Keine Sender gewählt.")
