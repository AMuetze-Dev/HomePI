# homepi-schiedsrichter

Spesenquittung aus der DFBnet-Ansetzung. Spiel wählen, Fahrt und Spesen
prüfen, PDF herunterladen.

Artefakt im HomePI-Gateway. Grundgerüst kommt aus `homepi-core`.

## Ablauf

1. Einmal den DFBnet-Zugang hinterlegen (verschlüsselt, Fernet). Danach
   holt der **Prüfdienst** die Spiele: anmelden, „Schiriansetzung“,
   „Eigene Daten“, Filter „Aktuelle Saison“. Er liest nur die Antworten der
   Seite mit (`api.dfbnet.org/api/referee/...`) und trägt nichts ein —
   „Spiele bestätigen“ und „Spesen erfassen“ fasst er nicht an.
2. Ein Spiel öffnen: Gespann mit Anschriften und Spielort sind ausgefüllt.
   Kilometer und ÖPNV-Preis je Person rechnet das Gateway beim Öffnen.
3. Jeder Betrag lässt sich überschreiben; Mitfahrer werden einem Fahrer
   zugeordnet. Gerechnet wird ausschließlich in `dienst.py`.
4. „PDF herunterladen“ füllt `vordrucke/SR-Quittung.pdf` aus.

## Warum der Prüfdienst und kein eigener Leser

DFBnet braucht einen echten Browser (Anmeldung über mehrere Seiten,
Angular-Anwendung mit eigenem Token). Den hat der Prüfdienst schon, samt
Anmeldung, Einwilligungsbanner und Containerbild mit Chromium. Ein zweiter
Container wäre ein zweites Chromium auf dem Pi für eine Handvoll Abrufe im
Monat. Die Schiri-Abrufe laufen dort in einem **eigenen Faden** mit
Long-Polling (`GET /auftraege/offen?warten=20`): sie stehen nicht hinter
einem minutenlangen Prüflauf an und beginnen binnen einer Viertelsekunde.

Einrichten auf dem Pi (einmal), dasselbe Dienstkonto wie für StaffelPilot:

```bash
docker exec gateway homepi benutzer recht pruefdienst schiedsrichter verwalter
```

Schlüssel und Dienstkonto nimmt das Artefakt aus `SCHIEDSRICHTER_SCHLUESSEL`
und `SCHIEDSRICHTER_DIENSTKONTO`, ohne eigene Angabe aus den Werten des
StaffelPilot.

## Wohin Daten gehen

Für Kilometer und Fahrpreis gehen **nur Anschriften** (Wohnort des
Gespanns, Spielort) an freie Dienste, ohne Konto und ohne Namen:

| Dienst | wofür |
|---|---|
| Photon (komoot) | Anschrift → Koordinaten |
| Nominatim (OpenStreetMap) | dasselbe, wenn Photon nicht antwortet |
| OSRM | Straßen-Kilometer, hin und zurück, aufgerundet |
| VVO-WebAPI | ÖPNV-Verbindung: Fahrzeit ohne Fußwege, Tarifzonen |

Ergebnisse werden je Strecke gespeichert; ein zweites Öffnen fragt nicht
erneut. Was nicht geht, steht als Hinweis an der Person — dann von Hand.

## Was von Hand bleibt

- **Spesen auf Landesebene**: die Sätze des SFV ließen sich nicht abrufen.
  Landesklasse, Landesliga und Landesfreundschaftsspiele bekommen keinen
  Vorschlag; die Seite sagt das.
- Spesen der Kreisebene folgen der SVFD-Tabelle (Stand 2026) und weichen im
  Einzelfall ab — deshalb ist jeder Betrag änderbar.
- ÖPNV: über 60 Minuten Fahrzeit (ohne Fußwege am Anfang und Ende) oder
  über die Zonengrenze Dresden–Radebeul gilt der höhere Tarif (VVO, gültig
  ab 1. April 2026).

## Entwickeln

```bash
make dev N=schiedsrichter
uv sync
uv run pytest -m 'not smoke'   # Integrationstests: HOMEPI_TEST_DATABASE_URL setzen
```

Ohne DFBnet liefert der Prüfdienst mit `PRUEFDIENST_LESER=demo` drei
erfundene Spiele (Stadtoberliga, Landesklasse, D-Junioren ohne Assistenten).
