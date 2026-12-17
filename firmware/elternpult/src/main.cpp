// Elternpult fuer das Spielgeraet "kinderzimmer".
//
// Vier Seiten, gezeichnet im Stil der Box:
//   Start   welches Spiel laeuft, die Box von vorn mit ihren acht Knoepfen
//           und was darauf liegt; unten Ton, Licht, Ruhe
//   Spiel   eines der Spiele waehlen, oder alle
//   Knopf   was dieser Knopf im laufenden Spiel sagt oder spielt
//   Box     Uhrzeit, WLAN, Pi, Stand, letzte Ereignisse
//
// Eine Belegung gilt sofort an der Box und geht von dort an den Pi, der sie
// in seine Einstellungen uebernimmt. Ueber die Grenzen vom Pi kommt das Pult
// nicht hinaus: Das prueft das Spielgeraet selbst. Ein eigenes Geraet, damit
// das Kind es nicht bedient (Leitlinie 3: kein Bildschirm fuer das Kind).
// Die Entscheidungen liegen in lib/bedienung und sind dort getestet; hier
// wird gezeichnet und getippt.

#include <Arduino.h>
#include <Preferences.h>
#include <time.h>

#include <cstdio>
#include <cstring>

#include "anzeige.h"
#include "aufnahmen.h"
#include "bedienung.h"
#include "box.h"
#include "funk.h"
#include "symbole.h"
#include "verlauf.h"

namespace {

Anzeige lcd;
LGFX_Sprite bild(&lcd);  // erst ganz zeichnen, dann zeigen: kein Flackern
ep::Bedienung bedienung;
ep::Verlauf verlauf;
ep::Aufnahmen aufnahmen;
ep::Druck druck;

constexpr int BREITE = 320;
constexpr int HOEHE = 240;
constexpr uint8_t HELL = 140;  // von 255; nachts blendet mehr
constexpr uint8_t GEDIMMT = 10;
constexpr uint32_t DIMMEN_NACH_MS = 30000;
constexpr int PIN_BOOT = 0;  // beim Start gedrueckt: Touch neu kalibrieren
// Deutsche Zeit mit Sommerzeit; das Spielgeraet liefert UTC.
constexpr const char* ZEITZONE = "CET-1CEST,M3.5.0,M10.5.0/3";

const sym::Farben& C = sym::f();

enum class Seite : uint8_t { start, spiel, knopf, box };
Seite seite = Seite::start;
uint8_t knopf_seite = 1;   // auf der Seite Knopf: welcher
uint8_t knopf_spiel = 0;   // und fuer welches Spiel
uint8_t blatt = 0;         // auf der Seite Knopf: erste sichtbare Zeile

constexpr int ZEILEN = 5;  // Aufnahmen je Blatt auf der Seite Knopf
constexpr int ZEILE_Y = 46;
constexpr int ZEILE_H = 38;

struct Feld {
    int16_t x, y, w, h;
};

bool trifft(const Feld& f, int x, int y) {
    return x >= f.x && x < f.x + f.w && y >= f.y && y < f.y + f.h;
}

// Kopfzeile
const Feld SPIEL_PILLE = {6, 4, 220, 32};
const Feld INFO = {278, 2, 40, 36};
const Feld ZURUECK = {0, 0, 52, 40};

// Leiste unten auf der Startseite
constexpr int LEISTE_Y = 194;
const Feld TON = {8, LEISTE_Y, 38, 40};
const Feld LEISER = {46, LEISTE_Y, 26, 40};
const Feld LAUTER = {104, LEISTE_Y, 28, 40};
const Feld LICHT = {138, LEISTE_Y, 34, 40};
const Feld DUNKLER = {172, LEISTE_Y, 26, 40};
const Feld HELLER = {226, LEISTE_Y, 30, 40};
const Feld RUHE = {262, LEISTE_Y, 52, 40};

// Seite Spiel
const Feld ALLE = {8, 44, 304, 38};
const Feld SPIELKARTE[4] = {{8, 88, 148, 70}, {164, 88, 148, 70}, {8, 164, 148, 70}, {164, 164, 148, 70}};
const uint8_t KARTENSPIEL[4] = {pf::SPIEL_LICHT_UND_KLANG, pf::SPIEL_STIMMEN, pf::SPIEL_KUCKUCK,
                                pf::SPIEL_TIERLAUTE};

// Seite Knopf
const Feld PROBE = {236, 2, 44, 40};
const Feld HOCH = {288, ZEILE_Y, 32, 90};
const Feld RUNTER = {288, ZEILE_Y + 100, 32, 90};

bool funk_an = false;
bool war_verbunden = false;
bool beruehrt = false;
bool gedimmt = false;
uint32_t letzte_beruehrung = 0;
bool neu_zeichnen = true;
uint8_t gezeichneter_kanal = 0;
uint8_t gezeichnet_leuchtet = 0;
uint32_t zustand_seit = 0;   // millis() beim letzten Zustand
uint32_t gezeichnet_um = 0;  // fuer die Seite Box: einmal je Sekunde neu

// --- kleine Helfer -------------------------------------------------------------

const char* spieltitel(uint8_t s) {
    switch (s) {
        case pf::SPIEL_LICHT_UND_KLANG:
            return "Licht und Klang";
        case pf::SPIEL_STIMMEN:
            return "Vertraute Stimmen";
        case pf::SPIEL_KUCKUCK:
            return "Kuckuck";
        case pf::SPIEL_TIERLAUTE:
            return "Wer macht was?";
        default:
            return "Alle Spiele";
    }
}

uint32_t spielfarbe(uint8_t s) {
    switch (s) {
        case pf::SPIEL_LICHT_UND_KLANG:
            return C.stern;
        case pf::SPIEL_STIMMEN:
            return C.rosa;
        case pf::SPIEL_KUCKUCK:
            return C.blau;
        case pf::SPIEL_TIERLAUTE:
            return C.minze;
        default:
            return C.karte;
    }
}

uint32_t spielfarbe_hell(uint8_t s) {
    switch (s) {
        case pf::SPIEL_LICHT_UND_KLANG:
            return C.stern_hell;
        case pf::SPIEL_STIMMEN:
            return C.rosa_hell;
        case pf::SPIEL_KUCKUCK:
            return C.blau_hell;
        case pf::SPIEL_TIERLAUTE:
            return C.minze_hell;
        default:
            return C.gitter;
    }
}

bool eingerichtet(const pf::Zustand& z, uint8_t knopf) {
    return knopf >= 1 && knopf <= pf::KNOEPFE && (z.knoepfe & (1u << (knopf - 1))) != 0;
}

bool hat_symbol(const pf::Zustand& z, uint8_t knopf) {
    return knopf >= 1 && knopf <= pf::KNOEPFE && (z.symbole & (1u << (knopf - 1))) != 0;
}

uint8_t belegung(const pf::Zustand& z, uint8_t spiel, uint8_t knopf) {
    if (knopf < 1 || knopf > pf::KNOEPFE) return pf::KEINE;
    return spiel == pf::SPIEL_STIMMEN ? z.stimme[knopf - 1] : z.klang[knopf - 1];
}

// Eintrag der Aufnahmeliste ist eine Stimme? Unbekannt: nach dem Spiel.
bool ist_stimme(uint8_t eintrag, uint8_t spiel) {
    if (eintrag < aufnahmen.anzahl()) return aufnahmen.eintrag(eintrag).stimme;
    return spiel == pf::SPIEL_STIMMEN;
}

void text(const char* t, int x, int y, uint32_t farbe, textdatum_t lage,
          const lgfx::IFont* schrift = &fonts::efontJA_16) {
    bild.setFont(schrift);
    bild.setTextColor(farbe);
    bild.setTextDatum(lage);
    bild.drawString(t, x, y);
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

void senden_wenn(bool ok, const pf::Befehl& b) {
    if (ok) funk::senden(b);
}

// --- Kopfzeilen ----------------------------------------------------------------

// Punkt fuer die Verbindung: gruen verbunden, gelb uebertraegt, grau sucht.
void verbindungspunkt(int x, int y, uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    uint32_t farbe = !funk_an ? C.schlecht
                     : !verbunden ? C.leise
                     : !bedienung.synchron() ? C.stern
                                             : C.gut;
    bild.fillSmoothCircle(x, y, 5, farbe);
}

void kopf_zurueck(const char* titel, uint32_t jetzt) {
    sym::zurueck(bild, 22, 20, 14, C.text);
    text(titel, 44, 21, C.text, lgfx::middle_left, &fonts::efontJA_16_b);
    if (seite != Seite::knopf) verbindungspunkt(302, 20, jetzt);
}

// --- Seite Start -----------------------------------------------------------------

void kappe_mit_belegung(const ep::Knopfplatz& p, const pf::Zustand& z, uint8_t spiel, bool verbunden,
                        uint8_t leuchtet) {
    bool da = verbunden && eingerichtet(z, p.nummer);
    if (leuchtet == p.nummer) {
        bild.fillSmoothCircle(p.x, p.y, ep::KNOPF_RADIUS + 7, C.stern_hell);
        bild.fillArc(p.x, p.y, ep::KNOPF_RADIUS + 4, ep::KNOPF_RADIUS + 7, 0, 360, C.stern);
    }
    sym::kappe(bild, p.x, p.y, ep::KNOPF_RADIUS, p.rosa, !da);
    if (!da || spiel == pf::SPIEL_ALLE) return;
    int r = 10;
    if (spiel == pf::SPIEL_LICHT_UND_KLANG && hat_symbol(z, p.nummer)) {
        sym::schloss(bild, p.x, p.y - 1, r, C.karte);
        return;
    }
    uint8_t e = belegung(z, spiel, p.nummer);
    if (e == pf::KEINE)
        sym::leer(bild, p.x, p.y, r, C.karte);
    else if (ist_stimme(e, spiel))
        sym::stimme(bild, p.x, p.y, r, C.karte);
    else
        sym::note(bild, p.x, p.y, r, C.karte);
}

void box_von_vorn(const pf::Zustand& z, uint8_t spiel, bool verbunden, uint8_t leuchtet) {
    // NFC-Feld oben, Sockel unten, dazwischen das weisse Gehaeuse.
    bild.fillSmoothRoundRect(118, 41, 84, 12, 5, C.rosa);
    bild.fillSmoothRoundRect(24, 156, 272, 34, 14, C.sockel);
    sym::karte(bild, 16, 46, 288, 132, 28, C.karte);
    bild.fillSmoothRoundRect(30, 56, 260, 112, 22, C.gitter);

    // Der Stern in der Mitte; er leuchtet mit, wenn an der Box gedrueckt wird.
    if (leuchtet != 0) bild.fillSmoothCircle(ep::STERN_X, ep::STERN_Y, 27, C.stern_hell);
    sym::stern(bild, ep::STERN_X, ep::STERN_Y, 21, 9, verbunden ? C.stern : C.linie);

    const ep::Knopfplatz* p = ep::plaetze();
    for (int i = 0; i < 8; ++i) kappe_mit_belegung(p[i], z, spiel, verbunden, leuchtet);

    if (!verbunden) {
        sym::karte(bild, 96, 98, 128, 28, 14, C.karte);
        text(funk_an ? "Box suchen …" : "Funk aus", 160, 113, C.leise, lgfx::middle_center);
    }
}

void wert(int x, uint8_t prozent, bool an) {
    char t[8];
    std::snprintf(t, sizeof(t), "%u", prozent);
    text(t, x, LEISTE_Y + 21, an ? C.text : C.leise, lgfx::middle_center, &fonts::efontJA_16_b);
}

void leiste(const pf::Zustand& z, bool verbunden) {
    const pf::Vorgaben& v = z.vorgaben;
    sym::karte(bild, 6, LEISTE_Y, 308, 40, 20, C.karte);
    sym::lautsprecher(bild, 27, LEISTE_Y + 20, 13, v.stumm ? C.leise : C.text, v.stumm);
    text("−", 59, LEISTE_Y + 20, C.leise, lgfx::middle_center, &fonts::efontJA_16_b);
    wert(88, v.lautstaerke, !v.stumm);
    text("+", 118, LEISTE_Y + 20, C.leise, lgfx::middle_center, &fonts::efontJA_16_b);
    bild.drawFastVLine(135, LEISTE_Y + 9, 22, C.linie);
    sym::sonne(bild, 155, LEISTE_Y + 20, 13, v.licht_aus ? C.leise : C.stern, v.licht_aus);
    text("−", 185, LEISTE_Y + 20, C.leise, lgfx::middle_center, &fonts::efontJA_16_b);
    wert(212, v.helligkeit, !v.licht_aus);
    text("+", 241, LEISTE_Y + 20, C.leise, lgfx::middle_center, &fonts::efontJA_16_b);
    bild.drawFastVLine(259, LEISTE_Y + 9, 22, C.linie);
    // Ruhe: der Mond. Gelb, solange die Box ruht.
    bool ruht = verbunden && z.ruht;
    if (ruht) bild.fillSmoothCircle(287, LEISTE_Y + 20, 16, C.stern_hell);
    sym::mond(bild, 287, LEISTE_Y + 20, 14, ruht ? C.stern : (verbunden ? C.text : C.linie),
              ruht ? C.stern_hell : C.karte);
}

void seite_start(uint32_t jetzt) {
    bool verbunden = bedienung.verbunden(jetzt);
    const pf::Zustand& z = bedienung.anzeige();
    uint8_t gewaehlt = z.vorgaben.spiel;

    // Spiel-Pille: was gewaehlt ist. Bei "alle" zeigt sie, was gerade laeuft.
    uint8_t zeigen = gewaehlt != pf::SPIEL_ALLE || !verbunden ? gewaehlt : z.spiel_jetzt;
    sym::karte(bild, SPIEL_PILLE.x, SPIEL_PILLE.y, SPIEL_PILLE.w, SPIEL_PILLE.h, 16, C.karte);
    bild.fillSmoothCircle(SPIEL_PILLE.x + 17, SPIEL_PILLE.y + 16, 12, spielfarbe_hell(zeigen));
    sym::spiel(bild, zeigen, SPIEL_PILLE.x + 17, SPIEL_PILLE.y + 16, 8,
               zeigen == pf::SPIEL_ALLE ? C.text : spielfarbe(zeigen));
    text(spieltitel(zeigen), SPIEL_PILLE.x + 36, SPIEL_PILLE.y + 17, C.text, lgfx::middle_left,
         &fonts::efontJA_16_b);
    if (gewaehlt == pf::SPIEL_ALLE && verbunden && zeigen != pf::SPIEL_ALLE)
        sym::spiel(bild, pf::SPIEL_ALLE, SPIEL_PILLE.x + SPIEL_PILLE.w - 16, SPIEL_PILLE.y + 16, 7, 0);
    else
        sym::pfeil(bild, SPIEL_PILLE.x + SPIEL_PILLE.w - 16, SPIEL_PILLE.y + 16, 7, C.leise, false);

    verbindungspunkt(256, 20, jetzt);
    sym::karte(bild, 278, 4, 34, 32, 16, C.karte);
    sym::info(bild, 295, 21, 13, C.leise);

    uint8_t spiel = ep::knopfspiel(gewaehlt, z.spiele_aktiv);
    uint8_t leuchtet = druck.leuchtet(jetzt);
    box_von_vorn(z, spiel, verbunden, leuchtet);
    leiste(z, verbunden);
}

// --- Seite Spiel ---------------------------------------------------------------

void seite_spiel(uint32_t jetzt) {
    const pf::Zustand& z = bedienung.anzeige();
    kopf_zurueck("Spiel wählen", jetzt);
    uint8_t gewaehlt = z.vorgaben.spiel;

    bool alle = gewaehlt == pf::SPIEL_ALLE;
    sym::karte(bild, ALLE.x, ALLE.y, ALLE.w, ALLE.h, 19, alle ? C.stern_hell : C.karte);
    sym::spiel(bild, pf::SPIEL_ALLE, ALLE.x + 24, ALLE.y + 19, 10, 0);
    text("Alle Spiele", ALLE.x + 46, ALLE.y + 20, C.text, lgfx::middle_left, &fonts::efontJA_16_b);
    if (alle) sym::haken(bild, ALLE.x + ALLE.w - 24, ALLE.y + 19, 11, C.text);

    for (int i = 0; i < 4; ++i) {
        const Feld& k = SPIELKARTE[i];
        uint8_t s = KARTENSPIEL[i];
        bool waehlbar = bedienung.spiel_waehlbar(s);
        bool an = gewaehlt == s;
        sym::karte(bild, k.x, k.y, k.w, k.h, 18, an ? C.rosa_ring : C.karte);
        if (an) bild.fillSmoothRoundRect(k.x + 3, k.y + 3, k.w - 6, k.h - 6, 15, C.karte);
        int cx = k.x + k.w / 2, cy = k.y + 26;
        bild.fillSmoothCircle(cx, cy, 18, waehlbar ? spielfarbe_hell(s) : C.gitter);
        sym::spiel(bild, s, cx, cy, 11, waehlbar ? spielfarbe(s) : C.linie);
        text(spieltitel(s), cx, k.y + 56, waehlbar ? C.text : C.linie, lgfx::middle_center);
        if (an) sym::haken(bild, k.x + k.w - 18, k.y + 16, 8, C.rosa_ring);
    }
}

// --- Seite Knopf ---------------------------------------------------------------

void seite_knopf(uint32_t jetzt) {
    const pf::Zustand& z = bedienung.anzeige();
    bool verbunden = bedienung.verbunden(jetzt);
    const ep::Knopfplatz& p = ep::platz(knopf_seite);

    // Kopf: zurueck, die Kappe dieses Knopfs, das Spiel, Probe an der Box.
    sym::zurueck(bild, 22, 20, 14, C.text);
    bool leuchtet = druck.leuchtet(jetzt) == knopf_seite;
    if (leuchtet) bild.fillSmoothCircle(62, 21, 20, C.stern_hell);
    sym::kappe(bild, 62, 20, 15, p.rosa, false);
    char nr[4];
    std::snprintf(nr, sizeof(nr), "%u", knopf_seite);
    text(nr, 62, 21, C.karte, lgfx::middle_center, &fonts::efontJA_16_b);
    bild.fillSmoothCircle(98, 21, 13, spielfarbe_hell(knopf_spiel));
    sym::spiel(bild, knopf_spiel, 98, 21, 8, spielfarbe(knopf_spiel));
    text(knopf_spiel == pf::SPIEL_STIMMEN ? "Stimme" : "Klang", 118, 21, C.text, lgfx::middle_left,
         &fonts::efontJA_16_b);

    sym::karte(bild, PROBE.x + 2, PROBE.y + 4, 40, 32, 16, verbunden ? C.stern : C.gitter);
    sym::abspielen(bild, PROBE.x + 23, PROBE.y + 20, 11, verbunden ? C.text : C.leise);
    verbindungspunkt(302, 20, jetzt);

    if (knopf_spiel == pf::SPIEL_LICHT_UND_KLANG && hat_symbol(z, knopf_seite)) {
        // Ein Plaettchen auf dem Knopf bestimmt den Klang; dafuer wird es umgesteckt.
        bild.fillSmoothCircle(160, 110, 30, C.gitter);
        sym::schloss(bild, 160, 106, 22, C.leise);
        text("Ein Symbol bestimmt den Klang", 160, 162, C.text, lgfx::middle_center);
        text("Bei Stimmen ist er frei", 160, 186, C.leise, lgfx::middle_center);
        return;
    }
    if (!verbunden) {
        text("Box nicht in Reichweite", 160, 130, C.leise, lgfx::middle_center);
        return;
    }

    // Zeilen: "nur Licht", dann die Aufnahmen, die passende Art zuerst.
    static uint8_t reihe[ep::Aufnahmen::MAX];
    size_t n = aufnahmen.reihenfolge(knopf_spiel == pf::SPIEL_STIMMEN, reihe, sizeof(reihe));
    size_t gesamt = n + 1;
    if (blatt >= gesamt) blatt = 0;
    uint8_t jetzt_drauf = belegung(z, knopf_spiel, knopf_seite);
    bool laedt = !aufnahmen.vollstaendig(z.liste_kennung);

    for (int i = 0; i < ZEILEN; ++i) {
        size_t zeile = blatt + i;
        int y = ZEILE_Y + i * ZEILE_H;
        if (zeile >= gesamt) {
            if (laedt && zeile == gesamt) text("…", 40, y + ZEILE_H / 2, C.leise, lgfx::middle_left);
            break;
        }
        uint8_t eintrag = zeile == 0 ? pf::KEINE : reihe[zeile - 1];
        bool drauf = eintrag == jetzt_drauf;
        bool stimme = eintrag != pf::KEINE && aufnahmen.eintrag(eintrag).stimme;
        if (drauf) bild.fillSmoothRoundRect(6, y + 2, 278, ZEILE_H - 4, 17, C.rosa_hell);
        int ix = 26, iy = y + ZEILE_H / 2;
        uint32_t rund = eintrag == pf::KEINE ? C.stern_hell : (stimme ? C.rosa_hell : C.blau_hell);
        bild.fillSmoothCircle(ix, iy, 13, drauf ? C.rosa_ring : rund);
        uint32_t zeichen = drauf ? C.karte : (eintrag == pf::KEINE ? C.stern : (stimme ? C.rosa_ring : C.blau_ring));
        if (drauf)
            sym::haken(bild, ix, iy, 9, zeichen);
        else if (eintrag == pf::KEINE)
            sym::stern(bild, ix, iy, 8, 4, zeichen);
        else if (stimme)
            sym::stimme(bild, ix, iy, 8, zeichen);
        else
            sym::note(bild, ix, iy, 8, zeichen);
        const char* titel = eintrag == pf::KEINE ? "Nur Licht" : aufnahmen.eintrag(eintrag).titel;
        text(titel, 48, iy + 1, C.text, lgfx::middle_left);
        if (eintrag != pf::KEINE) {
            bild.drawCircle(262, iy, 12, C.linie);
            sym::abspielen(bild, 263, iy, 9, C.leise);
        }
        if (i < ZEILEN - 1 && zeile + 1 < gesamt && !drauf)
            bild.drawFastHLine(48, y + ZEILE_H - 1, 228, C.linie);
    }

    // Blaettern, nur wenn es mehr gibt.
    if (blatt > 0) sym::pfeil(bild, 304, ZEILE_Y + 24, 10, C.text, true);
    if (blatt + ZEILEN < gesamt) sym::pfeil(bild, 304, ZEILE_Y + 166, 10, C.text, false);
}

// --- Seite Box -----------------------------------------------------------------

void zeile_box(int nr, const char* name, const char* wert, uint32_t farbe) {
    int y = 52 + nr * 19;
    text(name, 16, y, C.leise, lgfx::middle_left);
    text(wert, 92, y, farbe, lgfx::middle_left);
}

void seite_box(uint32_t jetzt) {
    kopf_zurueck("Box", jetzt);
    bool verbunden = bedienung.verbunden(jetzt);
    const pf::Zustand& z = bedienung.anzeige();
    sym::karte(bild, 6, 40, 308, 196, 16, C.karte);
    char t[64];
    if (!verbunden) {
        zeile_box(0, "Box", funk_an ? "nicht in Reichweite" : "Funk aus (Schlüssel fehlt)", C.schlecht);
    } else {
        hhmm(uhrzeit_jetzt(z, jetzt), t, sizeof(t));
        zeile_box(0, "Uhrzeit", z.uhrzeit != 0 ? t : "noch unbekannt", C.text);

        if (z.wlan)
            std::snprintf(t, sizeof(t), "verbunden, %d dBm", z.rssi);
        else
            std::snprintf(t, sizeof(t), "keine Verbindung");
        zeile_box(1, "WLAN", t, z.wlan ? C.text : C.schlecht);

        if (z.sek_seit_pi == 0xFFFFFFFF)
            std::snprintf(t, sizeof(t), "noch nie erreicht");
        else if (z.pi)
            std::snprintf(t, sizeof(t), "erreicht vor %u s", static_cast<unsigned>(z.sek_seit_pi));
        else
            std::snprintf(t, sizeof(t), "weg seit %u min", static_cast<unsigned>(z.sek_seit_pi / 60));
        zeile_box(2, "Pi", t, z.pi ? C.text : C.schlecht);

        if (z.stand[0] != '\0')
            std::snprintf(t, sizeof(t), "%.8s · %u warten", z.stand, z.puffer);
        else
            std::snprintf(t, sizeof(t), "noch keiner · %u warten", z.puffer);
        zeile_box(3, "Stand", t, C.text);

        unsigned stunden = z.laufzeit_s / 3600, minuten = (z.laufzeit_s / 60) % 60;
        std::snprintf(t, sizeof(t), "%u h %u min · %s", stunden, minuten, z.firmware);
        zeile_box(4, "Läuft", t, C.text);

        std::snprintf(t, sizeof(t), "%u Aufnahmen%s", z.liste_anzahl, z.ruht ? " · ruht" : "");
        zeile_box(5, "Spiel", t, C.text);
    }

    // Letzte Ereignisse, das neueste oben.
    bild.drawFastHLine(16, 52 + 6 * 19 - 6, 288, C.linie);
    for (size_t i = 0; i < verlauf.anzahl() && i < 4; ++i) {
        const ep::Eintrag& e = verlauf.eintrag(i);
        char zeit[8];
        hhmm(e.uhrzeit, zeit, sizeof(zeit));
        char was[48];
        if (e.art == pf::EREIGNIS_KNOPF || e.art == pf::EREIGNIS_BELEGUNG)
            std::snprintf(was, sizeof(was), "%s %u", pf::ereignis_name(e.art), e.knopf);
        else if (e.text[0] != '\0')
            std::snprintf(was, sizeof(was), "%s %s", pf::ereignis_name(e.art), e.text);
        else
            std::snprintf(was, sizeof(was), "%s", pf::ereignis_name(e.art));
        zeile_box(6 + static_cast<int>(i), zeit, was, i == 0 ? C.text : C.leise);
    }
}

void zeichne(uint32_t jetzt) {
    bild.fillScreen(C.grund);
    switch (seite) {
        case Seite::start:
            seite_start(jetzt);
            break;
        case Seite::spiel:
            seite_spiel(jetzt);
            break;
        case Seite::knopf:
            seite_knopf(jetzt);
            break;
        case Seite::box:
            seite_box(jetzt);
            break;
    }
    bild.pushSprite(0, 0);
    gezeichnet_um = jetzt;
}

// --- Tippen --------------------------------------------------------------------

void soll_merken(const pf::Vorgaben& vorher) {
    if (std::memcmp(&vorher, &bedienung.soll(), sizeof(vorher)) == 0) return;
    // Der Wunsch ueberdauert einen Neustart des Pults.
    Preferences p;
    p.begin("elternpult", false);
    p.putBytes("soll", &bedienung.soll(), sizeof(pf::Vorgaben));
    p.end();
}

void taste(ep::Taste t, uint32_t jetzt) {
    pf::Vorgaben vorher = bedienung.soll();
    pf::Befehl b;
    senden_wenn(bedienung.tippe(t, jetzt, b), b);
    soll_merken(vorher);
}

void knopf_oeffnen(uint8_t knopf, uint8_t spiel) {
    knopf_seite = knopf;
    knopf_spiel = spiel;
    blatt = 0;
    seite = Seite::knopf;
}

bool tippe_start(int x, int y, uint32_t jetzt) {
    if (trifft(SPIEL_PILLE, x, y)) {
        seite = Seite::spiel;
        return true;
    }
    if (trifft(INFO, x, y)) {
        seite = Seite::box;
        return true;
    }
    const Feld* felder[] = {&TON, &LEISER, &LAUTER, &LICHT, &DUNKLER, &HELLER, &RUHE};
    const ep::Taste tasten[] = {ep::Taste::ton,     ep::Taste::leiser, ep::Taste::lauter,
                                ep::Taste::licht,   ep::Taste::dunkler, ep::Taste::heller,
                                ep::Taste::ruhe};
    for (int i = 0; i < 7; ++i) {
        if (!trifft(*felder[i], x, y)) continue;
        taste(tasten[i], jetzt);
        return true;
    }
    uint8_t k = ep::knopf_bei(x, y);
    if (k == 0 || !bedienung.verbunden(jetzt)) return false;
    const pf::Zustand& z = bedienung.anzeige();
    uint8_t spiel = ep::knopfspiel(z.vorgaben.spiel, z.spiele_aktiv);
    if (spiel == pf::SPIEL_ALLE || !eingerichtet(z, k)) return false;
    knopf_oeffnen(k, spiel);
    return true;
}

bool tippe_spiel(int x, int y, uint32_t jetzt) {
    if (trifft(ZURUECK, x, y)) {
        seite = Seite::start;
        return true;
    }
    if (trifft(ALLE, x, y)) {
        taste(ep::Taste::spiel_alle, jetzt);
        seite = Seite::start;
        return true;
    }
    const ep::Taste tasten[] = {ep::Taste::spiel_licht, ep::Taste::spiel_stimmen,
                                ep::Taste::spiel_kuckuck, ep::Taste::spiel_tierlaute};
    for (int i = 0; i < 4; ++i) {
        if (!trifft(SPIELKARTE[i], x, y)) continue;
        if (!bedienung.spiel_waehlbar(KARTENSPIEL[i])) return false;
        taste(tasten[i], jetzt);
        seite = Seite::start;
        return true;
    }
    return false;
}

bool tippe_knopf(int x, int y, uint32_t jetzt) {
    if (trifft(ZURUECK, x, y)) {
        seite = Seite::start;
        return true;
    }
    pf::Befehl b;
    if (trifft(PROBE, x, y)) {
        senden_wenn(bedienung.probe(knopf_spiel, knopf_seite, jetzt, b), b);
        return false;
    }
    const pf::Zustand& z = bedienung.anzeige();
    if (knopf_spiel == pf::SPIEL_LICHT_UND_KLANG && hat_symbol(z, knopf_seite)) return false;

    static uint8_t reihe[ep::Aufnahmen::MAX];
    size_t n = aufnahmen.reihenfolge(knopf_spiel == pf::SPIEL_STIMMEN, reihe, sizeof(reihe));
    size_t gesamt = n + 1;
    if (trifft(HOCH, x, y) && blatt > 0) {
        blatt = blatt >= ZEILEN ? blatt - ZEILEN : 0;
        return true;
    }
    if (trifft(RUNTER, x, y) && blatt + ZEILEN < gesamt) {
        blatt += ZEILEN;
        return true;
    }
    if (x >= 286 || y < ZEILE_Y) return false;
    size_t zeile = blatt + (y - ZEILE_Y) / ZEILE_H;
    if (zeile >= gesamt) return false;
    uint8_t eintrag = zeile == 0 ? pf::KEINE : reihe[zeile - 1];
    if (x >= 240 && eintrag != pf::KEINE) {
        // Rechts das kleine Abspielen: nur anhoeren, nichts belegen.
        senden_wenn(bedienung.vorspielen(eintrag, jetzt, b), b);
        return false;
    }
    // Belegen; die Box spielt es gleich zur Probe.
    senden_wenn(bedienung.belegen(knopf_spiel, knopf_seite, eintrag, jetzt, b), b);
    return true;
}

bool tippe(int x, int y, uint32_t jetzt) {
    switch (seite) {
        case Seite::start:
            return tippe_start(x, y, jetzt);
        case Seite::spiel:
            return tippe_spiel(x, y, jetzt);
        case Seite::knopf:
            return tippe_knopf(x, y, jetzt);
        case Seite::box:
            if (trifft(ZURUECK, x, y)) {
                seite = Seite::start;
                return true;
            }
            return false;
    }
    return false;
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
        lcd.fillScreen(C.grund);
        lcd.setFont(&fonts::efontJA_16);
        lcd.setTextColor(C.text);
        lcd.setTextDatum(lgfx::middle_center);
        lcd.drawString("Touch einrichten:", BREITE / 2, HOEHE / 2 - 12);
        lcd.drawString("die Ecken der Reihe nach antippen", BREITE / 2, HOEHE / 2 + 12);
        delay(1500);
        lcd.calibrateTouch(werte, C.rosa_ring, C.grund, 20);
        p.putBytes("touch", werte, sizeof(werte));
    }
    p.end();
    lcd.setTouchCalibrate(werte);
}

// Nachrichten vom Spielgeraet: Zustand oder eine Seite der Aufnahmeliste.
void empfangen(uint32_t jetzt) {
    pf::Nachricht m;
    while (funk::naechste(m)) {
        if (m.typ == pf::Typ::liste) {
            aufnahmen.aufnehmen(m.liste);
            if (seite == Seite::knopf || seite == Seite::start) neu_zeichnen = true;
            continue;
        }
        const pf::Zustand& z = m.zustand;
        bedienung.zustand(z, jetzt);
        verlauf.aufnehmen(z);
        druck.aufnehmen(z, jetzt);
        zustand_seit = jetzt;
        neu_zeichnen = true;
        // Auf der Seite Knopf: Ein Druck an der Box waehlt diesen Knopf.
        uint8_t k = druck.leuchtet(jetzt);
        if (seite == Seite::knopf && k != 0 && k != knopf_seite && eingerichtet(z, k)) {
            knopf_seite = k;
            blatt = 0;
        }
    }
}

// Fehlt etwas von der Aufnahmeliste, die naechste Seite erbitten.
void liste_holen(uint32_t jetzt) {
    if (!bedienung.verbunden(jetzt)) return;
    const pf::Zustand& z = bedienung.anzeige();
    uint8_t ab;
    if (!aufnahmen.anfrage(z.liste_kennung, z.liste_anzahl, jetzt, ab)) return;
    pf::Befehl b;
    senden_wenn(bedienung.liste(ab, jetzt, b), b);
}

}  // namespace

void setup() {
    Serial.begin(115200);
    setenv("TZ", ZEITZONE, 1);
    tzset();
    lcd.init();
    lcd.setRotation(1);  // quer
    lcd.setBrightness(HELL);
    touch_kalibrieren();

    bild.setColorDepth(16);
    if (!bild.createSprite(BREITE, HOEHE)) {
        // Zu wenig Speicher fuer 16 Bit: 8 Bit reichen zur Not.
        bild.setColorDepth(8);
        bild.createSprite(BREITE, HOEHE);
    }
    sym::farben_setzen(bild);
    soll_laden();
    funk_an = funk::beginnen();
    letzte_beruehrung = millis();
    Serial.println("[elternpult] bereit");
}

void loop() {
    uint32_t jetzt = millis();
    bool verbunden = bedienung.verbunden(jetzt);
    funk::schritt(jetzt, verbunden);
    empfangen(jetzt);
    liste_holen(jetzt);

    if (verbunden != war_verbunden) {
        war_verbunden = verbunden;
        neu_zeichnen = true;
    }
    if (!verbunden && funk::kanal() != gezeichneter_kanal) {
        gezeichneter_kanal = funk::kanal();
        if (seite == Seite::box) neu_zeichnen = true;
    }
    // Ein Druck an der Box leuchtet kurz; danach wieder ohne.
    uint8_t leuchtet = druck.leuchtet(jetzt);
    if (leuchtet != gezeichnet_leuchtet) {
        gezeichnet_leuchtet = leuchtet;
        neu_zeichnen = true;
    }
    // Die Seite Box zeigt Uhrzeit und Alter: einmal je Sekunde neu.
    if (seite == Seite::box && jetzt - gezeichnet_um >= 1000) neu_zeichnen = true;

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
