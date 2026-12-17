# Firmware „elternpult“

Ein eigenes Gerät neben dem Spielgerät. Es zeigt, wie es dem Spielgerät geht,
und stellt ein, was die Eltern einstellen wollen. Es hängt an keinem Kabel des
Spielgeräts, sondern funkt per ESP-NOW. So kann es außer Reichweite des Kindes
liegen (Leitlinie 3 in `modules/kinderzimmer/AGENTS.md`: kein Bildschirm für
das Kind).

## Hardware

Elegoo „ESP32 2.8 Inch Display“, baugleich mit LCDwiki
[E32R28T](https://www.lcdwiki.com/2.8inch_ESP32-32E-7789): ESP32-32E N4 (4 MB
Flash), 240 × 320 Pixel mit resistivem Touch (XPT2046). Löten oder verdrahten
musst du nichts. Strom kommt über die USB-C-Buchse, z. B. von einem
Handy-Netzteil.

Unser Board hat einen **ILI9341** als Display-Controller. LCDwiki nennt für
die Revision E32R28T-1 einen ST7789. Mit dem falschen Controller bleibt das
Bild weiß. Für dieses Board baut man dann mit `-DPULT_PANEL_ST7789`, siehe
[`src/anzeige.h`](src/anzeige.h).

## Was es kann

Gestaltet wie die Box: warmes Weiß, rosa und hellblaue Kappen, der gelbe
Stern. Wenig Text, viel Symbol. Vier Seiten:

**Start**
- Oben die **Spiel-Pille**: welches Spiel gewählt ist. Bei „Alle Spiele“
  zeigt sie, was gerade läuft. Antippen öffnet die Spielwahl. Daneben der
  Punkt für die Verbindung (grün verbunden, gelb überträgt, grau sucht) und
  ⓘ für die Seite Box.
- In der Mitte die **Box von vorn** mit ihren acht Knöpfen an ihrem echten
  Platz und in ihrer Kappenfarbe:

  ```
  oben   6 5   1 2
  unten  7 8   4 3
  ```

  Auf jeder Kappe steht, was der Knopf im laufenden Spiel tut: Note = ein
  Klang, Sprechblase = eine Stimme, Ring = nur Licht, ein weißes Kärtchen
  mit Anfangsbuchstabe = das Plättchen darauf hält den Klang fest. Blasse
  Kappen hat der Pi nicht eingerichtet.
- **Hör und finde:** Der Stern trägt eine Lupe. Antippen, und die Box spielt
  den Klang eines der Plättchen, ohne Licht (nie zweimal dasselbe
  hintereinander). Die gefragte Kappe hat einen blauen Ring, bis das Kind
  den richtigen Knopf findet: dann Licht, Klang und euer Lob. Daneben
  gedrückt: die Box nennt, was es gedrückt hat, und fragt noch einmal. Von
  sich aus fragt die Box nie.
- **Ein Druck an der Box leuchtet auf dem Pult auf**, samt Stern. So lässt
  sich prüfen, ob die Knöpfe richtig zugeordnet sind (die LEDs der Box
  sitzen alle im Stern, nicht in den Knöpfen).
- Unten die Leiste: Lautsprecher (stumm/an) mit − und +, Sonne (Licht aus/an)
  mit − und +, Mond für **Jetzt Ruhe**. Jede neue Lautstärke spielt an der
  Box eine Probe in genau dieser Lautstärke.

**Spiel wählen:** sechs Karten – Alle, Klang, Stimmen, Kuckuck, Tiere,
Finden. Blass sind Spiele, die der Pi nicht freigegeben hat.

**Knopf** (Kappe auf der Startseite antippen)
- Gilt für das laufende Knopfspiel: bei Licht und Klang der **Klang**, bei
  Vertraute Stimmen die **Stimme**. Jedes Spiel hat seine eigene Belegung
  auf denselben Knöpfen.
- Eine Zeile antippen belegt den Knopf, und die Box spielt es gleich vor.
  „Nur Licht“ leert ihn. Das kleine ▶ rechts spielt eine Aufnahme nur an,
  ohne zu belegen. ▶ oben spielt den Knopf so, wie das Kind ihn hört.
- Die passende Art steht oben: bei Stimmen zuerst die Stimmen.
- Ein Druck an der Box springt zu diesem Knopf.
- **Die Belegung gilt sofort und geht an den Pi.** Die Box meldet sie als
  Ereignis `belegung`; der Pi übernimmt sie in seine Einstellungen, und die
  Website zeigt sie.
- **Plättchen umstecken:** Bei Licht und Klang stehen die Plättchen oben in
  der Liste. Eines antippen steckt es auf diesen Knopf (ein anderer Knopf
  verliert es), der Knopf klingt danach wie das Plättchen. Eine Aufnahme
  oder „Nur Licht“ nimmt das Plättchen ab. Bei Hör und finde: „Danach
  fragen“, die Plättchen und „Kein Plättchen“. Bei Stimmen gilt kein
  Plättchen.

**Box**
- **Uhrzeit:** deutsche Zeit mit Sommerzeit. Sie kommt vom Spielgerät, das
  sie per NTP holt.
- **WLAN** mit Signalstärke und **Pi** (wann zuletzt erreicht).
- **Stand** und wie viele Ereignisse noch nicht beim Pi sind.
- Laufzeit, Firmware, Zahl der Aufnahmen.
- Die **letzten Ereignisse** mit Uhrzeit. Das Spielgerät meldet sein letztes
  Ereignis mit jedem Zustand; mehrere in derselben Sekunde erscheinen
  deshalb nur mit dem letzten. Das Tagebuch auf dem Pi hat alle.

Die Prozentwerte sind ein **Anteil an den Grenzen vom Pi**. 100 % bedeutet:
genau die Grenze, mehr gibt es nicht. Das Spielgerät prüft das selbst, das
Pult schickt nur Wünsche.

**Auch ohne Verbindung einstellbar.** Das Pult merkt sich, was eingestellt
ist, auch über einen Neustart. Beim nächsten Kontakt schickt es den Wunsch,
bis das Spielgerät genau das meldet. Der Punkt oben ist solange gelb. Nur „Jetzt Ruhe“ geht ausschließlich mit Verbindung: Eine
Ruhe, die Minuten später ankommt, wäre eine Überraschung.

Die Anzeige dimmt nach 30 s. Die erste Berührung danach weckt
nur das Display und schaltet noch nichts.

## Funk

- Funk-Version 3. Spielgerät und Pult müssen dieselbe Version haben, also
  zusammen flashen.
- Die Aufnahmeliste holt das Pult seitenweise (acht je Nachricht) und hält
  sie, bis sich ihre Kennung im Zustand ändert. Belegt wird per Index in
  dieser Liste; passt die Kennung nicht mehr, verwirft die Box den Befehl.
- Das Pult ruft „hallo“. Zuerst geht es dabei die WLAN-Kanäle 1–13 durch,
  denn das Spielgerät funkt auf dem Kanal seines WLANs. Hat es das Spielgerät
  gefunden, ruft es einmal je Sekunde auf diesem Kanal.
- Das Spielgerät antwortet mit seinem Zustand. Ohne Pult funkt es nichts.
- Jede Nachricht trägt 16 Byte HMAC-SHA256 mit einem Schlüssel, den nur die
  beiden Geräte kennen. Ein fremdes Gerät kann so nichts steuern.
- Befehle gelten nur in der laufenden Sitzung des Spielgeräts und nur mit
  steigender Nummer. Ein mitgeschnittener Befehl wirkt deshalb kein zweites
  Mal.

Code dazu: [`../gemeinsam/pultfunk`](../gemeinsam/pultfunk), getestet im
Projekt des Spielgeräts.

## Einrichten und flashen

1. Den Schlüssel eintragen. Es muss **derselbe** sein wie in
   `firmware/kinderzimmer/include/secrets.h`:

   ```bash
   cp include/secrets.beispiel.h include/secrets.h
   ```

   Ein neuer Schlüssel in PowerShell:
   `-join (1..16 | % { '{0:x2}' -f (Get-Random -Max 256) })`. Der Beispielwert
   aus lauter Nullen gilt bewusst nicht.

2. Das Display per USB-C anschließen. Windows meldet einen Port „USB-SERIAL
   CH340“. Dann flashen:

   ```bash
   pio run -t upload --upload-port COM9
   ```

3. Beim ersten Start richtest du den Touch ein: der Reihe nach auf die Pfeile in
   den Ecken tippen. Hältst du beim Einschalten **BOOT** gedrückt, kommt die
   Einrichtung noch einmal.

## Prüfen

```bash
pio test -e native   # Bedienlogik auf dem PC
pio run              # für das Display-Board bauen
```

## Aufbau

```
lib/bedienung/   Was ein Tippen sendet, Wunsch und Abgleich, Kanalsuche,
                 Verlauf, Knopfplätze der Box, Aufnahmeliste. Getestet.
src/anzeige      Display und Touch (LovyanGFX), Pins laut LCDwiki
src/funk         ESP-NOW: hallo, Zustand empfangen, Befehle senden
src/symbole      Farben und Symbole im Stil der Box
src/main         Seiten Start, Spiel, Knopf und Box, Touch, Dimmen, Kalibrierung
```
