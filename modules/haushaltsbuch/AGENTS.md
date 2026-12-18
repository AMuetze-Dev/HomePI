# Artefakt „haushaltsbuch" — Auftrag für den Agenten

Dieses Artefakt ist **gefüllt und läuft**. Was es kann und warum es so
entschieden ist, steht in [README.md](README.md); dieser Text beschreibt, wie
hier gearbeitet wird und was noch aussteht.

Lies zuerst [`../../docs/06-artefakte.md`](../../docs/06-artefakte.md) — dort
steht, warum ein Artefakt ein Modul im Gateway ist und kein eigener Container.

## Stand (18.12.2026) - Bank direkt (PSD2, Etappe 2)

Nur lesend über Enable Banking (AIS). Jede Person legt dort **ihre eigene**
kostenlose App an ("Activate by linking accounts", eigene Konten verknüpft)
und hinterlegt App-ID und .pem in der Oberfläche; der Schlüssel liegt mit
Fernet (`HOMEPI_SCHLUESSEL`) verschlüsselt in der Datenbank und wird nie
zurückgegeben. Drei neue Tabellen (`bankapps`, `bankzugaenge`,
`psd2_konten`) - **vor** dem Ausrollen anlegen, keine Migration.

| Datei | Rolle |
|---|---|
| `psd2.py` | rein: Umsatz → `RoheBuchung`, Fingerabdruck aus `entry_reference`, Gläubiger-ID/Mandat aus dem Zweck, Abrufbeginn, Saldo, Freigabezustand, erlaubte Rückkehradresse, Kontoname |
| `enablebanking.py` | Client: JWT (RS256, von Hand), Banken, Auth, Sitzung, Umsätze (blättert), Salden; Fehler als deutsche Sätze |
| `bankspeicher.py` | App, Zugänge, Konto-Zuordnung (uid → bankkonto) |
| `uebernahme.py` | gemeinsamer Weg für Datei **und** Bank: Fingerabdruck, dann (Tag, Betrag) gegen die andere Quelle, dann zuordnen |
| `bankabruf.py` | Rückkehr einlösen, abrufen, `nachts` (05:30, `Aufgabe` im Gateway) |
| `bankrouter.py` | `/bank`: Stand, App setzen/entfernen, Banken, verbinden, Rückkehr, abrufen, trennen |

* **Rückkehr**: Die Bank schickt nach `/modul/haushaltsbuch/buchungen?code&state`
  zurück. Gespeichert ist nur der Hash des `state`; die Zeile wird beim
  Einlösen `FOR UPDATE` gesperrt - zwei gleichzeitige Rückkehren ergeben
  200 und 409, nicht zwei Sitzungen. Die Oberfläche merkt sich eingelöste
  Codes zusätzlich (StrictMode hängt in der Entwicklung doppelt ein).
* **Doppelte**: PSD2 untereinander über `entry_reference`; gegen Datei-Buchungen
  über (Tag, Betrag) als Multimenge in beiden Richtungen. Erster Abruf: 365
  Tage, oder ab dem letzten Datei-Tag; danach 7 Tage Überlappung.
* **Rate-Limit**: Banken lassen ohne den Kunden etwa vier Abrufe am Tag zu.
  Nachts einer, "Jetzt abrufen" auf Knopfdruck - nicht automatisch öfter.
* **Abgelaufen**: `EXPIRED_SESSION` setzt `gueltig_bis` auf jetzt. Sieben Tage
  vorher warnt der Überblick; erneuern kann nur, wer freigegeben hat.
* Kein Zahlungsendpunkt: `test_kein_zahlungsendpunkt_im_code` sucht im Paket
  nach `/payments`, `payment_type`, `"PIS"`.
* Lokal durchklicken: `HAUSHALTSBUCH_EB_ADRESSE=http://127.0.0.1:<port>` auf
  einen Nachbau zeigen lassen; nur dann ist eine http-Bankadresse erlaubt.

Offen: Depots mit Kursdienst.

## Stand (17.12.2026, später) - Vorschläge, Jahr, Statistik

Ohne Bank, ohne KI, alles bei jeder Anfrage neu aus den Buchungen gerechnet.
Eine neue Tabelle (`vorschlaege_ignoriert`, nur Schlüssel) - wieder
`homepi schema anlegen` **vor** dem Ausrollen, keine Migration.

| Datei | Rolle |
|---|---|
| `auswertung.py` | rein: `vorschlaege`, `annahme`, `regel_fuer`, `jahresstand`, `statistik` und je ein `…_ohne_zahlen` |
| `auswertungsrouter.py` | `GET /vorschlaege`, `POST /vorschlaege/annehmen`, `POST /vorschlaege/ignorieren`, `GET /jahr`, `GET /statistik` |

* **Vorschläge**: Gruppe nach Gläubiger-ID+Mandat, sonst IBAN, sonst Name,
  getrennt nach Richtung. Rhythmus aus den jüngsten sechs Abständen (28-35,
  85-97, 175-190, 355-375 Tage), mindestens drei Buchungen (jährlich zwei),
  Betrag der letzten drei ±5 % (Energie ±15 %). *Geändert*: Buchungen eines
  Postens, letzte weicht >3 % ab. *Entfallen*: zwei Rhythmen ohne Buchung -
  gemessen am **jüngsten Buchungstag**, nicht am Kalender, sonst meldet jede
  Einlesepause falsche "entfallen".
* **Annehmen** rechnet die Vorschläge neu und sucht den Schlüssel - der
  Client schickt keine Beträge. Neu legt Posten **und** Regel an (danach
  `_alle_neu_zuordnen`), geändert setzt den Betrag, entfallen stellt den
  Posten still statt ihn zu löschen. Fehlt das Konto, nimmt es das Konto des
  Bankkontos; fehlt auch das, 422 "Konto fehlt".
* **Schlüssel** sind Hashes (≤ 40 Zeichen): neu über die Gruppe, geändert über
  Posten+Betrag, entfallen über Posten+letzten Tag. Ändert sich das, kommt ein
  ignorierter Vorschlag wieder - gewollt.
* **Statistik** zählt nur volle Monate mit Buchungen; der laufende Monat nur
  bei den Auffälligkeiten (Budget >110 %, drei Monate >8 % über dem Mittel
  der sechs davor, Einzelbuchung >3× Median, Posten >3 % daneben).
* Oberfläche: Detailliert hat jetzt *Monat · Jahr · Statistik*; Vorschläge
  stehen im Monat zwischen festen Posten und Buchungen, Einfach zeigt nur
  einen Hinweis. Im Säulendiagramm sind Einnahmen ein Strich und Ausgaben ein
  Balken - Form statt zweiter Farbe; rot nur, wenn Einnahmen da waren und
  die Ausgaben darüber liegen.

Offen: PSD2-Abruf (Enable Banking - wartet auf die eigenen EB-Apps),
Depots mit Kursdienst. *(PSD2: erledigt, siehe oben.)*

## Stand (17.12.2026) - Buchungen, Etappe 1

Neu und neben dem Plan, ohne eine bestehende Tabelle anzufassen: echte
Umsätze. Fünf Tabellen (`bankkonten`, `buchungen`, `regeln`, `budgets`,
`ansichten`), die `homepi schema anlegen` anlegt - keine Migration nötig, aber
**vor** dem Ausrollen einspielen, sonst ist die API ein bis zwei Minuten weg.

| Datei | Rolle |
|---|---|
| `einlesen.py` | rein: CSV (DKB, Consorsbank, C24, englisch) und camt.053 → `RoheBuchung` mit Fingerabdruck. XML ohne DOCTYPE/ENTITY |
| `abgleich.py` | rein: Zuordnung (Gläubiger-ID → Regel → eigene IBAN → Betrag+Tag eines Postens → Händlerliste → offen) und `monatsstand` |
| `buchungsspeicher.py` / `buchungsrouter.py` | I/O und HTTP dazu; der Router hängt am Router des Plans |

* **Keine KI, keine Schätzung.** Jede Zuordnung trägt ihren Grund (`Art`), und
  die Oberfläche zeigt ihn. Was von Hand zugeordnet ist (`hand`), überschreibt
  keine spätere Regel.
* **Zahlen ausblenden passiert im Backend** (`?zahlen=false` → alle
  Eurofelder `null`), damit auch der Netzwerk-Mitschnitt nichts verrät.
* **Ansicht je Benutzer**, Daten je Haushalt: beide Verwalter sehen dasselbe.
* **Dateien kommen als Base64 im JSON**, weil das Gateway kein
  `python-multipart` hat.
* Oberfläche: `ueberblick` (Einfach / Detailliert, Startfläche) und
  `buchungen` (einlesen, zuordnen, Budgets, Konten, Regeln).

Offen damals: PSD2-Abruf, Dauerposten-Vorschläge, Jahr und Statistik,
Depots - Vorschläge, Jahr und Statistik sind inzwischen da (siehe oben).

## Stand (15.11.2026)

Gebaut: Personen, Konten, Kategorien und Posten mit vollem CRUD; der
Monatsplan mit Aufteilung nach Gewichten, Rücklagen und Sparquote je Person;
die **Anlage aus dem Überschuss**; das Flussbild als Sankey; vier Flächen in
der Oberfläche. 86 Artefakt-Tests (96 % Zeilen), 87 Tests der Oberfläche.

**Die Anlage ist die jüngste Entscheidung und die mit den meisten Fallen.**
Ein Posten mit `anlage_gewicht` hat keinen eigenen Betrag: Er bekommt seinen
Anteil an dem, was seiner Person nach allen Kosten und nach ihrem `sockel`
übrig bleibt. Daraus folgt dreierlei, und wer eines davon übersieht, baut
einen stillen Fehler ein:

* **Zwei Durchgänge, nicht einer.** `dienst.anlagebetraege` rechnet den
  Haushalt zuerst *ohne* die Anlageposten durch — ihr Topf ist das Ergebnis.
  Mit ihnen liefe die Rechnung im Kreis. Beide Durchgänge teilen sich
  `_durchrechnen`; wer dort etwas ändert, ändert beide.
* **Wer den Betrag braucht, muss ihn erfragen.** `posten.betrag` ist null.
  Monatsplan *und* Flussbild holen sich die Zahl aus `anlagebetraege` — ein
  dritter Ort, der `monatsrate` direkt aufruft, zeigt stillschweigend null.
* **Ein Anlageposten gehört zu einer Person.** Auf einem gemeinschaftlichen
  Konto gibt es keinen Überschuss, aus dem er schöpfen könnte;
  `speicher._anlage_ordnen` weist das ab und setzt Betrag und Rhythmus
  zurück. Die Regel steht dort und nicht im Schema, weil beide Wege hinein —
  Anlegen und Ändern — dort zusammenlaufen.

Offen, in der Reihenfolge, in der es sich lohnt:

| | |
|---|---|
| **Migrationen** | `homepi schema` legt nur an. Eine neue Spalte in einer bestehenden Tabelle hält das Gateway in Produktion auf `unhealthy` an. Zwei gibt es inzwischen (`personen.sockel`, `posten.anlage_gewicht`), eingespielt mit `scripts/migrationen/2026-11-15-haushaltsbuch-anlage.sql` — die nächste gehört genauso dorthin |
| **Ist gegen Soll** | Das Artefakt kennt keine Kontostände. Ob die Rücklage tatsächlich so hoch ist wie gerechnet, muss man im Online-Banking nachsehen. Ein Feld „Stand am" je Rücklagenkonto wäre der kleinste nützliche Schritt — eine Buchhaltung ausdrücklich nicht |
| **Jahresansicht** | Welcher Monat welche Abbuchungen trägt, steht heute nur je Monat. Eine Zeile über zwölf Monate würde zeigen, wo sich Jahresbeträge häufen |
| **Beispielhaushalt** | `POST /kategorien/grundgeruest` legt die Kategorien an. Ein vollständiger Beispielhaushalt zum Durchklicken fehlt |

**Eine Zusage ist nicht verhandelbar:** ein Betrag, der aufgeteilt wird, muss
in Summe wieder genau der Betrag sein. `dienst.aufteilen` leistet das, und
`tests/unit/test_dienst.py` prüft es. Wer dort rundet, nimmt jemandem jeden
Monat Cent weg, die ein Jahr später niemand mehr zuordnen kann.

---

## 1. Was bereits funktioniert

Nicht neu bauen, nicht umbauen:

| | |
|---|---|
| Anmeldung | Entry Point `homepi.module` in `pyproject.toml` → Gateway findet das Modul beim Start |
| Routing | Router hängt unter `/haushaltsbuch`; Traefik leitet `api.<domain>/haushaltsbuch` dorthin. **`GET /haushaltsbuch/` muss antworten** - daran erkennt der Rauchtest, dass das Modul wirklich eingehängt ist |
| Kachel | Startseite liest `GET /module` und zeigt „Haushaltsbuch" — ohne Frontend-Änderung |
| Zugriff | `zugang=Zugang.GESCHUETZT` in `__init__.py`: nur mit Recht `haushaltsbuch`. Die Prüfung hängt am ganzen Router |
| Health | `/health` und `/info` kommen aus `homepi-core` |
| Fehlerformat | Jeder Fehler wird RFC 9457 `problem+json`. Eigene Fehler erben von `ServiceError` |
| Logging | JSON in Produktion, Text lokal, `X-Request-ID` in jeder Zeile |
| DB-Sitzung | `DbSitzung` aus `homepi_core.deps` — eine Transaktion je Anfrage. Committet **vor** der Antwort; nie selbst committen |
| Testen | fünf Ebenen, Testdatenbank, bekannte Fallen: `docs/12-testen.md` |
| Tabellen | erben von `homepi_core.Base`; das Gateway legt sie beim Start an |

**Du schreibst nie selbst:** FastAPI-App, CORS, Middleware, Health-Endpunkt,
Datenbank-Engine, Logging-Konfiguration, Dockerfile, Compose-Fragment.

---

## 2. Dateien und ihre Rolle

```
modules/haushaltsbuch/
  src/homepi_haushaltsbuch/
    __init__.py    Anmeldung: modul = Modul(id=..., titel=..., router=...)
    schemas.py     Pydantic: was rein- und rausgeht
    modelle.py     SQLAlchemy: Tabellen (löschen, wenn kein DB-Bedarf)
    dienst.py      REINE Fachlogik - keine DB, kein await, keine Fixtures
    speicher.py    DB-Zugriff - kein einziges if
    router.py      HTTP: übersetzt Anfrage ↔ Fachlichkeit, sonst nichts
  tests/
    unit/          läuft immer, ohne DB, Millisekunden
    integration/   Marker `integration`, braucht Postgres

services/web/src/module/haushaltsbuch/
  api.ts                 typisierter Zugriff auf das Backend
  HaushaltsbuchSeite.tsx    die Oberfläche
  HaushaltsbuchSeite.module.css
```

### Die Trennung ist nicht verhandelbar

`dienst.py` enthält die Entscheidungen und ist rein. `speicher.py` macht I/O
und entscheidet nichts. `router.py` übersetzt.

Der Grund ist messbar: Unit-Tests laufen dadurch in Millisekunden, und nur
deshalb benutzt man die rot-grün-Schleife wirklich. Sobald eine
Fallunterscheidung in `speicher.py` oder `router.py` rutscht, braucht ihr Test
eine Datenbank — und ab da wird nicht mehr getestet, sondern geklickt.

---

## 3. Ablauf

### 3.1 Vertrag zuerst

Schreibe `schemas.py`. Was geht rein, was kommt raus, welche Werte sind
zulässig. Pydantic-Validierung wird automatisch zu `422` mit Feldnamen.

### 3.2 Fachlogik testgetrieben

1. Test in `tests/unit/test_dienst.py` schreiben und **scheitern sehen**
2. einfachste Änderung in `dienst.py`, die ihn grün macht
3. aufräumen, Tests bleiben unverändert

```bash
make dev N=haushaltsbuch              # Gateway lädt nur dieses Artefakt
cd modules/haushaltsbuch && uv run ptw . --now
```

Für die Oberfläche in einem zweiten Fenster:

```bash
make tdd-web N=haushaltsbuch
```

### 3.3 Persistenz

Tabellen in `modelle.py` (erben von `Base`), Zugriff in `speicher.py`.
Integrationstests gegen die Datenbank `test`:

```bash
make dev                       # Umgebung läuft
cd modules/haushaltsbuch
DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m ''
```

### 3.4 Endpunkte

`router.py`. Regeln:

- `summary=` bei jedem Endpunkt — die generische Ansicht im Frontend zeigt ihn
- feste Pfade **vor** parametrisierte, sonst liest FastAPI `/zusammenfassung`
  als UUID und antwortet `422`
- Fehler über eigene `ServiceError`-Klassen, nie `HTTPException`
- Rückgabetypen annotieren, sonst fehlt das OpenAPI-Schema

### 3.5 Oberfläche

`api.ts` erweitern, dann die Seite. Zugriff über Rollen und sichtbaren Text,
nie über CSS-Klassen. Nur Tokens aus `src/styles/tokens.css` — kein fester
Farbwert, keine feste Pixelzahl. Bausteine aus `src/ui`:
`Knopf`, `Karte`, `Feld`, `Etikett`, `Hinweis`, `Leerzustand`, `Platzhalter`.

Details: [`../../docs/08-design.md`](../../docs/08-design.md).

---

## 4. Abnahmekriterien

Fertig ist das Artefakt, wenn **alles** davon zutrifft:

```bash
# Backend
cd modules/haushaltsbuch
uv run ruff format --check . && uv run ruff check . && uv run mypy
DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m ''

# Frontend
cd services/web
npx prettier --check src && npx eslint . && npm run typecheck && npm run test:coverage

# Zusammenspiel
make dev && make smoke
```

Kürzer, solange du nur an diesem Artefakt arbeitest:

```bash
make test-modul N=haushaltsbuch
```

| Kriterium | Schwelle |
|---|---|
| Coverage Backend | ≥ 85 % |
| Coverage Frontend | ≥ 85 % Zeilen, ≥ 80 % Zweige |
| `mypy --strict` | keine Fehler |
| `GET /module` | `haushaltsbuch` mit `status: "bereit"` (angemeldet) |
| `GET /haushaltsbuch/` ohne Cookie | 401 — nicht 200 |
| Rauchtests | grün |

Zusätzlich, was kein Werkzeug prüft:

- [ ] Jeder Ladezustand hat einen Platzhalter, keinen Layoutsprung
- [ ] Der Erstzustand erklärt, was als Nächstes zu tun ist
- [ ] Fehlermeldungen des Backends erreichen den Benutzer wörtlich, nicht als
      „Fehler 409"
- [ ] Ein fehlgeschlagenes Formular behält seine Eingabe
- [ ] Bei 375 px Breite ist alles erreichbar, ohne horizontal zu scrollen
- [ ] Der `zugang` ist bewusst gesetzt. `GESCHUETZT` ist die Voreinstellung und
      meistens richtig; `OEFFENTLICH` macht das Artefakt für **jeden** sichtbar

---

## 5. Ausrollen

```bash
git commit && git push          # CI prüft
homepi deploy -s haushaltsbuch    # Pipeline baut arm64, Pi zieht
```

Die Kachel erscheint danach von selbst — bei allen, die ein Recht dafür haben:

```bash
homepi benutzer recht <name> haushaltsbuch nutzer
```

---

## 6. Häufige Fehler

| Symptom | Ursache |
|---|---|
| Kachel fehlt | Entry Point in `pyproject.toml` falsch, oder Modul nicht als Abhängigkeit im Gateway |
| `status: "fehler"` im Manifest | Import wirft. Grund steht in der Kachel und im Log |
| `422` statt Treffer | parametrisierte Route steht vor der festen |
| `RuntimeError: keine DATABASE_URL` | Unit-Test benutzt `DbSitzung`; das gehört in `tests/integration/` |
| Leere Tabelle nach Neustart | `DB_SCHEMA_ANLEGEN=false`. Lokal `true`, in Produktion braucht es eine Migration |
| Endpunkt fehlt in generischer Ansicht | `summary=` oder Rückgabetyp fehlt |
