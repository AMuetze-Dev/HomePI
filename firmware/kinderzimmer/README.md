# Firmware „kinderzimmer“ — Spielgerät, Phase 1

Die Firmware für das Spielgerät des Artefakts `kinderzimmer`. Das Gerät spielt
allein. Der Pi liefert nur den Stand und die Aufnahmen und empfängt das
Protokoll. Ist der Pi nicht erreichbar, spielt das Gerät mit dem letzten Stand
aus dem Flash weiter.

Der Vertrag mit dem Pi (Format `1`) steht im Abschnitt „Geräteschnittstelle“
in [`modules/kinderzimmer/AGENTS.md`](../../modules/kinderzimmer/AGENTS.md).
Die pädagogischen Leitlinien stehen in derselben Datei. Mehrere Zahlen weiter
unten folgen aus ihnen.

## Was es kann

| Spiel | Eingabe | Reaktion |
|---|---|---|
| `licht-und-klang` | Knopf drücken | Die LED unter dem Knopf blendet in 150 ms auf die Knopffarbe, dazu spielt der Klang des Knopfes |
| `stimmen` | Figur auflegen | Die Stimme der Figur, danach ihr Klang |
| `tierlaute` („Wer macht was?“) | Tierfigur auflegen | Erst der Klang (das Geräusch des Tieres), dann die Stimme („Die Kuh macht muuh.“) |
| `kuckuck` | Figur auflegen, wegnehmen, zurücklegen | Der Klang der Figur als Lied in Schleife, solange sie liegt. Weg: Das Lied hält an. Zurück: Es geht dort weiter, wo es war |
| `rituale` | Zahnbürste oder Gute-Nacht-Figur auflegen | **In jedem Spiel**, egal was am Pult steht: Ein Ritual (`art: "ritual"`) spielt seinen Klang, etwa das Zähneputzlied, sonst seine Stimme. „Gute Nacht“ (`art: "geschichte"`) spielt die Geschichte, die für heute Abend ausgesucht ist (`abend` im Manifest). Weg: hält an. Zurück: geht an derselben Stelle weiter |

- Jedes Spiel antwortet nur, solange es in `spiele_aktiv` steht. Knöpfe
  bedient immer `licht-und-klang`. Welches zuletzt benutzt wurde, steht als
  Ereignis `spiel` im Tagebuch.
- **Welches Spiel eine Figur bedient:** die Wahl am Elternpult. Steht dort
  „Alle“, entscheidet die Art der Figur: Tierfiguren spielen „Wer macht was?“,
  alle anderen „Stimmen“. Kuckuck nur, wenn er am Pult gewählt oder das
  einzige eingeschaltete Figurenspiel ist. Ein Lied in Schleife ist eine
  bewusste Wahl.
- Kuckuck merkt sich die Stelle je Figur, aus der Startzeit und der Dauer aus
  dem Manifest. Auch hier gilt die Ruhe nach `ruhe_nach_min`.
- Rituale merken sich die Stelle je Datei. Läuft eines, leuchten Knöpfe nur
  und unterbrechen es nicht, und die Ruhe zählt erst ab seinem Ende - eine
  Geschichte von zehn Minuten blendet nicht nach `ruhe_nach_min` aus. Am Pult
  stehen Rituale nicht zur Wahl; „stumm“ hält auch sie an.
- Jeder Ton setzt mit 10 ms weich ein. So knackt es auch nicht, wenn Kuckuck
  mitten im Lied weitermacht.
- Ein neuer Druck bricht den laufenden Klang ab. Derselbe Knopf noch einmal
  lässt das Licht an, es flackert nicht.
- Das Licht bleibt an, solange der Klang läuft, leuchtet 2 s nach und blendet
  dann in 1,2 s aus. Es wird nur überblendet, nie geschaltet. Lange Lücken in
  der Hauptschleife werden ebenfalls nicht zu Sprüngen.
- Eine unbekannte Figur und ein Knopf ohne Eintrag erscheinen nur im
  Protokoll, es gibt keinen Ton. So kann die Website unbekannte Figuren zum
  Anlegen anbieten.
- Nach `ruhe_nach_min` ohne Handlung blendet alles aus und das Gerät meldet
  `ruhe`. Von sich aus spielt es nie etwas, auch kein Licht.

### Harte Grenzen

- **Lautstärke:** Jedes Sample wird mit höchstens `lautstaerke_max / 100`
  multipliziert. Die Leistung steigt mit dem Quadrat der Amplitude und bleibt
  damit immer unter der Grenze. Knöpfe zum Lautermachen gibt es nicht.
- **Helligkeit:** Kein Farbkanal liegt je über `kanal × helligkeit_max / 100`.
- Werte außerhalb von 5–100 werden in diesen Bereich gezogen, so wie der Pi sie
  auch prüft. Fehlen sie, gelten 40 %.

### Abgleich mit dem Pi

1. **Beim Start:** WLAN, NTP, dann `GET /kinderzimmer/geraet/stand`.
2. Fehlende Aufnahmen werden einzeln geladen und gegen `sha256` und `bytes`
   geprüft, zuerst nach `/neu/`. Erst wenn alle da sind, wandern sie nach
   `/dateien/<sha256>.wav` (der Name bleibt `.wav`, auch für MP3), und das
   Manifest wird zu `/stand.json`.
3. **Umgeschaltet wird nur in einer Spielpause:** kein Ton, keine Figur auf dem
   Leser und 15 s lang nichts gedrückt. Bis dahin spielt der alte Stand weiter.
   Die Dateien heißen nach ihrer Prüfsumme, deshalb verdrängen die neuen
   Dateien die alten nicht. Danach meldet das Gerät `abgleich` und löscht, was
   nicht mehr gebraucht wird.
4. **Ereignisse** gehen live an `POST /kinderzimmer/geraet/ereignisse`. Ohne
   Verbindung landen sie sofort in `/puffer.jsonl` und werden beim nächsten
   Erfolg nachgereicht, das Gepufferte zuerst. Der Puffer fasst 20 000
   Ereignisse, darüber fallen die ältesten weg. Bei Fehlern wartet das Gerät
   erst 2 s, dann doppelt so lange, höchstens 5 Minuten.
5. Nennt eine Antwort einen anderen `stand`, gleicht das Gerät ab, sobald
   gerade kein Spiel läuft.
6. **Einmal je Minute** fragt das Gerät nach, mit `If-None-Match` und dem
   eigenen Stand. Ist nichts neu, kommt `304` ohne Inhalt. So liegt die
   Abendgeschichte bereit, bevor jemand die Figur auflegt.

Sonderfälle:

- Ein Manifest mit `format` > 1 übernimmt das Gerät nicht. Es behält den alten
  Stand und schreibt das ins serielle Log. Der Pi erkennt es daran, dass das
  Gerät im Kopf seiner Sendungen weiter den alten Stand nennt.
- Reicht der Flash nicht, bleibt ebenfalls der alte Stand.
- Lehnt der Pi eine Sendung mit 400 oder 422 ab, wird sie verworfen. Ein
  zweiter Versuch würde daran nichts ändern und alle folgenden aufhalten.
- Beim allerersten Start ohne Pi gilt die Voreinstellung des Pi: Knopf 1 in
  Bernstein (`#FFB000`), ohne Klang. Das Licht geht damit schon, der Ton kommt
  mit dem ersten Abgleich.
- `zeit` steht erst in den Ereignissen, wenn NTP lief, und zwar in UTC. Davor
  ist es `null`, und der Pi rechnet aus `jetzt_ms - ms` zurück.
- Ohne WLAN versucht das Gerät nur alle 30 s, sich zu verbinden. Jeder Versuch
  sucht alle Kanäle ab, und so lange verliert das Elternpult den Faden.

### Elternpult

Ein eigenes Gerät mit Display, per Funk (ESP-NOW), siehe
[`../elternpult/README.md`](../elternpult/README.md). Das Spielgerät nimmt
vom Pult Spielwahl, Stumm, Licht aus, Lautstärke, Helligkeit und „Jetzt Ruhe“
an:

- Lautstärke und Helligkeit sind ein Anteil an den Grenzen vom Pi. Mehr als
  100 % gibt es nicht, und ein Spiel, das der Pi abgeschaltet hat, schaltet
  auch das Pult nicht ein.
- Stumm bricht einen laufenden Ton ab. Licht aus blendet ab.
- Eine neue Lautstärke am Pult spielt eine Probe in genau dieser Lautstärke:
  den Klang von Knopf 1, falls es dazu eine Datei gibt, sonst einen kurzen
  Sinuston (300 ms, 660 Hz, weich ein- und ausgeblendet). Nicht über einen
  laufenden Klang und nicht stumm. In Ruhe ja, ohne das Gerät zu wecken.
- Die Vorgaben bleiben über einen Neustart erhalten, „Ruhe“ nicht.
- Der Pi erfährt davon nur, was ins Protokoll passt: `spiel` und `ruhe`.
- Befehle gelten nur mit gültiger Signatur (`PULT_SCHLUESSEL` in
  `secrets.h`), aus der laufenden Sitzung und mit neuer Nummer.
- Fehlt der Schlüssel oder ist es noch der Beispielwert, bleibt der Funk aus.

### Wenn etwas hängt

- **Log:** Logzeilen gehen in eine Warteschlange. Eine eigene Aufgabe mit
  niedrigster Priorität schreibt sie hinaus. Ohne PC am USB hing sonst das
  ganze Gerät an einer Logzeile. Ist die Warteschlange voll, fällt eine Zeile
  weg, und das Log meldet `[log] n Zeilen verloren`.
- **Wachhund:** Steht die Hauptschleife länger als 5 s, startet das Gerät neu.

## Verdrahtung

ESP32-S3 DevKitC-1 **N16R8** (16 MB Flash, 8 MB PSRAM). Die Pins stehen
gesammelt in [`include/pins.h`](include/pins.h).

![Schaltplan](docs/schaltplan.svg)

Der ganze Aufbau als Schaltplan: [`docs/schaltplan.svg`](docs/schaltplan.svg).
Ändert sich eine Pinbelegung, gehören `pins.h`, diese Tabelle und der Plan
in denselben Commit.

| Teil | Anschluss | ESP32-S3 |
|---|---|---|
| **MAX98357A** | VIN | **3V3**, solange der ESP über eine USB-Buchse versorgt wird (siehe unten); 5V nur an einer echten 5-V-Versorgung |
| | GND | GND |
| | BCLK | GPIO 4 |
| | LRC | GPIO 5 |
| | DIN | GPIO 6 |
| | SD | GPIO 7 (HIGH = an; in der Stille aus, damit nichts rauscht) |
| | GAIN | an VIN (6 dB) empfohlen; offen wären es 9 dB |
| | + / − | Lautsprecher 4–8 Ω |
| **PN532** | Schalter | I2C: SW1 = ON, SW2 = OFF |
| 4er-Leiste | SCL | GPIO 18 |
| | SDA | GPIO 17 |
| | VCC | 3V3 |
| | GND | GND |
| 8er-Leiste | IRQ | GPIO 16 |
| | RSTO | frei lassen: Das ist der Reset-*Ausgang* des PN532 |
| | SCK, MISO, MOSI, SS, VCC, GND | frei (SPI; Strom kommt über die 4er-Leiste) |
| **WS2812B** (2–3 Stück) | 5V | 5V, dazu 470–1000 µF zwischen 5V und GND |
| | GND | GND |
| | DIN | GPIO 47, wahlweise über 220–470 Ω (nachrüsten, wenn die erste LED flackert) |
| **Knöpfe 1–4** | Mikroschalter | GPIO 1, 2, 42, 41, gemeinsame Masse an GND (rechte Leiste, Pin 1) |
| **Knöpfe 5–8** | Mikroschalter | GPIO 11, 12, 13, 14, gemeinsame Masse an GND (linke Leiste, Pin 22) |

### Nach Stiftleisten

Jede Gruppe liegt als Block nebeneinander, damit sie als ein Kabelbündel an
den ESP geht. Pins von der Antennenseite des Boards aus gezählt, wie im
Pinout des DevKitC-1; maßgeblich ist die Beschriftung auf dem Board.

| Linke Leiste | | Rechte Leiste | |
|---|---|---|---|
| 1–2 3V3 | Verstärker VIN, PN532 VCC | 1 GND | Masse Knöpfe 1–4 |
| 4–7 GPIO 4, 5, 6, 7 | **Audio:** BCLK, LRC, DIN, SD | 4–7 GPIO 1, 2, 42, 41 | **Knöpfe 1–4** |
| 9–11 GPIO 16, 17, 18 | **NFC:** IRQ, SDA, SCL | 17 GPIO 47 | **LED-Daten** |
| 17–20 GPIO 11, 12, 13, 14 | **Knöpfe 5–8** | 21–22 GND | Masse Audio, NFC, LEDs |
| 21 5V | LEDs | | |
| 22 GND | Masse Knöpfe 5–8 | | |

- **Die LEDs zeigen alle dieselbe Farbe**: die des Knopfs, der gerade
  leuchtet. Sie sitzen gemeinsam im Gehäuse, nicht unter den Knöpfen, und
  laufen in Reihe (DOUT der einen an DIN der nächsten). Die Firmware steuert
  `LED_ANZAHL` = 3 an; fehlen welche, schadet das nicht.
- **Masse der Knöpfe paarweise durchschleifen:** 1+2 und 3+4 verbunden, dann
  gemeinsam an GND, ebenso 5–8. So gehen je Seite 5 Leitungen an den ESP.
- Knöpfe brauchen keinen Widerstand, der interne Pull-up reicht. Ein nicht
  verdrahteter Knopfpin bleibt still.
- Die erste WS2812B nimmt 3,3 V als Datenpegel meist an. Flackert sie, hilft
  ein 74AHCT125 als Pegelwandler.
- **Der 5V-Pin hat über die Buchse „USB“ keine brauchbare Spannung.** Das gilt
  für unseren DevKitC-Nachbau mit CH343. Am Aufbau verzerrte der Ton ab
  wenigen Prozent und lief sogar mit abgezogenem VIN weiter: Der Verstärker
  holte sich Strom über seine Signal-Pins. Mit VIN (und GAIN) an **3V3** ist
  der Klang sauber. Der MAX98357A läuft mit 2,7–5,5 V, an 3,3 V ist er nur
  etwas leiser.
  - Der Regler für 3V3 auf dem Board versorgt dann ESP, Leser und Verstärker
    zusammen. Bei voller Lautstärke kann das knapp werden. Bleib mit der
    Grenze vom Pi deshalb unter 100 %, solange es so verdrahtet ist.
  - Das gilt auch für die **WS2812B**: Sie brauchen echte 5 V. Erst mit dem
    Netzteil J1 an der 5-V-Schiene, also an 5V-Pin, VIN und LEDs zugleich,
    kommen 5 V überall an. Dann darf VIN wieder an 5 V.
- **Strom:** Bei 40 % Helligkeit brauchen 3 LEDs rund 70 mA, der Verstärker
  bei Spitzen bis 600 mA. Für ein fertiges Gerät besser ein Netzteil mit 5 V
  und 2 A an den 5V-Pin; für den Aufbau reicht USB.
- Ausgelassen sind GPIO 0, 3, 45 und 46 (Strapping), 19 und 20 (USB), 26–37
  (Flash und Octal-PSRAM), 43 und 44 (USB-Seriell) sowie 48/38 (die RGB-LED auf
  dem Board).

## Einrichten und flashen

1. PlatformIO installieren:

   ```bash
   uv tool install platformio
   ```

   Für die Tests auf dem PC braucht PlatformIO einen C++-Compiler. Unter
   Windows ist das z. B. `winget install BrechtSanders.WinLibs.POSIX.UCRT`.

2. Auf der Website unter *Kinderzimmer → Geräte* ein Gerät anlegen. Das
   Token wird genau einmal angezeigt.

3. Zugangsdaten eintragen. `include/secrets.h` ist in `.gitignore` und kommt
   nie ins Repo:

   ```bash
   cd firmware/kinderzimmer
   cp include/secrets.beispiel.h include/secrets.h
   ```

   `PI_ADRESSE` ist die Adresse, die die Website unter *Kinderzimmer →
   Geräte* anzeigt, z. B. `https://app.<domain>/api/kinderzimmer`, ohne
   Schrägstrich am Ende. Die Firmware hängt `/geraet/…` an. Im Heimnetz ist
   die LAN-Adresse besser als die aus dem Internet (Tailscale Funnel); beide
   gehen. Das Zertifikat von Let's Encrypt prüft die Firmware gegen die
   mitgelieferten Wurzeln ISRG Root X1 und X2. In der Entwicklung ist es
   `http://<PC-Adresse>:18000/kinderzimmer`. Das WLAN muss 2,4 GHz sein.

4. Das Board an der Buchse **USB** anschließen, nicht an „UART“. Windows
   meldet einen neuen COM-Port („Serielles USB-Gerät“, Kennung `303A:1001`).
   Flashen und Log laufen beide über diesen Port:

   ```bash
   pio run -t upload --upload-port COM8
   pio device monitor --port COM8
   ```

   `COM8` durch den eigenen Port ersetzen; `pio device list` zeigt ihn.

   Beim ersten Start formatiert die Firmware den LittleFS-Bereich, das dauert
   einige Sekunden. `pio run -t erase` setzt alles zurück, auch den
   Startzähler.

   **Warum nicht „UART“:** An unserem Board blieb der Weg über den CH343 an
   dieser Buchse stumm. Der ESP startete dort immer wieder neu, einmal mit
   `BROWNOUT_RST`, ohne dass im Log etwas ankam. An der Buchse „USB“ läuft er
   stabil. Hängt der Upload trotzdem bei „Connecting…“: BOOT halten, RST
   drücken, BOOT loslassen.

   Die Startzeilen sieht der Monitor nur, wenn er schon offen ist, während
   der ESP startet. Ein Reset trennt aber den USB-Port. Die Zeile, in der sich
   der Monitor verbindet, kommt manchmal verstümmelt an; danach ist alles
   sauber.

Im seriellen Log steht, was passiert: `[netz] Abgleich auf …`,
`[kinderzimmer] Spiele ab jetzt mit Stand …`, `[leser] kein PN532 gefunden`.
Jedes Ereignis erscheint dort auch ohne Pi, z. B. `[ereignis] #5 knopf 3` oder
`[ereignis] #6 figur_auf 04A1B2C3D4E5F6`. So lässt sich beim Aufbau jeder
Knopf prüfen, und die UID einer neuen Figur steht gleich da.

## Prüfen

```bash
pio test -e native   # Spiellogik auf dem PC, ohne Board
pio run              # für das Board bauen
```

Die Tests prüfen das Verhalten aus der Tabelle oben: die Grenzen für Licht und
Ton, dass das Licht nie springt, Ruhe, das Fenster für den Abgleich, das
Manifest, die Sendungen im Vertragsformat und den Puffer.

## Aufbau

```
lib/logik/       Entscheidungen. Kein Arduino, auf dem PC getestet.
  spielgeraet    Eingaben → Licht, Ton, Protokoll; Ruhe; Abgleich-Fenster
  stand          Manifest lesen, Grenzen, Vorgaben ohne Pi
  abgleich       welche Dateien fehlen, welche dürfen weg
  protokoll      Ereignisse und Sendungen im Vertragsformat
  paket          Ereignis als festes Paket für die Warteschlange zum Netz
  versand        live senden, puffern, nachreichen, Wartezeiten
  blende, farbe  Überblenden, Helligkeitsgrenze
  pegel, wav     Lautstärkegrenze, WAV-Kopf (Format 1)
  mp3            MP3-Kopf: Rate, Bitrate, Sprungziel; WAV oder MP3?
  entpreller, praesenz, uid
src/             dünne Schicht zur Hardware
  main           verbindet alles; erst reagieren, dann protokollieren
  ton            I2S-Aufgabe, WAV direkt, MP3 über libhelix; Rate je Datei
  licht          WS2812B
  leser          PN532-Aufgabe
  netz           WLAN, NTP, HTTP, Abgleich, Versand (eigene Aufgabe)
  pult           ESP-NOW zum Elternpult: Zustand senden, Befehle prüfen
  logbuch        Log über eine Warteschlange, blockiert nie
  ablage         LittleFS
test/            Unity, läuft mit `pio test -e native`
../gemeinsam/pultfunk   Nachrichten und Signatur, mit dem Elternpult geteilt
```

Flash-Aufteilung ([`partitions.csv`](partitions.csv)): 3 MB für die App,
12,8 MB für LittleFS. Abzüglich Reserve für Puffer und Stand sind das knapp
fünf Minuten Aufnahmen als WAV (44 KB je Sekunde). Lieder und die
Abendgeschichte kommen als MP3 mit 8 KB je Sekunde, eine Geschichte von zehn
Minuten sind rund 4,8 MB. Beim Wechsel liegen alte und neue Geschichte kurz
nebeneinander.

## Noch nicht drin

- Updates über WLAN. Es gibt nur einen App-Bereich.
- Spiele der Phase 2 und folgende.
