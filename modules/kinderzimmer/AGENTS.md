# Artefakt „kinderzimmer" — Auftrag

Lernspiele für ein Kleinkind, gespielt an einem ESP32 mit großen Knöpfen,
Lautsprecher und NFC-Leser. 3D-gedruckte Figuren tragen je einen NFC-Tag.

**Das Gerät spielt allein.** Der Pi ist die Redaktion: Hier werden Figuren,
Aufnahmen und Einstellungen gepflegt, und hier kommt das Protokoll an. Fällt
der Pi aus, spielt das Gerät mit dem letzten Stand weiter. Ein Babyspielzeug,
das bei einem WLAN-Ausfall verstummt, ist kaputt.

Allgemeine Regeln des Repos (Schichten, Tests zuerst, Tokens) stehen in
[`../../AGENTS.md`](../../AGENTS.md) und gelten hier unverändert.

---

## Pädagogische Leitlinien

Sie sind der Grund für mehrere technische Entscheidungen weiter unten. Wer an
einer davon dreht, liest zuerst hier.

1. **Das Gerät spielt mit, es ersetzt niemanden.** Bis etwa 2 Jahre ist jedes
   Spiel für ein Elternteil daneben gebaut.
2. **Eure Stimmen statt Sprachsynthese.** Im Spiel gibt es keine eingebaute
   Stimme, nur Aufnahmen. **Einzige Ausnahme: Gute-Nacht-Geschichten.** Die
   liest eine künstliche Stimme, und erst, nachdem ihr den Text gelesen und
   freigegeben habt. Figuren, Knöpfe und Rituale bekommen keine.
3. **Kein Bildschirm für das Kind.** Das Display ist für die Eltern.
4. **Fehler werden benannt, nicht bestraft.** Kein Summer, kein „falsch".
5. **Keine Belohnungsschleifen.** Keine Punkte, keine Zufallsfanfaren. Das
   Protokoll ist ein Tagebuch, keine Lernstatistik — es gibt bewusst
   **keine** Trefferquoten und keine Prozentwerte.
6. **Vorhersagbar.** Gleiche Figur, gleiche Reaktion.
7. **Kurz, mit Ende.** Nach `ruhe_nach_min` ohne Handlung wird das Gerät still
   und ruft nie von sich aus.
8. **Lautstärke hart gedeckelt.** `lautstaerke_max` ist eine Obergrenze, die die
   Firmware nicht überschreiten darf, auch nicht über die Knöpfe.

Die Spiele selbst, mit Ablauf, Förderziel und Begründung in einfacher Sprache,
stehen in `src/homepi_kinderzimmer/spiele.py`. Die Website zeigt genau diese
Texte. **Neue Spielart = Eintrag dort + Firmware.** Ein Spiel ist erst
`bereit`, wenn die Firmware es kann.

| Phase | Alter | Spiele | Stand |
|---|---|---|---|
| 1 Ich bewirke etwas | 5–9 Monate | Licht und Klang, Vertraute Stimmen | **bereit** |
| 2 Dinge verschwinden nicht | 8–18 Monate | Kuckuck, Wer macht was? (Tierlaute) | **bereit** |
| 3 Ich ordne die Welt | 1½–3 Jahre | Farben, Formenbox, Rituale, Hörfiguren | geplant |
| 4 Ich denke mit | 3–6 Jahre | Mengen, Echo, Gefühle, Anlaute | geplant |

---

## Was wo liegt

| Datei | Inhalt |
|---|---|
| `spiele.py` | Spielkatalog: feste Daten, keine Datenbank |
| `dienst.py` | Regeln: UID, WAV-Prüfung, Lieder, Abendwahl, Stand, Protokolltexte |
| `speicher.py` | Tabellen lesen und schreiben |
| `router.py` | Elternseite (Anmeldung) und Geräteseite (Token) |
| `geraet.py` | Prüfung des Gerätetokens |
| `geschichten/` | Gute-Nacht-Geschichten, eigene Schichten, siehe unten |

### Zwei Arten von Aufrufern

`zugang=Zugang.SELBST`: Das Artefakt prüft selbst, denn das Gerät hat kein
Benutzerkonto.

- **Eltern** — alle Pfade außer `/geraet/…`. Lesen braucht `leser`, Ändern
  braucht `nutzer`, Geräte verwalten braucht `verwalter`.
- **Gerät** — `/geraet/…` mit `Authorization: Bearer <token>`. Das Token
  entsteht beim Anlegen des Geräts, wird **einmal** angezeigt und liegt nur
  als SHA-256 in der Datenbank — wie ein Sitzungstoken.

`tests/unit/test_anmeldung.py` geht jede Route durch und verlangt eine der
beiden Prüfungen. Ein neuer Endpunkt ohne Prüfung lässt den Test scheitern.

---

## Gute-Nacht-Geschichten

Stichwort, Art, Länge und Stimme hinein, Geschichte zum Lesen oder Hören
heraus. Der Weg ist fest:

1. **Gemini schreibt** nach Altersstufe (`STUFEN`) und Art (`ARTEN`).
2. **Ein zweites Gemini-Modell liest gegen**, sechs Punkte, jeder mit Urteil.
   Ein anderes, damit nicht dasselbe seine eigenen Fehler durchwinkt. Die Länge
   zählt der Code.
3. Ist etwas offen, **überarbeitet** das erste, und das zweite liest erneut,
   höchstens zweimal. Was dann noch offen ist, steht im Bericht.
4. **Ihr lest, ändert, gebt frei.** Ohne Freigabe wird nichts vertont. Wer den
   Text ändert, nimmt Freigabe und Ton zurück.
5. **Vertont wird** einmal, der Ton liegt als MP3 in der Datenbank.

**Keine Geschichte kostet Geld.** Das ist Vorgabe: Dienste, die je Aufruf
abrechnen, kommen hier nicht hinein. Alle drei Gemini-Modelle haben ein
Gratis-Kontingent, und am Google-Projekt hängt keine Abrechnung.

| Datei | Inhalt |
|---|---|
| `geschichten/dienst.py` | Pädagogik, Aufträge an die KIs, nächster Schritt |
| `geschichten/ki.py` | Gespräch mit Gemini |
| `geschichten/stimmen.py` | Die dreißig Stimmen |
| `geschichten/proben.py` | Hörproben: jede Stimme einmal |
| `geschichten/ton.py` | Gesprochene Stücke, Pausen, MP3 |
| `geschichten/ablauf.py` | Die Warteschlange |
| `geschichten/zugang.py` | Der Schlüssel für „Schlüssel & Dienste“ |

Was dabei gilt:

- **Ein Schlüssel für alles**, aus Google AI Studio. Er beginnt mit `AQ.` und gilt
  nur für Gemini. „Cloud Text-to-Speech“ weist ihn mit 401 ab, auch wenn die
  Stimmen dort gleich heißen.
- **Eine Geschichte nach der anderen.** Bestellen heißt einreihen (`wartet`).
  Zuerst kommt, was schon begonnen war, dann Freigegebenes, dann Neues
  (`speicher.schlange`).
- **Leeres Kontingent ist kein Fehler der Geschichte** (`ki.Pause`): Sie bleibt in
  der Schlange, und die Seite sagt, bis wann. Die Minutengrenze wartet `ki.py`
  selbst ab. Schreiben und Vorlesen pausieren getrennt, denn jedes Modell hat
  sein eigenes Kontingent.
- **Ist ein Modell leer oder überlastet, springt das andere ein**
  (`ki._mit_reserve`), beim Schreiben, Gegenlesen und Vorlesen. Nur eine
  abgelehnte Anfrage geht nicht weiter. Im Normalfall lesen zwei verschiedene
  Modelle; mit Reserve kann es dasselbe sein.
- **Zwei Stimmmodelle** (`ki.STIMMMODELLE`): Das zweite liest, wenn das erste für
  heute leer ist. Hörproben kommen immer vom zweiten, damit das Aussuchen der
  Stimme keine Geschichte kostet.
- **Neustart:** `naechster_schritt` liest den Stand aus der Datenbank, und die
  Aufgabe `geschichten` weckt die Schlange beim Start und alle zwei Minuten.
- **Wenige, lange Anfragen beim Vorlesen** (`sprechstuecke`), denn jede zählt.
  `klingt_vollstaendig` misst, ob die Länge zum Text passt.
- **Jede Hörprobe kostet genau eine Anfrage**, alle Stimmen sprechen `proben.SATZ`
  und liegen danach in `kinderzimmer_stimmproben`. Fehlende holt die Aufgabe
  `geschichten` selbst, wenn keine Geschichte ansteht, höchstens `AM_TAG` in
  24 Stunden. Wer den Satz ändert, leert die Tabelle, sonst passt er nicht mehr
  bei allen.
- **Selbst vorgelesen** (`kinderzimmer_geschichten_lesungen`): Die Familie liest
  den Text ein oder lädt eine Datei hoch, ganz ohne Google. Umgerechnet wird im
  Browser, der Pi macht ein MP3 daraus. Solche Aufnahmen löscht nur ein Mensch,
  auch wenn der Text sich ändert: Googles Stimme lässt sich neu holen, Omas
  nicht. Namen der Familie stehen in den Einstellungen, nie im Code.
- **Gemma ist keine Reserve** (probiert am 16.12.2026): Das 26B-Modell schrieb
  Wortsalat, das 31B-Modell antwortete nicht.
- **Kein Name, kein Geburtsdatum an Google.** Nur Thema, Alter in Monaten, Text.
- Ohne Schlüssel ausprobieren: `dev/geschichten_attrappe.py`.

### Heute Abend (die Figur „Gute Nacht“)

Auf der Startseite sucht ihr jeden Abend eine vertonte Geschichte aus: den
KI-Ton oder eine eigene Lesung (`GET /abend/angebot`, `PUT /abend`,
`DELETE /abend`). Die Wahl liegt in `kinderzimmer_abend`, eine einzige Zeile.
Sie steht als zusätzliche Datei im Manifest (`art: "geschichte"`,
`typ: "mp3"`), und `abend` nennt ihre `id`. Eine Figur mit `art: "geschichte"`
spielt genau diese Datei. Wird die Geschichte neu geschrieben oder die Lesung
gelöscht, ist die Wahl weg (Fremdschlüssel mit CASCADE, Ton auf `NULL`).

Das bleibt `format: 1`: Die neuen Felder sind optional, eine alte Firmware
überliest sie.

---

## Geräteschnittstelle (Vertrag mit der Firmware)

Format `1`. Ändert sich etwas Inkompatibles, steigt `format`. Eine Firmware,
die ein höheres Format sieht, behält ihren alten Stand und meldet das.

### Ablauf

1. **Start:** `GET /kinderzimmer/geraet/stand` → Manifest.
2. Dateien mit unbekannter oder geänderter `sha256` einzeln holen:
   `GET /kinderzimmer/geraet/dateien/{id}`. Erst in einen Zwischenordner,
   dann umschalten, wenn alles da ist.
3. **Während des Spiels:** Ereignisse live senden,
   `POST /kinderzimmer/geraet/ereignisse`. Ohne Verbindung puffern und beim
   nächsten Erfolg nachsenden.
4. Jede Antwort auf Ereignisse trägt `stand`. Weicht er vom eigenen ab, gleicht
   das Gerät ab, **sobald gerade kein Spiel läuft** — nie mitten im Spiel.

5. **In Spielpausen** fragt die Box einmal je Minute nach, mit
   `If-None-Match: "<stand>"`. Ist nichts neu, antwortet der Pi `304` ohne
   Inhalt. So ist die Abendgeschichte da, bevor die Figur aufgelegt wird,
   auch wenn niemand gespielt hat.

### Manifest

```json
{
  "format": 1,
  "stand": "9f2c4a1b0e7d3c55",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "stimmen", "finden"],
    "lob": "<aufnahme-id>|null",
    "knoepfe": [{"nummer": 1, "farbe": "#FFB000", "klang": "<aufnahme-id>|null",
                 "stimme": "<aufnahme-id>|null", "symbol": "Kuh|null",
                 "plaettchen": "<symbol-id>|null", "eigener_klang": "<aufnahme-id>|null"}]
  },
  "symbole": [{"id": "<symbol-id>", "name": "Kuh", "klang": "<aufnahme-id>|null"}],
  "figuren": [
    {"uid": "04A1B2C3D4E5F6", "name": "Oma", "art": "familie",
     "farbe": null, "form": null, "menge": null,
     "stimme": "<aufnahme-id>|null", "klang": "<aufnahme-id>|null"}
  ],
  "dateien": [{"id": "<aufnahme-id>", "sha256": "…", "bytes": 88244, "dauer_ms": 2000,
               "titel": "Mama sagt Hallo", "art": "stimme|klang|lied|geschichte",
               "typ": "wav|mp3"}],
  "abend": "<datei-id>|null"
}
```

- `stand` ist eine Prüfsumme über alles andere, kein Zähler. Gleicher Inhalt
  ergibt denselben Stand, egal wie oft gespeichert wurde.
- `dateien` enthält **jede** Aufnahme, mit Titel und Art: Das Elternpult
  belegt Knöpfe daraus, auch mit Aufnahmen, die noch nirgends liegen. Das
  kostet Flash auf der Box (rund 12,9 MB frei); bei sehr vielen langen
  Aufnahmen wird das die Grenze.
- **Belegung je Spiel:** `klang` gilt bei Licht und Klang, `stimme` bei
  Vertraute Stimmen. Farbe und Symbol gehören dem Knopf, nicht dem Spiel.
- UIDs: Großbuchstaben in Hex ohne Trenner, 4, 7 oder 10 Byte.
- **Symbole auf den Knöpfen** (Plättchen mit Magnet, austauschbar): Klebt ein
  Symbol auf einem Knopf, steht im Manifest schon **dessen** Klang unter
  `klang`, und `symbol` nennt seinen Namen (für Log und Pult). Die Firmware
  muss von Symbolen nichts wissen, um zu spielen. Ein neu gemischter oder
  umgesteckter Knopf ändert den `stand` wie jede andere Änderung.
- **Umstecken am Elternpult:** `plaettchen` ist die Kennung des Plättchens auf
  dem Knopf, `eigener_klang` der Klang ohne Plättchen, `symbole` alle
  Plättchen (nach Namen). Damit steckt die Box ein Plättchen um, ohne den Pi
  zu fragen: Der Knopf bekommt den Klang des Plättchens, ein Knopf, der es
  vorher trug, wieder seinen eigenen. Jedes Plättchen gibt es nur einmal.
- **`lob`** ist die Aufnahme nach einem gefundenen Plättchen bei „Hör und
  finde“, `null` = nur Licht. Immer dieselbe, kein Steigern (Leitlinie 5).
- **Rituale** (`"rituale"` in `spiele_aktiv`): Figuren mit `art: "ritual"`
  (spielen ihren `klang`, sonst ihre `stimme`, etwa das Zähneputzlied) und
  `art: "geschichte"` (spielen `abend`) laufen **in jedem Spiel**, egal was am
  Pult gewählt ist. Wegnehmen hält an, Zurücklegen spielt an derselben Stelle
  weiter. Rituale sind kein Startspiel und stehen am Pult nicht zur Wahl.

### Audioformat

WAV, PCM, 16 Bit, **mono, 22 050 Hz**, höchstens 30 Sekunden. Der Browser
schneidet Stille ab, gleicht die Lautheit an und rechnet um, bevor er hochlädt.
Der Pi lehnt alles andere ab. Damit braucht die Firmware keinen Decoder: Sie
schiebt die Samples direkt an den MAX98357A.

Rechnung: 44 KB je Sekunde. Bei rund 10 MB freiem Flash sind das knapp vier
Minuten, also gut 70 Clips von drei Sekunden. Für Phase 1 und 2 reicht das.

**Lieder und die Abendgeschichte sind MP3** (`typ: "mp3"`), mono, 24 kHz,
64 kbit/s, also 8 KB je Sekunde. Ein Lied (Aufnahmeart `lied`) lädt der
Browser als WAV mit 24 kHz hoch, höchstens 10 Minuten. Der Pi rechnet es mit
lameenc um, wie die Geschichten. Die Firmware dekodiert mit libhelix und
erkennt WAV an `RIFF`, sonst MP3. Ein Lied bleibt ein Lied: Zwischen `lied`
und `stimme`/`klang` lässt sich die Art nicht wechseln.

Beim Abgleich liegen alte und neue Abendgeschichte kurz nebeneinander im
Flash. Eine Geschichte von zehn Minuten sind rund 4,8 MB.

### Ereignisse

```json
{
  "start": 17, "jetzt_ms": 912345, "firmware": "0.1.0", "stand": "9f2c4a1b0e7d3c55",
  "ereignisse": [
    {"nr": 1, "ms": 1200, "zeit": "2026-11-20T08:15:02+01:00", "art": "start"},
    {"nr": 2, "ms": 5400, "zeit": null, "art": "knopf", "knopf": 1},
    {"nr": 3, "ms": 9100, "zeit": null, "art": "figur_auf", "uid": "04A1B2C3D4E5F6"}
  ]
}
```

| Feld | Bedeutung |
|---|---|
| `start` (Kopf) | Startzähler des Geräts, steigt bei jedem Einschalten |
| `start` (Ereignis) | nur bei Nachgereichtem aus einem früheren Start, sonst weglassen |
| `nr` | laufende Nummer innerhalb eines Starts |
| `ms` | Millisekunden seit dem Start, als es geschah |
| `zeit` | Uhrzeit, falls NTP schon lief, sonst `null` |
| `jetzt_ms` | Millisekunden seit dem Start beim Absenden |

`art`: `start`, `knopf` (+`knopf`), `figur_auf` / `figur_ab` (+`uid`),
`spiel` (+`spiel`), `ruhe`, `abgleich`, `belegung` (+`knopf`, `spiel`,
`aufnahme` oder `null` für leer), `plaettchen` (+`knopf`, `symbol` oder
`null` für abgenommen), `frage` (+`knopf`, `symbol`: „Hör und finde“ hat am
Elternpult danach gefragt; nur fürs Tagebuch).

**`belegung` ändert die Einstellungen.** Das Elternpult belegt einen Knopf an
der Box; die Box spielt sofort damit und meldet es. Der Pi übernimmt nur
**neu eingefügte** Ereignisse, damit ein Doppelt-Senden nach einer späteren
Änderung auf der Website diese nicht zurückdreht. Unbekannte Spiele, Knöpfe
oder Aufnahmen und ein Klang auf einem Knopf mit Symbol werden übergangen.
**`plaettchen` ebenso:** Der Pi steckt das Plättchen um (und nimmt es dem
anderen Knopf ab); unbekannte Knöpfe oder Plättchen werden übergangen.
`belegung` und `plaettchen` gelten in der Reihenfolge, in der sie kamen.

**Doppelt senden ist harmlos.** `(gerät, start, nr)` ist eindeutig, und ein
zweites Mal wird stillschweigend übergangen. Die Antwort sagt, wie viele neu
waren. Ohne `zeit` rechnet der Pi aus `jetzt_ms - ms` zurück, aber nur für
Ereignisse aus dem **laufenden** Start. Ereignisse aus einem früheren Start ohne
Uhrzeit stehen mit „Zeit unbekannt" im Protokoll.

Antwort: `{"neu": 2, "doppelt": 1, "stand": "…"}`

---

## Hardware (Stand 29.11.2026)

ESP32-S3 DevKitC-1 N16R8 (16 MB Flash, 8 MB PSRAM), PN532, MAX98357A mit
Lautsprecher, Mikroschalter unter gedruckten Knöpfen, eine WS2812B je Knopf.

**Elternpult:** ein eigenes Gerät, das Elegoo-Display mit 2,8 Zoll und eigenem
ESP32 (LCDwiki E32R28T, Controller ILI9341). Es hängt an keinem Kabel des
Spielgeräts, sondern funkt per ESP-NOW, signiert mit einem gemeinsamen
Schlüssel. So bleibt es außer Reichweite des Kindes (Leitlinie 3). Es zeigt den
Zustand und stellt Spielwahl, Ton, Licht und Ruhe ein, immer nur unterhalb der
Grenzen vom Pi. Der Pi bekommt davon nur, was ins Protokoll passt: `spiel` und
`ruhe`. Firmware: `firmware/kinderzimmer` (Spielgerät) und
`firmware/elternpult`.

---

## Prüfen

```bash
cd modules/kinderzimmer
uv run ruff format --check . && uv run ruff check . && uv run mypy
DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m 'not smoke' --cov
cd ../../services/web && npx vitest run src/module/kinderzimmer
```

## Ausrollen

Neue Tabellen legt in Produktion `homepi schema anlegen` an (siehe
`docs/04-runbook.md`). Zuletzt neu: `kinderzimmer_abend` (Dezember 2026) -
vor dem Ausrollen einspielen. Spalten in bestehenden Tabellen brauchen eine Migration
unter `scripts/migrationen/`.
