// Elternpult fuer das Spielgeraet "kinderzimmer".
//
// Zwei Seiten:
//   Spielen  Spielwahl, Ton, Licht, Jetzt Ruhe
//   Zustand  Uhrzeit, WLAN, Pi, Stand, Figur auf dem Leser, letzte Ereignisse
//
// Nichts davon kann ueber die Grenzen vom Pi hinaus: Das prueft das
// Spielgeraet selbst, das Pult schickt nur Wuensche. Ein eigenes Geraet,
// damit das Kind es nicht bedient (Leitlinie 3: kein Bildschirm fuer das
// Kind). Die Entscheidungen liegen in lib/bedienung und sind dort getestet;
// hier wird gezeichnet und getippt.

#include <Arduino.h>
#include <Preferences.h>
#include <time.h>

#include <cstdio>
#include <cstring>

#include "anzeige.h"
#include "bedienung.h"
#include "funk.h"
#include "verlauf.h"

namespace {

Anzeige lcd;
LGFX_Sprite bild(&lcd);  // erst ganz zeichnen, dann zeigen: kein Flackern
ep::Bedienung bedienung;
ep::Verlauf verlauf;

constexpr int BREITE = 320;
constexpr int HOEHE = 240;
constexpr uint8_t HELL = 140;  // von 255; nachts blendet mehr
constexpr uint8_t GEDIMMT = 10;
constexpr uint32_t DIMMEN_NACH_MS = 30000;
constexpr int PIN_BOOT = 0;  // beim Start gedrueckt: Touch neu kalibrieren
// Deutsche Zeit mit Sommerzeit; das Spielgeraet liefert UTC.
constexpr const char* ZEITZONE = "CET-1CEST,M3.5.0,M10.5.0/3";

uint32_t HINTERGRUND, FLAECHE, RAND, TEXT, LEISE, AKZENT, GUT, SCHLECHT;

enum class Seite : uint8_t { spielen, zustand };
Seite seite = Seite::spielen;

// Was ein Tippen bewirkt: eine Taste der Bedienung oder ein Seitenwechsel.
struct Feld {
    int16_t x, y, w, h;
    ep::Taste taste;
};

const Feld TAB_SPIELEN = {194, 2, 60, 26, ep::Taste::ton};  // Taste unbenutzt
const Feld TAB_ZUSTAND = {258, 2, 58, 26, ep::Taste::ton};

const Feld SPIELWAHL[] = {
    {4, 36, 60, 34, ep::Taste::spiel_alle},
    {67, 36, 60, 34, ep::Taste::spiel_licht},
    {130, 36, 60, 34, ep::Taste::spiel_stimmen},
    {193, 36, 60, 34, ep::Taste::spiel_kuckuck},
    {256, 36, 60, 34, ep::Taste::spiel_tierlaute},
};
const char* const SPIELWAHL_TEXT[] = {"Alle", "Licht", "Stimme", "Kuckuck", "Tiere"};
const uint8_t SPIELWAHL_NUMMER[] = {pf::SPIEL_ALLE, pf::SPIEL_LICHT_UND_KLANG, pf::SPIEL_STIMMEN,
                                    pf::SPIEL_KUCKUCK, pf::SPIEL_TIERLAUTE};

const Feld BEDIENUNG[] = {
    {4, 76, 104, 36, ep::Taste::ton},
    {114, 76, 44, 36, ep::Taste::leiser},
    {268, 76, 48, 36, ep::Taste::lauter},
    {4, 118, 104, 36, ep::Taste::licht},
    {114, 118, 44, 36, ep::Taste::dunkler},
    {268, 118, 48, 36, ep::Taste::heller},
    {4, 162, 150, 38, ep::Taste::ruhe},
};

bool funk_an = false;
bool war_verbunden = false;
bool beruehrt = false;
bool gedimmt = false;
uint32_t letzte_beruehrung = 0;
bool neu_zeichnen = true;
uint8_t gezeichneter_kanal = 0;
uint32_t zustand_seit = 0;   // millis() beim letzten Zustand
uint32_t gezeichnet_um = 0;  // fuer die Seite Zustand: einmal je Sekunde neu

void farben() {
    HINTERGRUND = lcd.color888(16, 18, 24);
    FLAECHE = lcd.color888(40, 44, 56);
    RAND = lcd.color888(70, 76, 92);
    TEXT = lcd.color888(235, 235, 240);
    LEISE = lcd.color888(130, 135, 150);
    AKZENT = lcd.color888(255, 176, 0);  // wie Knopf 1: Bernstein
    GUT = lcd.color888(90, 200, 120);
    SCHLECHT = lcd.color888(230, 90, 80);
}

bool trifft(const Feld& f, int x, int y) {
    return x >= f.x && x < f.x + f.w && y >= f.y && y < f.y + f.h;
}

void knopf(const Feld& f, const char* text, bool aktiv, bool hervor) {
    uint32_t grund = hervor ? AKZENT : FLAECHE;
    uint32_t schrift = !aktiv ? LEISE : (hervor ? HINTERGRUND : TEXT);
    bild.fillRoundRect(f.x, f.y, f.w, f.h, 6, grund);
    if (!hervor) bild.drawRoundRect(f.x, f.y, f.w, f.h, 6, RAND);
    bild.setTextColor(schrift);
    bild.setTextDatum(lgfx::middle_center);
    bild.drawString(text, f.x + f.w / 2, f.y + f.h / 2 + 1);
}

void balken(int x, int y, int w, int h, uint8_t prozent, bool aktiv) {
    bild.drawRoundRect(x, y, w, h, 4, RAND);
    int innen = (w - 4) * prozent / 100;
    if (innen > 0) bild.fillRoundRect(x + 2, y + 2, innen, h - 4, 3, aktiv ? AKZENT : LEISE);
    char t[8];
    std::snprintf(t, sizeof(t), "%u %%", prozent);
    bild.setTextDatum(lgfx::middle_center);
    bild.setTextColor(TEXT);
    bild.drawString(t, x + w / 2, y + h / 2 + 1);
}

// Uhrzeit vom Spielgeraet, um die Zeit seit dem Empfang weitergezaehlt.
uint32_t uhrzeit_jetzt(const pf::Zustand& z, uint32_t jetzt) {
    if (z.uhrzeit == 0) return 0;
    return z.uhrzeit + (jetzt - zustand_seit) / 1000;
}

void hhmm(uint32_t sekunden, char* aus, size_t n) {
    if (sekunden == 0) {
        std::snprintf(aus, n, "--:--");
        return;
    }
    time_t t = static_cast<time_t>(sekunden);
    struct tm lokal;
    localtime_r(&t, &lokal);
    strftime(aus, n, "%H:%M", &lokal);
}

void kopf(uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    bild.setTextDatum(lgfx::middle_left);
    if (!funk_an) {
        bild.fillCircle(12, 15, 6, SCHLECHT);
        bild.setTextColor(TEXT);
        bild.drawString("Kein Schlüssel", 24, 16);
    } else if (verbunden) {
        bild.fillCircle(12, 15, 6, GUT);
        bild.setTextColor(TEXT);
        bild.drawString("verbunden", 24, 16);
    } else {
        bild.drawCircle(12, 15, 6, LEISE);
        bild.setTextColor(LEISE);
        char t[32];
        std::snprintf(t, sizeof(t), "sucht … Kanal %u", funk::kanal());
        bild.drawString(t, 24, 16);
    }
    knopf(TAB_SPIELEN, "Spielen", true, seite == Seite::spielen);
    knopf(TAB_ZUSTAND, "Zustand", true, seite == Seite::zustand);
}

void seite_spielen(uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    const pf::Zustand& z = bedienung.anzeige();
    const pf::Vorgaben& v = z.vorgaben;
    // Einstellen geht auch ohne Verbindung; das Pult merkt es sich.
    bool bedienbar = funk_an;

    for (int i = 0; i < 5; ++i)
        knopf(SPIELWAHL[i], SPIELWAHL_TEXT[i], bedienbar && bedienung.spiel_waehlbar(SPIELWAHL_NUMMER[i]),
              bedienbar && v.spiel == SPIELWAHL_NUMMER[i]);

    knopf(BEDIENUNG[0], v.stumm ? "Stumm" : "Ton an", bedienbar, bedienbar && !v.stumm);
    knopf(BEDIENUNG[1], "−", bedienbar, false);
    balken(162, 76, 102, 36, v.lautstaerke, bedienbar && !v.stumm);
    knopf(BEDIENUNG[2], "+", bedienbar, false);

    knopf(BEDIENUNG[3], v.licht_aus ? "Licht aus" : "Licht an", bedienbar, bedienbar && !v.licht_aus);
    knopf(BEDIENUNG[4], "−", bedienbar, false);
    balken(162, 118, 102, 36, v.helligkeit, bedienbar && !v.licht_aus);
    knopf(BEDIENUNG[5], "+", bedienbar, false);

    knopf(BEDIENUNG[6], "Jetzt Ruhe", verbunden, false);
    bild.setTextDatum(lgfx::top_left);
    if (verbunden) {
        bild.setTextColor(z.ruht ? AKZENT : TEXT);
        bild.drawString(z.ruht ? "Gerät in Ruhe" : "Gerät wach", 164, 164);
        bild.setTextColor(LEISE);
        const char* was = z.spielt ? "Ton läuft" : (z.figur[0] != '\0' ? "Figur liegt" : "");
        bild.drawString(was, 164, 183);
    }

    // Unten eine Zeile: was gerade mit den Einstellungen passiert.
    bild.setTextDatum(lgfx::middle_left);
    if (verbunden && !bedienung.synchron()) {
        bild.setTextColor(AKZENT);
        bild.drawString("Übertrage Einstellungen …", 6, 222);
    } else if (verbunden) {
        char t[64];
        std::snprintf(t, sizeof(t), "Grenzen vom Pi: Ton %u %%, Licht %u %%", z.lautstaerke_max,
                      z.helligkeit_max);
        bild.setTextColor(LEISE);
        bild.drawString(t, 6, 222);
    } else if (funk_an) {
        bild.setTextColor(LEISE);
        bild.drawString("Wird beim nächsten Kontakt übertragen", 6, 222);
    }
}

void zeile(int nr, const char* name, const char* wert, uint32_t farbe) {
    int y = 40 + nr * 17;
    bild.setTextDatum(lgfx::top_left);
    bild.setTextColor(LEISE);
    bild.drawString(name, 6, y);
    bild.setTextColor(farbe);
    bild.drawString(wert, 78, y);
}

void seite_zustand(uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    const pf::Zustand& z = bedienung.anzeige();
    char t[64];
    if (!verbunden) {
        zeile(0, "Gerät", funk_an ? "nicht in Reichweite" : "Funk aus (Schlüssel fehlt)", SCHLECHT);
        if (verlauf.anzahl() == 0) return;
    } else {
        hhmm(uhrzeit_jetzt(z, jetzt), t, sizeof(t));
        zeile(0, "Uhrzeit", z.uhrzeit != 0 ? t : "noch unbekannt", TEXT);

        if (z.wlan)
            std::snprintf(t, sizeof(t), "verbunden, %d dBm", z.rssi);
        else
            std::snprintf(t, sizeof(t), "keine Verbindung");
        zeile(1, "WLAN", t, z.wlan ? GUT : SCHLECHT);

        if (z.sek_seit_pi == 0xFFFFFFFF)
            std::snprintf(t, sizeof(t), "noch nie erreicht");
        else if (z.pi)
            std::snprintf(t, sizeof(t), "erreicht vor %u s", static_cast<unsigned>(z.sek_seit_pi));
        else
            std::snprintf(t, sizeof(t), "weg seit %u min", static_cast<unsigned>(z.sek_seit_pi / 60));
        zeile(2, "Pi", t, z.pi ? GUT : SCHLECHT);

        if (z.stand[0] != '\0')
            std::snprintf(t, sizeof(t), "%.8s · %u warten", z.stand, z.puffer);
        else
            std::snprintf(t, sizeof(t), "noch keiner · %u warten", z.puffer);
        zeile(3, "Stand", t, TEXT);

        unsigned stunden = z.laufzeit_s / 3600, minuten = (z.laufzeit_s / 60) % 60;
        std::snprintf(t, sizeof(t), "Nr. %u · %u h %u min · %s", static_cast<unsigned>(z.start), stunden,
                      minuten, z.firmware);
        zeile(4, "Gerät", t, TEXT);

        const char* spiel = z.spiel_jetzt == pf::SPIEL_ALLE ? "–" : pf::spiel_name(z.spiel_jetzt);
        std::snprintf(t, sizeof(t), "%s%s", spiel, z.ruht ? " · in Ruhe" : "");
        zeile(5, "Spiel", t, TEXT);

        zeile(6, "Figur", z.figur[0] != '\0' ? z.figur : "keine", z.figur[0] != '\0' ? AKZENT : LEISE);
    }

    // Letzte Ereignisse, das neueste oben.
    bild.drawFastHLine(6, 40 + 7 * 17 + 2, BREITE - 12, RAND);
    for (size_t i = 0; i < verlauf.anzahl() && i < 4; ++i) {
        const ep::Eintrag& e = verlauf.eintrag(i);
        char zeit[8];
        hhmm(e.uhrzeit, zeit, sizeof(zeit));
        char was[48];
        if (e.art == pf::EREIGNIS_KNOPF)
            std::snprintf(was, sizeof(was), "Knopf %u", e.knopf);
        else if (e.text[0] != '\0')
            std::snprintf(was, sizeof(was), "%s %s", pf::ereignis_name(e.art), e.text);
        else
            std::snprintf(was, sizeof(was), "%s", pf::ereignis_name(e.art));
        zeile(8 + static_cast<int>(i), zeit, was, i == 0 ? TEXT : LEISE);
    }
}

void zeichne(uint32_t jetzt) {
    bild.fillScreen(HINTERGRUND);
    bild.setFont(&fonts::efontJA_16);
    kopf(jetzt);
    if (seite == Seite::spielen)
        seite_spielen(jetzt);
    else
        seite_zustand(jetzt);
    bild.pushSprite(0, 0);
    gezeichnet_um = jetzt;
}

// Ein Tippen auf der aktuellen Seite. true = es hat sich etwas geaendert.
bool tippe(int x, int y, uint32_t jetzt) {
    if (trifft(TAB_SPIELEN, x, y)) {
        seite = Seite::spielen;
        return true;
    }
    if (trifft(TAB_ZUSTAND, x, y)) {
        seite = Seite::zustand;
        return true;
    }
    if (seite != Seite::spielen) return false;
    const Feld* getroffen = nullptr;
    for (const auto& f : SPIELWAHL)
        if (trifft(f, x, y)) getroffen = &f;
    for (const auto& f : BEDIENUNG)
        if (trifft(f, x, y)) getroffen = &f;
    if (getroffen == nullptr) return false;

    pf::Vorgaben vorher = bedienung.soll();
    pf::Befehl b;
    if (bedienung.tippe(getroffen->taste, jetzt, b)) funk::senden(b);
    if (std::memcmp(&vorher, &bedienung.soll(), sizeof(vorher)) != 0) {
        // Der Wunsch ueberdauert einen Neustart des Pults.
        Preferences p;
        p.begin("elternpult", false);
        p.putBytes("soll", &bedienung.soll(), sizeof(pf::Vorgaben));
        p.end();
    }
    return true;
}

void soll_laden() {
    Preferences p;
    p.begin("elternpult", true);
    pf::Vorgaben v;
    if (p.isKey("soll") && p.getBytes("soll", &v, sizeof(v)) == sizeof(v)) bedienung.soll_laden(v);
    p.end();
}

void touch_kalibrieren() {
    Preferences p;
    p.begin("elternpult", false);
    uint16_t werte[8];
    bool da = p.getBytes("touch", werte, sizeof(werte)) == sizeof(werte);
    pinMode(PIN_BOOT, INPUT_PULLUP);
    if (!da || digitalRead(PIN_BOOT) == LOW) {
        lcd.fillScreen(HINTERGRUND);
        lcd.setFont(&fonts::efontJA_16);
        lcd.setTextColor(TEXT);
        lcd.setTextDatum(lgfx::middle_center);
        lcd.drawString("Touch einrichten:", BREITE / 2, HOEHE / 2 - 12);
        lcd.drawString("die Ecken der Reihe nach antippen", BREITE / 2, HOEHE / 2 + 12);
        delay(1500);
        lcd.calibrateTouch(werte, AKZENT, HINTERGRUND, 20);
        p.putBytes("touch", werte, sizeof(werte));
    }
    p.end();
    lcd.setTouchCalibrate(werte);
}

}  // namespace

void setup() {
    Serial.begin(115200);
    setenv("TZ", ZEITZONE, 1);
    tzset();
    lcd.init();
    lcd.setRotation(1);  // quer
    lcd.setBrightness(HELL);
    farben();
    touch_kalibrieren();

    bild.setColorDepth(16);
    if (!bild.createSprite(BREITE, HOEHE)) {
        // Zu wenig Speicher fuer 16 Bit: 8 Bit reichen fuer diese Farben.
        bild.setColorDepth(8);
        bild.createSprite(BREITE, HOEHE);
    }
    soll_laden();
    funk_an = funk::beginnen();
    letzte_beruehrung = millis();
    Serial.println("[elternpult] bereit");
}

void loop() {
    uint32_t jetzt = millis();
    bool verbunden = bedienung.verbunden(jetzt);
    funk::schritt(jetzt, verbunden);

    pf::Zustand z;
    if (funk::zustand(z)) {
        bedienung.zustand(z, jetzt);
        verlauf.aufnehmen(z);
        zustand_seit = jetzt;
        neu_zeichnen = true;
    }
    if (verbunden != war_verbunden) {
        war_verbunden = verbunden;
        neu_zeichnen = true;
    }
    if (!verbunden && funk::kanal() != gezeichneter_kanal) {
        gezeichneter_kanal = funk::kanal();
        neu_zeichnen = true;
    }
    // Die Seite Zustand zeigt Uhrzeit und Alter: einmal je Sekunde neu.
    if (seite == Seite::zustand && jetzt - gezeichnet_um >= 1000) neu_zeichnen = true;

    lgfx::touch_point_t tp;
    bool jetzt_beruehrt = lcd.getTouch(&tp) > 0;
    if (jetzt_beruehrt && !beruehrt) {
        letzte_beruehrung = jetzt;
        if (gedimmt) {
            // Die erste Beruehrung weckt nur das Display, sie schaltet nichts.
            gedimmt = false;
            lcd.setBrightness(HELL);
        } else if (tippe(tp.x, tp.y, jetzt)) {
            neu_zeichnen = true;
        }
    }
    beruehrt = jetzt_beruehrt;

    // Weicht das Spielgeraet vom Wunsch ab, erneut senden (gedrosselt).
    pf::Befehl nach;
    if (bedienung.abgleich(jetzt, nach)) funk::senden(nach);

    if (!gedimmt && jetzt - letzte_beruehrung > DIMMEN_NACH_MS) {
        gedimmt = true;
        lcd.setBrightness(GEDIMMT);
    }

    if (neu_zeichnen) {
        zeichne(jetzt);
        neu_zeichnen = false;
    }
    delay(10);
}
