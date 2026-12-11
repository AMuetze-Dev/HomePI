# homepi-spielrecht

**Spielrechtsprüfung für Trainer.** Vor dem eigenen Spiel nachsehen, ob
jeder auf dem Spielberichtsbogen spielen darf: die Aufstellung in DFBnet
anlegen, hier das Spiel wählen, „Aufstellung prüfen". Je Spieler steht dann
„spielberechtigt" oder der Verstoß mit Paragraf und Grund.

Unabhängig vom StaffelPilot und von der Schiri-Quittung, aber mit
**denselben Regeldateien** wie der StaffelPilot. Ein Trainer sieht vor dem
Spiel, wonach die Staffelleitung danach prüft; eine zweite Fassung der
Spielordnung würde auseinanderlaufen.

**Für Agenten: [AGENTS.md](AGENTS.md)** - dort steht, was offen ist.

## Wer was sieht

- Trainer brauchen nur das Recht **`nutzer`** auf `spielrecht`.
- Jeder sieht nur seinen eigenen DFBnet-Zugang, seine Mannschaften, Spiele
  und Prüfungen. Auch ein `verwalter` sieht keine fremden.
- Ein Trainer mit mehreren Mannschaften legt jede einzeln an; die Oberfläche
  zeigt immer genau eine, mit einer Wahl oben.
- Regeldateien schreibt hier niemand. Sie kommen aus dem StaffelPilot, wo nur
  Betreiber sie ändern dürfen.

## Ablauf

```
Trainer                 Artefakt spielrecht            Prüfdienst (Faden „trainer")
───────                 ───────────────────            ────────────────────────────
Zugang + Mannschaft  →  speichert (Passwort Fernet)
„Aufstellung prüfen" →  Auftrag „pruefung"          ←  GET /auftraege/offen?warten=20
                                                        POST /zugang/abholen
                                                        DFBnet: Spielbericht-App lesen
                                                        regelwerk: dieselben Regeln
                        PUT /auftraege/{id}/ergebnis ←  Spieler, Befunde, Regelkatalog
Ergebnis je Spieler  ←  auswerten() in dienst.py
```

Vor dem Spiel ist dreierlei anders als danach (siehe
`services/pruefdienst/src/homepi_pruefdienst/trainer.py`):

- Nur die **eigene** Mannschaft wird geholt und geprüft.
- Die **Bank zählt mit**: jeder auf dem Bogen wird geprüft, als käme er.
  Wer dort einen Verstoß hat, bekommt „Darf nicht eingewechselt werden".
- Befunde ohne Bezug zur eigenen Mannschaft (Ergebnis, Karten, Gegner)
  fallen weg.

## Gegenprüfung

Ab dem Anpfiff gibt es am Spiel „Gegner prüfen": dieselben Regeln auf die
Aufstellung des Gegners. DFBnet zeigt sie einer Vereinskennung erst später -
vorher sagt `teams` beim Gegner `authorizedToViewLineUp: false`, und der
Auftrag `gegner` endet mit diesem Grund.

- **Nur wer gespielt hat**, zählt als eingesetzt. Die Minuten stehen in der
  Einsatzstatistik; fehlen sie noch, zählt die Bank mit und das steht dabei.
- **Höhere Mannschaften** kommen aus den Namen - immer vorläufig.
- **Gespeichert werden nur Befunde** (`spielrecht_gegner`), nicht die
  Aufstellung: es sind Spieler eines fremden Vereins.
- Nicht geprüft wird der Spielverlauf (Karten, Zahl der Wechsel).

## Kaderplaner

Eigener Menüpunkt: einen Spieler wählen, anhaken, in welchen kommenden
Spielen er aufläuft, und sofort sehen, was das für die anderen heißt. Je
Spiel: darf er, warum nicht, ab wann wieder; dazu Stammspieler und U23.

- **Alle eigenen Mannschaften zusammen, jede für sich beurteilt.** Ein
  Einsatz in der Ersten wirkt auf die Dritte, wenn die Erste dort als
  **höhere Mannschaft** eingetragen ist.
- **Dieselben Regeldateien.** Gerechnet wird im Prüfdienst (`planer.py`):
  angehakte Spiele werden zu erdachten Einsätzen. Kommende Spiele ohne Haken
  gehen mit null Minuten ein - Stammspieler hängt auch daran, wie oft die
  höhere Mannschaft spielt.
- **Spielerliste** ist die Spielberechtigungsliste aus DFBnet samt Einsätzen
  (`spielrecht_kader`). Sie enthält das Geburtsdatum (U23), geht nie an die
  Oberfläche und verschwindet mit der Mannschaft.
- **Simulationen werden nicht gespeichert**, ihr Ergebnis liegt nur im
  Speicher des Gateways, bis die Seite es abgeholt hat.
- **Nicht geprüft** wird die ganze Aufstellung: dass höchstens zwei
  Stammspieler auflaufen dürfen, steht nur als Hinweis da.
- Eine **Sperre** nennt DFBnet nur zu dem Spiel, über das die Liste geholt
  wurde. Bei anderen Spielen wird daraus „bitte prüfen".

## Höhere Mannschaften

Die Stammspielerregel (§ 68) braucht die höheren Mannschaften des Vereins.
DFBnet weiß sie nicht sicher, der Trainer schon. Bis er sie **bestätigt**,
leitet der Prüfdienst sie aus den Namen ab und das Ergebnis heißt
„vorläufig". Der letzte Abruf legt seinen Vorschlag an der Mannschaft ab.

## Altersklassen

In `dienst.ALTERSKLASSEN`, als Daten. Freigegeben sind Herren und die
Ü-Klassen; Frauen und Jugend stehen drin, sind aber gesperrt, bis ihre
Regeln hinterlegt sind. Freischalten heißt: `freigegeben=True` und den
passenden `regelwert`, den der Übersetzer des Regelwerks kennt.

## Einrichten auf dem Pi

Dasselbe Dienstkonto wie für StaffelPilot, ein weiteres Recht:

```bash
docker exec gateway homepi benutzer recht pruefdienst spielrecht verwalter
homepi benutzer recht <trainer> spielrecht nutzer
```

Schlüssel und Dienstkonto nimmt das Artefakt aus `SPIELRECHT_SCHLUESSEL`
und `SPIELRECHT_DIENSTKONTO`, ohne eigene Angabe aus den Werten des
StaffelPilot. Der Prüfdienst startet den Faden von selbst
(`PRUEFDIENST_TRAINER=0` schaltet ihn ab); `PRUEFDIENST_LESER=demo` liefert
Beispieldaten statt DFBnet.

## Entwickeln

```bash
uv sync
uv run pytest -m 'not smoke'          # Integrationstests brauchen Postgres:
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
  uv run pytest -m 'not smoke' --cov
```

Die Regeltests an den Fristgrenzen stehen beim Prüfdienst:
`services/pruefdienst/tests/unit/regelwerk/test_trainer_fristgrenzen.py`.
