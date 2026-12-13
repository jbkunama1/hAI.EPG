# hAI.EPG
Docker-Container mit Weboberfläche und Telegram-Bot: XMLTV-EPG einlesen, Favoriten anzeigen
(jetzt / 20:15 / 22:15 / freie Zeit), Einzelsender per Befehl (`/jetzt zdf`).

## Start
1. `.env.example` nach `.env` kopieren; Bot-Token, eigene Telegram-ID und `WEB_TOKEN` setzen.
2. `docker compose up -d --build` (oder als Stack in Portainer).
3. Web: `http://HOST:8080/?token=WEB_TOKEN` · Health: `/health`

## Befehle
`/jetzt [sender]` `/2015 [sender]` `/2215 [sender]` `/zeit 21:30 [sender]` `/zeit 17.12. 20:15 [sender]`
`/sender [suche]` `/favoriten` `/favorit_add x` `/favorit_del x` `/status` `/menue` `/hilfe`

## Quellen
`EPG_SOURCES` = `Name|URL;Name|URL`, Reihenfolge = Priorität. Sender werden über den normalisierten
Namen zusammengeführt (Aliase in `config.py`); je Sender gewinnt die Quelle mit höchster Priorität.
Programmdaten werden nicht öffentlich ausgeliefert – Web nur mit Token betreiben.
