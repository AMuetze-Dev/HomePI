"""Ein nachgestelltes Home Assistant mit einer Alexa-Einkaufsliste.

Zum Ausprobieren des Abgleichs, ohne dass Testdaten in einer echten
Alexa-Liste landen. Kann genau die drei Aufrufe, die das Artefakt
einkaufsliste benutzt, und hat eine Seite zum "Ansagen" und Abhaken.

    python dev/alexa_attrappe.py        # http://localhost:8123

Das Gateway braucht dazu EINKAUFSLISTE_HA_URL auf diese Adresse,
EINKAUFSLISTE_HA_TOKEN=attrappe und EINKAUFSLISTE_HA_LISTE=todo.attrappe.
Alles steht nur im Speicher und ist nach einem Neustart wie am Anfang.
"""

from __future__ import annotations

import html
import itertools
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

LISTE = "todo.attrappe"
TOKEN = "attrappe"
nummer = itertools.count(1)
artikel: dict[str, dict[str, str]] = {}
erreichbar = True


def sage(text: str) -> None:
    uid = f"attrappe-{next(nummer)}"
    artikel[uid] = {"uid": uid, "summary": text, "status": "needs_action"}


for t in ("zwei Milch", "K lachs", "Flammkuchen (k)", "500 g Hackfleisch", "Eier"):
    sage(t)


def seite() -> str:
    zeilen = "".join(
        f"<li><form method=post><input type=hidden name=uid value='{a['uid']}'>"
        f"<span class={a['status']}>{html.escape(a['summary'])}</span>"
        f"<button name=tat value=umschalten>{'Abhaken' if a['status'] == 'needs_action' else 'Wieder öffnen'}</button>"
        "<button name=tat value=loeschen>Löschen</button></form></li>"
        for a in artikel.values()
    )
    stand = "erreichbar" if erreichbar else "nicht erreichbar (antwortet mit 500)"
    return f"""<!doctype html><html lang=de><meta charset=utf-8>
<meta name=viewport content="width=device-width">
<title>Alexa-Attrappe</title>
<style>body{{font:16px system-ui;max-width:34rem;margin:2rem auto;padding:0 1rem}}
li form{{display:flex;gap:.5rem;align-items:center;padding:.3rem 0}}li span{{flex:1}}
ul{{padding:0;list-style:none}}.completed{{text-decoration:line-through;color:#777}}</style>
<h1>Alexa-Attrappe</h1><p>Nachgestellt, nicht eure echte Liste.</p>
<form method=post><input name=text placeholder="Ansagen, z. B. drei Brot" aria-label=Ansagen required>
<button name=tat value=ansagen>Ansagen</button></form><ul>{zeilen}</ul>
<form method=post>Home Assistant ist {stand}. <button name=tat value=stoerung>Umschalten</button></form>"""


class Antwort(BaseHTTPRequestHandler):
    def _sende(self, status: int, text: str, art: str) -> None:
        daten = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{art}; charset=utf-8")
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def do_GET(self) -> None:
        self._sende(200, seite(), "text/html")

    def do_POST(self) -> None:
        koerper = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.path.startswith("/api/services/todo/"):
            self._dienst(self.path.split("?")[0].rsplit("/", 1)[-1], json.loads(koerper))
        else:
            self._seite({k: v[0] for k, v in parse_qs(koerper).items()})

    def _dienst(self, name: str, daten: dict[str, object]) -> None:
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._sende(401, "{}", "application/json")
        if not erreichbar:
            return self._sende(500, "{}", "application/json")
        antwort: object = []
        if daten.get("entity_id") != LISTE:
            antwort = {"service_response": {}}
        elif name == "get_items":
            antwort = {"service_response": {LISTE: {"items": list(artikel.values())}}}
        elif name == "update_item":
            if daten["item"] not in artikel:
                return self._sende(400, "{}", "application/json")
            artikel[str(daten["item"])]["status"] = str(daten["status"])
        self._sende(200, json.dumps(antwort), "application/json")

    def _seite(self, formular: dict[str, str]) -> None:
        global erreichbar
        uid = formular.get("uid", "")
        match formular.get("tat"):
            case "ansagen":
                sage(formular.get("text", ""))
            case "loeschen":
                artikel.pop(uid, None)
            case "umschalten" if uid in artikel:
                offen = artikel[uid]["status"] == "needs_action"
                artikel[uid]["status"] = "completed" if offen else "needs_action"
            case "stoerung":
                erreichbar = not erreichbar
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()


if __name__ == "__main__":
    print("Alexa-Attrappe auf http://localhost:8123")
    ThreadingHTTPServer(("0.0.0.0", 8123), Antwort).serve_forever()
