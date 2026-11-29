// Elternpult fuer das Spielgeraet "kinderzimmer".
//
// Zeigt, wie es dem Spielgeraet geht, und stellt Spielwahl, Ton, Licht und
// Ruhe ein. Nichts davon kann ueber die Grenzen vom Pi hinaus: Das prueft
// das Spielgeraet selbst, das Pult schickt nur Wuensche.
//
// Ein eigenes Geraet, damit das Kind es nicht bedient (Leitlinie 3: kein
// Bildschirm fuer das Kind). Die Entscheidungen liegen in lib/bedienung und
// sind dort getestet; hier wird gezeichnet und getippt.

#include <Arduino.h>
#include <Preferences.h>

#include <cstdio>
#include <cstring>

#include "anzeige.h"
#include "bedienung.h"
#include "funk.h"

namespace {

Anzeige lcd;
LGFX_Sprite bild(&lcd);  // erst ganz zeichnen, dann zeigen: kein Flackern
ep::Bedienung bedienung;

constexpr int BREITE = 320;
constexpr int HOEHE = 240;
constexpr uint8_t HELL = 140;     // von 255; nachts blendet mehr
constexpr uint8_t GEDIMMT = 10;
constexpr uint32_t DIMMEN_NACH_MS = 30000;
constexpr int PIN_BOOT = 0;       // beim Start gedrueckt: Touch neu kalibrieren

uint32_t HINTERGRUND, FLAECHE, RAND, TEXT, LEISE, AKZENT, GUT, SCHLECHT;

struct Feld {
    int16_t x, y, w, h;
    ep::Taste taste;
};

const Feld FELDER[] = {
    {6, 58, 100, 36, ep::Taste::spiel_alle},
    {110, 58, 100, 36, ep::Taste::spiel_licht},
    {214, 58, 100, 36, ep::Taste::spiel_stimmen},
    {6, 102, 104, 36, ep::Taste::ton},
    {116, 102, 44, 36, ep::Taste::leiser},
    {270, 102, 44, 36, ep::Taste::lauter},
    {6, 146, 104, 36, ep::Taste::licht},
    {116, 146, 44, 36, ep::Taste::dunkler},
    {270, 146, 44, 36, ep::Taste::heller},
    {6, 192, 150, 42, ep::Taste::ruhe},
};

bool funk_an = false;
bool war_verbunden = false;
bool beruehrt = false;
bool gedimmt = false;
uint32_t letzte_beruehrung = 0;
bool neu_zeichnen = true;
uint8_t gezeichneter_kanal = 0;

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

void zeichne(uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    const pf::Zustand& z = bedienung.anzeige();
    const pf::Vorgaben& v = z.vorgaben;
    bild.fillScreen(HINTERGRUND);
    bild.setFont(&fonts::efontJA_16);

    // Kopf: Verbindung zum Spielgeraet, WLAN und Pi.
    bild.setTextDatum(lgfx::middle_left);
    if (!funk_an) {
        bild.fillCircle(14, 16, 6, SCHLECHT);
        bild.setTextColor(TEXT);
        bild.drawString("Kein Schlüssel, siehe README", 28, 17);
    } else if (verbunden) {
        bild.fillCircle(14, 16, 6, GUT);
        bild.setTextColor(TEXT);
        bild.drawString("Spielgerät verbunden", 28, 17);
        bild.setTextDatum(lgfx::middle_right);
        bild.setTextColor(z.wlan ? GUT : SCHLECHT);
        bild.drawString("WLAN", 262, 17);
        bild.setTextColor(z.pi ? GUT : SCHLECHT);
        bild.drawString("Pi", 312, 17);
    } else {
        bild.drawCircle(14, 16, 6, LEISE);
        bild.setTextColor(LEISE);
        char t[48];
        std::snprintf(t, sizeof(t), "Suche Spielgerät … Kanal %u", funk::kanal());
        bild.drawString(t, 28, 17);
    }

    // Eine Zeile Einzelheiten. Ohne Verbindung: was mit dem Getippten passiert.
    bild.setTextDatum(lgfx::middle_left);
    bild.setTextColor(LEISE);
    if (verbunden && !bedienung.synchron()) {
        bild.setTextColor(AKZENT);
        bild.drawString("Übertrage Einstellungen …", 8, 42);
    } else if (verbunden) {
        char t[80];
        if (z.stand[0] != '\0')
            std::snprintf(t, sizeof(t), "Stand %.8s · %u warten · Start %u", z.stand, z.puffer,
                          static_cast<unsigned>(z.start));
        else
            std::snprintf(t, sizeof(t), "Noch kein Stand vom Pi · %u warten", z.puffer);
        bild.drawString(t, 8, 42);
    } else if (funk_an) {
        bild.drawString("Einstellungen gehen beim nächsten Kontakt raus", 8, 42);
    }

    // Einstellen geht auch ohne Verbindung; das Pult merkt es sich.
    bool bedienbar = funk_an;

    // Spielwahl
    knopf(FELDER[0], "Alle", bedienbar, bedienbar && v.spiel == pf::SPIEL_ALLE);
    knopf(FELDER[1], "Licht+Klang", bedienbar && bedienung.spiel_waehlbar(pf::SPIEL_LICHT_UND_KLANG),
          bedienbar && v.spiel == pf::SPIEL_LICHT_UND_KLANG);
    knopf(FELDER[2], "Stimmen", bedienbar && bedienung.spiel_waehlbar(pf::SPIEL_STIMMEN),
          bedienbar && v.spiel == pf::SPIEL_STIMMEN);

    // Ton
    knopf(FELDER[3], v.stumm ? "Stumm" : "Ton an", bedienbar, bedienbar && !v.stumm);
    knopf(FELDER[4], "−", bedienbar, false);
    balken(166, 102, 98, 36, v.lautstaerke, bedienbar && !v.stumm);
    knopf(FELDER[5], "+", bedienbar, false);

    // Licht
    knopf(FELDER[6], v.licht_aus ? "Licht aus" : "Licht an", bedienbar, bedienbar && !v.licht_aus);
    knopf(FELDER[7], "−", bedienbar, false);
    balken(166, 146, 98, 36, v.helligkeit, bedienbar && !v.licht_aus);
    knopf(FELDER[8], "+", bedienbar, false);

    // Ruhe und Grenzen
    knopf(FELDER[9], "Jetzt Ruhe", verbunden, false);
    if (verbunden) {
        bild.setTextDatum(lgfx::top_left);
        bild.setTextColor(z.ruht ? AKZENT : TEXT);
        bild.drawString(z.ruht ? "Gerät in Ruhe" : "Gerät wach", 166, 194);
        char t[40];
        std::snprintf(t, sizeof(t), "Grenze %u %% / %u %%", z.lautstaerke_max, z.helligkeit_max);
        bild.setTextColor(LEISE);
        bild.drawString(t, 166, 214);
    }
    bild.pushSprite(0, 0);
}

const Feld* feld_bei(int x, int y) {
    for (const auto& f : FELDER)
        if (x >= f.x && x < f.x + f.w && y >= f.y && y < f.y + f.h) return &f;
    return nullptr;
}

// Der Wunsch des Pults ueberdauert einen Neustart des Pults.
void soll_speichern(const pf::Vorgaben& v) {
    Preferences p;
    p.begin("elternpult", false);
    p.putBytes("soll", &v, sizeof(v));
    p.end();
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

    lgfx::touch_point_t tp;
    bool jetzt_beruehrt = lcd.getTouch(&tp) > 0;
    if (jetzt_beruehrt && !beruehrt) {
        letzte_beruehrung = jetzt;
        if (gedimmt) {
            // Die erste Beruehrung weckt nur das Display, sie schaltet nichts.
            gedimmt = false;
            lcd.setBrightness(HELL);
        } else if (const Feld* f = feld_bei(tp.x, tp.y)) {
            pf::Vorgaben vorher = bedienung.soll();
            pf::Befehl b;
            if (bedienung.tippe(f->taste, jetzt, b)) funk::senden(b);
            if (std::memcmp(&vorher, &bedienung.soll(), sizeof(vorher)) != 0)
                soll_speichern(bedienung.soll());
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
