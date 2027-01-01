# 08 — Designsystem

Entwurf **„Lumen"**: hochwertig wie ein Gerät aus einem guten Haus, und
trotzdem etwas, das ein Kind anfasst. Helle, weich gerundete Flächen auf
tiefem Grund; ein Akzent, der als Fläche auftritt, wo gehandelt wird;
App-Zeichen in einem Stil, getönt in der gewählten Grundfarbe. Wörter nur, wo
ein Wort fehlt.

## Fünf Regeln

1. **Das Wichtigste, sonst nichts.** Kein Satz erklärt, was man ohnehin
   sieht: keine Beschreibung unter dem Namen einer Anwendung, keine Version
   über ihrem Inhalt, kein Satz zur Anzahl. Ein Erstzustand sagt in einer
   Zeile, was zu tun ist - und bietet den Knopf dafür.
2. **Ein Akzent, und er handelt.** Genau einer - welcher, bestimmt die
   Grundfarbe (Nocturne: Indigo). Als gefüllte Fläche
   trägt er die **eine** Primäraktion einer Fläche, sonst tritt er als
   Schrift, Ring oder getönte Pille auf. Signalfarben bleiben Zuständen
   vorbehalten.
3. **Zeichen in einem Stil.** Jede Anwendung hat ein Zeichen
   (`ArtefaktZeichen`), wie ein App-Symbol - alle getönt im Akzent, keine
   Einzelfarben. Man erkennt eine Anwendung an ihrem Symbol, bevor man liest,
   und wer noch nicht lesen kann, erkennt sie trotzdem. Bunte Zeichen je
   Anwendung waren der Stil von gestern.
4. **Ebenen statt Linien.** Flächen heben sich durch Helligkeit und weiche
   Schatten vom Grund ab, nicht durch Rahmen. Felder sind gefüllte Mulden,
   Knöpfe Kapseln, Karten großzügig gerundet.
5. **Bewegung, die man anfassen kann.** Rückmeldungen bleiben kurz (unter
   250 ms). Nur was man berührt - ein Zeichen, ein Knopf - federt leicht
   nach (`--verlauf-feder`). `prefers-reduced-motion` schaltet alles ab.

## Aufbau

```
src/styles/tokens.css   alle Werte - Farben, Typo, Maße, Bewegung
src/styles/basis.css    Reset und Elementgrundlagen
src/ui/atome/           ein Bedienelement oder Zeichen (Knopf, Eingabe, Kaestchen, …)
src/ui/molekuele/       wenige Atome zu einer Aufgabe (Feld, Suchfeld, Klappkopf, …)
src/ui/organismen/      eigenständige Abschnitte (Tafel, Tabelle, Dialog, …)
src/ui/vorlagen/        das Gerüst einer Seite (Inhaltsbreite)
src/ui/index.ts         die einzige Stelle, aus der Ansichten importieren
src/huelle/             Rahmen: Kopfleiste, Navigationsfläche, Darstellung
src/module/register.ts  was jedes Artefakt an Platz und Bereichen anmeldet
src/seiten/             Ansichten, einschließlich der Einstellungen
```

Jede Komponente bringt ihr eigenes `*.module.css` mit. CSS Modules statt einer
Utility-Bibliothek: die Klassennamen bleiben lesbar, das Markup bleibt frei von
Stilrauschen, und es kommt keine Abhängigkeit dazu. Der Vite-Build kann das von
Haus aus.

**Eine Komponente greift nie zu einem festen Wert.** Jede Farbe, jeder Abstand,
jede Dauer kommt aus einem Token. Sobald irgendwo `#f5f5f5` oder `13px` steht,
beginnt das Erscheinungsbild auseinanderzulaufen.

## Tokens

### Farbe

Die Namen beschreiben die **Rolle**, nicht den Wert: `--farbe-text-leise` statt
`--grau-500`. Dadurch ist der Dunkelmodus eine Frage der Werte, nicht der
Komponenten.

| Token                                    | Verwendung                                              |
| ---------------------------------------- | ------------------------------------------------------- |
| `--farbe-grund`                          | Seitenhintergrund                                       |
| `--farbe-flaeche`                        | Flächen                                                 |
| `--farbe-flaeche-erhoben`                | Karten, Dialoge, das gewählte Segment                   |
| `--farbe-eingabe`                        | die Mulde eines Eingabefeldes, der zweite Knopf         |
| `--farbe-glas` + `--glas-filter`         | Kopfleiste und Navigation: der Inhalt scheint durch     |
| `--farbe-flaeche-gedaempft`              | Zeilen beim Zeigen, Felder zum Nachsehen                |
| `--farbe-rand` / `--farbe-rand-stark`    | Trennlinien und Ränder von Flächen (unter 3:1, Absicht) |
| `--farbe-rand-bedien`                    | die einzige Kante eines Bedienelements, ≥ 3:1           |
| `--farbe-linie`                          | die ausblendende Trennlinie (`<Regel>`)                 |
| `--farbe-text` / `-gedaempft` / `-leise` | drei Stufen, mehr braucht es nicht                      |
| `--farbe-akzent`                         | Linie, Rand, Punkt — der Akzent als **Kante**           |
| `--farbe-akzent-schrift`                 | derselbe Akzent als **Schrift**, eine Stufe tiefer      |
| `--farbe-akzent-fuellung` / `-spur`      | 14 % bzw. 8 % Akzent — getönte Pillen, Zeigen           |
| `--farbe-aktion` / `-schrift` / `-hover` | die gefüllte Primäraktion, Weiß darauf ≥ 4,5:1          |
| `--zeichen-*`                            | Fläche und Symbol der App-Zeichen, aus dem Akzent       |
| `--farbe-fokus`                          | Fokusring — ebenfalls der Akzent, kein zweites Blau     |
| `--signal-gut` / `-warnung` / `-fehler`  | Zustände, je mit `-flaeche`                             |

**Kante und Schrift sind zwei Tokens, und das ist kein Luxus.** Das Paar
Akzent/Grund ist auf 3:1 gestimmt — genug für Symbole, große Schrift und
Bedienränder, nicht für einen Absatz. Wo der Akzent als Text in Lesegröße
steht, gilt `--farbe-akzent-schrift`; wo er eine Linie ist, `--farbe-akzent`.
Auf hellem Grund liegen zwei Rampenstufen dazwischen.

Hell und Dunkel stehen über `light-dark()` in **einer** Deklaration:

```css
--farbe-grund: light-dark(var(--ton-100), var(--ton-950));
```

Das ist kein Schönheitsgewinn, sondern der Grund, warum die beiden Schemata
nicht auseinanderlaufen können: es gibt keinen zweiten Satz Farben, den man
vergessen könnte mitzupflegen. Der Umschalter setzt nur `color-scheme`.

### Die Grundfarbe ist wählbar

„Nocturne" ist die Voreinstellung: ein fast schwarzer Grund mit einer Spur
Blau, die ihm die Härte nimmt. Wer ihn nicht
will, nimmt **Schiefer** (ohne Stich), **Glut**, **Moos** oder
**Bernstein** — die Auswahl steht in den Einstellungen.

Geändert werden der **Akzent** - Primäraktion, Auswahl, Fokus, App-Zeichen -
und der Stich von Grund, Flächen und Rändern, wie die Akzentfarbe bei macOS.
Die Signalfarben (gut, Warnung, Fehler) tragen Bedeutung und bleiben; jeder
Akzent liegt mindestens 25° Farbton neben der Signalfarbe, der er ähnelt.
Die Akzentstufen sind aus dem Helligkeitsverlauf von Nocturne gerechnet
(OKLCH) - deshalb gelten dieselben Kontraste, nachgerechnet in
`kontrast.test.ts`.

Die Werte stehen in `tokens.css` unter `[data-grund="…"]`, und zwar
ausdrücklich **nicht** an `:root` festgenagelt. Dadurch kann ein einzelnes
Element dasselbe Attribut tragen und zeigt dann diese Farbe — genau das macht
der Farbtupfen in den Einstellungen. Eine zweite Liste von Hexwerten für die
Vorschau wäre die erste, die veraltet.

Dabei eine Falle, die einen kostet, wenn man sie nicht kennt: **`var()` in
einer Custom Property wird dort aufgelöst, wo die Eigenschaft deklariert
ist**, nicht dort, wo sie geerbt wird. `--farbe-grund` rechnet also mit dem
`--ton-950` von `:root`, und das Ergebnis erben alle Kinder fertig
ausgerechnet; ein Element, das `--ton-950` selbst überschreibt, ändert daran
nichts mehr. Die Rollen, die ein Grund neu ergibt, werden deshalb am Wähler
`[data-grund]` noch einmal deklariert.

Der Dunkelmodus ist **kein invertierter Hellmodus**. Im Dunkeln braucht es
weniger Kontrast, nicht denselben; Flächen werden angehoben statt Schatten
verstärkt. Hell ist Papierweiß auf einem Hauch Grau - dort trägt der weiche
Schatten die Ebene, dunkel die Haarlinie. Wer die Palette ändert, ändert beide
Seiten in einem Zug.

### Typografie

`--schrift` nennt **Inter zuerst** und fällt auf den Systemstapel zurück.
Geladen wird Inter **nicht**: Ein Webfont von einem fremden Server
widerspricht dem Zweck dieser Installation, und lokal eingebunden kostet er
den ersten Seitenaufbau. Wer Inter installiert hat, sieht Inter; alle anderen
den Systemstapel, der auf jeder Plattform nativ optimiert rendert.

| Token        | Größe | Verwendung                    |
| ------------ | ----- | ----------------------------- |
| `--text-xs`  | 12 px | Etiketten, Pfade, Versionen   |
| `--text-sm`  | 13 px | Sekundärtext, Tabellen, Namen im Raster |
| `--text-md`  | 15 px | **Basisgröße der Oberfläche** |
| `--text-lg`  | 17 px | Navigation, Abschnittsüberschriften |
| `--text-xl`  | 20 px | Dialogtitel                   |
| `--text-2xl` | 28 px | Seitentitel                   |
| `--text-3xl` | 36 px | die Begrüßung am Telefon      |
| `--text-4xl` | 48 px | die Begrüßung, und sonst nichts |
| `--text-eingabe` | 15 px, am Finger 16 px | Schrift in Eingabefeldern |
| `--text-gross-1` … `-4` | 28 / 36 / 40 / 44 px | **nur** Bestellungen (siehe unten) |

Titel stehen in `--schrift-titel`, den Display-Schnitten derselben
Systemschriften (SF Pro Display, Segoe UI Variable Display), halbfett bis
fett und mit enger Laufweite (`--laufweite-titel`). Fließtext bleibt im
Textschnitt.

Bestellungen ist bewusst eine eigene, große Stufe: bedient am Tablet, von
einer unsicheren Hand, kein Text unter `--text-xl`. Diese Größen stehen als
`--text-gross-*` in `tokens.css` statt als Zahlen im Modul - sonst wüchse
neben jeder Stufe eine zweite aus Literalen.

`--text-eingabe` ist die eine Ausnahme von der Basisgröße: Unter 16 px zoomt
iOS Safari beim Antippen eines Feldes die ganze Seite heran, und man scrollt
danach seitwärts zurück. Bei `pointer: coarse` steigt sie deshalb auf 16 px;
`basis.css` setzt sie für jedes `input`, `select` und `textarea` in
`:where()`, damit ein Baustein sie überstimmen kann (das Codefeld im Quiz).

Überschriften tragen **600**, die großen Titel (Begrüßung, Seitentitel)
**700** - zusammen mit der engen Laufweite ergibt das den ruhigen, festen
Titel, den man von guten Geräten kennt.

Negative Laufweite (`--laufweite-eng`, `--laufweite-enger`) erst ab
Überschriftengröße — im Fließtext macht sie die Zeile schlechter lesbar, nicht
besser. Positiv wird sie nur in den gesperrten Kapitälchen über einem
Abschnitt (`--laufweite-weit`) und in der Wortmarke (`--laufweite-marke`).
Zahlen laufen durchgehend mit `tabular-nums`, damit Spalten nicht tanzen.

**Inter wirklich mitliefern**, falls gewünscht: die woff2-Datei unter
`public/schriften/` ablegen und eine `@font-face`-Regel in `basis.css`
ergänzen — `--schrift` nennt sie bereits an erster Stelle. Bewusst nicht von
Google Fonts: Das wäre eine Abhängigkeit vom Internet für eine Anwendung, die
gerade deshalb im eigenen Netz läuft.

### Maß und Bewegung

Vierer-Raster: `--raum-1` (4 px) bis `--raum-20` (80 px). Jeder Abstand im
Produkt ist ein Vielfaches davon.

Rundungen: `--rundung-sm` 6 px (Tasten), `--rundung-md` 10 px (Felder,
Zeilen), `--rundung-lg` 18 px (Karten), `--rundung-xl` 26 px (Dialoge),
`--rundung-voll` für Knöpfe, Etiketten und Bereichspillen. Ein
Artefakt-Zeichen rundet mit 27 % seiner Kante, wie ein App-Symbol.

| Dauer                    | Wofür                      |
| ------------------------ | -------------------------- |
| `--dauer-sofort` 80 ms   | Druckpunkt beim Klick      |
| `--dauer-schnell` 140 ms | Zeigen, Fokus, Farbwechsel |
| `--dauer-normal` 220 ms  | Eintritt von Inhalten      |

Zwei Verläufe: `--verlauf` für Zustandswechsel, `--verlauf-eintritt` für
erscheinende Elemente. Beide ohne Überschwingen.

**Ein Fokusring für alles:** `--fokus-ring` (2 px im Akzent),
`--fokus-ring-gross` für Flächen, die man aus zwei Metern bedient (Quiz am
Beamer, Bestellungen am Tablet), `--fokus-schatten` für Eingabefelder, deren
Rundung er folgen soll, und `--fokus-breite` für Versatz und Linien, die
sich danach richten. Vorher stand derselbe Ring 61-mal als Zahl im
Modul-CSS und daneben drei andere Formen.

### Was der Regeltest prüft

`src/styles/regeln.test.ts` liest jede CSS-Datei unter `src/` und schlägt
an bei: einer Schriftgröße in `px` oder `rem`, einem Hexwert außerhalb von
`tokens.css`, einem Umbruchpunkt außerhalb der Reihe unten und einem
Fokusring aus einer Zahl statt einem Token. **Ausnahmen gibt es keine.**

Zwei weitere Tests halten die Bausteine zusammen:

- `src/ui/Schichten.test.ts` - jede Stufe importiert nur aus sich selbst und
  den Stufen darunter, und nichts liegt lose in `src/ui`.
- `src/module/Bausteinpflicht.test.ts` - kein Artefakt schreibt ein rohes
  `<button>`, `<input>`, `<select>` oder `<textarea>`. Die eine Ausnahme
  steht dort mit ihrem Grund (der Quelltexteditor des StaffelPilot, dessen
  Feld deckungsgleich über der Färbung liegt).

Eine Fläche, die nach ihrer **eigenen** Breite umbrechen muss - der
Leitstand des Quiz am Beamer, die Produktliste der Bestellungen am Tablet -
misst mit `@container` an sich selbst statt mit `@media` am Fenster. Das
ist kein Umbruchpunkt der Oberfläche und deshalb frei; es verschiebt sich
mit, wenn die Hülle mehr oder weniger Platz nimmt.

## Bausteine

### Vier Stufen

Die Bausteine sind nach **Atomic Design** geordnet. Jede Stufe baut nur aus
den Stufen darunter; ein Test sorgt dafür.

| Stufe        | Was dort liegt                                               |
| ------------ | ------------------------------------------------------------ |
| `atome`      | ein Bedienelement oder Zeichen, sonst nichts                 |
| `molekuele`  | wenige Atome zu einer Aufgabe: Beschriftung + Feld + Fehler  |
| `organismen` | eigenständige Abschnitte einer Fläche                        |
| `vorlagen`   | das Gerüst einer Seite                                       |

Ein Artefakt baut **nur** aus diesen Bausteinen. Vor dem Umbau brachten zwölf
Artefakte rund 120 eigene Knöpfe und Felder mit, jedes mit eigener Höhe,
Rundung und Fokusfarbe. Braucht ein Artefakt etwas, das `src/ui` nicht hat,
wird es dort ein Baustein - dann hat es das nächste auch.

**Was wofür:**

| Ich brauche …                                       | Baustein                 |
| --------------------------------------------------- | ------------------------ |
| eine Handlung in einem Formular oder einer Leiste   | `Knopf`                  |
| eine Handlung, die nur ein Zeichen zeigt            | `Zeichenknopf` (Name ist Pflicht) |
| einen großen Knopf zum Spielen, Buzzern, Tippen     | `Spielknopf` (`ton`: aktion, gut, fehler, warnung, neutral) |
| einen Filter, eine Marke zum Antippen, eine Punktzahl | `Chip` (`gewaehlt` nur, wenn er umschaltet) |
| eine Zeile, Karte oder Fläche, die man antippt      | `Druckflaeche` (ohne eigenes Aussehen) |
| den Kopf eines Eintrags, der aufklappt              | `Klappkopf` oder `Druckflaeche` mit eigenem Pfeil |
| ein Feld mit Beschriftung darüber                   | `Feld`, `Auswahl`, `Textfeld`, `Dateiwahl` |
| ein Feld, dessen Zeile schon sagt, was hinein gehört | `Eingabe`, `Wahl`, `Mehrzeiler` (mit `aria-label`) |
| ein solches Feld mit sichtbarer Beschriftung        | `Beschriftet` um `Eingabe`, `Wahl`, `Mehrzeiler` (`verborgen` nur zum Vorlesen) |
| ein Ankreuzfeld oder eine Option mit Text           | `Kaestchen` (`art="punkt"` für Optionen) |
| einen Zustand, der sofort gilt                      | `Schalter`               |
| eine Zahl auf einer Skala                           | `Regler`                 |
| eine Suche                                          | `Suchfeld`               |
| Dateien wählen                                      | `Dateiknopf` (in einer Reihe) oder `Dateiwahl` (im Formular) |

**Der Absendeknopf eines Formulars ist dessen Primäraktion** und damit
`primaer` - außer er wiederholt sich je Zeile („Übernehmen“) oder steht in
einer Hinzufügen-Zeile neben einer anderen Primäraktion.

Die Klasse eines Artefakts an einem Baustein (`className`) regelt **Lage und
Größe** - Breite, Abstand, Raster -, nicht das Aussehen. Wer dort Rand,
Hintergrund oder Fokus nachbaut, hebt die Einheitlichkeit wieder auf.

### Die Bausteine im Einzelnen

| Komponente      | Zweck                                                            |
| --------------- | ---------------------------------------------------------------- |
| `Knopf`         | drei Ausprägungen: `primaer`, `sekundaer`, `leise`               |
|                 | `arbeitet` + `arbeitsText`: gesperrt, sagt was läuft, gleich breit |
| `Karte`         | abgegrenzte Fläche; `blank` für Inhalte mit eigenem Innenabstand |
| `Feld`          | Eingabe mit verbundener Beschriftung                             |
| `Tafel`         | der Kopf einer Fläche: Titel, Zahl daneben, Handlungen rechts    |
| `Abschnitt`     | Kapitälchen-Überschrift und ihr Inhalt als ein Block             |
| `Tabelle` + `Reihe` + `Zelle` | dichte Liste in Spalten, Reihen klappen auf       |
| `Regel`         | die ausblendende Trennlinie; `kurz` für schmale Spalten          |
| `Marke`         | vier Felder, eines im Akzent — Zeichen und Navigationsknopf      |
| `Zeichen`       | der eine Satz Symbole: 24er-Raster, Strich 1,75, runde Enden; immer `aria-hidden` |
| `ArtefaktZeichen` (`huelle/`) | das farbige App-Symbol eines Artefakts; ohne eigenes Symbol sein Kürzel |
| `Monogramm`     | Kürzel für ein Konto (zwei Buchstaben) oder ein Artefakt (einer; zwei, wo Nachbarn gleich anfangen: Sc, Sp, St) |
| `Segmentwahl`   | zwei bis vier Möglichkeiten, auf echten Optionsfeldern           |
| `Farbwahl`      | dasselbe, aber man sieht die Farbe statt nur ihren Namen         |
| `Schalter`      | ein Zustand, der sofort gilt, auf einem echten Kästchen          |
| `Etikett`       | kompakter Zustand oder Kennung; `mono` für Technisches           |
| `Statuspunkt`   | reine Dekoration, Bedeutung steht im Text daneben                |
| `Hinweis`       | Meldung mit `role="alert"` oder `role="status"`                  |
| `Leerzustand`   | Erstzustand mit Erklärung, was als Nächstes zu tun ist           |
| `Platzhalter`   | Skelett während des Ladens                                       |
| `Seitenkopf`    | Titel, Beschreibung, Zurück-Verweis                              |
| `Inhaltsbreite` | begrenzt eine Ansicht auf die angemeldete Stufe                  |
| `Auswahl`       | `Feld` für `<select>` — gleiche Beschriftung, gleicher Fehler    |
| `Textfeld`      | `Feld` für mehrzeiligen Text                                     |
| `Dateiwahl`     | echtes Dateifeld unter einem Knopf, daneben der gewählte Name   |
| `Formularraster` + `Knopfzeile` | Felder nebeneinander, solange Platz ist; Knöpfe am Ende |
| `Aufklappung` + `useAufklappung` | ein Formular auf Knopfdruck (siehe unten)      |
| `Dialog`        | Fenster auf dem nativen `<dialog>`, Fokus kehrt zurück           |
| `useBestaetigung` | Rückfrage im Stil der Oberfläche statt `window.confirm`       |
| `Ladefehler`    | die Meldung des Backends wörtlich und „Erneut versuchen"         |
| `DfbnetZugang` (`module/gemeinsam`) | die eine Anmeldung bei DFBnet für Schiri-Quittung, Spielrecht und StaffelPilot |
| `Kennzahlen` + `Kennzahl` | eine Reihe großer Zahlen, jede mit ihrer Bezeichnung   |
| `Saeulen`       | Säulen je Monat oder Klasse, gestapelt bei mehreren Reihen; die Summe steht darüber |
| `Anteile`       | wie sich ein Ganzes verteilt: Streifen, darunter Name, Prozent, Zahl |
| `KnopfWeg`      | ein Weg in der Oberfläche, der aussieht wie ein Knopf            |
| `Zeichenknopf`  | runder Knopf aus einem Zeichen; Beschriftung wird Name und Hinweis |
| `Spielknopf`    | große, gefüllte Fläche zum Spielen; gibt beim Drücken nach       |
| `Chip`          | Kapsel zum Antippen; gewählt gefüllt im Akzent                   |
| `Druckflaeche`  | Knopf ohne Aussehen: `type="button"`, Fokusring, sonst nichts    |
| `Klappkopf`     | Kopf eines aufklappbaren Eintrags mit drehendem Pfeil            |
| `Eingabe` / `Wahl` / `Mehrzeiler` | die nackten Felder, auf denen `Feld` & Co. bauen |
| `Kaestchen`     | gezeichnetes Kästchen oder Optionsfeld mit Text; `gross` am Tablet |
| `Regler`        | Schieberegler in der Aktionsfarbe                                |
| `Suchfeld`      | Kapsel mit Lupe                                                  |
| `Dateiknopf`    | Knopf, unter dem das echte Dateifeld liegt; dieselbe Datei geht zweimal |
| `Beschriftet`   | dieselbe Beschriftung wie `Feld`, um ein nacktes Feld herum      |

**Es gibt genau drei Knopf-Ausprägungen, und das ist Absicht.** Sobald eine
vierte dazukommt, hat die Seite eine Hierarchie zu viel und keine ist mehr klar.
Die Primäraktion ist eine **gefüllte Kapsel im Akzent** - es gibt je Fläche
genau eine, und man soll sie finden, ohne zu suchen. Der zweite Knopf ist
getönt statt umrandet, der leise ist Akzentschrift ohne Fläche. Ein Rand um
jeden Knopf ist das, was eine Oberfläche nach Formular aussehen lässt.

Deaktiviert heißt gedämpft, nicht durchscheinend: bloße Transparenz macht aus
einem Primärknopf einen schweren grauen Block, der mehr Aufmerksamkeit zieht
als der aktive daneben.

**Segmentwahl und Schalter sitzen auf nativen Elementen** — Optionsfeld und
Kästchen. Pfeiltasten, Gruppenansage und die Frage „welches ist gewählt"
bringt der Browser mit; ein nachgebautes Element müsste das erst wieder
lernen, und es lernt es erfahrungsgemäß halb. Das Feld selbst ist unsichtbar,
aber nicht `display: none` — damit verschwände es auch aus der Tastaturfolge.

**Jede Auswahl aus zwei bis vier Möglichkeiten ist eine `Segmentwahl.`** Im
StaffelPilot standen dafür dreimal Knöpfe mit `aria-pressed` nebeneinander —
dieselbe Bedeutung, dreimal von Hand gebaut, jedes Mal ohne Pfeiltasten.

### Mengen stehen in einer `Tabelle`, nicht in Karten

Spaltenköpfe in gesperrten Kapitälchen, darunter Reihen, die eine
ausblendende Linie trennt. **Kein Rahmen je Zeile:** Zwanzig Zeilen in
zwanzig Kästen sind zwanzigmal dieselbe Kante, und die liest man mit.

Eine Reihe kann **aufklappen**, statt wegzuführen. Das ist der Grund, warum
es trotz Spalten eine Liste ist und kein `<table>`: Ein Tabellenfeld, in dem
ein ganzer Bericht aufgeht, ist für einen Screenreader eine Zelle, die
plötzlich eine Seite enthält; als Liste mit `aria-expanded` am Reihenkopf ist
dieselbe Bedienung erklärbar. Der Preis ist, dass die Spaltennamen nicht zu
jedem Wert mitgesagt werden — **deshalb muss jede Zelle für sich sprechen**
(„2 offen", nicht „2").

Zwei Zustände trägt die Reihe selbst: `betont` für das, was dran ist (ein
Hauch Akzent von links), und `leise` für Erledigtes. Erledigtes verschwindet
nicht — wer nachsehen will, was letzte Woche war, findet es noch.

Unter 48 rem löst sich das Raster auf: Die erste Zelle wird zur Überschrift
der Reihe, die übrigen zu einer Zeile dahinter, mit Mittelpunkten getrennt.
Eine Tabelle, die auf einem Telefon waagerecht scrollt, versteckt
ausgerechnet die rechte Spalte — also meist den Zustand, wegen dessen man
hinsieht.

**Zahlen stehen rechts, und ihr Spaltenkopf steht darüber auch rechts.** Eine
Zahlenspalte braucht beides: `<Zelle rechts einheit="Gelb">` und im Kopf
`{ wort: "Gelb", rechts: true }`. Die `einheit` ist neben dem Kopf unsichtbar
und wird immer vorgelesen; am Telefon, wo der Kopf fehlt, macht sie aus
„25 · 1 · 0" wieder „25 Gelb · 1 Gelb-Rot · 0 Rot".

### Handlungen stehen in der Ausklappung, nicht in jeder Zeile

Die Postenliste des Haushaltsbuchs trug an jeder Zeile drei Knöpfe — ändern,
pausieren, entfernen. Bei neunzehn Posten waren das **57 Knöpfe auf einem
Bildschirm**, und gesucht hat man trotzdem einen Namen. Dieselbe Rechnung
galt in der Verwaltung: je Konto drei Knöpfe und ein Rechteblock.

Die Regel daraus: In der Zeile steht, **wonach man sucht**; was man damit
tun kann, steht in der Ausklappung. Das kostet einen Klick und gibt dafür
die Liste zurück. Es gilt auch für Angaben, die nur den Einzelfall
betreffen — wer wie viel von einem gemeinsamen Posten trägt, welche Rechte
ein Konto hat, warum ein Startpasswort zählt.

Zwei Ausnahmen, beide aus dem Betrieb: Die **eine** Handlung einer Fläche
(„Posten anlegen", „Konto anlegen") gehört in den Kopf der Tafel, wo sie
immer am selben Fleck steht. Und eine Handlung, die man im Durchgehen
braucht — ein Sieger im Turnier, ein Haken an einem Spielbericht — bleibt in
der Zeile; dort ist sie der Grund, warum man die Liste überhaupt offen hat.

### Ein Formular steht nicht dauernd offen

Unter beiden Listen klebte ein Formular mit einem Dutzend Feldern, auch wenn
man nur nachsehen wollte. Ein Posten wird einmal angelegt und dann jahrelang
nicht mehr; ein Konto noch seltener. Das Formular klappt deshalb erst auf,
wenn jemand es verlangt — und schließt sich wieder, wenn er abbricht.

Der Preis ist ein Klick vor der Eingabe. Der Gewinn ist, dass die Fläche
zeigt, was sie ist: eine Liste, und kein Eingabebogen mit einer Liste
darüber.

**Gebaut wird das mit `Aufklappung` und `useAufklappung`**, nicht von Hand.
Jedes Artefakt hatte es selbst gebaut, und jedes hatte dabei einen Teil
vergessen. Der Baustein erledigt alle drei:

- Der Knopf trägt `aria-expanded` und `aria-controls`.
- Die Aufklappung steht **direkt unter dem Kopf der Tafel**, rollt in den
  Blick und setzt den Fokus ins erste Feld. In der Verwaltung ging das
  Formular unter der Kontenliste auf; bei zwanzig Konten schien der Klick
  nichts zu tun.
- Abbrechen und Escape schließen sie, und der Fokus kehrt zum Knopf zurück.

```tsx
const anlegen = useAufklappung();
<Tafel titel="Staffeln" aktionen={<Knopf {...anlegen.knopf}>Staffel anlegen</Knopf>}>
  <Aufklappung {...anlegen.bereich} titel="Staffel anlegen">…</Aufklappung>
```

### Eine Rückfrage ist ein Dialog, kein `window.confirm`

`window.confirm` sieht in jedem Browser anders aus, kann nicht sagen, was
danach anders ist, und ist im Test nur mit einem Mock zu sehen.
`useBestaetigung` fragt im Stil der Oberfläche, als `alertdialog` mit Titel,
Beschreibung und einem Verb auf dem Knopf („Entfernen", nicht „OK"):

```tsx
const [bestaetige, bestaetigung] = useBestaetigung();
const ja = await bestaetige({ titel: "Konto entfernen?", text: "…", ja: "Entfernen", gefaehrlich: true });
```

`gefaehrlich` färbt Rand und Schrift in der Fehlerfarbe — weiterhin keine
gefüllte Fläche.

`window.confirm` kommt in der Oberfläche nicht mehr vor, und jeder Dialog
steht auf `ui/Dialog` - mit einer Ausnahme: Das `Fenster` der Bestellungen
bleibt eigen. Es lässt sich während der Einweisung nicht schließen, schließt
nicht beim Tipp daneben (das passiert einer unsicheren Hand aus Versehen)
und trägt die große Schrift dieser Fläche.

### Ein Zustand steht im Text, auch wenn die Farbe ihn schon sagt

Im KO-Raster trug jeder Sieger ein Etikett „weiter". Bei einem Raster für
sechzehn ist das in der Hälfte aller Zeilen dasselbe Wort — und es sagt
nichts, was die Zeile nicht schon sagt: Der Sieger steht halbfett mit einem
Strich an der Kante, der Verlierer tritt zurück, und in der nächsten Runde
steht sein Name statt „Sieger aus Spiel 13".

Sichtbar ist es deshalb weg. **Vorgelesen bleibt es stehen** — als
`nur-vorlesen`-Text. Schriftschnitt und Strich kommen bei einem Screenreader
nicht an, und die Regel „kein Zustand nur über Farbe" gilt weiter. Das ist
die allgemeine Form: Wo eine visuelle Auszeichnung ein Wort überflüssig
macht, verschwindet das Wort aus dem Bild, nicht aus dem Dokument.

### Wer die Überschrift setzt

Für einen Bereich setzt die Modulseite den Bereichsnamen als `h1`. Das
genügt, solange über dem Inhalt nur ein Wort stehen muss.

Sobald daneben etwas gehört, das **nur der Bereich kennt** — „3 Berichte
warten · 2 fällig", ein Filter, die eine Handlung dieser Fläche —, geht das
nicht mehr: Die Modulseite kennt diese Zahlen nicht. Dann trägt der Bereich
`eigenerTitel: true` im Register, baut seinen Kopf selbst mit `<Tafel>`, und
die Modulseite hält sich heraus. Ohne diese Unterscheidung stünde dasselbe
Wort zweimal untereinander.

## Aufbau der Oberfläche

**Eine Zeile oben, sonst nichts.** Die Kopfleiste ist 48 px hoch und
beantwortet genau eine Frage — wo bin ich gerade: Zeichen, Weg, Konto. Die
vollständige Navigation ist eine **Fläche über der Seite**, die man ruft und
wieder wegschickt.

Bis zu dieser Fassung stand links eine Navigationsleiste über die volle Höhe.
Sie kostete 15 rem Breite auf **jeder** Seite, dauerhaft, und zeigte dabei
meistens dasselbe: vier Artefakte, von denen eines offen ist. Bei einer
Spielprüftabelle mit fünf Spalten ist das der Unterschied zwischen lesbar und
gequetscht. Die Fläche ist seltener sichtbar, dafür ist sie dann ganz da:
beide Ebenen **nebeneinander** statt eingerückt untereinander, in Wortgrößen,
die man aus zwei Metern liest.

Der Preis ist ein Griff mehr zum nächsten Artefakt. Deshalb liegt dieser Griff
auf **Escape** und nicht in einem Menü — eine Taste, die jede Tastatur hat und
auf der ohnehin „weg hier" liegt. Escape öffnet die Fläche und schließt sie
wieder; wer gerade in einem Feld tippt, behält Escape für das Feld. Ohne
Tastatur führt dasselbe Zeichen oben links hinein, und die Startseite nennt
die Taste in ihrer Fußzeile — außer auf Geräten, die keine haben.

Die Seite darunter bleibt schemenhaft sichtbar. Nicht als Effekt: Sie ist die
Antwort auf „wohin komme ich zurück, wenn ich das hier wegklicke".

**Wer auf ein Artefakt zeigt, sieht dessen Bereiche.** Die rechte Spalte
folgt dem Zeiger (und dem Tastaturfokus), nicht nur dem geöffneten Artefakt.
Vorher führte der Weg zu „Haushaltsbuch · Posten" über drei Schritte:
Artefakt anklicken, warten, Fläche noch einmal aufziehen, Bereich anklicken —
während die Liste der Bereiche die ganze Zeit zwei Zentimeter daneben stand.
Jedes Artefakt steht dort mit demselben farbigen Zeichen wie auf der
Startseite; das geöffnete trägt eine getönte Zeile.

Ein Artefakt ohne Bereiche hat schlicht keine zweite Ebene. Kein leerer
Platzhalter, keine Spalte, die aussieht, als fehle etwas — **derselbe Stil,
unterschiedlicher Umfang.**

### Die Bereiche stehen in der Hülle, nicht im Inhalt

Solange die Dauerleiste die Bereiche trug, erschien eine Leiste über dem
Inhalt nur auf Telefonen: zweimal dieselbe Navigation wäre eine zu viel
gewesen.

Diese Leiste gibt es nicht mehr. Der Bereichswechsel ist aber die häufigste
Bewegung innerhalb eines Artefakts — bei StaffelPilot zwischen zehn Flächen.
Jedes Mal erst die Navigationsfläche zu rufen wären zwei Handgriffe statt
einem, und zwar genau dort, wo man am häufigsten greift.

Sie steht deshalb **in der Kopfleiste selbst**, hinter dem Namen des
Artefakts — nicht im Inhalt und auch nicht als zweite Zeile darunter. Im
Inhalt lag sie in dessen Spalte, und die ist je Bereich verschieden breit:
Ein Bereich mit `text` ist 40 rem breit, einer mit `voll` nimmt den ganzen
Monitor. Die Leiste wanderte also bei jedem Wechsel mit, sprang in der
Breite und saß auf einem breiten Monitor mitten im Bild statt an einer
Kante. Als eigene Zeile wiederum waren es zwei Zeilen für eine Aufgabe: eine,
die sagt wo man ist, und eine, mit der man sich bewegt.

Das letzte Glied der Brotkrume entfällt dafür. Welcher Bereich gilt, steht an
der Markierung in der Leiste daneben — zweimal dasselbe Wort in einer Zeile
ist eines zu viel.

Sie zeigt nur die **sichtbaren** Unterseiten: Eine versteckte ist eine echte
Adresse, aber kein Reiter. Ein Artefakt ohne zweite Ebene bekommt gar keine
Leiste — ein leerer Streifen sähe aus, als fehle etwas.

### Die Breite meldet das Artefakt an, nicht die Hülle

Vorher gab es genau ein `--breite-inhalt` von 68 rem für alles. Das ging so
lange gut, wie es ein Artefakt gab. Bei dreien ist es falsch: Ein Formular mit
drei Feldern braucht keine 1088 px, eine Spielprüftabelle hätte gern mehr, und auf einem 2560-px-Monitor war über die Hälfte Rand.

Jetzt meldet jedes Artefakt seinen Bedarf in `src/module/register.ts` an:

| Stufe    | Maß         | Wofür                                       |
| -------- | ----------- | ------------------------------------------- |
| `text`   | 40 rem      | Formulare, Fließtext, Einstellungen         |
| `normal` | 68 rem      | **Voreinstellung.** Karten, mittlere Listen |
| `weit`   | 100 rem     | dichte Listen, mehrspaltige Raster          |
| `voll`   | ohne Grenze | Tabellen, Pläne, Übersichten                |

Vier Stufen, mehr nicht. Eine fünfte wäre schon eine, bei der niemand mehr
sagen könnte, wann man sie nimmt.

**Jede Stufe hängt an der linken Kante**, nicht in der Mitte. Zentriert war
es, solange links eine Navigationsleiste stand; ohne sie schwamm eine Spalte
von 40 rem auf einem breiten Monitor in der Mitte, während Brotkrume,
Bereichsleiste und Titel links standen — und beim Wechsel zwischen zwei
verschieden breiten Bereichen sprang sie seitwärts. Was eine Stufe nicht
braucht, bleibt rechts frei.

**Auch ein einzelner Bereich darf abweichen.** Das ist kein Feinschliff,
sondern ein Fehler, den man sofort sieht: Bei StaffelPilot braucht die
Spielprüfung jeden Millimeter, während das Formular „Staffel anlegen" bei
voller Breite Eingabefelder von 1400 px bekäme — quer über den Monitor, mit
dem Namensfeld links und der Beschriftung außer Sichtweite.

```ts
{
  id: "staffelpilot",
  breite: "voll",                                  // Grundmaß des Artefakts
  unterseiten: [
    { id: "spiele", wort: "Spielprüfung" },        // erbt "voll"
    { id: "zugang", wort: "DFBnet-Zugang",
      breite: "text" },                            // weicht ab
  ],
}
```

Die Suche geht von genau nach grob: Bereich, dann Artefakt, dann
Voreinstellung. Ein Bereich muss also nur etwas sagen, wenn er abweicht.

### Bereiche sind Adressen, keine Zustände

`/modul/staffelpilot/spiele` ist eine echte Adresse. Das ist keine
Förmlichkeit:

- Ein Bereich lässt sich verlinken und als Lesezeichen ablegen.
- Der Zurück-Knopf führt zum vorigen Bereich statt aus dem Artefakt heraus.
- Ein Neuladen landet dort, wo man war — und nicht wieder auf der ersten von
  neun Flächen.
- Eine Adresse, die es nicht gibt, **sagt das**: `NichtGefunden` für einen
  unbekannten Pfad, „Bereich nicht gefunden" für einen unbekannten Bereich,
  jeweils mit dem Weg zurück. Vorher stand stillschweigend die Startseite
  oder der erste Bereich da, und wer einem alten Link folgte, suchte dort
  nach etwas, das nie kam.

Der frühere Einwand dagegen lautete, ein Seitenwechsel bedeute einen neuen
Ladevorgang samt verlorener Stelle in der Liste. Das verwechselt Unterseite
mit Neuladen: **Die Modulkomponente bleibt über allen Bereichen montiert**,
ihre Daten bleiben stehen, der Wechsel kostet keinen Abruf. In `ModulSeite`
steht deshalb ausdrücklich _kein_ `key` am Inhalt — ein wechselnder `key`
montierte neu und brächte genau den Nachteil zurück.

## Verhalten auf schmalen Geräten

Vier Umbruchpunkte, mehr braucht es nicht:

| Breite    | Was passiert                                                 |
| --------- | ------------------------------------------------------------ |
| ≥ 60 rem  | die Navigationsfläche legt ihre beiden Ebenen nebeneinander  |
| < 48 rem  | Seitenränder schrumpfen, die Linien blenden kürzer aus       |
| < 40 rem  | Tabellenzeilen werden zu Karten, Einstellungszeilen stapeln  |
| < 34 rem  | Formularzeile wird zum Stapel                                |

Dazu eine Höhe: `height < 48rem` - das Tablet im Querformat, in dem das
Ziffernfeld der Bestellungen ohne Scrollen stehen muss.

Unterhalb von 60 rem stehen Artefakte und Bereiche untereinander statt
nebeneinander — zwei Spalten à 180 px wären zwei zu schmale Spalten. Die
Bereichsleiste über dem Inhalt scrollt waagerecht statt umzubrechen: Zehn
Wörter brechen auf einem Telefon in drei Zeilen um, und der Inhalt darunter
rutscht bei jedem Wechsel hoch und runter.

Was an einer **Tastatur** hängt, verschwindet ohne sie. Bei `pointer: coarse`
entfällt der Esc-Hinweis auf der Startseite, und der Knopf in der
Navigationsfläche heißt dort „Schließen" statt „Esc schließt" — ein Hinweis
auf eine Taste, die das Gerät nicht hat, ist nicht nutzlos, sondern falsch.
Der zugängliche Name bleibt in beiden Fällen „Navigation schließen".

Die Tabelle **scrollt nicht horizontal**. Das würde ausgerechnet die
Schaltflächen am rechten Rand verstecken — also genau das, wofür man die
Seite geöffnet hat. Stattdessen wird jede Zeile zu einer Karte: Name und
Zustand oben, Raum darunter, Aktionen in voller Breite.

Damit `display: block` den Tabellenelementen nicht ihre Bedeutung nimmt, tragen
sie ausdrückliche `role`-Attribute. Ohne die liest ein Screenreader danach nur
noch lose Textblöcke.

CSS ist **mobil zuerst** geschrieben: Stapel als Grundregel, Zeile ab genug
Breite. Andersherum müsste die Ausnahme das `flex: 1 1 12rem` der Kinder wieder
aufheben — und dafür bräuchte sie dieselbe Spezifität. Diese Richtung spart den
Kampf.

## Fernseher und alte Browser

Der Fernseher im Wohnzimmer bringt Chrome 63 mit und lässt sich nicht
aktualisieren. Das normale Bundle versteht er nicht - die Seite blieb weiß.
`npm run build` baut deshalb aus demselben Quelltext **zwei Fassungen**:

| | Ziel | für |
|---|---|---|
| `dist/` | heutige Browser | alle, unverändert |
| `dist/kompat/` | Chrome 63 | wer `light-dark()` nicht kennt |

Ein kurzes Skript am Anfang der `index.html` schickt alte Browser hinüber; die
Adresse bleibt dieselbe. `kompat/css.ts` übersetzt das fertige CSS - Farben
ausgerechnet, `gap` in Flexboxen als Außenabstand -, und was erst im Browser
feststeht (`clamp()`, `:has()`, Seitenverhältnisse), trägt `src/kompat/layout.ts`
nach. **Im Alltag ist nichts zu beachten**: modernes CSS schreiben wie bisher.
Nur JavaScript-Funktionen, die `core-js` nicht kennt, gehören in
`src/kompat/nachruesten.ts`.

Jeder Fernseher, auch ein neuer, bekommt dazu `data-geraet="fernseher"`
(`src/huelle/fernseher.ts`): alles so groß gezeichnet, als wäre das Bild 1280
breit, und ohne eigene Wahl dunkel. Die Anzeigetafel im Quiz füllt dort das
ganze Bild.

Nicht übersetzt: die PDF-Ansicht - `pdf.js` verlangt einen neueren Browser.

---

## Zugänglichkeit

Kein Zusatz, sondern Teil der Qualität:

- **Fokus** über `:focus-visible` — sichtbar bei Tastaturbedienung, kein
  Aufblitzen bei jedem Mausklick. Bei Eingabefeldern liegt der Ring als
  Schatten an, damit er der Rundung folgt.
- **Kein Zustand nur über Farbe.** Der Statuspunkt ist `aria-hidden`, die
  Bedeutung steht immer im Text daneben.
- **Kennzahlen** tragen ein `aria-label`, das Zahl und Bezeichnung
  zusammenfasst — sonst kommt „1" und „Geräte" als zwei zusammenhanglose
  Fetzen an.
- **Kachelraster, Kennzahlen und Kartenlisten sind `<ul>`**, damit ein
  Screenreader „Liste, 5 Einträge" ansagt. Punkte und Einzug tragen dazu
  nichts bei und brechen das Raster: `basis.css` nimmt sie allen Listen ab.
  Eine echte Aufzählung im Fließtext holt sie sich mit `list-style: disc`
  zurück.
- **`prefers-reduced-motion`** schaltet alle Übergänge ab. Für Menschen mit
  vestibulären Beschwerden sind Animationen ein echtes Problem, keine
  Geschmacksfrage. Daneben gibt es in den Einstellungen einen eigenen
  Schalter, der `data-bewegung="reduziert"` setzt: Auf einem Pi im Wohnzimmer
  bedient oft jemand das Gerät, dessen Systemeinstellung jemand anderem
  gehört. Der Schalter gilt **zusätzlich**, nie stattdessen.
- **Die Navigationsfläche ist ein `dialog` mit `aria-modal`.** Der Fokus
  springt beim Öffnen hinein, Tabulator bleibt darin, und beim Schließen kehrt
  er dorthin zurück, wo er war. Ohne das bedient die Tastatur eine Seite,
  die gerade niemand sieht.
- **Thema und Bewegung werden vor dem ersten Rendern gesetzt**
  (`huelle/darstellung.ts`, aufgerufen in `main.tsx`). In einem Effekt gesetzt,
  zeigte die Seite einen Wimpernschlag lang das Thema des Systems, bevor sie
  auf die Wahl des Benutzers umspringt — ein Aufblitzen, das man einmal sieht
  und nicht mehr vergisst.
- **Sprung zum Inhalt** als erstes fokussierbares Element.
- Kontraste der Textrollen erfüllen WCAG AA in beiden Schemata.

## Anpassen

**Andere Akzentfarbe:** die Rampe `--akzent-100` … `--akzent-900` in
`tokens.css` und die vier Rollen darüber (`--farbe-akzent`, `-hell`,
`-schrift`, `-fuellung`). Sonst nichts — keine Komponente kennt eine Farbe.
Wichtig ist nur, dass `-schrift` auf hellem Grund **tiefer** liegt als
`--farbe-akzent`: Sonst verliert jeder Akzenttext seinen Kontrast.

**Dichter oder luftiger:** die `--raum-*`-Skala skalieren. Alle Abstände folgen.

**Ein Artefakt bekommt mehr oder weniger Platz:** eine Zeile in
`src/module/register.ts`. Keine Ansicht kennt ihre eigene Breite — sonst
stünde die Entscheidung an so vielen Stellen, wie es Ansichten gibt.

**Ein Bereich kommt dazu:** ebenfalls dort, in `unterseiten`. Navigation,
Adresse und Markierung entstehen daraus von selbst; das Artefakt bekommt nur
noch mitgeteilt, welcher Bereich gerade dran ist.

**Andere Rundung:** `--rundung-*`. Kanten statt Rundungen bekommt man mit `0`.

**Ein neuer Baustein** gehört nach `src/ui/`, bekommt ein eigenes
`*.module.css` und wird in `src/ui/index.ts` exportiert. Ansichten importieren
ausschließlich von dort.

## Export dieser Dokumentation

Die Datei ist bewusst reines Markdown ohne projektspezifische Erweiterungen —
sie lässt sich unverändert weiterreichen.

```bash
# als PDF (Pandoc)
pandoc docs/08-design.md -o designsystem.pdf \
  -V geometry:margin=2.5cm -V mainfont="Segoe UI"

# als eigenständiges HTML
pandoc docs/08-design.md -o designsystem.html --standalone --toc
```

Die Tokens selbst sind maschinenlesbar: `src/styles/tokens.css` ist eine
gewöhnliche CSS-Datei und lässt sich für Figma oder ein anderes Werkzeug direkt
auslesen.

## Zeichen statt Wörter, wo das Zeichen eindeutig ist

Zeichen kommen aus **einem** Satz (`ui/Zeichen.tsx`), alle auf demselben
Raster gezeichnet. Gemischte Sätze - eines aus dieser Bibliothek, eines aus
jener, ein Emoji dazwischen - sind das Erste, woran man eine billige
Oberfläche erkennt. Ein neues Zeichen wird im selben Strich dazugezeichnet.

Ein Zeichen ist immer Schmuck (`aria-hidden`). Steht es allein auf einem
Knopf (der QR-Code auf der Startseite), trägt der Knopf `aria-label` und
`title` mit dem Wort. Neben Text bekommt ein Zeichen nur, was man ohne
Lesen wiedererkennen soll: Anwendungen, Zustände in Hinweisen, Konto-
Handlungen. Bereiche und Tabellen bleiben Wörter.

**Die Startseite ist ein Raster aus Zeichen**, wie der Startbildschirm eines
Telefons: drei Spalten am Telefon, bis zu sechs am Monitor, Name unter dem
Zeichen, sonst nichts. Ein neues Artefakt ohne eingetragenes Symbol erscheint
mit seinem Kürzel auf einer Farbe, die aus seinem Namen folgt - weiterhin
ohne Änderung am Frontend (`huelle/ArtefaktZeichen.tsx`).
