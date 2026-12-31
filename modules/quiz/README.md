# homepi-quiz

Quizrunden für einen Abend: **Jeder** kann eine Runde starten und leiten,
die Mitspieler antworten mit dem Handy, beides **ohne Konto**. Eine
Anzeigetafel zeigt Frage, Countdown und Rangliste am Beamer. Ein Konto
braucht nur, wer Fragenkataloge pflegt.

Nachgebaut aus dem eigenen Projekt Battle.Net (`D:\DevLibrary\Battle.Net`),
mit einem bewussten Unterschied: Dort kam man allein über den Namen zurück
in die Runde, und damit konnte jeder unter jedem Namen weiterspielen. Hier
gehört ein Name dem Gerät, das ihn gewählt hat.

**Für Agenten: [AGENTS.md](AGENTS.md)**

## Bereiche

| Bereich        | Adresse                          | Konto                |
| -------------- | -------------------------------- | -------------------- |
| Mitspielen     | `/modul/quiz/spielen?code=…`     | nein                 |
| Leiten         | `/modul/quiz/leiten`             | nein                 |
| Anzeigetafel   | `/modul/quiz/tafel?code=…`       | nein - nicht im Menü; über „Mitspielen“ mit dem Rundencode oder aus dem Dashboard |
| Kataloge       | `/modul/quiz/kataloge`           | `quiz` ab `leser`    |

Fragen schreiben und Kataloge freigeben braucht `nutzer`, einen Katalog
löschen `verwalter`:

```bash
homepi benutzer recht <name> quiz nutzer
```

## Leiten ohne Konto

- **Starten:** Unter „Leiten“ einen **freigegebenen** Katalog wählen oder ein
  eigenes Quiz hochladen (Battle.Net-ZIP oder hier gesichertes ZIP). Ein
  eigenes Quiz gehört nur dieser Runde und taucht unter „Kataloge“ nicht auf.
- **Moderatorcode:** Nach dem Start steht er genau einmal da, mit QR-Code
  (`/modul/quiz/leiten?zugang=…`). Damit übernimmt jedes Gerät die Leitung.
  Gespeichert wird nur sein SHA-256; das Gerät, das ihn eingelöst hat, merkt
  sich die Leitung in einem Cookie je Runde. Wer ihn verloren hat, stellt im
  Dashboard einen neuen aus - der alte gilt dann nicht mehr.
- **Wiedereinstieg auf demselben Gerät:** Unter „Leiten“ stehen die Runden,
  deren Code dieses Gerät im Cookie hat (`GET /quiz/leitung/meine`).
- **Freigabe:** Wer `nutzer` hat, gibt im Katalog „Für alle frei“. Ohne
  Freigabe kann ein Gast den Katalog nicht starten und nicht einmal sehen.
- **Aufräumen:** Runden ohne Konto verschwinden **48 Stunden nach der letzten
  Aktivität**, samt eigenem Quiz. Geprüft wird beim Laden der Startseite und
  beim Starten - einen Zeitplaner braucht es dafür nicht.
- **Grenzen:** höchstens 40 offene Runden ohne Konto, ein eigenes Quiz
  höchstens 20 MB.

Mit Konto (`nutzer`) leitet man jede Runde auch ohne Code; ein `leser` darf
zusehen.

## Dashboard

Die Leitung ist ein Dashboard in Bildschirmhöhe, ohne Seitenscrollen: links
die Spieler, in der Mitte die Bühne mit **der einen** nächsten Handlung
(zeigen, sperren, auflösen, nächste Frage), rechts die Fragen. Was nicht
dauernd zu sehen sein muss, liegt hinter einem Symbol in der Kopfleiste und
öffnet sich als Dialog: QR-Code zum Mitspielen, Anzeigetafel, Teams,
Beitritt, Auswertung, Moderatorcode, Beenden. Ein Klick auf einen Spieler
öffnet Punktkorrektur, Wiederkehrcode und Entfernen.

- **Timer:** Vor dem Zeigen bietet das Dashboard die Zeit an - die des
  Katalogs, sonst die der Runde (Voreinstellung 30 s). Die Leitung ändert
  sie je Frage; eine Zeit bei einer Frage ohne eigene gilt für die weiteren
  Fragen der Runde mit (Rundengestaltung).
- **Tastatur:** Leertaste für die nächste Handlung, ←/→ für die Fragen, A
  auflösen, Q QR-Code, T Tafel, ? Übersicht.
- **Nach dem Auflösen:** richtige Antworten zuerst; Punkte stehen als
  Etikett, ein Klick darauf ändert sie. Bei Auswahlfragen die Verteilung je
  Option - im Dashboard und nach dem Auflösen auf der Tafel.
- **Bilder:** Hat eine Frage kein Bild, ist das Einblenden aus. Nur Bild-,
  Hotspot- und Bildauswahlfragen ohne Bild sind ein Problem: in der Leiste
  markiert, und „Frage zeigen“ fehlt, bis das Bild im Katalog ist.
- **Spieler:** offline mit „vor 3 min“; Runde löschen fragt nach.

Die **Anzeigetafel** passt in die Bildschirmhöhe (auch 1280×720) und geht
mit dem Symbol oder der Taste F ins Vollbild. Am Handy gibt die
Einfachauswahl mit einem Tipp ab.

## Joker

Die Leitung wählt im Dashboard („Joker“), welche der 24 Joker es in der Runde
gibt - jederzeit änderbar - und je Joker, wie er verteilt wird:

- **für alle:** jeder Spieler bekommt ihn zu Beginn einmal, mit Teams jedes Team.
- **zu verdienen:** niemand hat ihn, bis die Leitung ihn schenkt - im
  Spielerdialog oder am Ende eines Themenblocks direkt an den Sieger.
  Geschenke lassen sich zurücknehmen; ein Joker kann so auch zweimal da sein.

Das Handy meldet einen neuen Joker kurz („Neuer Joker: …“). Am Handy öffnet „Joker (n)“ die Liste;
was gerade nicht passt (Fragetyp, Phase, Timer), ist ausgegraut. Einsätze
stehen klein bei der Frage - auf der Tafel und im Dashboard.

| Gruppe | Joker |
| --- | --- |
| Wissen | 50:50, Spion, Erster Buchstabe, Eingrenzen, Richtung, Sortierhilfe, Zuordnungshilfe, Lupe, Telefonjoker |
| Punkte | Doppelte Punkte, Alles oder nichts, Sicherheitsnetz, Freilos, Wette (1-5), Jackpot |
| Gegeneinander | Punkteklau, Duell, Schild, Abschreiben |
| Zeit | Mehr Zeit (+15 s), Nachspielzeit (10 s nach dem Sperren), Zweite Chance (Buzzer), Zeitdruck (-10 s) |
| Zufall | Glücksrad - zieht einen passenden Joker ohne Ziel und Einsatz |

Punkte-Joker wirken beim Auflösen auf automatisch bewertete Fragen und auf
jedes Richtig oder Falsch der Leitung; von Hand eingetragene Punkte bleiben,
wie sie sind. Wette und Duell erscheinen als Korrekturen. Das
Schild wehrt einmal Punkteklau, Duell oder Zeitdruck ab. Die Regeln stehen in
`joker.py`, rein wie `dienst.py`.

## Themenblöcke und Statistik

Ein **Themenblock** sind aufeinanderfolgende Fragen derselben Kategorie (in
Katalogreihenfolge) - eine eigene Blockverwaltung gibt es nicht. Nach der
letzten Frage eines Blocks zeigen Tafel und Dashboard den Sieger; im
Dashboard lässt sich ihm direkt ein Joker schenken.

Die **Tafel** hat drei Ansichten: Live, Blöcke, Statistik (Quoten je Frage,
schwerste und leichteste Frage, Punkteverlauf der besten fünf). Die Leitung
schaltet für alle Tafeln um („Tafel: …“); wer die Tafel auf dem eigenen Gerät
offen hat, schaltet dort selbst. Blöcke und Statistik gehen nur an die Tafel
(`GET /runden/{code}?tafel=1`), nicht an die Handys. Gerechnet wird in
`statistik.py`.

## Fragetypen

Alle aus Battle.Net, jeweils mit eigener Eingabe am Handy - die acht aus der
Spezifikation und die zwei, die der Battle.Net-Editor zusätzlich kannte:

| Typ           | Spieler                       | Bewertung                                        |
| ------------- | ----------------------------- | ------------------------------------------------ |
| Freitext      | Textfeld                      | gleich einer Lösung, ohne Groß/klein             |
| Zahl          | Zahlfeld                      | innerhalb der Toleranz                           |
| Schätzfrage   | Schieberegler                 | wer am nächsten liegt (bei Gleichstand alle)     |
| Auswahl       | eine oder mehrere Optionen    | +1 je richtige, −1 je falsche, nie unter 0       |
| Buzzer        | großer Knopf, sobald frei     | Leitung; falsch gibt allen anderen +1             |
| Bildfrage     | Bild + Textfeld               | wie Freitext, ohne Lösung von Hand               |
| Bild antippen | Tipp ins Bild                 | innerhalb eines Zielkreises                      |
| Sortieren     | Liste mit ↑/↓                 | anteilig nach richtigen Plätzen                  |
| Zuordnen      | je Zeile eine Auswahl         | anteilig nach richtigen Paaren                   |
| Bildauswahl   | Bilder als Antworten          | wie Auswahl                                      |

Bei "Bild antippen" sieht die Leitung das Bild mit dem Lösungskreis und allen
Klicks, nummeriert wie die Liste daneben, und je Antwort die **Abweichung**:
Pixel im Originalbild vom Klick bis zur Mitte des nächsten Ziels. Der Radius
eines Ziels ist in Prozent der Bild**breite**, und so wird auch gewertet: Was im
gezeichneten Kreis liegt, ist richtig, im Quer- wie im Hochformat. Spieler
erfahren die Abweichung nicht - solange die Frage offen ist, könnten sie sich
damit herantasten.

Jede Frage kann zusätzlich ein Bild und einen **Ton** tragen. Den Ton spielt
die Leitung oder die Anzeigetafel ab, nicht das Handy.

`punkte` einer Frage ist immer die Höchstzahl. Nach dem Auflösen hat die
Leitung das letzte Wort: "Doch richtig" oder "Doch falsch" dreht das Urteil
einer Antwort um, der Dienst rechnet Punkte, Joker, Wette und Duell neu, und
der Punktestand gilt sofort. Ein Tipp auf die Punkte trägt eine eigene Zahl
ein. Für alles ohne Antwort - eine mündliche Zusatzaufgabe - gibt der Dialog
eines Spielers beliebig viele Punkte dazu oder zieht sie ab.

## Spieler ohne Konto

- **Beitritt** mit Rundencode und Namen. Der Name ist je Runde **einmal**
  vergeben, verglichen nach NFKC + `casefold`: `ANNA`, `anna` und `Ａｎｎａ`
  sind derselbe. Unsichtbare Zeichen (Kategorie C, etwa Nullbreite) werden
  abgelehnt, sonst ließe sich ein Doppelgänger bauen. Die Datenbank sichert
  das mit einer Eindeutigkeit, nicht eine Vorabprüfung.
- **Token**: 256 Bit aus `secrets`, als `httponly`-Cookie
  `homepi_quiz_<CODE>` (`SameSite=Lax`, `secure` in Produktion, zwei Tage).
  In der Datenbank steht nur der SHA-256, wie bei den Sitzungen in
  homepi-core.
- **Gerät verloren**: Die Leitung stellt einen Wiederkehrcode aus (acht
  Zeichen, 15 Minuten, einmal). Mit Namen und Code bekommt der Spieler ein
  neues Token; das alte ist damit wertlos. Über den Namen allein kommt
  niemand hinein.
- **Was öffentlich ist**: Stand der Runde mit Name und Punkten je Platz, die
  Frage erst nach dem Zeigen, die Lösung erst nach dem Auflösen, das Bild erst
  mit der Frage. Kataloge sind nie öffentlich - dort stehen die Lösungen.
- Die Sortier-Elemente haben Kennungen, die ihren Platz nicht verraten; die
  Mischung ist je Frage fest, damit die Liste beim Abruf nicht springt.

## Teams

Die Leitung legt je Runde Teams an. Ab dann wählt jeder neue Spieler beim
Beitritt eines; vor dem Start darf er selbst wechseln, danach setzt nur die
Leitung um. Ein Team zählt die **Summe** seiner Mitglieder, und beim Buzzer
drückt jedes Team einmal. Ohne Teams spielt jeder für sich.

Wer falsch buzzert, schenkt **allen anderen einen Punkt** - bei jedem falschen
Druck. Mit Teams bekommt ihn jedes andere Team einmal (`dienst.buzzer_trost`).

## Beitritt schließen

Ein Code am Beamer ist von jedem abfotografierbar, und die Seite ist aus dem
Internet erreichbar. Deshalb kann die Leitung den Beitritt schließen - dann
kommt nur noch zurück, wer einen Wiederkehrcode hat.

## Import, Export, Auswertung

- **Aus einer Tabelle (CSV):** Unter „Kataloge“ eine CSV übernehmen - eine Zeile
  je Frage, Spalten `typ;frage;loesung;optionen;punkte;kategorie;zeit`. Die
  Vorlage („Vorlage für Tabellen“) zeigt jeden Typ einmal; mehrere Werte stehen
  mit `|` getrennt, Paare als `links=rechts`. Semikolon, Komma oder Tab als
  Trenner; UTF-8 oder das cp1252 eines deutschen Excel. Der Dateiname wird zum
  Titel. Bild-, Hotspot- und Bildauswahlfragen gehen nicht per Tabelle - die
  Zeile wird genannt und übersprungen. Auch „Eigenes Quiz“ ohne Konto nimmt CSV.
- **Verlinken:** Ein Katalog kann Fragen anderer Kataloge verlinken („Fragen
  verlinken“). Bearbeitet werden sie an der Quelle - eine Korrektur gilt
  überall. Wird die Quelle (Frage oder Katalog) gelöscht, wird jeder Verweis
  zur eigenen Kopie an derselben Stelle, samt Bild und Ton; Runden des
  verlinkenden Katalogs behalten ihre Antworten. Ein eigenes Quiz einer Runde
  ohne Konto ist keine Quelle.
- **Bereits gespielt:** Jede Frage zeigt dezent, wann sie zuletzt in einer
  Runde aufgelöst wurde - über alle Runden und Verweise hinweg, im Katalog und
  in der Fragenleiste des Dashboards (dort ohne die laufende Runde).
- **Pflegen:** Fragen duplizieren (die Kopie steht direkt dahinter, samt Bild
  und Ton), durchsuchen (Frage, Lösung, Antworten) und nach Kategorie filtern.
  Bilder lassen sich mit Strg+V einfügen - in das markierte Bildfeld oder,
  ohne Auswahl, als Bild der geöffneten Frage.

- **Battle.Net übernehmen:** Unter „Kataloge“ ein gespeichertes Battle.Net-Quiz
  hochladen (das ZIP aus `backend/data/quizzes/` mit `quiz.json`, Bilder und
  Ton als Data-URL). Was nicht passt, steht danach als Hinweis im Katalog.
  Bilder von **fremden Adressen werden nicht geholt** - der Pi greift nicht auf
  Zuruf einer Datei ins Internet. Das XML-Format der Spezifikation gab es nur
  als Beispieldatei und wird nicht übernommen.
- **Sichern:** „Als ZIP sichern“ schreibt `katalog.json` plus `medien/`. Dasselbe
  ZIP lässt sich wieder übernehmen, ohne Verlust.
- **Auswertung:** In der Runde je gespielter Frage, wer was geantwortet hat,
  dazu das Ergebnis als CSV (Semikolon, BOM - öffnet in Excel richtig).
  Spielernamen, die mit `=`, `+`, `@` oder `-` beginnen, werden dort als Text
  geschrieben und nicht als Formel.

## Live

Server-Sent Events statt WebSocket: Handy, Tafel und Leitung hören auf
`/runden/{code}/ereignisse` bzw. `/leitung/{id}/ereignisse`. Der Stream meldet
nur "geändert" mit einer Versionsnummer, den Stand holt sich jedes Gerät über
die gewohnten Endpunkte. Alle 20 s fragt es trotzdem nach, ohne EventSource
alle anderthalb Sekunden. Die Frist rechnet mit der Uhr des Servers (`jetzt`
in jeder Antwort). Die Buzzer-Reihenfolge steht unter "Schlechtes Netz".

## Schlechtes Netz

Wer schwachen Empfang hat, soll nicht verlieren. Zwei Stellen, an denen er
bisher hinten lag:

- **Bilder.** Ein Bild ist erst mit der Frage öffentlich - wer es dann erst
  laden muss, rät Sekunden später. Jetzt holt jedes Gerät die Bilder der
  Runde schon vorher, **klein** (WebP, längste Kante 960 px) und
  **verschlüsselt** (AES-GCM): `GET /runden/{code}/vorrat` listet sie,
  `/vorrat/{frage}/{teil}` liefert sie, eins nach dem anderen, leise, und
  nicht, solange eine Frage offen ist. Mit der Frage steht im Rundenstand nur
  `schluessel` - je Teil (`bild`, `option-0` …) sechzehn Byte, und nur für das,
  was gerade öffentlich ist. Je Runde ein eigenes Geheimnis
  (`quiz_vorrat`); die kleinen Fassungen rechnet das Gateway einmal und
  hält sie im Speicher. Ohne WebCrypto (eine Seite ohne https) gibt es keinen
  Vorrat; dann kommt das Bild wenigstens klein (`?groesse=klein`). Die Tafel
  zeigt erst klein und tauscht gegen die scharfe Fassung, sobald sie da ist.
- **Buzzer freigeben.** "Frage zeigen" zeigt nur die Frage; gedrückt werden
  darf erst, wenn die Leitung den Buzzer von Hand freigibt - also wenn auch
  das langsamste Handy die Frage hat. Vorher weist der Server jeden Druck ab.
  Ein Timer läuft ab der Freigabe. "Buzzer sperren und neu ansetzen" verwirft
  alle Drücke und die dabei vergebenen Punkte und macht wieder zu. Frei ist der Buzzer genau dann, wenn es
  einen Eintrag in `quiz_buzzerstarts` gibt.
- **Buzzer werten.** Das Handy misst, wie lange es vom Freiwerden des Buzzers
  (mit Bild: frühestens ab dem Moment, in dem das Bild zu sehen ist) bis zum
  Druck dauerte, und schickt das mit. Der
  Server glaubt das nur in Grenzen: höchstens **2 s** gutgeschrieben
  (`dienst.BUZZER_AUSGLEICH_MS`), nie langsamer als das, was er selbst sah.
  Bis kein späterer Druck den Ersten mehr überholen kann, heißt es "wird
  ausgewertet" und die Leitung kann nicht urteilen; danach meldet der Server
  den Stand von selbst. Die Leitung sieht je Druck die Zeit und wie viel
  Netz ausgeglichen wurde. Ein manipuliertes Handy kann sich so höchstens
  die 2 s erschummeln - das ist der Preis dafür, dass ein Handy im Keller
  mitspielen kann. Ein Handy mit der alten Seite schickt keine Zeit; für
  dessen Druck zählt der Eingang.

Wer mitspielt, lädt nur das Mitspielen: Leitung, Tafel und Kataloge sind
eigene Pakete (rund 17 statt 38 kB gzip für das Quiz am Handy).

## Ende des Abends

- **Dein Abend:** Ist die Runde beendet, zeigt jedes Handy die eigene Bilanz:
  Platz (mit Teams der des Teams), Punkte, richtig von gespielt, längste
  Serie, stärkste Kategorie (erst ab zwei Kategorien) und eingesetzte Joker.
  Gerechnet wird in `abschluss.py`, rein wie `dienst.py`.
- **Reaktionen:** Fünf Zeichen (Applaus, Lachen, Staunen, Feuer, Grübeln),
  höchstens eines alle drei Sekunden je Spieler, still während eine Frage
  läuft. Sie steigen auf der Tafel am rechten Rand kurz auf, ohne Namen. Sie
  sind kein neuer Stand: Nur die Tafel bekommt sie (`?reaktionen=1`), Handys
  laden ihretwegen nicht nach. Die Leitung kann sie je Runde abschalten
  (`quiz_einstellungen`).
- **Urkunde:** Am Ende lädt jeder seine Urkunde als PDF
  (`/runden/{code}/urkunde.pdf`), die Leitung alle auf einmal in der
  Auswertung. Eine A4-Seite mit Medaille, Titel nach Platz, Kennzahlen,
  Verlauf, Auszeichnungen und den eigenen Themen - gezeichnet mit ReportLab in
  `urkunde.py`, Schrift Helvetica (Windows-1252; was darüber hinausgeht, wird
  lesbar ersetzt).
- **Ton:** Die Tafel klingt, wenn sie es soll: neue Frage, die letzten fünf
  Sekunden, Auflösung, Ende. Erzeugt über Web Audio, voreingestellt aus,
  je Gerät gemerkt.

## Ohne Moderator

Beim Start ankreuzbar oder vor der ersten Frage umschaltbar: Wer die Runde
startet, spielt selbst mit und hat dafür in der Spieleransicht „Quiz starten“,
„Jetzt auflösen“, „Nächste Frage“ und „Gelten lassen“ (Tippfehler bei freien
Antworten).

- Aufgelöst wird von selbst, sobald alle abgegeben haben oder die Zeit um ist.
  Wer sich drei Minuten nicht gemeldet hat, hält niemanden mehr auf.
- Buzzerfragen, freie Antworten ohne hinterlegte Lösung und Fragen mit
  fehlendem Bild fallen weg; Joker gibt es nicht.
- Die Leitungsansicht liefert bis zum Ende weder Fragen noch Lösungen.
- Tabelle `quiz_ohne_leitung` - neu, ohne Migration. Die letzte Abgabe sperrt
  die Runde (`runde_sperren`), sonst sähen zwei gleichzeitige Antworten
  einander nicht und niemand löste auf.

## Probebühne

Ein ganzer Abend auf einem Bildschirm, ohne Mitspieler: vier echte
Browserfenster im Raster (Leitung, Tafel, Handy Anna, Handy Ben), jedes mit
eigenen Cookies, dazu Bots ohne Fenster. Das Drehbuch geht durch Beitritt,
Joker, alle Fragetypen, Buzzer, Reaktionen und das Ende. Nach jedem Schritt
landet ein Bild jedes Bildschirms im Bildprotokoll
(`services/web/probe-ergebnis/<zeit>/index.html`).

```bash
make quiz-probe                                  # gegen make dev
cd services/web && npm run probe:quiz -- --schritt --teams --url http://127.0.0.1:5473
```

Gespielt wird ohne Konto (eigenes Quiz), die Runde wird am Ende gelöscht.

## Entwickeln

```bash
make dev N=quiz
cd modules/quiz && uv run ptw . --now
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
  uv run pytest -m 'not smoke' --cov
```

## Prüfen

Neben Unit- und Integrationstests eine eigene Oberflächenreise
(`services/web/e2e/quiz.spec.ts`, in `make e2e` und der CI-Matrix):
Einrichtung, Recht, Battle.Net-Import, Spieler ohne Konto in eigenem
Browser-Kontext, Namensschutz, Antwort, Auflösung, Podest, 375 px.

## Ausrollen

Tabellen `quiz_*`. Für den fairen Buzzer und den Bildervorrat kamen
`quiz_buzzerstarts`, `quiz_buzzerwertungen` und `quiz_vorrat` dazu - neue
Tabellen, die `homepi schema anlegen` ohne Migration anlegt. Seit Teams und Medien zusätzlich eine Spalte an einer
schon laufenden Tabelle - auf dem Pi **in dieser Reihenfolge**:

```bash
docker exec -i postgres psql -U app -d app -v ON_ERROR_STOP=1 \
  -f - < scripts/migrationen/2026-11-28-quiz-beitritt-offen.sql
docker compose exec gateway homepi schema anlegen
```
