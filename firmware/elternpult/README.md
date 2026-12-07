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

Oben steht immer, ob das Spielgerät in Reichweite ist. Rechts daneben liegen
die beiden Seiten **Spielen** und **Zustand**.

**Spielen**
- **Spielwahl:** Alle, Licht (Licht und Klang), Stimme, Kuckuck, Tiere („Wer
  macht was?“). Wählbar sind nur Spiele, die der Pi freigegeben hat.
- **Ton:** stumm oder an, dazu − und + in Zehnerschritten. Jede neue
  Lautstärke spielt am Spielgerät eine Probe in genau dieser Lautstärke: den
  Klang von Knopf 1, sonst einen kurzen Sinuston.
- **Licht:** aus oder an, dazu − und + in Zehnerschritten.
- **Jetzt Ruhe:** Das Spielgerät wird sofort still und dunkel. Der nächste
  Knopfdruck am Spielgerät weckt es.
- Daneben steht, ob das Gerät wach oder in Ruhe ist, ob gerade Ton läuft
  und ob eine Figur liegt.
- Ganz unten stehen die Grenzen vom Pi. Ohne Verbindung steht dort, dass die
  Einstellung beim nächsten Kontakt übertragen wird.

**Zustand**
- **Uhrzeit:** deutsche Zeit mit Sommerzeit. Sie kommt vom Spielgerät, das
  sie per NTP holt.
- **WLAN** mit Signalstärke und **Pi** (wann zuletzt erreicht).
- **Stand** und wie viele Ereignisse noch nicht beim Pi sind.
- Startnummer, Laufzeit und Firmware des Spielgeräts.
- Das aktuelle Spiel und die **Figur auf dem Leser** mit ihrer UID. Damit
  legst du eine neue Figur auf der Website an.
- Die **letzten Ereignisse** mit Uhrzeit. Das Spielgerät meldet einmal je
  Sekunde sein letztes Ereignis; mehrere in derselben Sekunde erscheinen
  deshalb nur mit dem letzten. Das Tagebuch auf dem Pi hat alle.

Die Prozentwerte sind ein **Anteil an den Grenzen vom Pi**. 100 % bedeutet:
genau die Grenze, mehr gibt es nicht. Das Spielgerät prüft das selbst, das
Pult schickt nur Wünsche.

**Auch ohne Verbindung einstellbar.** Das Pult merkt sich, was eingestellt
ist, auch über einen Neustart. Beim nächsten Kontakt schickt es den Wunsch,
bis das Spielgerät genau das meldet. Oben steht dann „Übertrage
Einstellungen …“. Nur „Jetzt Ruhe“ geht ausschließlich mit Verbindung: Eine
Ruhe, die Minuten später ankommt, wäre eine Überraschung.

Die Anzeige ist dunkel und dimmt nach 30 s. Die erste Berührung danach weckt
nur das Display und schaltet noch nichts.

## Funk

- Funk-Version 2. Spielgerät und Pult müssen dieselbe Version haben, also
  zusammen flashen.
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
                 Verlauf der letzten Ereignisse. Getestet.
src/anzeige      Display und Touch (LovyanGFX), Pins laut LCDwiki
src/funk         ESP-NOW: hallo, Zustand empfangen, Befehle senden
src/main         Seiten Spielen und Zustand, Touch, Dimmen, Kalibrierung
```
