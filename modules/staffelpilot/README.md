# homepi-staffelpilot

Spielberichte pruefen und abhaken - der Kern der Arbeit eines Staffelleiters.

Geprüfte Spielberichte kommen ueber `POST /staffelpilot/import` herein, ihre
Befunde werden entschieden, und **erst wenn zu jedem Befund eine Entscheidung
vorliegt**, laesst sich ein Bericht abhaken. Das ist die eine Zusage dieses
Artefakts: nichts uebersehen.

Die zweite steht daneben und ist genauso wichtig: **hier wird nichts
verschickt.** Aus einem Befund entsteht ein Entwurf aus einer Vorlage - Wort
fuer Wort vorhersagbar, ohne erzeugte Sprache. Abgeschickt wird er von einem
Menschen, in seinem Mailprogramm.

## Endpunkte

### Die taegliche Arbeit

| Endpunkt | |
|---|---|
| `GET /` | Warteschlange, optional `?staffel_id=` und `?nur_faellig=true` |
| `GET /zusammenfassung` | die Zahlen fuer die Kachel |
| `GET /spiele/{id}` | ein Bericht mit seinen Befunden, sortiert |
| `POST/DELETE /spiele/{id}/haken` | abhaken und wieder loesen |
| `POST /befunde/{id}/entscheidung` | `kenntnis` oder `verworfen` (mit Grund) |
| `DELETE /befunde/{id}/entscheidung` | zurücknehmen — der Haken fällt mit |
| `GET /befunde` | alle Befunde flach, `?staffel_id=` und `?nur_offen=` |

### Was aus einem Befund wird

| Endpunkt | |
|---|---|
| `POST /befunde/{id}/vorgang` | Entwurf erzeugen - Mahnung oder Antrag |
| `GET /vorgaenge` | Liste, optional `?zustand=entwurf\|versandt\|erledigt` |
| `GET/PATCH/DELETE /vorgaenge/{id}` | oeffnen, Text aendern, verwerfen |
| `POST /vorgaenge/{id}/zustand` | weiterstellen |

### Stammdaten

| Endpunkt | |
|---|---|
| `GET/POST /staffeln`, `PATCH/DELETE /staffeln/{id}` | Staffeln verwalten |
| `GET/PUT /staffeln/{id}/mannschaften` | Mannschaften und ihr Aufbau |
| `GET/PUT /regeln`, `PATCH /regeln/{id}` | Regelkatalog, und darin der eigene Regelsatz |
| `GET/PUT /einstellungen` | die eigenen: Staffelleiter, Verband, Zeitraeume, Pause |
| `GET/PUT/DELETE /zugang` | die eigenen DFBnet-Zugangsdaten (verschluesselt) |
| `POST /import` | geprueftte Berichte einspielen |

### Was der Prüfdienst treibt

| Endpunkt | |
|---|---|
| `GET/POST /auftraege` | Prueflauf oder Initialisierung anfordern |
| `GET /auftraege/offen` | der eigene, der laeuft -- oder `null`. Beim Pruefdienst der aelteste von allen |
| `GET /auftraege/{id}` | einer mit seinem Protokoll |
| `POST /auftraege/{id}/fortschritt` | vom Pruefdienst |
| `POST /auftraege/{id}/abschluss` | vom Pruefdienst, oder Abbruch |
| `GET/POST /uebertragungen` | was nach DFBnet hinaus soll |
| `POST /uebertragungen/pause` | der eine Schalter |
| `POST /uebertragungen/wiederholen` | Gescheitertes zurueck in die Schlange |
| `POST /uebertragungen/{id}/selbst-geprueft` | Gescheiterte Freigabe, die der Staffelleiter in DFBnet selbst geregelt hat |
| `POST /uebertragungen/{id}/abschluss` | vom Pruefdienst |
| `POST /zugang/abholen?konto=` | Zugangsdaten, nur fuer den Pruefdienst |
| `GET /regelsatz` | der eigene Regelsatz, aufgeloest |

## Die Entscheidungen, die hier stecken

**Ein Prueflauf ist die vollstaendige Aussage ueber einen Bericht**, kein
Nachtrag: was er nicht mehr meldet, ist keine offene Arbeit mehr. Was es schon
gab, wird **weitergefuehrt und nicht ersetzt** - an der Kennung des Befundes
haengen Entscheidung und Vorgang. Bis zum 23.11.2026 wurde ersetzt, und mit
jedem Lauf verschwanden alle Mahnungen und Antraege des Spiels, auch versandte;
ihre Nummer bekam das naechste Schreiben.

Wiedererkannt wird an Regel, Person und Mannschaft. Die Mannschaft gehoert dazu,
weil nicht jede Regel eine Person nennt: zwei verspaetete Bestaetigungen in
einem Spiel sind zwei, und das Schreiben an den Heimverein gehoert nicht an den
Befund des Gastes. Stimmt alles drei bei mehreren ueberein, entscheidet der
Text; ist keiner am Text zu erkennen und sind es gleich viele, gilt die
Reihenfolge (die Regel hat neu formuliert). Sonst wird nicht geraten: ein Befund
zu viel faellt auf, ein Schreiben am falschen Befund nicht.

**Ein Befund mit Vorgang bleibt, auch wenn der Lauf ihn nicht mehr meldet** -
in jedem Zustand, hinter den gemeldeten:

- *versandt* oder *erledigt*, weil der Verein das Schreiben hat. Eine Akte, die
  es nicht kennt, waere falsch, und seine Nummer bekaeme ein anderes.
- ein *Entwurf*, weil ein Lauf auch dann weniger meldet, wenn DFBnet die
  Aufstellung gerade nicht hergab. Der Text kann von Hand geschrieben und der
  Fall beim Sportgericht schon angelegt sein; was ein Mensch angelegt hat,
  verwirft kein Prueflauf.

Der Preis: dem Entwurf sieht man nicht an, dass der letzte Lauf den Verstoss
nicht mehr gemeldet hat. Wer ihn verwirft, ist mit dem naechsten Lauf auch den
Befund los. Solange der Befund steht, braucht er wie jeder andere eine
Entscheidung, bevor der Bericht abgehakt werden kann.

**Bleibt nach einem Lauf ein Befund offen, faellt der Haken** - und mit ihm
`abgehakt_am`. Abgehakt heisst, zu jedem Befund liegt eine Entscheidung vor; ein
Lauf, den niemand angesehen hat, aendert daran nichts. Bis zum 23.11.2026 blieb
der Haken stehen, und der neue Befund verschwand hinter einem erledigten Spiel.
Ein Lauf ohne offenen Befund laesst Haken und Zeitpunkt, wie sie sind: was schon
entschieden war, muss niemand noch einmal abhaken.

Die Prueferfreigabe zu dem Spiel haengt an derselben Zusage. Sie sagt dem
Verein, der Bericht sei geprueft, und der Pruefdienst laesst einen freigegebenen
Bericht danach aus - der offene Befund kaeme mit keinem Lauf mehr nach. Was mit
ihr geschieht, richtet sich nach ihrem Zustand:

| Zustand | |
|---|---|
| `offen` | wird zurueckgezogen. Das erneute Abhaken merkt sie wieder vor |
| `fehler` | ebenso - "alle wiederholen" schickte sie sonst doch noch hinaus |
| `laeuft` | bleibt. Der Pruefdienst ist in DFBnet schon dabei, und ohne die Zeile koennte er nicht melden, was herauskam |
| `selbst` | bleibt. Das erneute Abhaken merkt sie wieder vor |
| `fertig` | bleibt, und ein erneutes Abhaken merkt keine zweite vor. Hat jemand die Freigabe in DFBnet zurueckgenommen, erteilt er sie dort auch wieder |

Zurueckgezogen heisst hier geloescht und nicht angehalten: den Haken hat niemand
angefasst, und eine Zeile, die wartet, ohne dass jemand weiss worauf, waere eine
offene Arbeit, die niemand erledigen kann. Das gilt auch, wenn der Haken vorher
schon von Hand entfernt war. Die Fallanlage bleibt; sie gehoert zu ihrem Vorgang.

**Eine Prueferfreigabe geht nur hinaus, solange das Spiel abgehakt ist.**
Geprueft wird bei der Ausgabe an den Pruefdienst und nicht beim Vormerken:
dazwischen liegen Stunden, in denen jemand den Haken entfernt, eine Entscheidung
zuruecknimmt oder eine gescheiterte Freigabe wiederholt. Solange der Haken fehlt,
bleibt die Zeile `offen` und wartet; das Abhaken gibt sie wieder frei. Der
Staffelleiter zaehlt sie mit, der Pruefdienst nicht. Was er schon uebernommen hat
(`laeuft`), holt auch das nicht zurueck.

**Der Weg eines Befundes kommt von aussen.** Ob aus einem Feldverweis ein
Sportgerichtsfall wird, steht in der Spielordnung, und die kennt dieses
Artefakt nicht. Der Prueflauf sagt es beim Einspielen (`weg`); hier entsteht
daraus der passende Entwurf.

**Der Aufbau der Mannschaften ist geraten, und das steht dran.** Welche
Mannschaft eines Vereins ueber welcher spielt, liefert DFBnet nicht mit - es
wird aus dem Namenszusatz geschlossen. Ein falscher Schluss faellt nicht laut
auf: er aendert still, wessen Einsaetze als Stammspieler zaehlen. Deshalb
traegt jede Zeile "geraten" oder "bestaetigt", eine Spielgemeinschaft gilt als
"pruefen", und eine Handkorrektur ueberlebt jedes weitere Einspielen. Eine
angehaengte Zahl ueber 20 ist eine Jahreszahl und keine Mannschaftsnummer
("Dresdner SC 1898").

**Der Schalter an einer Regel gehoert dem Staffelleiter** - jedem sein eigener,
siehe "Der Regelsatz". Der Katalog meldet, was es gibt - nicht, was jemand
davon sehen will. Was der Prueflauf nicht mehr meldet, verschwindet: ein
Schalter fuer eine Regel, die niemand mehr prueft, verspricht etwas, das nicht
passiert.

**`faellig` wird berechnet, nicht gespeichert.** Der Pruefzeitraum verschiebt
sich mit jedem Tag; ein geschriebener Wert waere am Morgen darauf falsch.

**Ein Auftrag ist ein Datensatz, kein Prozess.** Der Prueflauf faehrt
minutenlang einen Browser und laeuft im Pruefdienst; hier steht nur, wer ihn
angefordert hat, wie weit er ist und was herauskam. Das Gateway darf neu
starten, ohne dass jemand vor einer Anzeige sitzt, die nie wieder
weiterzaehlt. Es gibt je Konto genau **einen** offenen Auftrag, weil es je Konto
genau eine DFBnet-Sitzung gibt. Der Pruefdienst arbeitet sie nacheinander ab,
der aelteste zuerst; wer wartet, sieht, wie viele vor ihm sind.

**Eine Entscheidung laesst sich zuruecknehmen -- solange nichts hinaus ist.**
Der Haken faellt dabei mit: abgehakt heisst, zu jedem Befund liegt eine
Entscheidung vor. Ist zu dem Befund schon ein Schreiben **versandt**, geht es
nicht; der Verein hat es, und ein Befund, der hier wieder "offen" heisst,
waere eine Akte, die dem widerspricht.

**Die Uebertragung ist auf einer frischen Installation pausiert.** Eine
Freigabe in DFBnet ist eine Handlung nach aussen; sie soll nicht passieren,
weil jemand die Software zum ersten Mal gestartet hat. Sie ist idempotent
ueber `(aktion, referenz)` -- abhaken, Haken entfernen und wieder abhaken
erzeugt keine zwei Freigaben.

**Nicht jede Freigabe laesst sich eintragen.** Ein ausgefallenes Spiel fuehrt
DFBnet auf "In Planung" und bietet dafuer keine Prueferfreigabe an (06.12.2026).
"Wiederholen" half dort nie, und der Fehler blieb stehen. Darum kann der
Staffelleiter eine gescheiterte Freigabe mit "Selbst geprueft" bestaetigen: die
Zeile geht auf `selbst`, zaehlt nicht als eingetragen und wird nicht mehr
versucht. An der Fallanlage gibt es das nicht -- ihr fehlte danach das
Aktenzeichen. Die erste Zeile von `letzter_fehler` ist der Grund fuer den
Staffelleiter, alles nach dem Umbruch sind Einzelheiten fuer die Fehlersuche.

**Das DFBnet-Passwort liegt verschluesselt.** Der Schluessel steht in der
Umgebung (`STAFFELPILOT_SCHLUESSEL`), nicht in der Datenbank -- sonst laege er
neben dem, was er schuetzt. Fehlt er, wird **nichts** abgelegt, und die
Oberflaeche sagt das, bevor jemand tippt. Der Preis: wer den Schluessel
verliert, traegt die Zugangsdaten neu ein. Das ist der richtige Preis.

## Was hier bewusst nicht liegt

Die **DFBnet-Automation**. Sie faehrt minutenlang einen echten Browser und
gehoert nach [docs/06-artefakte.md](../../docs/06-artefakte.md) in einen
eigenen Dienst - im gemeinsamen Gateway-Prozess wuerde sie jedes andere
Artefakt blockieren, und die synchrone Playwright-API laesst sich aus einer
laufenden Event-Loop ohnehin nicht aufrufen.

**Er ist gebaut**: `services/pruefdienst` (eigener Container, eigene README).
Was er schon tut und was ihm noch fehlt, steht dort. Der Dienst

1. holt sich die Zugangsdaten (`POST /zugang/abholen`),
2. nimmt den offenen Auftrag (`GET /auftraege/offen`),
3. meldet Fortschritt (`POST /auftraege/{id}/fortschritt`),
4. spielt ein (`POST /import`, `PUT /regeln`,
   `PUT /staffeln/{id}/mannschaften`),
5. schliesst ab (`POST /auftraege/{id}/abschluss`),
6. arbeitet die Uebertragungen ab -- **nur wenn sie nicht pausiert ist** --
   und meldet jede einzeln (`POST /uebertragungen/{id}/abschluss`).

Noch offen: die **Mahnung als PDF**. Der Vordruck des Verbandes wird im alten
StaffelPilot ausgefuellt (`src/core/mahnung.py`); hier gibt es den Text, aber
kein Formular.

Ebenfalls nicht uebernommen: der Auftragstyp `sportrichter_mail` der alten
Warteschlange. Schreiben werden vorbereitet und von einem Menschen
abgeschickt; ein Programm, das Post an einen Sportrichter verschickt, ist
etwas anderes als eines, das einen Entwurf hinlegt.

Die bestehende Anwendung, aus der die Fachlichkeit stammt, liegt unter
`D:/DevLibrary/StaffelPilot` und ist von diesem Artefakt unberuehrt.

Artefakt im HomePI-Gateway. Grundgeruest kommt aus `homepi-core`:
Einstellungen, Logging, `/health`, `/info`, Fehlerformat, Anfrage-Kennung,
Anmeldung. Das Artefakt ist `Zugang.GESCHUETZT` - in einem Spielbericht stehen
Namen und Entscheidungen ueber Personen.

**Fuer Agenten: [AGENTS.md](AGENTS.md)** - dort steht, was zu tun ist.

## Entwickeln

```bash
make dev                  # Umgebung hoch (Frontend 5173, API 18000)
make dev-testkonto        # Konto zum Durchklicken
uv sync
uv run ptw . --now        # Unit-Tests im Watch-Modus
```

Integrationstests brauchen die laufende Datenbank:

```bash
HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
  uv run pytest -m 'not smoke' --cov
```

Wie genau geprueft wird, steht in
[docs/12-testen.md](../../docs/12-testen.md).

### Die Karten einer Saison

`staffelpilot_karten` haelt fest, wer wann eine Karte bekommen hat -- Spieltag,
Wettbewerb, Person, Passnummer, Art, Minute. Sie sind **kein Befund**, sondern
Gedaechtnis: Paragraf 58 SpO rechnet ueber die Saison, die fuenfte Verwarnung
sperrt, und nach jeder Sperre faengt der Zaehler von vorn an. Nichts davon
steht im einzelnen Spielbericht.

Ein erneuter Import ersetzt die Karten desselben Spiels. Wuerden sie sich
anhaeufen, zaehlte Paragraf 58 nach dem dritten Prueflauf die dreifache Zahl.

**Gezaehlt wird hier nicht.** `GET /karten?pass_nr=...` gibt heraus, was das
Artefakt weiss (aus den eigenen Staffeln); die Schwellen stehen in den Regeldateien des Staffelleiters
(`30_karten.py`), und der Zaehler selbst im Pruefdienst (`auskunft.py`).

**Ausser fuer die Anzeige.** `statistik.py` rechnet die Saison zusammen, rein
und ohne Datenbank: `GET /statistik/karten` je Mannschaft und Spieler,
`GET /statistik/saison` Tore, Ausgaenge, Monate, Spielminuten und den
Vergleich der Staffeln. Der Stand bis zur naechsten Sperre folgt dabei
derselben Regel wie der Pruefdienst: nur Meisterschaft, nach einer Sperre von
vorn, und eine Gelbe im selben Spiel wie Gelb-Rot oder Rot zaehlt nicht mit.
Aendert sich die eine Stelle, muss die andere mit.

Fairnesspunkte: Gelb 1, Gelb-Rot 3, Rot 5. Ein ausgefallenes Spiel zaehlt in
keinem Durchschnitt.

### Erfundene Spiele

Der Pruefdienst kann statt DFBnet eine Attrappe lesen, die zu jeder Staffel
Spiele erfindet (`PRUEFDIENST_LESER=demo`). Zum Durchklicken ist sie
unverzichtbar. Zwischen echten Spielen ist sie ein Spiel, aus dem eine Mahnung
an einen Verein entstehen kann, den niemand geprueft hat -- genau das ist am
20.09.2026 passiert: drei erfundene Spiele standen zwischen achtundzwanzig
aus DFBnet.

Darum huetet dieses Artefakt seine Liste selbst. Ein Import mit Kennungen, die
mit `DEMO-` anfangen, wird **abgewiesen** (409), solange in den Einstellungen
nicht ausdruecklich "Beispieldaten annehmen" steht. Der ganze Lauf, nicht das
einzelne Spiel: ein halb eingespielter Lauf sieht hinterher aus wie einer, bei
dem nichts war.

Der Praefix steht damit in zwei Diensten -- in `leser.BeispielLeser` des
Pruefdienstes und als `dienst.BEISPIEL_PRAEFIX` hier. Das ist Absicht: wer die
scharfen Daten huetet, darf sich nicht darauf verlassen, dass der andere
Dienst ehrlich bleibt. Ein Test haelt die Zeichenkette fest.

`GET /beispieldaten` sagt, wie viele noch stecken, `DELETE /beispieldaten`
raeumt sie weg -- nur sie, die Bedingung steht auf der Kennung und nicht auf
einem Zeitraum. In der Oberflaeche erscheint der Knopf dafuer **nur, wenn es
welche gibt**.

### Die Mahnung

Der Vordruck des Verbandes ("Mahnungsformular Bagatellsachen") liegt im Paket
unter `vordrucke/`. Er ist ein echtes AcroForm mit siebzehn benannten Feldern:
die Werte gehen in die Felder, die der Verband definiert hat, und nichts wird
an geratenen Koordinaten darueber gedruckt. Eine geaenderte Fassung faellt
deshalb **laut** auf -- unbekanntes Feld -- statt Text in den falschen Kasten
zu setzen.

`GET /vorgaenge/{id}/mahnung.pdf` liefert es gefuellt. Was nicht bekannt ist,
bleibt **leer** und steht im Kopf `X-Fehlende-Felder`; die Oberflaeche nennt
die Luecken, bevor jemand das Schreiben abschickt. Ein Schriftstueck an einen
Verein traegt keine erfundenen Angaben.

Ein Kreuz wird nur gesetzt, wo der Verband einen Tatbestand vorsieht
(`REGEL_ZU_BAGATELLE`). Die Liste ist **geschlossen**: eine Regel ohne
Zuordnung bekommt keins. Ein geratenes Kreuz behauptete etwas, das niemand
geprueft hat.

### Die Einsatzübersicht

Wer aus einer Mannschaft wo wie oft gespielt hat, als PDF: für das
Sportgericht oder eine Mannschaft, die nachfragt. Gewünscht am 10.12.2026,
und ausdrücklich nebensächlich: sie liegt in der Spielprüfung hinter einem
Rechtsklick auf das Spiel und bekommt keinen Knopf.

`POST /spiele/{id}/einsatzuebersicht/{heim|gast}` fordert einen Auftrag
`einsaetze` an. Der Prüfdienst liest Aufstellung und Einsätze aus DFBnet,
vergleicht mit den hinterlegten höheren Mannschaften und legt das PDF am Spiel
ab. Je Mannschaft gibt es eines; ein neues ersetzt das alte.

Drei Dinge, die man beim Ändern wissen muss:

- **Mannschaften werden über DFBnets `teamId` getrennt**, nicht über den
  Namen: Herren, Ü35 und Ü50 heißen gleich, und im Pokal verrät auch die
  Spielklasse nichts.
- **Das Blatt bewertet nicht.** Es nennt Zahlen und den Maßstab des § 68.
- **Es trägt Geburtsdaten.** Deshalb `no-store`, und es geht mit dem Spiel.

### Die Fallprobe

**Ein Aktenzeichen ist dauerhaft.** Wer die Fallanlage ausprobieren will, legt
sonst ein Verfahren gegen eine benannte Person an -- und loescht es nicht
wieder. Es gibt deshalb eine Auftragsart `fallprobe`: sie geht denselben Weg
bis **vor** das Speichern (Menue, Suche, Treffer, Formular, Felder) und
druckt es nicht.

`POST /vorgaenge/{id}/fallprobe` fordert sie an -- mit denselben
Pflichtangaben wie die Anlage, denn eine Probe, die mehr durchlaesst als die
Sache selbst, prueft die falsche Sache. Ein **Auftrag** und keine Uebertragung:
die Uebertragung ist die Liste dessen, was wirklich hinaus soll.

Sie haengt **nicht** an den beiden Schaltern, die das Eintragen hueten. Eine
Probe traegt nichts ein; sie an ihnen haengen zu lassen hiesse, dass gerade
der nicht an sie herankommt, der sie am dringendsten braucht.

Geprueft ist der Weg zweifach:

* `tests/unit/test_fallanlage.py` im Pruefdienst -- die Logik, mit einer
  nachgebauten Playwright-Schnittstelle, in Millisekunden.
* `tests/browser/test_fallanlage_seite.py` -- **dieselben Selektoren in einem
  echten DOM**, gegen nachgebaute Seiten unter `tests/seiten/sportgericht/`
  und einen echten Chromium (`uv run pytest -m browser`). Ein Tippfehler in
  `input[name='kontext.suche.spielkennung']` faellt einer Attrappe nicht auf;
  er faellt beim ersten echten Fall auf, und der ist nicht zurueckzunehmen.

Dabei kam eine Berichtigung heraus: `context.new_page()` liefert eine leere
Seite, und auf einer leeren Seite gibt es kein Menue -- `_navigieren` lief in
einen Zeitablauf. Dass es in der alten Anwendung genauso stand, heisst nur,
dass es dort nie gelaufen ist.

### Die Mail an den Sportrichter

Der Pruefdienst legt den Fall an, DFBnet vergibt eine Nummer, und **aus dieser
Nummer entsteht die Mail an den Sportrichter.** Bis zum 26.10.2026 endete sie
in einer Meldungszeile: der Fall war angelegt, aber das Schreiben dazu liess
sich nicht vorbereiten, weil niemand mehr wusste, wie die Akte heisst.

Jetzt wandert sie mit: `POST /uebertragungen/{id}/abschluss` nimmt ein
`aktenzeichen` an, der Speicher traegt es an den Vorgang, und
`GET /vorgaenge/{id}/mail` macht daraus das Schreiben. Steht sie nicht auf der
Seite -- das kommt vor --, bleibt sie leer und laesst sich von Hand nachtragen
(`PATCH /vorgaenge/{id}`). Erfunden wird keine: sie benennt eine Akte, die es
dann nicht gaebe.

Der Wortlaut stammt vom Staffelleiter (30.08.2026) und steht in
`sportrichtermail.py`. Zwei Schreibfehler sind berichtigt; Aufbau, Reihenfolge
der Kerndaten und Tonfall sind seine. Betreff: `[Aktenzeichen], Verein,
Angeklagter` -- die Klammern gehoeren dazu, so sortiert der Sportrichter seine
Eingaenge. Der Text endet nach dem Hinweis, ohne Gruss; auch das ist seine
Entscheidung.

Zwei Schreiben, je nach Stand:

| Stand | Was `/mail` liefert |
|---|---|
| Fall noch nicht angelegt | Der **Antrag** an das Sportgericht, aus der Vorlage |
| Aktenzeichen da | Die **Mail an den Sportrichter**, aus der Nummer |

`fehlende_felder` nennt in beiden Faellen, was noch fehlt. Ein Schreiben mit
Luecke ist besser als eines mit erfundener Angabe -- aber nur, wenn die Luecke
auffaellt.

**Versendet wird nichts.** Nirgends. `tests/unit/test_kein_mailversand.py`
macht aus dieser Entscheidung eine Eigenschaft: keine Mailbibliothek, keine
Funktion, die wie ein Versand heisst, kein Selektor, der auf ein Postfach
zeigt, und kein Schalter, der es einschalten koennte. Geprueft wird das ganze
Mehrfachpaket und nicht nur dieses Artefakt -- gefaehrlich waere der
Pruefdienst, der mit einer angemeldeten DFBnet-Sitzung vor dem
Verbandspostfach steht.

### Die Einrichtung

Ohne DFBnet-Zugang und ohne Staffel bleibt jede Liste leer. Vorher stand dort
"keine Spielberichte" -- gemeint war "nicht eingerichtet", und das ist der
Unterschied zwischen einer Anwendung, die nichts zu tun hat, und einer, die
noch nichts tun kann.

`GET /einrichtung` beantwortet in **einer** Antwort, was fehlt: Zugang da,
Anzahl aktiver Staffeln, abgehakt, Schluessel vorhanden. Drei Abrufe dafuer
(Zugang, Staffeln, Einstellungen) waeren drei Gelegenheiten, auf halbem Weg
stehenzubleiben und etwas anzuzeigen, das nur zur Haelfte stimmt. Welcher
Schritt daraus folgt, entscheidet `dienst.einrichtung_schritt` -- und nur
dort, sonst beantwortet jede Ansicht es selbst und zwei von ihnen antworten
irgendwann verschieden.

Die Reihenfolge ist nicht beliebig: ohne Zugang laesst sich keine Staffel
holen. Von Hand angelegte Staffeln ersetzen ihn **nicht** -- ohne ihn liest
der Pruefdienst keinen einzigen Spielbericht.

**Geprueft wird wirklich.** Der Zugang wird nicht nur abgelegt, sondern mit
einer Anmeldeprobe gegen DFBnet ausprobiert: Auftragsart `anmeldeprobe`,
anmelden und sonst nichts. Ein eigener Auftrag und kein Nebenprodukt des
Staffelholens, denn ein falsches Passwort soll als falsches Passwort dastehen
und nicht als "Staffeln liessen sich nicht holen". Er liest nichts und aendert
nichts -- eine Probe, die nebenbei Daten anfasst, ist keine Probe, und ein
Verband sieht jeden Zugriff.

`einrichtung_erledigt` steht in den Einstellungen und wird am Ende des Weges
gesetzt -- oder wenn jemand ihn ueberspringt. Ein Weg, der sich nicht
schliessen laesst, ist eine Sackgasse. Umgekehrt macht der Knopf in den
Einstellungen ihn wieder auf; in der Navigationsleiste steht er nicht, denn er
wird einmal durchlaufen und stuende ab dem zweiten Tag nur im Weg.

Am 24.10.2026 scharf durchgelaufen: die Probe meldete "Angemeldet als
63630712" und schloss mit "Die Anmeldung bei DFBnet hat geklappt".

### Die Regeldateien

Der Quelltext der Pruefungen steht jetzt **im Artefakt**. Bisher lag er nur in
einem Band am Pruefdienst: wer eine Regel aendern wollte, brauchte eine
Konsole auf dem Pi.

`GET /regeldateien` listet sie ohne Quelltext -- dreissig Dateien mit je
zweihundert Zeilen waeren ein Viertelmegabyte fuer eine Liste. Der Text kommt
beim Oeffnen. `PUT` legt an oder ueberschreibt (am Dateinamen erkannt),
`PATCH` aendert Text oder Schalter, `DELETE` entfernt.

**Das ist ausfuehrbarer Code.** Er laeuft im Pruefdienst, in dessen Container,
mit dessen Rechten. Schreiben darf deshalb nur ein Verwalter; lesen jeder, der
das Artefakt sieht. Der Dateiname wird zu einem Pfad in jenem Ordner, also
laesst das Muster nur Ziffern, Buchstaben, Unterstrich und `.py` zu -- ein
`../` darin waere ein Weg aus dem Ordner heraus.

Der Pruefdienst schreibt sich die Dateien **vor jedem Lauf** in seinen Ordner
und fuehrt Buch darueber in `_aus_artefakt.json`. Ohne dieses Buch liesse sich
eine geloeschte Datei nicht von einer mitgelieferten Vorlage unterscheiden,
und das Aufraeumen leerte beim ersten Lauf das ganze Regelwerk.

**Die neun mitgelieferten Pruefungen kommen herueber.** Sie lagen bisher nur
im Ordner des Dienstes: die Oberflaeche zeigte "Keine eigenen Regeldateien",
obwohl neun liefen -- und zu bearbeiten gab es nichts. Vor dem Spiegeln bietet
der Dienst sie deshalb an (`POST /regeldateien/vorlagen`), und das Artefakt
entscheidet:

* **Einmal.** Der Vermerk steht als eigener Schluessel neben den
  Einstellungen, mit Unterstrich, denn er entscheidet nichts, sondern haelt
  etwas fest. Er liegt im Artefakt und nicht im Ordner: der ueberlebt kein
  neues Abbild, die Datenbank schon -- und eine Uebergabe, die sich nach jedem
  Neubau wiederholt, holt geloeschte Regeln zurueck.
* **Nie ueber etwas drueber.** Was schon dasteht, bleibt stehen, auch wenn
  eine neuere Fassung die Vorlage geaendert hat. Eine Aktualisierung, die eine
  von Hand geschaerfte Regel zuruecksetzt, ist schlimmer als eine veraltete
  Vorlage, weil sie nichts sagt. Zweite Sperre neben dem Vermerk: fiele der
  aus, griffe noch diese.

Danach fuehrt das Artefakt die Regeln allein. Der Lader des Dienstes legt
keine Vorlage mehr hin, sobald das Buch im Ordner liegt -- sonst waere jedes
Loeschen vergeblich: der Spiegel raeumte die Datei weg, und der naechste
Ladevorgang legte sie als Vorlage wieder hin. Die Regel liefe weiter, und
niemand saehe warum.

Abgeschaltet heisst: liegt im Artefakt, laeuft nicht -- besser als geloescht,
wenn jemand sie nur vorruebergehend stilllegen will. Entfernt heisst "wird
nicht mehr geprueft" und nicht "ist nie passiert": Befunde frueherer Laeufe
bleiben stehen.

**Der Editor.** Hochladen reicht fuer eine Regel, die anderswo entstanden ist;
wer eine Schwelle aendert, will sie nicht herunterladen, bearbeiten und wieder
hochladen. Das Feld faerbt deshalb ein, nummeriert die Zeilen -- die
Fehlermeldung des Laders nennt eine Zeile, und ohne Nummern zaehlt man sie ab
-- und behandelt Tabulator und Eingabetaste so, wie Python es verlangt:
einruecken, Einrueckung halten, nach einem Doppelpunkt eine Stufe tiefer.

Gebaut ist es als durchsichtiges `textarea` ueber einem `pre`
(`Quelltexteditor.tsx`). Damit behaelt das Browser-Textfeld alles, was es gut
kann -- Schreibmarke, Auswahl, Rueckgaengig, Vorlesen --, und das `pre`
darunter liefert nur die Farbe. **Kein Editorpaket:** die Oberflaeche hat drei
Laufzeitabhaengigkeiten und bindet nicht einmal eine Schrift von aussen ein,
weil sie auf einem Pi laeuft; CodeMirror waeren sechs Pakete mehr fuer ein
Feld, in dem Regeldateien stehen. Der Einfaerber (`quelltext.ts`) versteht
Python **nicht**, er erkennt es nur -- ob eine Datei laedt, sagt weiterhin der
Pruefdienst.

Weil der Tabulator hier einrueckt, gibt **Escape** ihn einmal frei: ein Feld,
das die Tastatur festhaelt, ist eine Falle und kein Editor. Das steht unter dem
Feld, denn raten wuerde es niemand. Die sechs Farben kommen aus den
vorhandenen Signalfarben und erfuellen AA in beiden Ansichten (gemessen am
24.10.2026: hell 4.67:1 bis 6.89:1, dunkel 5.76:1 bis 7.73:1) -- deshalb steht
der Quelltext-Blau in `tokens.css` als eigener Wert: als Rand reicht
`--farbe-fokus`, als Schrift auf heller Flaeche nicht.

### Der Regelsatz

Jeder Staffelleiter hat seinen eigenen: welche Regeln an sind, und mit welchen
Werten sie pruefen. Er gilt fuer alle seine Staffeln -- und da eine Staffel
genau einem Konto gehoert, gibt es nie die Frage, wessen gilt.

**Gespeichert wird nur, was abweicht** (`staffelpilot_regelwahl`). Ein Schalter
wie die Vorgabe ist keine Zeile, ein Wert gleich der Vorgabe auch nicht. Sonst
hielte das erste Speichern den heutigen Stand fest, und eine spaeter geaenderte
Vorgabe kaeme bei niemandem mehr an.

**Die Vorgabe des Schalters ist `Regel.aktiv`.** Die Spalte gab es vorher schon,
als es nur einen Staffelleiter gab. Was damals abgeschaltet war, bleibt damit
fuer alle aus, bis es jemand fuer sich einschaltet. Ueber die Oberflaeche aendert
sie niemand mehr.

**Was einstellbar ist, meldet die Regel selbst** - Name, Art (`uhrzeit`,
`minuten`, `stunden`, `zahl`), Vorgabe, Grenzen, ein erklaerender Satz. Dieses
Artefakt kennt die Spielordnung weiterhin nicht; es prueft nur, ob ein Wert zu
dem passt, was die Regel zulaesst. Heute tun das zwei: die Bestaetigung durch
die Mannschaften und die Freigabe durch den Schiedsrichter, beide nach
Paragraf 59 (17). Ein weiterer Parameter braucht hier **keine** Aenderung.

**Alles in neuen Tabellen.** Eine Spalte an `Staffel` oder `Regel` waere
naheliegender gewesen, hielte das Gateway aber an (siehe "Wenn das Schema sich
geaendert hat"). Neue Tabellen kommen von allein.

### Wem was gehoert

**Staffeln sind wie Einstellungen.** Jeder legt seine eigenen an oder holt sie
mit seinem Zugang aus DFBnet, und niemand sonst sieht sie. StaffelPilot
verwaltet nicht, wer welche Staffel leitet, und es ist ihm egal, wie viele
jemand hat: der Vorsitzende hat eben alle.

Fuehren zwei dieselbe Staffel -- ein Jugendausschuss arbeitet in Zweierteams --,
hat jeder **seine**: eigene Berichte, eigene Entscheidungen, eigener Regelsatz.
Nichts davon ist gemeinsam, denn jeder kann es anders eingestellt haben. Der
Abgleich mit DFBnet vergleicht deshalb nur mit den eigenen, auch bei gleicher
Kennung.

| | |
|---|---|
| Staffel, und daran Spiele, Befunde, Vorgaenge, Karten, Mannschaften, Uebertragungen | `staffelpilot_staffelkonten` |
| Einstellungen, samt Uebertragungspause | `staffelpilot_kontoeinstellungen` |
| Regelsatz | `staffelpilot_regelwahl` |
| Saetze fuers Schreiben | `staffelpilot_kontotexte` |
| DFBnet-Zugang | `staffelpilot_kontozugang` |
| Auftrag | `staffelpilot_auftraggeber` |

Gemeinsam bleiben der Regelkatalog und die Regeldateien. Sie sind Programm und
kein Inhalt; aendern darf sie nur ein Verwalter.

**Regeldateien schreibt nur der Betreiber** -- "Verwalten" im StaffelPilot
**und** in der Verwaltung (`dienst.darf_regeln_schreiben`). Sie sind
Programmcode, den der Pruefdienst mit seinem Konto ausfuehrt; wer sie
schreibt, kaeme ueber `/zugang/abholen` an die DFBnet-Zugaenge aller
Staffelleiter (Sicherheitspruefung am 03.12.2026). Die mitgelieferten
Vorlagen bietet der Pruefdienst selbst an. Offen: die Regeln im Pruefdienst
in einem Kindprozess ohne Umgebung und Netz auszufuehren.

**Fremdes ist 404, nicht 403.** Dass es etwas gibt, ist auch schon eine
Auskunft.

**Aktenzeichen vergibt das Sportgericht**, nicht dieses Programm. Angezeigt wird
nur seines (`dfbnet_aktenzeichen`); eine Mahnung hat keines. Die eigene Zaehlung
(`aktenzeichen`) bleibt als innere Nummer, weil die Spalte Pflicht ist: sie
sortiert die Liste, zaehlt je Konto und steht auf keinem Schreiben.

**Eine Nummer gibt es einmal**, auch die eines verworfenen Vorgangs. Ob das
Schreiben nicht doch hinausging, weiss nur, wer es verworfen hat; zwei Schreiben
mit derselben Nummer kann ein Verein nicht auseinanderhalten. Deshalb steht die
letzte je Konto und Saison in `staffelpilot_kontoeinstellungen`
(`_aktenzeichen_26-27`), und es wird nie zurueckgezaehlt. Der Preis sind Luecken:
in der eigenen Zaehlung heisst eine fehlende Nummer *verworfen*, auch die eines
Entwurfs zu Beispieldaten. Bis zum 23.11.2026 war die Nummer die Anzahl der
Vorgaenge plus eins. Wer von zweien den ersten verwarf, bekam die zweite doppelt.

**Die Rolle aendert daran nichts.** `nutzer` genuegt fuer alles Eigene, auch fuer
den Zugang und die Fallanlage. Ein Verwalter betreibt das Artefakt (Katalog,
Regeldateien) und sieht trotzdem nur seine Staffeln.

**Jede Route hat einen Blick** (`router._blick`, `dienst.Blick`): mit wessen Augen
sie liest. Im Speicher ist das Konto eine Pflichtangabe ohne Vorgabewert; eine
Funktion, die es vergisst, scheitert am Typpruefer. Dass keine Route den Blick
auslaesst, haelt `test_jede_route_weiss_fuer_wen_sie_antwortet` fest.

**Die eine Ausnahme ist der Pruefdienst.** Er muss fuer alle arbeiten, ist kein
Mensch und deshalb **benannt**: `STAFFELPILOT_DIENSTKONTO` in der Umgebung des
Gateways traegt seinen Kontonamen, dazu braucht das Konto die Rolle `verwalter`.
Nicht gesetzt heisst: niemand, und dann laeuft kein Auftrag. Nur dieses Konto holt
Passwoerter ab; vorher konnte das jeder Verwalter.

Im Lauf nennt er mit `?konto=`, fuer wen er arbeitet, und sieht dann nur, was
diesem Konto gehoert. Einem Menschen antwortet `?konto=` mit einem fremden Konto
403.

Wird ein Konto geloescht, gehen Zugang, Einstellungen, Saetze und Regelsatz mit.
Seine Staffeln bleiben unsichtbar in der Datenbank liegen -- die Zuordnung steht
in einer eigenen Tabelle und nicht als Spalte an der Staffel. Wer sie los sein
will, loescht sie vorher in der Oberflaeche.

**Was vor der Trennung da war, sieht zunaechst niemand.** Es gehoert keinem Konto.
`scripts/migrationen/2026-11-23-staffelpilot-je-konto.sql` findet das eine Konto
selbst, legt es ihm zu und loest zwei Eindeutigkeiten (Staffelname, Aktenzeichen),
die je Installation galten. Ist das Konto nicht eindeutig, aendert es nichts und
nennt die, die in Frage kommen. Beim Ausrollen einmal von Hand.

### Wer ueber wem spielt

Welche Mannschaft eines Vereins ueber welcher steht, liefert DFBnet nicht mit.
Daran haengt Paragraf 68: ein falscher Schluss faellt nicht laut auf, er
aendert still, wessen Einsaetze als Stammspieler zaehlen.

Angeboten werden jetzt drei Wege, und keiner davon raet fuer den
Staffelleiter:

* **Die Mannschaften derselben Staffel** zum Ankreuzen, wie bisher.
* **Vorschlaege aus dem Namen** (`dienst.hoehere_vorschlaege`): zu
  "Dresdner SC 1898 3" gehoeren "Dresdner SC 1898 2" und "Dresdner SC 1898".
  Die Erste traegt keine Nummer -- das ist die Schreibweise des Verbandes.
  Diese beiden spielen hoeherklassig und stehen deshalb gar nicht in dieser
  Staffel; ankreuzen liess sich vorher nur, wer hier mitspielt, und damit war
  Paragraf 68 fuer genau die Faelle blind, um die es geht.
* **Ein Textfeld.** Fuer die Spielgemeinschaft gibt es keinen anderen Weg:
  "SpG Kickers 2 / Hafen 2" gehoert zwei Vereinen, darueber stehen
  "FV Loebtauer Kickers" und "FV Hafen Dresden", und keiner der beiden Namen
  steckt im Namen der SG. Deshalb kommt dort auch **kein** Vorschlag: ein
  geratener waere schlimmer als keiner.

Eingetragene Namen stehen als Chips mit Kreuz -- ohne sie war eine von Hand
getippte Mannschaft nie wieder loszuwerden.

### Zusehen ohne Bildschirm

Der Pruefdienst faehrt einen Browser in einem Container **ohne Bildschirm**.
Ein sichtbares Chromium kann es dort nie geben (`Missing X server`), und auf
Windows soll er nicht laufen muessen -- wer kein Windows und kein Docker hat,
soll ihn trotzdem betreiben koennen. Also fotografiert er die Seite, statt sie
zu zeigen.

**Warum ein Bild und kein gespiegeltes HTML.** Gemessen am 22.10.2026: die
Spielberichtssuche wiegt als JPEG 85 KiB, ihr rohes HTML 203 KiB. Und das
HTML waere in der eigenen Oberflaeche trotzdem unbrauchbar -- DFBnets CSS und
Bilder liegen hinter derselben Sitzung, relative Verweise zeigen ins Leere,
und fremdes HTML in die eigene Seite zu haengen ist ein XSS-Loch. Vor allem
sind die Comboboxen JS-getrieben: genau das, was man sehen will, stuende im
rohen DOM nicht drin. Im Abbild schon, samt aufgeklappter Liste -- 73
Optionen, nachgezaehlt.

`PUT`/`GET /auftraege/{id}/ansicht/{art}`, dazu `/ansichten` fuer die Frage,
welche es gibt. Der Rumpf ist das JPEG selbst und kein JSON mit Base64 darin:
das waere ein Drittel mehr Bytes fuer nichts.

**Hoechstens zwei je Auftrag**, ersetzt statt angehaeuft: `aktuell` veraltet
im Sekundentakt, `fehler` ist der Beweis und wird vom naechsten Schritt nicht
ueberschrieben. Ein Band aus Bildern waere nach drei Prueflaeufen groesser als
die ganze uebrige Datenbank.

Fotografiert wird beim Anmelden, nach jeder Trefferliste und **beim Scheitern,
bevor der Browser zugeht** -- genau dieses Bild beantwortet die Frage, an der
ohne Bildschirm niemand weiterkam. Der Schalter dafuer ist
"Beim Pruefen zusehen" in den Einstellungen.

Ein Prueflauf stirbt nie am Fotografieren: Fehler dabei bleiben folgenlos und
landen im Protokoll. Eine Vorschau, die einen Lauf mitnimmt, waere schlimmer
als gar keine.

### Die eigenen Staffeln

`PUT /staffeln/aus-dfbnet` uebernimmt, was DFBnet unter "Eigene Staffeln"
fuehrt. Das ersetzt das Abschreiben von Hand -- und genau daran war die
Pruefung gescheitert: eine Spielklasse "Stadtliga C", die DFBnet nicht kennt,
und ein Name, der nicht in der Meisterschaftsliste steht. Ein Konto sieht
ohnehin nur seine eigenen Staffeln; abzuschreiben war nie noetig. Sie gehoeren
danach dem, der sie angefordert hat.

Abgeglichen wird **zuerst ueber die Kennung**, dann ueber Name und
Spielklasse -- beide normalisiert und beide gegen beide (`dienst.gefaltet`).
Ohne diese Faltung legte der erste Versuch drei Staffeln **neben** die drei
vorhandenen: "1. Kreisklasse" traf nicht auf "1.Kreisklasse", die alten
behielten die Spielberichte, die neuen waren leer.

Zusammengefuehrt wird nur bei **genau einem** Treffer. Zwei Kandidaten heissen
raten, und eine falsch zusammengelegte Staffel nimmt fremde Spielberichte mit.

**Geloescht wird nichts**, und `aktiv` bleibt unberuehrt: was nicht in der
Liste steht, kann aus einer frueheren Saison stammen, und ob eine Staffel
mitlaeuft, entscheidet der Staffelleiter.

### Ein Fall beim Sportgericht

`POST /vorgaenge/{id}/fallanlage` merkt einen Sportgerichtsfall vor. **Das
eroeffnet ein Verfahren gegen eine benannte Person** -- deshalb haengt es an
einem eigenen Aufruf und passiert nie nebenbei, wenn jemand einen Spielbericht
abhakt. Die Prueferfreigabe tut das; ein Verfahren nicht.

Vorgemerkt, nicht getan: angelegt wird es vom Pruefdienst, und der arbeitet
nur, wenn die Uebertragung nicht pausiert ist.

Abgewiesen wird **hier** und nicht draussen am Formular, wenn eine der vier
Pflichtangaben fehlt, die DFBnet verlangt: Art des Vorgangs, Sportgericht an
der Staffel, Spielnummer am Bericht, Grund am Vorgang. Eine vorgemerkte Zeile,
der eine davon fehlt, scheitert sonst erst im Browser -- und ihre Ursache
liegt zwei Klicks entfernt in den Staffeleinstellungen.

### Die Saetze

Welcher Satz zu welchem Vergehen gehoert, steht in `vordrucke/texte.yaml`:
je Regel ein Sachverhalt und ein Hinweis, mit Paragraf. **Es wird nichts
formuliert.** Fuer denselben Verstoss steht jedes Mal derselbe Satz -- das ist
der Sinn der Sache, wenn ein Schreiben vor dem Sportgericht landen kann.

Die Werte kommen aus den Einzelheiten des Befundes: Zeitstempel, Rollen,
Namen. Fehlt einer, verschwindet der Satzteil in den eckigen Klammern **ganz**,
statt als "erst am " mit einer Luecke dahinter stehen zu bleiben. Kennt die
Datei eine Regel nicht, bleibt es beim Text des Prueflaufs -- der sagt, was
war, nur in der Sprache der Pruefung statt in der des Verbandes.

Aendern laesst sich das in der Regeluebersicht: je Regel ein Sachverhalt und
ein Hinweis, dazu der Folgesatz in den Einstellungen. **Leer heisst dabei: der
mitgelieferte Satz gilt.** Die Vorgabe steht im Feld als Platzhalter und wird
nicht hineingeschrieben -- sonst hielte der erste Klick auf Speichern den
heutigen Wortlaut fest, samt Paragraf, und eine spaetere Korrektur kaeme nie
an.

Die eigenen Saetze stehen in `staffelpilot_kontotexte` und nicht an der Regel:
der Katalog wird als Ganzes eingespielt, und was der Prueflauf einmal nicht
meldet, verschwindet. Eine eigene Regeldatei mit einem Tippfehler genuegt --
und mit der Regel waeren die Saetze weg, an denen jemand eine Viertelstunde
gesessen hat.

Ein schon erstellter Entwurf aendert sich nicht mehr, wenn die Saetze spaeter
geaendert werden: sein Text liegt am Vorgang.

`GET /vorgaenge/{id}/mail` gibt Betreff, Text und die Adresse des Formulars --
alles, was in ein Mailfenster gehoert. **Abgeschickt wird hier nichts**, und
es gibt auch keinen Weg dorthin: der Empfaenger ist ein Vorschlag, und
gesendet wird im Mailprogramm des Staffelleiters.

### Wenn das Schema sich geaendert hat

`homepi schema` legt Fehlendes an und aendert nichts Vorhandenes - es ist kein
Migrationssystem. Eine **neue Tabelle** kommt beim naechsten Start von allein;
eine **neue Spalte in einer bestehenden Tabelle** nicht, und dann bleibt das
Gateway auf `unhealthy` stehen mit

```
Schema unvollständig: staffelpilot_befunde ohne weg
```

Das ist richtig so: lieber gar nicht starten als halb. In der Entwicklung
entweder `make dev-reset` (wirft die Datenbank weg) oder die Spalte von Hand
nachziehen.

**Seit 19.09.2026: `staffelpilot_staffeln.spieltage`.** Wer eine Datenbank von
vorher weiterbenutzt, zieht sie so nach:

```sql
ALTER TABLE staffelpilot_staffeln
  ADD COLUMN spieltage INTEGER NOT NULL DEFAULT 0;
```

0 heisst dabei *nicht bekannt* und nicht "keine": ohne die Saisonlaenge laesst
sich die U23-Ausnahme nach Paragraf 68 (2) c) an den letzten vier Spieltagen
nicht aufheben, und die Regel sagt das dann selbst.

**Seit 20.09.2026: die Kopfdaten fuer das Mahnungsformular.**

```sql
ALTER TABLE staffelpilot_spielberichte
  ADD COLUMN spielnummer    VARCHAR(40)  NOT NULL DEFAULT '',
  ADD COLUMN anstoss        VARCHAR(10)  NOT NULL DEFAULT '',
  ADD COLUMN spielort       VARCHAR(200) NOT NULL DEFAULT '',
  ADD COLUMN spieltag       VARCHAR(10)  NOT NULL DEFAULT '',
  ADD COLUMN mannschaftsart VARCHAR(60)  NOT NULL DEFAULT '',
  ADD COLUMN wettbewerb     VARCHAR(120) NOT NULL DEFAULT '';
```

Der naechste Prueflauf traegt sie nach. Leer heisst auch hier: nicht bekannt --
das Formular nennt die Luecke, statt sie zu fuellen.

**Ebenfalls seit 20.09.2026: die Einzelheiten am Befund.**

```sql
ALTER TABLE staffelpilot_befunde
  ADD COLUMN einzelheiten JSONB NOT NULL DEFAULT '{}'::jsonb;
```

Darin stehen Zeitstempel, Rollen und Passnummern -- die Werte, die im
Schreiben an der Stelle eines Platzhalters landen. Ein alter Befund hat sie
nicht; dann faellt der Satzteil weg, statt eine Luecke zu hinterlassen.

**Seit 21.10.2026: das Sportgericht an der Staffel.**

```sql
ALTER TABLE staffelpilot_staffeln
  ADD COLUMN sportgericht VARCHAR(200) NOT NULL DEFAULT '';
```

Es gehoert an die Staffel und nicht in die Einstellungen: wer Staffeln in zwei
Gebieten fuehrt, hat nicht dasselbe Gericht. Leer heisst: aus dieser Staffel
laesst sich kein Fall anlegen -- und das sagt die Route, statt vor einem
falschen Gericht eines zu eroeffnen.

**Ebenfalls seit 21.10.2026: die Kennung aus DFBnet.**

```sql
ALTER TABLE staffelpilot_staffeln
  ADD COLUMN dfbnet_kennung VARCHAR(20) NOT NULL DEFAULT '';
CREATE INDEX ix_staffelpilot_staffeln_dfbnet_kennung
  ON staffelpilot_staffeln (dfbnet_kennung);
```

Sie ist das einzig Stabile an einer Staffel. Die Bezeichnung traegt einen
Sponsornamen ("Brandible Stadtliga C"), und die Spielklasse heisst in den
beiden Masken von DFBnet verschieden -- in der Spielplanbearbeitung
"Kreisliga C", in der Spielberichtssuche "3.Kreisliga (C)". Leer bei allem,
was von Hand angelegt wurde.

**Seit 26.10.2026: das Aktenzeichen aus DFBnet und die Beilagen.**

```sql
ALTER TABLE staffelpilot_vorgaenge
  ADD COLUMN dfbnet_aktenzeichen VARCHAR(60)  NOT NULL DEFAULT '',
  ADD COLUMN anlagen             VARCHAR(300) NOT NULL DEFAULT '',
  ADD COLUMN hinweis             VARCHAR(500) NOT NULL DEFAULT '';
```

`dfbnet_aktenzeichen` ist eine andere Sache als das `aktenzeichen` daneben:
das eine vergibt diese Anwendung fortlaufend je Saison, das andere DFBnet beim
Anlegen des Falls. Aus dem zweiten entsteht die Mail an den Sportrichter.
`anlagen` und `hinweis` sind ihre letzten beiden Zeilen ("Sonderbericht des
Schiedsrichters", "Ich habe bisher keine Stellungnahmen angefordert.") -- leer
laesst die Zeile weg, denn eine leere Anlagenzeile liest sich wie "ich habe es
vergessen".

### Nachsehen, was vorbereitet ist

`tools/nachsehen.py` liest aus, was dastehen **wuerde** -- und tut nichts:

```bash
HOMEPI_BENUTZER=... HOMEPI_PASSWORT=... python tools/nachsehen.py mails
HOMEPI_BENUTZER=... HOMEPI_PASSWORT=... python tools/nachsehen.py faelle
HOMEPI_BENUTZER=... HOMEPI_PASSWORT=... python tools/nachsehen.py probe <vorgang-id>
```

`mails` zeigt jeden Vorgang mit seinem Mailentwurf, Wort fuer Wort. `faelle`
zeigt, was im DFBnet-Formular staende, und was davon fehlt. Beide rufen nur
`GET`-Routen auf. `probe` fordert eine Fallprobe an -- der einzige Aufruf, der
etwas anlegt, und das ist ein Auftrag und kein Verfahren.

Wozu, wenn es Tests gibt: ein Test prueft, ob etwas stimmt. Hier geht es
darum, **nachzulesen**, was wirklich dasteht. Vor einem Schreiben an einen
Verein oder ein Sportgericht ist das keine Bequemlichkeit -- und genau so kam
am 26.10.2026 heraus, dass `GET /spiele/{id}` alle sechs Kopfdaten weglaesst
und damit jede Fallanlage an einer Spielkennung gescheitert waere, die in der
Datenbank steht.

### Der Schlüssel für die Zugangsdaten

`compose.dev.yml` setzt `STAFFELPILOT_SCHLUESSEL` fest -- zum Entwickeln, und
nur dafuer. In Produktion gehoert er in ein Secret:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Ohne ihn laeuft alles andere weiter; nur der DFBnet-Zugang laesst sich nicht
hinterlegen, und das steht dann in der Oberflaeche.

## Ausrollen

```bash
homepi deploy -s staffelpilot
```

Danach erscheint die Kachel auf der Startseite - ohne Frontend-Aenderung.
