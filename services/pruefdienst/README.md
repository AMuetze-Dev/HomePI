# homepi-pruefdienst

Liest DFBnet und spielt in das Artefakt `staffelpilot` ein.

**Eigener Container und kein Artefakt im Gateway.** Er fährt minutenlang einen
echten Browser; im gemeinsamen Prozess würde er jedes andere Artefakt
blockieren, und die synchrone Playwright-API lässt sich aus einer laufenden
Event-Loop ohnehin nicht aufrufen. Das steht so auch in
[docs/06-artefakte.md](../../docs/06-artefakte.md).

## Wie er arbeitet

Er hält **nichts** fest. Sein Gedächtnis ist der Auftrag im Artefakt — stirbt
der Container mitten im Lauf, steht dort, wie weit er kam, und der nächste
Start findet ihn wieder. Genau dafür ist ein Auftrag ein Datensatz und kein
Thread.

```
Oberfläche          Artefakt                      Prüfdienst
────────────────────────────────────────────────────────────────────
"Prüflauf"  ──────► POST /auftraege
                    (angefordert)   ◄──────────── GET /auftraege/offen
                                                   nennt, wer angefordert hat
                    POST /zugang/abholen ◄──────── holt dessen Zugangsdaten
                                                   meldet sich bei DFBnet an
                    …/fortschritt   ◄──────────── Schritt, Zahlen, Protokoll
                    POST /import    ◄──────────── die gelesenen Spiele
                    …/abschluss     ◄──────────── fertig oder gescheitert
Prüflauf-Tafel ◄─── GET /auftraege/offen
```

Er meldet sich am Gateway an wie jeder andere Benutzer — kein eigener
Schlüssel, kein Sonderweg. So steht in jedem Zugriffsprotokoll, wer gearbeitet
hat, und ein Konto, das abhandenkommt, lässt sich sperren wie jedes andere.

### Für wen er arbeitet

Jeder Staffelleiter hat seine eigenen Staffeln, Einstellungen und seinen eigenen
DFBnet-Zugang, und kein Konto sieht die eines anderen. Der Dienst muss für alle
da sein; **welches Konto er ist**, sagt dem Artefakt die Umgebung des Gateways:

```
STAFFELPILOT_DIENSTKONTO=pruefdienst     # derselbe Name wie PRUEFDIENST_BENUTZER
```

Ohne diese Zeile ist er ein Verwalter wie jeder andere, sieht keinen Auftrag und
tut nichts.

Als er selbst sieht er nur nach, ob es etwas zu tun gibt. Alles andere geht über
`Gateway.fuer(konto)`: jeder Aufruf nennt dann, für wen, und liefert nur, was dem
gehört. Ein Auftrag läuft mit dem Zugang dessen, der ihn angefordert hat; eine
Übertragung mit dem dessen, dem die Staffel gehört, und nur, wenn er sie
freigegeben hat.

Übertragungen arbeitet er **Konto für Konto** ab und nicht in der Reihenfolge des
Vormerkens — sonst meldete er sich nach jeder Zeile um. Scheitert eine Anmeldung,
wird sie nicht wiederholt: nach ein paar falschen Passwörtern sperrt DFBnet das
Konto. Die Zeilen scheitern dann mit diesem Grund.

## Einrichten

Der Container läuft in der Entwicklungsumgebung mit. Was ihm fehlt, ist ein
Konto:

```bash
make dev
make dev-pruefdienst
```

Nur `verwalter` für **staffelpilot**, nicht für `verwaltung`: Letzteres wäre
ein Administrator, und dann gälte die Installation als eingerichtet — die
Wache der Oberflächentests bricht dort ab.

`--passwort-stdin` und nicht `--startpasswort`: ein Dienst kann kein Passwort
wechseln.

Ohne Konto **stürzt er nicht ab**, sondern sagt einmal, was fehlt, und wartet.
Ein Container in einer Neustartschleife füllt das Protokoll mit Abstürzen und
verdeckt genau den Satz, auf den es ankommt.

Danach in der Oberfläche unter **DFBnet-Zugang** die Anmeldedaten hinterlegen.

**Auf dem Pi** steht er in `stacks/apps/services/pruefdienst.yml`; die
Einrichtung dort (Konto, `.env`) steht als Kommentar in derselben Datei. In
Produktion ist der echte Leser voreingestellt und das Eintragen in DFBnet
aus (`PRUEFDIENST_DARF_SCHREIBEN=0`). Bis zum 30.11.2026 lief er dort gar
nicht -- jede Anmeldeprobe blieb auf "angefordert" stehen. Seitdem traegt
jeder offene Auftrag `pruefdienst: bereit | still | fehlt`, und die
Oberflaeche sagt es, statt endlos zu warten.
Ohne sie bricht jeder Lauf mit einer klaren Meldung ab.

## Was er liest

| `PRUEFDIENST_LESER` | |
|---|---|
| `demo` *(Voreinstellung)* | **Beispieldaten.** Klopft nirgends an, erfindet zu jeder Staffel drei Spiele, vier Mannschaften (davon eine SG) und zwei Befunde am ersten Spiel |
| `dfbnet` | ein echter Browser, echte Anmeldung |

Wer nichts sagt, bekommt den, der nirgends anklopft. Ein Dienst, der beim
ersten Start ungefragt einen Browser nach DFBnet schickt, ist eine Überraschung
zu viel.

Die Beispieldaten sagen, dass sie welche sind: jede Spielkennung fängt mit
`DEMO-` an, und in jedem Befundtext steht „(Beispieldaten)". Wer das in der
Oberfläche sieht, weiß, dass niemand bei DFBnet war.

**Und sie kommen nicht in die scharfe Liste.** Das Artefakt weist einen Lauf
mit solchen Kennungen ab (409), solange dort nicht ausdrücklich
„Beispieldaten annehmen“ steht. Zum Durchklicken braucht es also beides:
diesen Leser und den Schalter in den Einstellungen. Wer den Schalter
vergisst, sieht einen abgebrochenen Lauf mit einem Satz, der sagt, welcher
fehlt — und keine erfundenen Spiele zwischen echten. Der Grund steht im
README des Artefakts: am 20.09.2026 standen drei davon zwischen
achtundzwanzig echten.

## Der erste echte Lauf

Am 19.09.2026 lief der Dienst zum ersten Mal gegen das echte DFBnet: eine
Staffel, dreißig Tage, 24 Spielberichte, **nur lesend**
(`PRUEFDIENST_DARF_SCHREIBEN=0`). Er hat vier Fehler gefunden, die kein Test
finden konnte — und alle vier waren still:

| Was passierte | Warum es niemand gemerkt hätte |
|---|---|
| Der Bericht wurde über seine Adresse angesprungen | DFBnet lädt dann eine Seite, die aussieht wie der Bericht, aber leer bleibt. Die Schnittstelle antwortet 401 |
| Die Aufstellung wurde mit der falschen Kennung geholt | Verlinkt wird `report/<id>`, geöffnet `report-details/<andere id>`. 404, und der Kader bleibt leer |
| Der Verlaufsreiter fehlte | Dort stehen die Bestätigungen. 48 erfundene „Bestätigung fehlt" auf 24 Spielen |
| Gelesen wurde, bevor die Seite ihre Daten hatte | Ohne Paarung liegt der Gastkader auf der Heimseite — 52 von 87 Karten fanden ihren Spieler nicht |

Dazu einer, der laut war: 78 von 108 Befunden hießen „Verwarnungszähler nicht
verfügbar". Die Regel hatte recht — die Karten der Saison lagen nirgends.
Seitdem liegen sie im Artefakt.

Danach: **24 Spiele, 36 Befunde**, und die verteilen sich auf Ordnungsdienst,
Feldverweise, fehlende Bestätigungen und Spielerfotos. Das ist die Arbeit, die
ein Staffelleiter wirklich hat.

## Zusehen

**Der Schalter steht in den Einstellungen**: *Beim Prüfen zusehen*. Ab Werk
aus — ein Fenster, das sich von selbst öffnet und durch DFBnet klickt, ist
beim Zusehen schön und bei der Arbeit im Weg: es nimmt den Vordergrund und
fängt Tastendrücke ab.

Gelesen wird er **vor jedem Anmelden**, nicht beim Start des Dienstes: wer ihn
umlegt, sieht den nächsten Lauf. Im Container gibt es keinen Bildschirm; dort
fällt der Dienst auf das unsichtbare Fenster zurück und schreibt das ins
Protokoll, statt an einer Einstellung zu scheitern, die mit dem Prüfen nichts
zu tun hat.

`PRUEFDIENST_BROWSER_SICHTBAR` ist nur noch die Vorgabe für den ersten Lauf,
bevor jemand den Schalter angefasst hat.

Wer dem Prüflauf auf dem eigenen Rechner zusehen will — mit den Regeln und
Zugangsdaten der Entwicklungsumgebung:

```bash
make pruefdienst-zusehen            # Beispieldaten, kein Browser
make pruefdienst-zusehen L=dfbnet   # echter, sichtbarer Browser
```

Der Container wird dafür angehalten: es gibt genau eine DFBnet-Sitzung, und
zwei Dienste würden sich um jeden Auftrag streiten.

Ohne sichtbaren Browser steht der Fortschritt in der Oberfläche unter
**Prüflauf** — Schritt, Balken und Protokoll, im Drei-Sekunden-Takt.

## Was er **nicht** tut

**Er trägt nichts in DFBnet ein**, solange nicht *beide* Schalter an sind:

| | |
|---|---|
| in der Oberfläche | Prüflauf → „Übertragung freigeben" |
| in der Umgebung | `PRUEFDIENST_DARF_SCHREIBEN=1` |

Eine Prüferfreigabe ist eine Handlung, die ein Verein sieht. Sie soll nicht
passieren, weil ein Container gestartet wurde.

## Der Stand, ehrlich

| | |
|---|---|
| Anfordern, anmelden, Fortschritt, Abschluss, Fehlerbehandlung | **geprüft** — gegen ein nachgebautes Gateway und den Demo-Leser |
| Meldung einer Staffel holen (Initialisierung) | gebaut, **nicht gegen das echte DFBnet geprüft** |
| Spielbericht aus HTML lesen | **geprüft** — gegen echtes, aufgezeichnetes DFBnet-HTML (`tests/aufnahmen/`): Kopfdaten, Karten, Tore, Wechsel, Bestätigungen, Vorkommnisse |
| Anmelden, Staffel wählen, Trefferliste, Bericht lesen, Aufstellung holen | **gegen das echte DFBnet gelaufen** (19.09.2026, 24 Spielberichte einer Staffel, nur lesend) |
| Aufstellung aus der Schnittstelle | die **Übersetzung** ist geprüft (`aufstellung.py`, 99 %); der Abruf ist gebaut (zwei Aufrufe mit der Sitzung des Browsers), **nicht gegen das echte DFBnet geprüft**. Der DOM-Rückfall der alten Anwendung ist nicht portiert — misslingt der Abruf, bleibt die Aufstellung *unbekannt* und keine Regel macht daraus einen Verstoß |
| Regeln, die **nur den Bericht** brauchen | **übernommen und geprüft** (`regeln.py`, 100 %): Vorkommnisse, Kommentare an Bestätigungen, Ordnungsdienst, fehlende Bestätigungen, Fristen nach § 59 (17), Dokumente, Spielrecht aus der Aufstellung |
| Der **Regelkatalog** des Staffelleiters (32 Regeln) | **übernommen, geprüft und im Lauf** (`regelwerk/`, 250 übernommene Tests): Altersklassen, Stammspieler, Karten, Spieldurchführung, Spielabbruch, Spielerfoto, Spielrecht, Wechsel und Spielführer, Spielbericht |
| Verwarnungszähler nach § 58 | **gebaut und am echten Lauf geprüft**: die Karten liegen im Artefakt, `GatewayAuskunft` rechnet daraus „seit der letzten Sperre". Ohne Passnummer oder ohne Antwort kommt `None` — *weiß ich nicht* —, und die Regel sagt das selbst, statt eine 0 zu behaupten |
| Einsätze in höheren Mannschaften (Stammspieler, § 68) | **gebaut** — nicht über `Auskunft`, sondern über die Aufstellung: DFBnet liefert je Spieler die Saisoneinsätze (`einsaetze_aus_api`), der Übersetzer macht daraus `Person.einsaetze`, und `einsatzquote_bei` rechnet die 50 %. Beim echten Lauf am 19.09.2026 trugen 22 von 22 Spielern ihre Einsätze. Kommt der Abruf nicht durch, bleibt die Historie **leer** statt 0 — und die Regel sagt, dass sie nichts weiß |
| Ein Bericht, der nicht kam | wird eine **Warnung am Spiel**, keine leere Liste. Eine leere Liste sieht in der Warteschlange aus wie „geprüft und sauber" |
| Meldung einer Staffel holen (Initialisierung) | gebaut: Spielplanbearbeitung, „Eigene Staffeln", Staffel öffnen, Reiter „Mannschaften", Tabelle lesen (`meldung.py`, 100 %). **Nicht gegen das echte DFBnet geprüft, und von dieser Seite gibt es keine Aufnahme** — die Tests beschreiben den Aufbau, den die alte Anwendung vorfand. Misslingt es, kommt eine leere Liste, und die überschreibt im Artefakt nichts |
| Prüferfreigabe in DFBnet | **am 30.11.2026 scharf gelaufen**: zwei Freigaben gingen durch (vom Staffelleiter in DFBnet bestätigt). Drei Dinge waren dafür nötig: der Reiter „Spielverlauf“ wird geprüft geöffnet und notfalls auf zwei weiteren Wegen (der erste Klick blieb auf „Info“); fehlt der Knopf im Fenster der Trefferliste, geht es über die Spielbericht-App; und Erfolg wird **am Knopf** erkannt („Prüferfreigabe“ weg, „Freigabe zurücknehmen“ da) — der Status auf dem Reiter Info zog nach dem Neuladen nicht nach. Jede gescheiterte Freigabe nennt die Knöpfe und die Adresse, die DFBnet zeigte |
| Die **eigenen Staffeln** holen | **gebaut und am echten DFBnet gelaufen** (21.10.2026): Spielplanbearbeitung, Haken „Eigene Staffeln“, Trefferliste lesen (`meldung.staffeln_lesen`, 16 Tests gegen die abgelesenen Zeilen). Sie ersetzt das Abschreiben von Hand — genau daran war die Prüfung gescheitert. Die Legende unter den Daten steht im selben `tbody`; unterschieden wird am Knopf „Staffel bearbeiten“ |
| Schon freigegebene Berichte **nicht** erneut lesen | **gebaut und am echten DFBnet geläufen** (22.10.2026): der Stand steht nicht als Text in der Zelle, sondern als `title` am Symbol — `zellen[-1]` war immer leer. „Prüferfreigabe“ ist der Stand, den die eigene Freigabe setzt; solche Zeilen werden übersprungen und das steht im Protokoll. „Schiedsrichterfreigabe“, „In Nacherfassung“ und ein **leerer** Stand werden geprüft — unbekannt heißt nicht erledigt |
| Regeldateien aus dem Artefakt | **gebaut und am echten Lauf geprüft**: der Quelltext steht im Artefakt, der Dienst schreibt ihn vor jedem Lauf in `/data/regeln` und führt darüber Buch in `_aus_artefakt.json`. Eine gelöschte Datei fällt beim nächsten Lauf, die mitgelieferten Vorlagen bleiben. Wer bisher eine Regel ändern wollte, brauchte eine Konsole auf dem Pi |
| Fallanlage (Sportgericht) | **gebaut** (`fallanlage.py`, wörtlich übernommen; die Selektoren sind dort am 31.08.2026 am lebenden Modul abgelesen — bis vor das Speichern). **Noch nie scharf gelaufen.** Sie wird nur über einen eigenen Knopf am Vorgang vorgemerkt, nie beim Abhaken, und das Artefakt weist sie ab, solange Sportgericht, Spielnummer oder Grund fehlen |
| Eintragen **simuliert** | mit den Beispieldaten wird jede Übertragung als erledigt gemeldet — mit dem Vermerk „Simuliert — es war kein Browser bei DFBnet" an der Zeile. Nur so lässt sich der Weg bis zum Freigeben einmal durchklicken |

Was fehlt, liegt fertig in der alten Anwendung unter
`D:/DevLibrary/StaffelPilot/src/automation/` und `src/rules/` — rund 5000
beziehungsweise mehrere tausend Zeilen, über eine Saison gewachsen. Das wird
übernommen und nicht neu geschrieben.

> Von diesem Rechner aus gibt es keine DFBnet-Zugangsdaten, und ein Probelauf
> gegen das Livesystem ist eine Handlung, die ein Verband sieht. Der erste
> echte Lauf ist der Beweis, nicht diese Datei.

## Aufbau

```
src/homepi_pruefdienst/
  dienst.py       REINE Entscheidungen - Zeile zerlegen, Fortschritt, Wartezeit
  bericht.py      Spielbericht aus HTML (uebernommen, woertlich)
  regeln.py       die Regeln, die nur den Bericht brauchen (uebernommen)
  meldung.py      die Mannschaften einer Staffel aus der Tabelle (uebernommen)
  katalog.py      die Bruecke zu den Regeldateien (uebernommen)
  regelwerk/      das anpassbare Regelwerk (uebernommen, mit Vorlagen)
  auswahl.py      Namen gegen die Auswahlfelder von DFBnet (uebernommen)
  auskunft.py     der Verwarnungszaehler nach Paragraf 58
  freigabe.py     die Prueferfreigabe in DFBnet (uebernommen)
  aufstellung.py  Aufstellung aus der DFBnet-Schnittstelle (uebernommen)
  gateway.py      HTTP zum Artefakt
  leser.py        das Protokoll, und ein Leser ohne DFBnet
  dfbnet.py       der echte Browser
  schleife.py     der Ablauf
  __main__.py     Umgebung, Signale, Schleife
```

### Was übernommen ist und warum

`bericht.py` und `aufstellung.py` sind **wörtlich** aus
`D:/DevLibrary/StaffelPilot/src/automation/` übernommen. Sie sind dort über
eine Saison an echten Seiten gewachsen und haben zwei Fehler gefunden, die 630
andere Tests nicht sahen. Sie neu zu schreiben hieße, dieselben Fehler noch
einmal zu machen.

Deshalb sind sie auch von `ruff` und `mypy` ausgenommen: sie nach unserem
Geschmack umzuformen hieße, jede Zeile anzufassen, die sich bewährt hat — und
der Vergleich mit dem Original wäre danach keiner mehr. Gehalten werden sie
durch die Golden-Tests.

**Aus dem HTML kommt keine Aufstellung.** Die Seite nennt die beiden
Mannschaftsnamen und sonst nichts; Spieler, Geburtsdaten, Spielrecht und Fotos
kommen aus der Aufstellungsschnittstelle. Ein eigener Test hält das fest —
sonst sähe der leere Kader aus wie ein Extraktor, der aufgehört hat zu
arbeiten.

Das Zerlegen einer Tabellenzeile steht in `dienst.py` und nicht in
`dfbnet.py` — es ist die Stelle, die kaputtgeht, wenn DFBnet eine Spalte
verschiebt, und dort ist sie in Millisekunden prüfbar. Beide Anordnungen, die
DFBnet bisher hatte, haben einen Test.

## Was die Regeln **nicht** tun

Sie beurteilen nichts. Ein Vorkommnis wird vorgelegt, nicht bewertet;
Stichworte heben nur die Schwere an, damit ein Eintrag über Gewalt nicht
zwischen zwanzig Routinenotizen verschwindet. Was er bedeutet, entscheidet der
Staffelleiter.

Und sie machen aus **Unwissen keinen Verstoß**. Das ist die Regel, an der die
beiden echten Fehlalarme hingen:

* Eine leere Aufstellung heißt *nicht abgerufen*, nicht *niemand da* — sonst
  bekommt jeder Heimverein eine Mahnung wegen fehlendem Ordnungsdienst.
* Ein unlesbarer Zeitstempel wird gemeldet (`confirmation_unlesbar`) und nicht
  verschwiegen: Schweigen sähe genauso aus wie „fristgerecht".

Dasselbe Prinzip wie beim Spielerfoto in `aufstellung.py`.

## Was an einem Befund haengt

Neben Text und Schwere gibt jede Regel ihre **Einzelheiten** mit: Zeitstempel,
Rollen, Namen. Sie sind keine Zierde -- aus ihnen wird im Artefakt der Satz im
Schreiben an den Verein: aus `signed_at` wird "erst am 22:35", aus `roles` die
Aufzaehlung der Doppelfunktion.

`als_befund` laesst nur Zeichenketten durch, hoechstens zwoelf und je 200
Zeichen, und wirft Leeres weg. Das Wegwerfen ist Absicht: die Vorlage laesst
einen Satzteil verschwinden, wenn sein Wert **fehlt** -- ein leeres `""` waere
ein Wert, und im Brief stuende "erst am " mit einer Luecke dahinter.

## Die Regeln, die dem Staffelleiter gehören

Zweiunddreißig Prüfungen der Spielordnung stehen **nicht im Programm**, sondern in
Python-Dateien in einem Ordner, der ein neues Abbild überlebt:

```
PRUEFDIENST_REGELN=/data/regeln     # Vorgabe
```

Beim ersten Lauf werden die mitgelieferten Vorlagen dorthin kopiert — und
danach **nie wieder überschrieben**. Was jemand angepasst hat, bleibt, auch
wenn eine neue Fassung der Vorlage mitkommt. Eine Aktualisierung, die eine von
Hand geschärfte Regel zurücksetzt, ist schlimmer als eine veraltete Vorlage,
weil sie nichts sagt.

**Im Artefakt stehen sie gleich nach dem Start des Dienstes**, nicht erst
nach dem ersten Prüflauf: Katalog und Vorlagen gehen beim Start einmal hinüber
(`Prueflauf._abgleichen`), danach wie bisher je Lauf. Bis zum 30.11.2026 kam
beides nur mit dem Prüflauf -- auf dem Pi waren Anmeldeprobe und Staffeln
durch, und unter "Regeln" stand nichts. Steht das Gateway beim Start noch
nicht, versucht er es in der nächsten Runde wieder.

**Stammspieler (§ 68 (2) b)), seit dem 30.11.2026 so gezählt:** je
hinterlegter höherer Mannschaft *dieser* Mannschaft (nicht der ganzen
Staffel) alle ihre Spiele ohne Freundschaftsspiele; wer in mindestens der
Hälfte davon mindestens eine Minute **für** sie gespielt hat, ist
Stammspieler, ab ihrem fünften Spiel. Wie viele Spiele sie hatte, weiß der
Kader zusammen: jeder, der dort auf dem Bogen stand, kennt einige. Vorher
zählten die eigenen Einsätze des Spielers (fünf von den ersten fünf =
100 %), Freundschaftsspiele zählten mit, und weil die höheren Mannschaften
aller Vereine einer Staffel vereinigt wurden, zählten auch Ligaspiele gegen
fremde „höhere" als Einsatz oben. `stammspieler_kennzeichnung` nennt jeden
Stammspieler mit „7 von 9 Spielen bei …", U23 mit Vermerk.

Die **vierte Verwarnung** (`verwarnung_vier` in `30_karten.py`) ist am
30.11.2026 aus der alten Anwendung nachgezogen (`fourth_yellow_card`). Dort
legte sie selbst einen Vorgang mit Vorwarnung an den Verein an; hier ist sie
ein Hinweis, und das Schreiben entscheidet der Staffelleiter.

Eine Regeldatei beginnt nicht mit sechs `from …`-Zeilen: `regel`, `melde`,
`ANZAHL` und die Datumshilfen stellt der Lader. Ein Linter versteht das nicht
— eine Konfigurationsdatei ist aber auch kein Modul.

**Ein Fehler legt genau eine Regel still, und zwar laut.** Eine kaputte Datei
liefert je Spiel den Befund „Regel X ist fehlerhaft" (kritisch, damit das
Spiel sich nicht abhaken lässt), alle anderen laufen weiter. Wird gar keine
Regel geladen — kein Schreibrecht auf dem Band, nichts ausgerollt —, steht das
genauso an jedem Spiel.

**Der Ü32-Wert.** `10_altersklassen.py` erlaubt drei Spieler unter dem
Altersband. Das ist der Wert aus dem laufenden Betrieb im Kreis Dresden,
mündlich bestätigt am 06.09.2026; eine schriftliche Fundstelle gibt es nicht.
Genau deshalb steht er in einer Datei, die sich ändern lässt.

### Wessen Regelsatz gilt

Einmal je Lauf holt er `GET /staffelpilot/regelsatz`: was aus ist und welche
Werte gelten, bei dem, der den Lauf angefordert hat. Das Protokoll nennt ihn.
Kommt keine Antwort, wird mit den Vorgaben geprüft, und auch das steht im
Protokoll.

Einstellbar sind heute die Fristen nach § 59 (17): `Fristen` in `regeln.py`,
gemeldet mit dem Katalog (`_parameter_zu`). Vorgabe und geprüfte Zahl stehen an
derselben Stelle, und ein Test hält sie zusammen. Regeldateien können noch
keine Parameter melden.

### Was die Regeln noch nicht wissen

Der Katalog läuft im Prüflauf mit — neben den eingebauten Regeln, nicht statt
ihrer. Zwei Angaben fehlen ihm noch:

* die **höheren Mannschaften** je Mannschaft. Das Artefakt führt sie, der
  Dienst holt sie noch nicht; der Übersetzer erschließt sie so lange aus den
  Namen („SV Loschwitz" steht über „SV Loschwitz 2"). Das ist die
  Rückfallebene der alten Anwendung — die gepflegte Liste kennt
  Spielgemeinschaften, die aus einem Namen nicht abzulesen sind.
* die **Saisongeschichte** für Verwarnungszähler und Einsätze in höheren
  Mannschaften. `Auskunft` antwortet dann `None`, also *weiß ich nicht*, und
  die Regeln sagen das selbst.

Die **Spieltage** stehen seit dem 19.09.2026 an der Staffel und lassen sich
unter *Staffeln verwalten* eintragen. Leer heißt *nicht bekannt*: dann bleibt
die U23-Ausnahme an den letzten vier Spieltagen stehen, und
`spieltage_unbekannt` sagt, dass hier etwas ungeprüft blieb. Aus DFBnet holt
der Dienst die Zahl noch nicht.

## Entwickeln

```bash
cd services/pruefdienst
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy
uv run pytest --cov
```

`dfbnet.py` und `__main__.py` sind von der Abdeckung ausgenommen: das eine
braucht einen Browser, das andere einen Prozess. Eine Zahl, die so tut, wäre
schlimmer als die ehrliche Lücke.

`bericht.py` ebenfalls, aus einem anderen Grund: er ist durch die Golden-Tests
gehalten und kommt dabei auf **70 %**. Was fehlt, sind Zweige für
Auszeichnungsvarianten, von denen hier keine Aufnahme existiert — sie mit
selbst erfundenem HTML anzufahren hieße, die eigene Erfindung zu prüfen und
nicht DFBnet. Die Schwelle von 90 % gilt damit für das, was wir selbst
geschrieben haben.

### Der ganze Weg

`services/web/e2e/staffelpilot.spec.ts` geht ihn durch — Ersteinrichtung,
Recht vergeben, Staffel anlegen, Zugang hinterlegen, Saisondaten holen,
Prüflauf, Befund entscheiden, abhaken, freigeben. Gegen einen echten
Container, eine echte Datenbank und diesen Dienst:

```bash
make e2e
```

Beide Reisen dort brauchen eine **frische** Installation — die eine richtet
ein, die andere prüft, dass die Einrichtung noch offen ist. Sie bekommen
deshalb je einen eigenen Durchgang.
