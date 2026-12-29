# Artefakt „spiele" — Orientierung für Agenten

Brettspiele zu zweit für einen Abend: jeder spielt am eigenen Handy, der
Fernseher zeigt als **Tafel** das ganze Feld. Ohne Konto - wer den Code des
Tisches kennt, setzt sich dazu.

Die Grundlagen jedes Artefakts (Anmeldung im Gateway, Fehlerformat,
DB-Sitzung, Tests in fünf Ebenen) stehen in
[`../../docs/09-artefakt-bauen.md`](../../docs/09-artefakt-bauen.md) und
[`../../docs/12-testen.md`](../../docs/12-testen.md). Hier steht nur, was
dieses Artefakt eigen macht.

---

## Begriffe

| | |
|---|---|
| **Tisch** | zwei Plätze, ein Code aus fünf Zeichen (`spiele_tische`). Lebt drei Tage nach dem letzten Zug |
| **Platz** | 1 oder 2. Das Gerät beweist ihn mit einem Cookie `homepi_spiele_<CODE>`; in der Datenbank steht nur dessen Hash |
| **Tafel** | jedes Gerät ohne Platz - oder eines mit `?tafel=true`. Sieht nur, was beide sehen dürfen |
| **Partie** | ein Spiel an einem Tisch, als JSON in `spiele_tische.partie`. Beendete Partien landen in `spiele_partien` für die Bilanz |
| **Weckkanal** | SSE `GET /tische/{code}/ereignisse` sagt nur „es gibt Neues"; jedes Gerät holt dann **seine** Sicht (aus `homepi_core.kanal`) |

## Wo was liegt

```
src/homepi_spiele/
  regeln/__init__.py   Spiel[Z]: neu, ziehen, am_zug, ergebnis, sicht
  regeln/schiffe.py    Schiffe versenken
  regeln/viergewinnt.py
  regeln/schach.py     vollständige Regeln, Perft-geprüft
  regeln/halma.py      Sternhalma zu zweit, 121 Löcher, Sprungketten
  regeln/muehle.py     setzen, ziehen, springen, schlagen
  regeln/dame.py       deutsche Regeln: Schlagzwang, fliegende Dame
  regeln/reversi.py    / fuenf.py / kaesekaestchen.py / kalaha.py
  regeln/codeknacker.py beide raten gleichzeitig den Code des anderen
  regeln/nebel.py      verdeckte Figuren, Kampf deckt auf
  regeln/backgammon.py der Server würfelt; Höchstwurf-Regel
  regeln/sudoku.py     gemeinsam - Erzeuger mit eindeutiger Lösung
  regeln/tatort.py     gemeinsam - Detektivrätsel, Fall samt Hinweisen erzeugt
  regeln/kreuzwort.py  gemeinsam - Gitter aus fester Wortliste, Hinweise geteilt
  regeln/wuerfelpoker.py Würfel und Block, drei Würfe je Zug
  regeln/hex.py / go.py  Hex 9x9 mit Tauschregel; Go 9x9, Ko, Flächenwertung
  regeln/karten.py     Blatt, Mischen, Sortieren - für alle Kartenspiele
  regeln/maumau.py / schwimmen.py / sechsundsechzig.py / romme.py
  regeln/wortduell.py  jedes Wort aus fünf Buchstaben - keine Wortliste
  regeln/kennen.py     "Wer kennt wen besser?" - Fragen stehen in FRAGEN
  regeln/entschaerfen.py gemeinsam, gegen die Uhr - Gerät und Handbuch getrennt
  regeln/kunterbunt.py Ablegespiel: Farbe oder Wert, Aktionskarten, „Letzte!" rufen
  regeln/expedition.py / grenzsteine.py  Kartenduelle: Expeditionen, neun Steine
  regeln/wettlauf.py   Sudoku-Rennen, Wortrennen, Tageswort (tagesgebunden)
  regeln/blindflug.py  gemeinsam - eigene Karten verdeckt, Hinweise an den Partner
  regeln/stichauftrag.py gemeinsam - Stiche nach Aufträgen, einmal melden
  regeln/einzel.py     allein - Minenfeld, Patience
  regeln/machbar.py    Löser: Pyramide und Patience teilen nur aus, was aufgeht
  regeln/teams.py      2 gegen 2 - Schiffe im Team
  dienst.py            Tisch, Plätze, Partie, Bilanz - rein
  speicher.py          I/O, entscheidet nichts
  router.py            HTTP, Cookie, Weckkanal

services/web/src/module/spiele/
  Start / TischSeite / TafelSeite   der Rahmen, für alle Spiele gleich
  katalog.tsx                       je Spiel: Spieler- und Tafelansicht
  schiffe/ vier/ schach/           die Ansichten der Spiele
  halma/ muehle/ dame/ reversi/ fuenf/ kaese/ kalaha/
  code/ nebel/ backgammon/ sudoku/ tatort/ kreuz/
  poker/ hex/ go/ maumau/ schwimmen/ sechs/ romme/ wort/ kennen/ bombe/
  kunterbunt/ expedition/ grenzsteine/ wettlauf/ blindflug/ stichauftrag/
  allein/ teams/                    die neuen Spiele, je Spieler- und Tafelansicht
  karten/                           Karte, Hand, verdeckte Hand - für alle Kartenspiele
  farbkarten/                       Karten nach Farbe und Wert, mit Zeichen je Farbe
  plaetze.ts                        wer sitzt, wer spielt mit, was geht gerade nicht
  Spielesammlung.tsx                die Übersicht: Spielart oben, darin nach Familie
  Anleitung.tsx                     das "i": Ziel und Ablauf, vor und während der Partie
  Feldbrett.tsx                     Brett aus gleichen Feldern, für Dame & Co.
```

## Die eine Regel: der Server ist die einzige Wahrheit

Verdecktes bleibt auf dem Server. `sicht(zustand, sitz)` entscheidet, was ein
Platz sieht - die Schiffe des Gegners, die möglichen Züge, alles. Was das
Handy nicht sehen darf, steht nicht in seiner Antwort; ein Blick in die
Entwicklerwerkzeuge verrät nichts. Ein Test dafür gehört zu jedem Spiel mit
verdeckter Information (`test_die_tafel_vom_eigenen_handy_zeigt_keine_eigenen_schiffe`).

## Ein neues Spiel

1. `tests/unit/test_<spiel>.py` schreiben und scheitern sehen.
2. `regeln/<spiel>.py`: Zustand als Pydantic-Modell, `Spiel[Zustand]`
   ableiten, Sicht-Modell mit `spiel: Literal["<kennung>"]`. **Pflicht:**
   `ziel` (ein Satz) und `ablauf` (Schritte) - daraus wird das „i" mit der
   Spielanleitung; manche Spiele kennt am Tisch niemand.
   `test_jedes_spiel_hat_eine_anleitung` fällt sonst. Ebenso Pflicht:
   `familie` (`brett`, `karten` oder `raten`) - danach gruppiert die
   Übersicht. `modus` ist `duell`, wenn nichts anderes gesetzt ist.
3. In `dienst.SPIELE` und in `schemas.PartieSicht` eintragen.
4. Ein Integrationstest in `tests/integration/test_router.py`.
5. Oberfläche: Typ in `api.ts`, `<spiel>/` mit Spieler- und Tafelansicht,
   Eintrag in `katalog.tsx`. Bedienbare Felder sagen, was sie sind
   („e2: weißer Bauer", „C4: Treffer").

Der Rahmen (Tisch, Platz, Spielwahl, Ergebnis, Revanche, Aufgeben, Bilanz)
kommt dann von selbst.

**Gemeinsam statt gegeneinander:** `modus = "gemeinsam"` setzen
(`gemeinsam` folgt daraus), `am_zug` gibt
beide Plätze zurück, `ergebnis` meldet `gemeinsam=True` und `geschafft`.
Aufgeben heißt dann Auflösen: der Dienst ruft `aufloesen(zustand)`, danach
zeigt die Sicht die Lösung. Gemeinsame Partien zählen nicht in der Bilanz.

**Allein und 2 gegen 2:** Ein Tisch hat vier Plätze. 1 und 2 stehen in
`spiele_tische`, 3 und 4 in `spiele_plaetze` (eigene Tabelle, damit
`spiele_tische` keine Spalte und keine Migration braucht). Wer mitspielt,
entscheidet `dienst.spieler(partie)` nach `modus`:

- `duell`, `gemeinsam`: Platz 1 und 2. Beide müssen sitzen.
- `einzel`: wer das Spiel gewählt hat (`waehler`); er ist `beginner`. Geht
  auch allein am Tisch.
- `teams`: alle vier. Team 1 ist Platz 1 und 3, Team 2 Platz 2 und 4;
  `Ergebnis.gewinner` ist das Team. `regeln/teams.py` zeigt das Muster:
  ein Duellspiel einpacken, das Team als Spieler, dazu wer im Team dran ist.

Wer nicht mitspielt, schaut zu: Züge und Aufgeben lehnt der Dienst ab, die
Sicht ist die der Tafel, Verlassen kostet nichts. In der Bilanz zählen nur
Duelle - allein und gemeinsam gibt es keinen Sieger, und die Bilanz steht
zwischen zwei Namen, nicht zwei Teams. `Tischstand` nennt `modus`,
`spieler` und `abend` (nur die Partien dieses Tisches). Die Oberfläche
zeigt, was gerade nicht geht, mit Grund an der Kachel (`plaetze.ts`).

**Tagesrätsel:** `tagesgebunden = True`. Der Router gibt das Datum in
Europe/Berlin mit, der Dienst mischt dann mit `"{kennung}-{datum}"` statt
mit dem Zufall - an jedem Tisch dasselbe Rätsel am selben Tag.

**Farbkarten:** Karten, die nach Farbe und Wert heißen („rot-7"), zeigt
`farbkarten/` - mit einem Zeichen je Farbe, denn die Farbe allein sagt bei
Farbsehschwäche nichts. Karten-IDs müssen eindeutig sein (`bunt-plus4-1`):
die Hand nutzt sie als Schlüssel.

**Gegen die Uhr:** `zeitgebunden = True` setzen. Der Dienst gibt dann jedem
Zug `jetzt` mit - die Zeit des Servers; was der Browser schickt, wird
ersetzt. Die Regeln bleiben rein und prüfen Fristen an diesem Wert. Läuft
die Zeit ab, ohne dass jemand zieht, schickt die Oberfläche einen eigenen
Zug (bei Entschärfen `zeit`), den der Server nur nach Ablauf annimmt.

## Prüfen

```bash
make test-modul N=spiele
make e2e E2E_SPECS=spieleabend     # zwei Handys und die Tafel
```

## Ausrollen

Zwei neue Tabellen: `spiele_tische`, `spiele_partien`. Sie müssen **vor** dem
Ausrollen angelegt sein (`homepi schema anlegen`), sonst fehlt die API ein bis
zwei Minuten.

Zugang ist `OEFFENTLICH`: die Kachel sieht jeder, ein Recht braucht es nicht.
Damit fremde Geräte die Datenbank nicht füllen, gibt es höchstens 50 offene
Tische.
