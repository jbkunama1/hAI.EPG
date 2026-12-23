# hAI.EPG
Docker-Container mit Weboberfläche und Telegram-Bot: XMLTV-EPG einlesen, Favoriten anzeigen
(jetzt / 20:15 / 22:15 / freie Zeit), Einzelsender per Befehl (`/jetzt zdf`).

## Start
1. `.env.example` nach `.env` kopieren; Bot-Token, eigene Telegram-ID und `WEB_TOKEN` setzen.
2. Docker-Netzwerk `highfishNetwork` muss existieren (`docker network create highfishNetwork`).
3. `docker compose up -d --build` (oder als Stack in Portainer).
4. Web: `http://HOST:8082/?token=WEB_TOKEN` · Health: `/health` (Port extern 8082, intern 8080)

## Befehle
`/jetzt [sender]` `/2015 [sender]` `/2215 [sender]` `/zeit 21:30 [sender]` `/zeit 17.12. 20:15 [sender]`
`/sender [suche]` `/favoriten` `/favorit_add x` `/favorit_del x` `/info [sender]` `/quellen` `/status` `/menue` `/hilfe`

## EPG-Quellen (bis zu 10)
Standard, ohne Konfiguration:

| Prio | Quelle |
|---|---|
| 1 | xmltv.ch (CH/DACH) – `https://xmltv.ch/xmltv/xmltv-tvsd.xml.gz` |
| 2 | EPGShare DE – `https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz` |
| 3 | EPG.PW DE – `https://epg.pw/xmltv/epg_DE.xml.gz` |

Eigene Quellen: `EPG_SOURCE_1` … `EPG_SOURCE_10` (`Name|URL` oder nur URL) oder gesammelt in `EPG_SOURCES`
(mit `;` getrennt). Sie stehen vor den Standardquellen; insgesamt werden maximal 10 verwendet.
`EPG_USE_DEFAULTS=0` schaltet die Standardquellen ab. Entfernte Quellen werden beim nächsten Lauf aus der
Datenbank gelöscht.

Sender werden über den normalisierten Namen zusammengeführt (Aliase in `config.py`); je Sender gewinnt die
Quelle mit der höchsten Priorität, die zum Zeitpunkt Daten hat. Programmdaten werden nicht öffentlich
ausgeliefert – Web nur mit Token betreiben.

## Zusatzinfos (TMDB)
`TMDB_API_KEY` (v3) oder `TMDB_READ_TOKEN` (v4) setzen. Dann liefern `/info [sender]` im Bot und der Info-Button
in der Weboberfläche Bewertung, Handlung, Poster und Link zum laufenden Titel. Treffer werden 30 Tage in der
Datenbank gecacht (`INFO_CACHE_DAYS`). Weitere Anbieter lassen sich in `app/info.py` unter `PROVIDERS` ergänzen.

This product uses the TMDB API but is not endorsed or certified by TMDB.
