# 09 — Ein Artefakt bauen

Vom leeren Verzeichnis bis zur Kachel auf dem Pi. Warum ein Artefakt ein Modul
im Gateway ist und kein eigener Container, steht in
[06-artefakte.md](06-artefakte.md) — hier geht es nur ums Wie. Wer das
Artefakt am Ende sehen darf, steht in [11-anmeldung.md](11-anmeldung.md).

## Erzeugen

```bash
homepi new messwerte --titel "Messwerte" --beschreibung "Zahlen aus dem Haus"
```

| Option            | Wirkung                                                         |
| ----------------- | --------------------------------------------------------------- |
| `--modus service` | eigener Container statt Modul im Gateway                        |
| `--no-web`        | ohne eigene Oberfläche — die generische Ansicht reicht zunächst |
| `--no-db`         | ohne `modelle.py`, `speicher.py` und Integrationstests          |
| `--titel`         | Beschriftung der Kachel (Standard: aus dem Namen)               |
| `--force`         | vorhandene Dateien überschreiben                                |

Entsteht:

```
modules/messwerte/
  AGENTS.md                  der Auftrag - für Agenten die wichtigste Datei
  pyproject.toml             Entry Point homepi.module
  src/homepi_messwerte/
    __init__.py              modul = Modul(id=…, titel=…, router=…)
    schemas.py               Vertrag nach außen
    modelle.py               Tabellen (erben von homepi_core.Base)
    dienst.py                REINE Fachlogik
    speicher.py              DB-Zugriff
    router.py                HTTP
  tests/unit/                läuft immer, ohne DB
  tests/integration/         Marker `integration`

services/web/src/module/messwerte/
  api.ts  MesswerteSeite.tsx  MesswerteSeite.module.css  MesswerteSeite.test.tsx
```

Die Kennung ist Kleinbuchstaben, Ziffern, Bindestriche. Vergeben sind die
Pfade des Gateways und die Namen seiner Pakete — `auth`, `health`, `info`,
`module`, `docs`, `redoc`, `core`, `gateway`, `pruefdienst`. Ein Artefakt
`auth` hinge seine Pfade neben die Anmeldung; `homepi new` und das Gateway
lehnen sie ab (`VERGEBEN` in `homepi_core/modules.py`).

Automatisch mit eingetragen:

- `services/gateway/pyproject.toml` → Abhängigkeit und `tool.uv.sources`
- `services/web/src/module/register.ts` → verzögerter Import (`lazy`) und Eintrag in `OBERFLAECHEN`

Der Gateway-Eintrag ist der Punkt, an dem es am häufigsten klemmt: ohne ihn
lädt niemand den Entry Point, und die Kachel fehlt kommentarlos.

## In Betrieb nehmen

```bash
cd services/gateway && uv sync    # Modul in die Umgebung holen
make dev
```

Artefakte sind per Voreinstellung verschlossen. Einmalig ein Konto anlegen,
sonst bleibt die Startseite beim Anmeldeformular:

```bash
export DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/app'
cd packages/homepi-core
uv run homepi benutzer anlegen entwickler --artefakt messwerte --rolle verwalter
```

Danach zeigt `http://localhost:5173` nach der Anmeldung die Kachel, und
`GET /module` listet das Artefakt mit `status: "bereit"`. Ist die Liste leer,
fehlt das Recht — nicht das Artefakt.

## Bauen

### Vertrag zuerst

`schemas.py`. Pydantic-Validierung wird automatisch zu `422` mit Feldnamen —
das Frontend kann sie unverändert anzeigen.

### Fachlogik testgetrieben

Was wo geprüft wird und warum, steht vollständig in
[12-testen.md](12-testen.md). Hier nur der Takt:

```bash
cd modules/messwerte && uv run ptw . --now
```

Rot, grün, aufräumen. Alles, was entscheidet, gehört in `dienst.py` und bleibt
rein. Sobald ein Test dort eine Datenbank braucht, ist die Logik an der
falschen Stelle.

### Persistenz

Tabellen in `modelle.py`, Zugriff in `speicher.py`. Integrationstests:

```bash
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
  uv run pytest -m 'not smoke'
```

Niemals `app`: die Tests legen Tabellen an und löschen sie wieder. Die
angegebene Datenbank ist dabei nur die Vorlage — jeder Lauf bekommt eine
eigene. Alles dazu in [12-testen.md](12-testen.md).

### Endpunkte

`router.py`. Vier Regeln, alle schon einmal teuer gewesen:

1. `summary=` bei jedem Endpunkt — sonst bleibt er in der generischen Ansicht
   namenlos. Ein Test in der Vorlage prüft das.
2. Feste Pfade **vor** parametrisierten. Sonst liest FastAPI
   `/zusammenfassung` als UUID und antwortet `422`.
3. Fehler über eigene `ServiceError`-Klassen, nie `HTTPException` — nur so
   wird daraus `problem+json` mit brauchbarem Text.
4. Rückgabetypen annotieren, sonst fehlt das OpenAPI-Schema.

### Wiederkehrende Arbeit

Muss etwas jeden Tag zu einer festen Uhrzeit laufen — Prospekte abrufen,
Erinnerungen verschicken —, kein eigener Hintergrund-Task und kein Cron im
Container. Das Artefakt meldet eine `Aufgabe` an, der Zeitplaner aus
`homepi-core` führt sie aus:

```python
from datetime import time
from homepi_core import Aufgabe, Modul

async def _abrufen(kontext: ServiceContext) -> None:
    async with kontext.db.session() as sitzung:
        ...

modul = Modul(..., aufgaben=(Aufgabe(name="angebote", uhrzeit=time(5, 0), ausfuehren=_abrufen),))
```

Die Uhrzeit ist Ortszeit (`TZ`, Voreinstellung Europe/Berlin). Was öfter
laufen soll, nimmt statt `uhrzeit` einen Abstand: `alle=timedelta(minutes=5)` -
gleich nach dem Start und danach alle fünf Minuten, in einer eigenen Schleife.

Eine Postgres-Sperre sorgt dafür, dass bei mehreren Gateway-Prozessen nur einer
läuft; ein Fehler landet im Log und hält die übrigen Aufgaben nicht auf. In
Tests ist der Zeitplaner mit `ServiceSettings(zeitplaner=False)` aus — die
Aufgabe selbst ruft man dort direkt auf.

### Schlüssel für fremde Dienste

Braucht ein Artefakt einen API-Schlüssel oder eine Adresse, meldet es einen
`Fremddienst` an. Er erscheint in der Verwaltung unter „Schlüssel & Dienste“
und lässt sich dort im Betrieb eintragen, ändern und prüfen:

```python
from homepi_core import Einstellwert, Fremddienst, Modul
from homepi_core.fremddienste import speicher as fremddienste

modul = Modul(
    ...,
    fremddienste=(
        Fremddienst(
            id="vorhersage",
            titel="Wetterdienst",
            werte=(Einstellwert("WETTER_SCHLUESSEL", "API-Schlüssel"),),
            pruefen=_pruefe,  # bekommt die Werte, antwortet mit einem Satz
        ),
    ),
)

# Gelesen wird bei jedem Gebrauch, nicht beim Start:
werte = await fremddienste.werte(sitzung, ("WETTER_SCHLUESSEL",))
```

Was in der Verwaltung steht, geht der gleichnamigen Umgebungsvariable vor. Der
Name beginnt mit der Kennung des Artefakts; alles andere lehnt der Start ab.
`pruefen` darf nichts kosten und nichts ändern. Beispiele:
`kinderzimmer/geschichten/zugang.py` und `einkaufsliste/alexa.py`.

### Oberfläche

`api.ts` erweitern, dann die Seite. `api.ts` benutzt `schnittstelle()` aus
`src/api/schnittstelle.ts` und schreibt kein eigenes `fetch`. Bausteine aus
`src/ui`, Werte aus `src/styles/tokens.css`. Details: [08-design.md](08-design.md).

Braucht das Artefakt keine eigene Oberfläche, `--no-web` benutzen — die
generische Ansicht liest die Endpunkte aus dem Schema und ist damit immer
aktuell.

## An einem einzelnen Artefakt arbeiten

Mit wachsender Zahl an Artefakten will man nicht mehr alles laufen lassen.
Drei Ebenen lassen sich einzeln ansprechen:

```bash
make modul N=messwerte        # wo liegen die beiden Hälften?
make dev N=messwerte          # Gateway lädt NUR dieses Artefakt
make tdd-api P=modules/messwerte
make tdd-web N=messwerte      # vitest nur für dessen Oberfläche
make test-modul N=messwerte   # beide Hälften vollständig prüfen
```

`make dev N=…` setzt `HOMEPI_MODULE`. Die Auswahl greift **vor** dem Import:
ein übersprungenes Artefakt wird nicht geladen, sonst spart sie keine
Startzeit — und genau dafür ist sie da.

Zwei Nebenwirkungen, die im Alltag nützlich sind:

- Ein Artefakt, das gerade kaputt ist, steht beim Arbeiten am nächsten nicht
  im Weg. Es erscheint dann auch nicht als `status: "fehler"` — es ist
  schlicht nicht dabei.
- Die Startseite zeigt nur die ausgewählte Kachel. Das ist beim Entwickeln
  gewollt und in Produktion falsch, deshalb bleibt die Variable dort leer.

Das Gateway schreibt beim Start eine Warnung ins Log, solange die Auswahl
aktiv ist — sonst sucht man irgendwann, warum eine Kachel fehlt.

## Abnahme

```bash
cd modules/messwerte
uv run ruff format --check . && uv run ruff check . && uv run mypy
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' uv run pytest -m 'not smoke'

cd services/web
npx prettier --check src && npx eslint . && npm run typecheck && npm run test:coverage

make dev && make smoke
```

Die Coverage-Schwelle steht in der `pyproject.toml` des Artefakts
(`[tool.coverage.report] fail_under`), nicht in der CI — so gilt sie auch
lokal und muss beim Anlegen nirgends nachgetragen werden.

**Die CI findet neue Module von selbst.** Ihre Matrix wird aus
`packages/*`, `modules/*` und `services/gateway` erzeugt, nicht aufgezählt.
Ein Artefakt, an dessen Eintrag in `ci.yml` niemand gedacht hat, wäre sonst
ungeprüft.

## Ausrollen

```bash
git push
homepi deploy -s messwerte
```

Baut das arm64-Image über die Pipeline, der Pi zieht es. Danach steht die
Kachel dort.

## Wenn etwas fehlt

| Symptom                               | Ursache                                                                                            |
| ------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Kachel fehlt                          | Entry Point falsch, oder Modul nicht als Abhängigkeit im Gateway — `uv sync` im Gateway vergessen? |
| `status: "fehler"` im Manifest        | Import wirft. Grund steht in der Kachel und im Log                                                 |
| `422` statt Treffer                   | parametrisierte Route steht vor der festen                                                         |
| `RuntimeError: keine DATABASE_URL`    | Unit-Test benutzt `DbSitzung` — das gehört nach `tests/integration/`                               |
| Endpunkt fehlt in generischer Ansicht | `summary=` oder Rückgabetyp fehlt                                                                  |
| Tabelle fehlt nach Neustart           | in Produktion ist `DB_SCHEMA_ANLEGEN=false`; dort braucht es eine Migration                        |
