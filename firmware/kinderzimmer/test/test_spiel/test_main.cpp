// Spiele der Phase 1, Ruhe, Abgleich-Fenster, Entprellen, Figur auf dem Leser.
#include <unity.h>

#include <cstdlib>
#include <string>

#include "entpreller.h"
#include "praesenz.h"
#include "spielgeraet.h"
#include "stand.h"

using namespace kz;

void setUp() {}
void tearDown() {}

static const char* MANIFEST = R"({
  "format": 1, "stand": "s-eins",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "stimmen"],
    "knoepfe": [
      {"nummer": 1, "farbe": "#FFB000", "klang": "k1"},
      {"nummer": 2, "farbe": "#3366FF", "klang": null}
    ]
  },
  "figuren": [
    {"uid": "04A1B2C3D4E5F6", "name": "Oma", "art": "familie", "farbe": null,
     "form": null, "menge": null, "stimme": "oma-stimme", "klang": "oma-klang"},
    {"uid": "DEADBEEF", "name": "Ente", "art": "tier", "farbe": null,
     "form": null, "menge": null, "stimme": null, "klang": "quak"}
  ],
  "dateien": []
})";

static Stand stand(const char* json = MANIFEST) {
    Stand s;
    TEST_ASSERT_EQUAL(LeseErgebnis::ok, stand_lesen(json, s));
    return s;
}

static std::string ohne(const char* spiel) {
    std::string json = MANIFEST;
    std::string eintrag = std::string("\"") + spiel + "\"";
    size_t pos = json.find(eintrag, json.find("spiele_aktiv"));
    json.erase(pos, eintrag.size());
    // Das uebrig gebliebene Komma stoert ArduinoJson nicht, aber sauber ist sauber.
    size_t komma = json.find("[, ");
    if (komma != std::string::npos) json.erase(komma + 1, 2);
    komma = json.find(", ]");
    if (komma != std::string::npos) json.erase(komma, 2);
    return json;
}

static bool hat(const Ausgabe& a, Art art) {
    for (const auto& m : a.meldungen)
        if (m.art == art) return true;
    return false;
}

static const uint32_t MINUTE = 60000;

// Die Hauptschleife taktet alle paar Millisekunden. Lange Luecken laesst
// das Geraet nicht zu Spruengen werden, deshalb takten die Tests auch.
static Ausgabe laufe(Spielgeraet& g, uint32_t von, uint32_t bis) {
    Ausgabe alle;
    for (uint32_t t = von; t <= bis; t += 10) {
        Ausgabe a = g.tick(t);
        alle.meldungen.insert(alle.meldungen.end(), a.meldungen.begin(), a.meldungen.end());
        alle.ton_stoppen = alle.ton_stoppen || a.ton_stoppen;
    }
    return alle;
}

// --- Start -------------------------------------------------------------------

void test_start_meldet_start_und_das_startspiel() {
    Spielgeraet g(stand());
    Ausgabe a = g.start(100);
    TEST_ASSERT_EQUAL(2, a.meldungen.size());
    TEST_ASSERT_EQUAL(Art::start, a.meldungen[0].art);
    TEST_ASSERT_EQUAL(Art::spiel, a.meldungen[1].art);
    TEST_ASSERT_EQUAL_STRING("licht-und-klang", a.meldungen[1].spiel.c_str());
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_das_geraet_ruft_nie_von_sich_aus() {
    Spielgeraet g(stand());
    g.start(0);
    for (uint32_t t = 0; t < 60 * MINUTE; t += 997) {
        Ausgabe a = g.tick(t);
        TEST_ASSERT_FALSE(a.ton_starten);
    }
    for (uint8_t i = 0; i < Spielgeraet::LEDS; ++i) TEST_ASSERT_EQUAL_UINT8(0, g.led(i).r);
}

// --- Licht und Klang ---------------------------------------------------------

void test_knopf_spielt_seinen_klang_und_meldet_sich() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_TRUE(hat(a, Art::knopf));
    TEST_ASSERT_EQUAL_UINT8(1, a.meldungen.back().knopf);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("k1", a.ton[0].c_str());
}

void test_licht_kommt_sofort() {
    // Kein Warten: schon eine Millisekunde spaeter ist es heller als aus.
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    g.tick(1001);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
}

void test_licht_hat_die_knopffarbe_und_haelt_die_helligkeitsgrenze() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    Farbe soll = gedimmt({0xFF, 0xB0, 0x00}, 40, 255);
    TEST_ASSERT_EQUAL_UINT8(soll.r, g.led(0).r);
    TEST_ASSERT_EQUAL_UINT8(soll.g, g.led(0).g);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).b);
    TEST_ASSERT_LESS_OR_EQUAL_UINT8(102, g.led(0).r);
}

void test_knopf_ohne_klang_leuchtet_nur() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.knopf(2, 1000);
    TEST_ASSERT_FALSE(a.ton_starten);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(1).b);
}

void test_unbekannter_knopf_wird_nur_protokolliert() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.knopf(5, 1000);
    TEST_ASSERT_TRUE(hat(a, Art::knopf));
    TEST_ASSERT_FALSE(a.ton_starten);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(4).r);
}

void test_abgeschaltetes_spiel_reagiert_nicht() {
    // Beide Knopfspiele aus: Licht und Klang, und Vertraute Stimmen, das
    // ebenfalls Knoepfe kennt. Uebrig bleibt nur das Protokoll.
    std::string json = MANIFEST;
    json.replace(json.find("[\"licht-und-klang\", \"stimmen\"]"),
                 std::string("[\"licht-und-klang\", \"stimmen\"]").size(), "[\"kuckuck\"]");
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_TRUE(hat(a, Art::knopf));
    TEST_ASSERT_FALSE(a.ton_starten);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
}

void test_licht_bleibt_solange_der_klang_laeuft_und_blendet_dann_aus() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.knopf(1, 1000);
    laufe(g, 1000, 20000);  // Klang laeuft noch
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
    g.wiedergabe_ende(a.ton_nr, 20000);
    laufe(g, 20010, 20000 + Spielgeraet::NACHLEUCHTEN_MS - 10);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
    laufe(g, 20000 + Spielgeraet::NACHLEUCHTEN_MS,
          20000 + Spielgeraet::NACHLEUCHTEN_MS + Spielgeraet::AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
}

void test_ohne_klang_leuchtet_es_nach_und_geht_aus() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(2, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::NACHLEUCHTEN_MS + Spielgeraet::AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(1).b);
}

void test_neuer_knopf_unterbricht_und_der_alte_blendet_aus() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe erst = g.knopf(1, 1000);
    laufe(g, 1000, 1290);
    Ausgabe dann = g.knopf(2, 1300);
    TEST_ASSERT_TRUE(dann.ton_stoppen);
    TEST_ASSERT_NOT_EQUAL(erst.ton_nr, dann.ton_nr);
    // Das verspaetete Ende des ersten Klangs gilt nicht mehr.
    g.wiedergabe_ende(erst.ton_nr, 1400);
    TEST_ASSERT_FALSE(g.spielt());  // Knopf 2 hat keinen Klang
    laufe(g, 1300, 1300 + Spielgeraet::AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(1).b);
}

void test_verspaetetes_ende_eines_alten_klangs_wird_uebergangen() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe erst = g.knopf(1, 1000);
    Ausgabe zweit = g.knopf(1, 1100);
    g.wiedergabe_ende(erst.ton_nr, 1200);
    TEST_ASSERT_TRUE(g.spielt());
    g.wiedergabe_ende(zweit.ton_nr, 1300);
    TEST_ASSERT_FALSE(g.spielt());
}

void test_gleicher_knopf_nochmal_wird_nicht_dunkel() {
    // Ein Baby drueckt oft mehrmals: Das Licht bleibt an, es flackert nicht.
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    uint8_t hell = g.led(0).r;
    g.knopf(1, 1200);
    g.tick(1210);
    TEST_ASSERT_EQUAL_UINT8(hell, g.led(0).r);
}

void test_licht_aendert_sich_nie_sprunghaft() {
    // Wildes Druecken: Zwischen zwei Takten von 10 ms aendert sich kein
    // Kanal mehr, als die kuerzeste Blende erlaubt. Das ist "nie blinken".
    Spielgeraet g(stand());
    g.start(0);
    std::srand(7);
    Farbe vorher[Spielgeraet::LEDS] = {};
    const int GRENZE = 2 * 255 * 10 / Spielgeraet::AN_MS + 2;
    for (uint32_t t = 10; t < 30000; t += 10) {
        if (std::rand() % 15 == 0) g.knopf(1 + std::rand() % 2, t);
        g.tick(t);
        for (uint8_t i = 0; i < 2; ++i) {
            Farbe f = g.led(i);
            TEST_ASSERT_LESS_OR_EQUAL_INT(GRENZE, std::abs(f.r - vorher[i].r));
            TEST_ASSERT_LESS_OR_EQUAL_INT(GRENZE, std::abs(f.g - vorher[i].g));
            TEST_ASSERT_LESS_OR_EQUAL_INT(GRENZE, std::abs(f.b - vorher[i].b));
            vorher[i] = f;
        }
    }
}

void test_lautstaerke_ist_die_obergrenze_aus_dem_stand() {
    Spielgeraet g(stand());
    TEST_ASSERT_EQUAL_UINT8(50, g.lautstaerke());
}

// --- Stimmen -----------------------------------------------------------------

void test_figur_spielt_erst_die_stimme_dann_den_klang() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("04A1B2C3D4E5F6", 1000);
    TEST_ASSERT_TRUE(hat(a, Art::figur_auf));
    TEST_ASSERT_EQUAL_STRING("04A1B2C3D4E5F6", a.meldungen.back().uid.c_str());
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL(2, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("oma-stimme", a.ton[0].c_str());
    TEST_ASSERT_EQUAL_STRING("oma-klang", a.ton[1].c_str());
}

void test_spielwechsel_wird_vor_der_handlung_gemeldet() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("04A1B2C3D4E5F6", 1000);
    TEST_ASSERT_EQUAL(Art::spiel, a.meldungen[0].art);
    TEST_ASSERT_EQUAL_STRING("stimmen", a.meldungen[0].spiel.c_str());
    TEST_ASSERT_EQUAL(Art::figur_auf, a.meldungen[1].art);
    // Zweite Figur im selben Spiel: kein neuer Wechsel.
    g.figur_ab(2000);
    Ausgabe b = g.figur_auf("DEADBEEF", 3000);
    TEST_ASSERT_FALSE(hat(b, Art::spiel));
    // Zurueck zum Knopf: wieder ein Wechsel.
    Ausgabe c = g.knopf(1, 4000);
    TEST_ASSERT_EQUAL(Art::spiel, c.meldungen[0].art);
    TEST_ASSERT_EQUAL_STRING("licht-und-klang", c.meldungen[0].spiel.c_str());
}

void test_figur_ohne_stimme_spielt_nur_den_klang() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("DEADBEEF", 1000);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("quak", a.ton[0].c_str());
}

void test_unbekannte_figur_wird_nur_protokolliert() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("01020304", 1000);
    TEST_ASSERT_TRUE(hat(a, Art::figur_auf));
    TEST_ASSERT_FALSE(hat(a, Art::spiel));
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_figur_ab_wird_gemeldet() {
    Spielgeraet g(stand());
    g.start(0);
    g.figur_auf("DEADBEEF", 1000);
    Ausgabe a = g.figur_ab(2000);
    TEST_ASSERT_TRUE(hat(a, Art::figur_ab));
    TEST_ASSERT_EQUAL_STRING("DEADBEEF", a.meldungen.back().uid.c_str());
}

void test_stimmen_abgeschaltet_spielt_keine_figur() {
    std::string json = ohne("stimmen");
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    Ausgabe a = g.figur_auf("04A1B2C3D4E5F6", 1000);
    TEST_ASSERT_TRUE(hat(a, Art::figur_auf));
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_gleiche_figur_gleiche_reaktion() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("DEADBEEF", 1000);
    g.figur_ab(2000);
    Ausgabe b = g.figur_auf("DEADBEEF", 3000);
    TEST_ASSERT_EQUAL(a.ton.size(), b.ton.size());
    TEST_ASSERT_EQUAL_STRING(a.ton[0].c_str(), b.ton[0].c_str());
}

// --- Ruhe --------------------------------------------------------------------

void test_nach_der_ruhezeit_wird_es_still_und_dunkel() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(2, 1000);
    Ausgabe vorher = g.tick(1000 + 10 * MINUTE - 1);
    TEST_ASSERT_FALSE(hat(vorher, Art::ruhe));
    Ausgabe a = g.tick(1000 + 10 * MINUTE);
    TEST_ASSERT_TRUE(hat(a, Art::ruhe));
    TEST_ASSERT_TRUE(a.ton_stoppen);
    TEST_ASSERT_TRUE(g.ruht());
    laufe(g, 1000 + 10 * MINUTE, 1000 + 10 * MINUTE + Spielgeraet::RUHE_AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(1).b);
}

void test_ruhe_wird_nur_einmal_gemeldet() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(2, 1000);
    g.tick(1000 + 10 * MINUTE);
    Ausgabe a = g.tick(1000 + 20 * MINUTE);
    TEST_ASSERT_FALSE(hat(a, Art::ruhe));
}

void test_ohne_handlung_keine_ruhe_meldung() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.tick(30 * MINUTE);
    TEST_ASSERT_FALSE(hat(a, Art::ruhe));
}

void test_ein_knopf_weckt_aus_der_ruhe() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(2, 1000);
    g.tick(1000 + 10 * MINUTE);
    Ausgabe a = g.knopf(1, 1000 + 11 * MINUTE);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_FALSE(g.ruht());
}

// --- Abgleich-Fenster --------------------------------------------------------

void test_nach_dem_start_darf_abgeglichen_werden() {
    Spielgeraet g(stand());
    g.start(0);
    TEST_ASSERT_TRUE(g.darf_abgleichen(10));
}

// Vor dem Start gibt niemand den Probeklang aus, also meldet auch niemand
// sein Ende. Zaehlte er als laufend, kaeme nach dem Einschalten kein
// Abgleich, bis jemand einen Knopf drueckt.
void test_gespeicherte_lautstaerke_haelt_den_abgleich_nicht_auf() {
    Stand s = stand();
    Datei d;
    d.id = s.knopf(1)->klang;
    s.dateien.push_back(d);
    Spielgeraet g(s);
    Pultvorgaben v;
    v.lautstaerke = 70;
    g.pult(v, 0);
    g.start(100);
    TEST_ASSERT_FALSE(g.spielt());
    TEST_ASSERT_TRUE(g.darf_abgleichen(200));
}

void test_waehrend_ein_klang_laeuft_kein_abgleich() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    TEST_ASSERT_FALSE(g.darf_abgleichen(1000 + 10 * Spielgeraet::ABGLEICH_PAUSE_MS));
}

void test_kurz_nach_einer_handlung_kein_abgleich() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(2, 1000);
    TEST_ASSERT_FALSE(g.darf_abgleichen(1000 + Spielgeraet::ABGLEICH_PAUSE_MS - 1));
    TEST_ASSERT_TRUE(g.darf_abgleichen(1000 + Spielgeraet::ABGLEICH_PAUSE_MS));
}

void test_solange_eine_figur_liegt_kein_abgleich() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("DEADBEEF", 1000);
    g.wiedergabe_ende(a.ton_nr, 2000);
    TEST_ASSERT_FALSE(g.darf_abgleichen(1000 + 10 * Spielgeraet::ABGLEICH_PAUSE_MS));
    g.figur_ab(3000);
    TEST_ASSERT_TRUE(g.darf_abgleichen(3000 + Spielgeraet::ABGLEICH_PAUSE_MS));
}

void test_neuer_stand_gilt_sofort_fuer_den_naechsten_knopf() {
    Spielgeraet g(stand());
    g.start(0);
    std::string json = MANIFEST;
    json.replace(json.find("\"k1\""), 4, "\"k9\"");
    g.neuer_stand(stand(json.c_str()));
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_EQUAL_STRING("k9", a.ton[0].c_str());
}

// --- Vorgaben vom Elternpult -------------------------------------------------
// Das Pult macht nur leiser, dunkler oder stiller, nie mehr als der Pi erlaubt.

static Pultvorgaben vorgaben() {
    return Pultvorgaben{};
}

void test_ohne_pult_gelten_die_grenzen_vom_pi() {
    Spielgeraet g(stand());
    TEST_ASSERT_EQUAL_UINT8(50, g.lautstaerke());
    TEST_ASSERT_TRUE(g.pult().spiel.empty());
}

void test_stumm_spielt_keinen_ton_aber_licht() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.stumm = true;
    g.pult(v, 500);
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_TRUE(hat(a, Art::knopf));
    TEST_ASSERT_FALSE(a.ton_starten);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
    TEST_ASSERT_EQUAL_UINT8(0, g.lautstaerke());
}

void test_stumm_schalten_bricht_den_laufenden_ton_ab() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    Pultvorgaben v = vorgaben();
    v.stumm = true;
    Ausgabe a = g.pult(v, 1100);
    TEST_ASSERT_TRUE(a.ton_stoppen);
    TEST_ASSERT_FALSE(g.spielt());
}

void test_lautstaerke_vom_pult_ist_ein_anteil_der_grenze() {
    Spielgeraet g(stand());  // lautstaerke_max 50
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 50;
    g.pult(v, 0);
    TEST_ASSERT_EQUAL_UINT8(25, g.lautstaerke());
}

void test_pult_kann_nicht_ueber_die_grenze_vom_pi() {
    Spielgeraet g(stand());
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 250;
    v.helligkeit = 250;
    g.pult(v, 0);
    TEST_ASSERT_EQUAL_UINT8(50, g.lautstaerke());
    TEST_ASSERT_EQUAL_UINT8(100, g.pult().lautstaerke);
    g.start(0);
    g.knopf(1, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_LESS_OR_EQUAL_UINT8(gedimmt({0xFF, 0xB0, 0}, 40, 255).r, g.led(0).r);
}

void test_helligkeit_vom_pult_dimmt_unter_der_grenze() {
    Spielgeraet g(stand());  // helligkeit_max 40
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.helligkeit = 50;
    g.pult(v, 0);
    g.knopf(1, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_EQUAL_UINT8(gedimmt({0xFF, 0xB0, 0}, 20, 255).r, g.led(0).r);
}

void test_licht_aus_blendet_ab_und_bleibt_bei_knoepfen_dunkel() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    Pultvorgaben v = vorgaben();
    v.licht_aus = true;
    g.pult(v, 1200);
    g.tick(1210);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);  // kein Sprung, es blendet
    laufe(g, 1200, 1200 + Spielgeraet::AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
    Ausgabe a = g.knopf(1, 5000);
    TEST_ASSERT_TRUE(a.ton_starten);  // Ton bleibt
    laufe(g, 5000, 5000 + Spielgeraet::AN_MS);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
}

void test_spielwahl_laesst_nur_das_gewaehlte_spiel_antworten() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.spiel = "stimmen";
    Ausgabe a = g.pult(v, 500);
    TEST_ASSERT_TRUE(hat(a, Art::spiel));
    TEST_ASSERT_EQUAL_STRING("stimmen", g.aktuelles_spiel().c_str());
    Ausgabe k = g.knopf(1, 1000);
    TEST_ASSERT_TRUE(hat(k, Art::knopf));
    TEST_ASSERT_FALSE(k.ton_starten);
    Ausgabe f = g.figur_auf("DEADBEEF", 2000);
    TEST_ASSERT_TRUE(f.ton_starten);
}

void test_spielwahl_kann_kein_abgeschaltetes_spiel_einschalten() {
    std::string json = ohne("stimmen");
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.spiel = "stimmen";
    g.pult(v, 500);
    Ausgabe f = g.figur_auf("DEADBEEF", 1000);
    TEST_ASSERT_FALSE(f.ton_starten);
}

void test_gleiche_vorgaben_melden_kein_spiel_erneut() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.spiel = "stimmen";
    g.pult(v, 500);
    Ausgabe a = g.pult(v, 600);
    TEST_ASSERT_FALSE(hat(a, Art::spiel));
}

void test_jetzt_ruhe_macht_still_und_dunkel() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);
    Ausgabe a = g.jetzt_ruhe(1500);
    TEST_ASSERT_TRUE(hat(a, Art::ruhe));
    TEST_ASSERT_TRUE(a.ton_stoppen);
    TEST_ASSERT_TRUE(g.ruht());
    TEST_ASSERT_FALSE(g.spielt());
    laufe(g, 1500, 1500 + Spielgeraet::RUHE_AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, g.led(0).r);
    // Der naechste Druck weckt.
    Ausgabe k = g.knopf(1, 9000);
    TEST_ASSERT_TRUE(k.ton_starten);
    TEST_ASSERT_FALSE(g.ruht());
}

void test_gespeicherte_spielwahl_gilt_ab_dem_start() {
    // Nach einem Neustart setzt das Geraet die gespeicherten Vorgaben vor
    // start(). Dann meldet der Start das gewaehlte Spiel, nicht das Startspiel.
    Spielgeraet g(stand());
    Pultvorgaben v = vorgaben();
    v.spiel = "stimmen";
    g.pult(v, 0);
    Ausgabe a = g.start(0);
    TEST_ASSERT_EQUAL(Art::spiel, a.meldungen[1].art);
    TEST_ASSERT_EQUAL_STRING("stimmen", a.meldungen[1].spiel.c_str());
}

// --- Probeton: neue Lautstaerke am Pult hoerbar machen ------------------------

void test_neue_lautstaerke_spielt_einen_probeton() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 70;
    Ausgabe a = g.pult(v, 100);
    TEST_ASSERT_TRUE(a.probeton);
    TEST_ASSERT_FALSE(a.ton_starten);
    TEST_ASSERT_EQUAL_UINT8(35, g.lautstaerke());  // 70 % von 50
}

void test_gleiche_lautstaerke_kein_probeton() {
    // Das Pult schickt beim Abgleich dieselben Vorgaben noch einmal.
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 70;
    g.pult(v, 100);
    TEST_ASSERT_FALSE(g.pult(v, 200).probeton);
}

void test_andere_einstellung_kein_probeton() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.helligkeit = 50;
    TEST_ASSERT_FALSE(g.pult(v, 100).probeton);
}

void test_stumm_oder_null_kein_probeton() {
    Spielgeraet g(stand());
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.stumm = true;
    v.lautstaerke = 60;
    TEST_ASSERT_FALSE(g.pult(v, 100).probeton);
    Pultvorgaben null = vorgaben();
    null.lautstaerke = 0;
    TEST_ASSERT_FALSE(g.pult(null, 200).probeton);
}

void test_laufender_klang_wird_nicht_unterbrochen() {
    Spielgeraet g(stand());
    g.start(0);
    g.knopf(1, 1000);  // Klang laeuft
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 60;
    Ausgabe a = g.pult(v, 1100);
    TEST_ASSERT_FALSE(a.probeton);
    TEST_ASSERT_TRUE(g.spielt());
}

void test_probeton_auch_in_ruhe_ohne_zu_wecken() {
    // Die Eltern stellen am Pult bewusst ein; der Ton bestaetigt das. Das
    // Geraet bleibt dabei in Ruhe und spielt von sich aus weiter nichts.
    Spielgeraet g(stand());
    g.start(0);
    g.jetzt_ruhe(100);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 40;
    TEST_ASSERT_TRUE(g.pult(v, 200).probeton);
    TEST_ASSERT_TRUE(g.ruht());
}

static std::string mit_datei_fuer_knopf_1() {
    std::string json = MANIFEST;
    const char* leer = "\"dateien\": []";
    json.replace(json.find(leer), std::string(leer).size(),
                 "\"dateien\": [{\"id\": \"k1\", \"sha256\": \"a\", \"bytes\": 4410, \"dauer_ms\": 100}]");
    return json;
}

void test_probeton_nimmt_den_klang_von_knopf_1_wenn_es_ihn_gibt() {
    // Die neue Lautstaerke hoert man an dem Klang, den das Kind am
    // haeufigsten hoert.
    std::string json = mit_datei_fuer_knopf_1();
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 60;
    Ausgabe a = g.pult(v, 100);
    TEST_ASSERT_FALSE(a.probeton);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("k1", a.ton[0].c_str());
    TEST_ASSERT_FALSE(a.ton_schleife);
}

void test_probeklang_weckt_nicht_aus_der_ruhe() {
    std::string json = mit_datei_fuer_knopf_1();
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    g.jetzt_ruhe(50);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 60;
    TEST_ASSERT_TRUE(g.pult(v, 100).ton_starten);
    TEST_ASSERT_TRUE(g.ruht());
}

void test_ohne_datei_fuer_knopf_1_bleibt_es_beim_sinus() {
    Spielgeraet g(stand());  // Knopf 1 nennt "k1", das Manifest hat keine Datei dazu
    g.start(0);
    Pultvorgaben v = vorgaben();
    v.lautstaerke = 60;
    Ausgabe a = g.pult(v, 100);
    TEST_ASSERT_TRUE(a.probeton);
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_jetzt_ruhe_zweimal_meldet_einmal() {
    Spielgeraet g(stand());
    g.start(0);
    g.jetzt_ruhe(100);
    Ausgabe a = g.jetzt_ruhe(200);
    TEST_ASSERT_FALSE(hat(a, Art::ruhe));
}

// --- Entpreller --------------------------------------------------------------

void test_prellen_ergibt_einen_druck() {
    Entpreller e;
    int drucke = 0;
    // 0..9 ms prellt es, dann liegt der Kontakt fest an.
    for (uint32_t t = 0; t < 10; ++t) drucke += e.schritt(t % 2 == 0, t);
    for (uint32_t t = 10; t < 100; ++t) drucke += e.schritt(true, t);
    TEST_ASSERT_EQUAL(1, drucke);
}

void test_kurzer_stoerimpuls_ist_kein_druck() {
    Entpreller e;
    int drucke = 0;
    for (uint32_t t = 0; t < 5; ++t) drucke += e.schritt(true, t);
    for (uint32_t t = 5; t < 100; ++t) drucke += e.schritt(false, t);
    TEST_ASSERT_EQUAL(0, drucke);
}

void test_loslassen_und_wieder_druecken_sind_zwei_drucke() {
    Entpreller e;
    int drucke = 0;
    for (uint32_t t = 0; t < 100; ++t) drucke += e.schritt(true, t);
    for (uint32_t t = 100; t < 200; ++t) drucke += e.schritt(false, t);
    for (uint32_t t = 200; t < 300; ++t) drucke += e.schritt(true, t);
    TEST_ASSERT_EQUAL(2, drucke);
}

// --- Praesenz ----------------------------------------------------------------

void test_figur_wird_beim_ersten_lesen_aufgelegt() {
    Praesenz p;
    Wechsel w = p.melde("DEADBEEF", 100);
    TEST_ASSERT_TRUE(w.auf);
    TEST_ASSERT_FALSE(w.ab);
    TEST_ASSERT_EQUAL_STRING("DEADBEEF", w.uid.c_str());
}

void test_liegende_figur_meldet_sich_nicht_nochmal() {
    Praesenz p;
    p.melde("DEADBEEF", 100);
    Wechsel w = p.melde("DEADBEEF", 200);
    TEST_ASSERT_FALSE(w.auf);
    TEST_ASSERT_FALSE(w.ab);
}

void test_einzelner_fehllesevorgang_ist_kein_abheben() {
    Praesenz p;
    p.melde("DEADBEEF", 100);
    TEST_ASSERT_FALSE(p.melde("", 200).ab);
    TEST_ASSERT_FALSE(p.melde("DEADBEEF", 300).auf);
}

void test_figur_gilt_nach_der_haltezeit_als_abgehoben() {
    Praesenz p;
    p.melde("DEADBEEF", 100);
    TEST_ASSERT_FALSE(p.melde("", 100 + Praesenz::HALTE_MS - 1).ab);
    Wechsel w = p.melde("", 100 + Praesenz::HALTE_MS);
    TEST_ASSERT_TRUE(w.ab);
    TEST_ASSERT_EQUAL_STRING("DEADBEEF", w.uid.c_str());
    TEST_ASSERT_FALSE(p.melde("", 5000).ab);
}

void test_andere_figur_ist_ab_und_auf() {
    Praesenz p;
    p.melde("DEADBEEF", 100);
    Wechsel w = p.melde("04A1B2C3D4E5F6", 200);
    TEST_ASSERT_TRUE(w.ab);
    TEST_ASSERT_TRUE(w.auf);
    TEST_ASSERT_EQUAL_STRING("04A1B2C3D4E5F6", w.uid.c_str());
}


// --- Belegung je Spiel und Elternpult ----------------------------------------

static const char* MIT_STIMMEN = R"({
  "format": 1, "stand": "s-zwei",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "stimmen"],
    "knoepfe": [
      {"nummer": 1, "farbe": "#FFB000", "klang": "glocke", "stimme": "mama"},
      {"nummer": 2, "farbe": "#3366FF", "klang": "muh", "stimme": null, "symbol": "Kuh"}
    ]
  },
  "figuren": [],
  "dateien": [
    {"id": "glocke", "sha256": "aa", "bytes": 10, "dauer_ms": 500, "titel": "Glocke", "art": "klang"},
    {"id": "mama", "sha256": "bb", "bytes": 10, "dauer_ms": 900, "titel": "Mama: Hallo", "art": "stimme"},
    {"id": "muh", "sha256": "cc", "bytes": 10, "dauer_ms": 700, "titel": "Muh", "art": "klang"},
    {"id": "papa", "sha256": "dd", "bytes": 10, "dauer_ms": 800, "titel": "Papa", "art": "stimme"}
  ]
})";

static Pultvorgaben spiel_am_pult(const char* spiel) {
    Pultvorgaben v;
    v.spiel = spiel;
    return v;
}

static const Meldung* meldung(const Ausgabe& a, Art art) {
    for (const auto& m : a.meldungen)
        if (m.art == art) return &m;
    return nullptr;
}

void test_stand_kennt_stimme_symbol_und_titel() {
    Stand s = stand(MIT_STIMMEN);
    TEST_ASSERT_EQUAL_STRING("mama", s.knopf(1)->stimme.c_str());
    TEST_ASSERT_EQUAL_STRING("Kuh", s.knopf(2)->symbol.c_str());
    TEST_ASSERT_EQUAL_STRING("Mama: Hallo", s.datei("mama")->titel.c_str());
    TEST_ASSERT_TRUE(s.datei("mama")->stimme);
    TEST_ASSERT_FALSE(s.datei("glocke")->stimme);
}

void test_knopf_sagt_beim_spiel_stimmen_seine_stimme() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.pult(spiel_am_pult("stimmen"), 0);
    g.start(0);
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_STRING("mama", a.ton[0].c_str());
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);  // Licht wie immer
}

void test_knopf_ohne_spielwahl_spielt_den_klang() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.start(0);
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_EQUAL_STRING("glocke", a.ton[0].c_str());
}

void test_belegen_gilt_sofort_wird_gemeldet_und_klingt_zur_probe() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.pult(spiel_am_pult("stimmen"), 0);
    g.start(0);
    Ausgabe a = g.belegen("stimmen", 1, "papa", 1000);
    const Meldung* m = meldung(a, Art::belegung);
    TEST_ASSERT_NOT_NULL(m);
    TEST_ASSERT_EQUAL_UINT8(1, m->knopf);
    TEST_ASSERT_EQUAL_STRING("stimmen", m->spiel.c_str());
    TEST_ASSERT_EQUAL_STRING("papa", m->aufnahme.c_str());
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_STRING("papa", a.ton[0].c_str());

    Ausgabe druck = g.knopf(1, 5000);
    TEST_ASSERT_EQUAL_STRING("papa", druck.ton[0].c_str());
    TEST_ASSERT_EQUAL_STRING("glocke", g.stand().knopf(1)->klang.c_str());
}

void test_belegen_mit_nichts_laesst_den_knopf_nur_leuchten() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.start(0);
    Ausgabe a = g.belegen("licht-und-klang", 1, "", 1000);
    TEST_ASSERT_NOT_NULL(meldung(a, Art::belegung));
    TEST_ASSERT_EQUAL_STRING("", meldung(a, Art::belegung)->aufnahme.c_str());
    TEST_ASSERT_FALSE(g.knopf(1, 5000).ton_starten);
}

void test_belegen_geht_nicht_wo_es_nicht_passt() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.start(0);
    // Ein Symbol haelt den Klang fest; dafuer wird das Plaettchen umgesteckt.
    TEST_ASSERT_FALSE(hat(g.belegen("licht-und-klang", 2, "glocke", 1000), Art::belegung));
    // Unbekannte Datei, unbekannter Knopf, kein Knopfspiel.
    TEST_ASSERT_FALSE(hat(g.belegen("stimmen", 1, "gibts-nicht", 1000), Art::belegung));
    TEST_ASSERT_FALSE(hat(g.belegen("stimmen", 7, "papa", 1000), Art::belegung));
    TEST_ASSERT_FALSE(hat(g.belegen("kuckuck", 1, "papa", 1000), Art::belegung));
    // Bei Stimmen gilt das Symbol nicht.
    TEST_ASSERT_TRUE(hat(g.belegen("stimmen", 2, "papa", 1000), Art::belegung));
}

void test_probe_zeigt_den_knopf_ohne_meldung() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.start(0);
    Ausgabe a = g.probe("stimmen", 1, 1000);
    TEST_ASSERT_TRUE(a.meldungen.empty());
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_STRING("mama", a.ton[0].c_str());
    laufe(g, 1000, 1000 + Spielgeraet::AN_MS);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
}

void test_vorspielen_spielt_eine_datei_ohne_meldung() {
    Spielgeraet g(stand(MIT_STIMMEN));
    g.start(0);
    Ausgabe a = g.vorspielen("papa", 1000);
    TEST_ASSERT_TRUE(a.meldungen.empty());
    TEST_ASSERT_EQUAL_STRING("papa", a.ton[0].c_str());
    TEST_ASSERT_FALSE(g.vorspielen("gibts-nicht", 1000).ton_starten);
}



// --- Plaettchen und Hoer und finde --------------------------------------------

static const char* MIT_PLAETTCHEN = R"({
  "format": 1, "stand": "s-drei",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "finden"],
    "lob": "toll",
    "knoepfe": [
      {"nummer": 1, "farbe": "#FFB000", "klang": "muh", "eigener_klang": "glocke",
       "plaettchen": "kuh", "symbol": "Kuh"},
      {"nummer": 2, "farbe": "#3366FF", "klang": "quak", "eigener_klang": null,
       "plaettchen": "ente", "symbol": "Ente"},
      {"nummer": 3, "farbe": "#33CC66", "klang": "glocke", "eigener_klang": "glocke",
       "plaettchen": null, "symbol": null}
    ]
  },
  "figuren": [],
  "symbole": [
    {"id": "ente", "name": "Ente", "klang": "quak"},
    {"id": "kuh", "name": "Kuh", "klang": "muh"},
    {"id": "schaf", "name": "Schaf", "klang": "maeh"}
  ],
  "dateien": [
    {"id": "muh", "sha256": "a", "bytes": 1, "dauer_ms": 500, "titel": "Muh", "art": "klang"},
    {"id": "quak", "sha256": "b", "bytes": 1, "dauer_ms": 500, "titel": "Quak", "art": "klang"},
    {"id": "maeh", "sha256": "c", "bytes": 1, "dauer_ms": 500, "titel": "Maeh", "art": "klang"},
    {"id": "glocke", "sha256": "d", "bytes": 1, "dauer_ms": 500, "titel": "Glocke", "art": "klang"},
    {"id": "toll", "sha256": "e", "bytes": 1, "dauer_ms": 900, "titel": "Toll", "art": "stimme"}
  ]
})";

static Spielgeraet finden_geraet() {
    Spielgeraet g(stand(MIT_PLAETTCHEN));
    g.pult(spiel_am_pult("finden"), 0);
    g.start(0);
    return g;
}

static bool dunkel(const Spielgeraet& g) {
    for (uint8_t i = 0; i < Spielgeraet::LEDS; ++i)
        if (g.led(i).r != 0 || g.led(i).g != 0 || g.led(i).b != 0) return false;
    return true;
}

void test_stand_kennt_plaettchen_eigenen_klang_und_lob() {
    Stand s = stand(MIT_PLAETTCHEN);
    TEST_ASSERT_EQUAL(3, s.symbole.size());
    TEST_ASSERT_EQUAL_STRING("Schaf", s.plaettchen("schaf")->name.c_str());
    TEST_ASSERT_EQUAL_STRING("maeh", s.plaettchen("schaf")->klang.c_str());
    TEST_ASSERT_EQUAL_STRING("kuh", s.knopf(1)->plaettchen.c_str());
    TEST_ASSERT_EQUAL_STRING("glocke", s.knopf(1)->eigener_klang.c_str());
    TEST_ASSERT_EQUAL_STRING("toll", s.lob.c_str());
}

void test_plaettchen_umstecken_nimmt_den_klang_mit() {
    Spielgeraet g = finden_geraet();
    Ausgabe a = g.plaettchen(3, "kuh", 1000);
    const Meldung* m = meldung(a, Art::plaettchen);
    TEST_ASSERT_NOT_NULL(m);
    TEST_ASSERT_EQUAL_UINT8(3, m->knopf);
    TEST_ASSERT_EQUAL_STRING("kuh", m->symbol.c_str());
    // Zur Probe der neue Klang.
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
    const Stand& s = g.stand();
    TEST_ASSERT_EQUAL_STRING("muh", s.knopf(3)->klang.c_str());
    TEST_ASSERT_EQUAL_STRING("Kuh", s.knopf(3)->symbol.c_str());
    // Knopf 1 hat die Kuh nicht mehr und klingt wieder wie er selbst.
    TEST_ASSERT_EQUAL_STRING("", s.knopf(1)->plaettchen.c_str());
    TEST_ASSERT_EQUAL_STRING("", s.knopf(1)->symbol.c_str());
    TEST_ASSERT_EQUAL_STRING("glocke", s.knopf(1)->klang.c_str());
}

void test_plaettchen_abnehmen_und_unbekanntes() {
    Spielgeraet g = finden_geraet();
    Ausgabe a = g.plaettchen(2, "", 1000);
    TEST_ASSERT_EQUAL_STRING("", meldung(a, Art::plaettchen)->symbol.c_str());
    TEST_ASSERT_EQUAL_STRING("", g.stand().knopf(2)->klang.c_str());
    TEST_ASSERT_FALSE(hat(g.plaettchen(2, "gibts-nicht", 1000), Art::plaettchen));
    TEST_ASSERT_FALSE(hat(g.plaettchen(7, "kuh", 1000), Art::plaettchen));
}

void test_frage_spielt_den_klang_ohne_licht() {
    Spielgeraet g = finden_geraet();
    Ausgabe a = g.frage(1, 1000);
    const Meldung* m = meldung(a, Art::frage);
    TEST_ASSERT_NOT_NULL(m);
    TEST_ASSERT_EQUAL_UINT8(1, m->knopf);
    TEST_ASSERT_EQUAL_STRING("kuh", m->symbol.c_str());
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
    laufe(g, 1000, 1500);
    TEST_ASSERT_TRUE(dunkel(g));  // kein Hinweis durchs Licht
    TEST_ASSERT_EQUAL_UINT8(1, g.offene_frage());
}

void test_richtig_leuchtet_und_lobt() {
    Spielgeraet g = finden_geraet();
    g.frage(1, 1000);
    Ausgabe a = g.knopf(1, 2000);
    TEST_ASSERT_EQUAL(2, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
    TEST_ASSERT_EQUAL_STRING("toll", a.ton[1].c_str());
    laufe(g, 2000, 2000 + Spielgeraet::AN_MS);
    TEST_ASSERT_GREATER_THAN_UINT8(0, g.led(0).r);
    TEST_ASSERT_EQUAL_UINT8(0, g.offene_frage());
}

void test_daneben_wird_benannt_und_noch_einmal_gefragt() {
    Spielgeraet g = finden_geraet();
    g.frage(1, 1000);
    Ausgabe a = g.knopf(2, 2000);
    // Erst was sie gedrueckt hat ("Quak"), dann die Frage noch einmal.
    TEST_ASSERT_EQUAL(2, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("quak", a.ton[0].c_str());
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[1].c_str());
    TEST_ASSERT_EQUAL_UINT8(1, g.offene_frage());
    // Kein Plaettchen auf Knopf 3: nur die Frage noch einmal.
    Ausgabe b = g.knopf(3, 3000);
    TEST_ASSERT_EQUAL(1, b.ton.size());
    TEST_ASSERT_EQUAL_STRING("muh", b.ton[0].c_str());
    TEST_ASSERT_EQUAL(2, g.knopf(1, 4000).ton.size());  // jetzt richtig
}

void test_zufallsfrage_wechselt_das_plaettchen() {
    Spielgeraet g = finden_geraet();
    uint8_t vorher = 0;
    for (int i = 0; i < 6; ++i) {
        Ausgabe a = g.frage(0, 1000 + i * 1000);
        const Meldung* m = meldung(a, Art::frage);
        TEST_ASSERT_NOT_NULL(m);
        TEST_ASSERT_TRUE(m->knopf == 1 || m->knopf == 2);  // Knopf 3 hat keines
        TEST_ASSERT_NOT_EQUAL(vorher, m->knopf);
        vorher = m->knopf;
    }
}

void test_frage_nur_wenn_das_spiel_an_ist_und_ein_plaettchen_steckt() {
    std::string json = MIT_PLAETTCHEN;
    json.replace(json.find("\"finden\"]"), 9, "\"stimmen\"]");
    Spielgeraet g(stand(json.c_str()));
    g.start(0);
    TEST_ASSERT_FALSE(g.frage(1, 1000).ton_starten);
    Spielgeraet h = finden_geraet();
    TEST_ASSERT_FALSE(hat(h.frage(3, 1000), Art::frage));
}

void test_die_box_fragt_nie_von_sich_aus_nach() {
    Spielgeraet g = finden_geraet();
    g.frage(1, 1000);
    g.wiedergabe_ende(g.knopf(5, 1500).ton_nr, 2000);
    Ausgabe a = laufe(g, 2000, 2000 + 5 * MINUTE);
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_ruhe_beendet_die_frage() {
    Spielgeraet g = finden_geraet();
    g.frage(1, 1000);
    g.jetzt_ruhe(2000);
    TEST_ASSERT_EQUAL_UINT8(0, g.offene_frage());
}

void test_ohne_frage_klingt_ein_knopf_wie_immer() {
    Spielgeraet g = finden_geraet();
    Ausgabe a = g.knopf(1, 1000);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
}


int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_start_meldet_start_und_das_startspiel);
    RUN_TEST(test_das_geraet_ruft_nie_von_sich_aus);
    RUN_TEST(test_knopf_spielt_seinen_klang_und_meldet_sich);
    RUN_TEST(test_licht_kommt_sofort);
    RUN_TEST(test_licht_hat_die_knopffarbe_und_haelt_die_helligkeitsgrenze);
    RUN_TEST(test_knopf_ohne_klang_leuchtet_nur);
    RUN_TEST(test_unbekannter_knopf_wird_nur_protokolliert);
    RUN_TEST(test_abgeschaltetes_spiel_reagiert_nicht);
    RUN_TEST(test_licht_bleibt_solange_der_klang_laeuft_und_blendet_dann_aus);
    RUN_TEST(test_ohne_klang_leuchtet_es_nach_und_geht_aus);
    RUN_TEST(test_neuer_knopf_unterbricht_und_der_alte_blendet_aus);
    RUN_TEST(test_verspaetetes_ende_eines_alten_klangs_wird_uebergangen);
    RUN_TEST(test_gleicher_knopf_nochmal_wird_nicht_dunkel);
    RUN_TEST(test_licht_aendert_sich_nie_sprunghaft);
    RUN_TEST(test_lautstaerke_ist_die_obergrenze_aus_dem_stand);
    RUN_TEST(test_figur_spielt_erst_die_stimme_dann_den_klang);
    RUN_TEST(test_spielwechsel_wird_vor_der_handlung_gemeldet);
    RUN_TEST(test_figur_ohne_stimme_spielt_nur_den_klang);
    RUN_TEST(test_unbekannte_figur_wird_nur_protokolliert);
    RUN_TEST(test_figur_ab_wird_gemeldet);
    RUN_TEST(test_stimmen_abgeschaltet_spielt_keine_figur);
    RUN_TEST(test_gleiche_figur_gleiche_reaktion);
    RUN_TEST(test_nach_der_ruhezeit_wird_es_still_und_dunkel);
    RUN_TEST(test_ruhe_wird_nur_einmal_gemeldet);
    RUN_TEST(test_ohne_handlung_keine_ruhe_meldung);
    RUN_TEST(test_ein_knopf_weckt_aus_der_ruhe);
    RUN_TEST(test_nach_dem_start_darf_abgeglichen_werden);
    RUN_TEST(test_gespeicherte_lautstaerke_haelt_den_abgleich_nicht_auf);
    RUN_TEST(test_waehrend_ein_klang_laeuft_kein_abgleich);
    RUN_TEST(test_kurz_nach_einer_handlung_kein_abgleich);
    RUN_TEST(test_solange_eine_figur_liegt_kein_abgleich);
    RUN_TEST(test_neuer_stand_gilt_sofort_fuer_den_naechsten_knopf);
    RUN_TEST(test_ohne_pult_gelten_die_grenzen_vom_pi);
    RUN_TEST(test_stumm_spielt_keinen_ton_aber_licht);
    RUN_TEST(test_stumm_schalten_bricht_den_laufenden_ton_ab);
    RUN_TEST(test_lautstaerke_vom_pult_ist_ein_anteil_der_grenze);
    RUN_TEST(test_pult_kann_nicht_ueber_die_grenze_vom_pi);
    RUN_TEST(test_helligkeit_vom_pult_dimmt_unter_der_grenze);
    RUN_TEST(test_licht_aus_blendet_ab_und_bleibt_bei_knoepfen_dunkel);
    RUN_TEST(test_spielwahl_laesst_nur_das_gewaehlte_spiel_antworten);
    RUN_TEST(test_spielwahl_kann_kein_abgeschaltetes_spiel_einschalten);
    RUN_TEST(test_gleiche_vorgaben_melden_kein_spiel_erneut);
    RUN_TEST(test_jetzt_ruhe_macht_still_und_dunkel);
    RUN_TEST(test_jetzt_ruhe_zweimal_meldet_einmal);
    RUN_TEST(test_neue_lautstaerke_spielt_einen_probeton);
    RUN_TEST(test_gleiche_lautstaerke_kein_probeton);
    RUN_TEST(test_andere_einstellung_kein_probeton);
    RUN_TEST(test_stumm_oder_null_kein_probeton);
    RUN_TEST(test_laufender_klang_wird_nicht_unterbrochen);
    RUN_TEST(test_probeton_auch_in_ruhe_ohne_zu_wecken);
    RUN_TEST(test_probeton_nimmt_den_klang_von_knopf_1_wenn_es_ihn_gibt);
    RUN_TEST(test_probeklang_weckt_nicht_aus_der_ruhe);
    RUN_TEST(test_ohne_datei_fuer_knopf_1_bleibt_es_beim_sinus);
    RUN_TEST(test_gespeicherte_spielwahl_gilt_ab_dem_start);
    RUN_TEST(test_prellen_ergibt_einen_druck);
    RUN_TEST(test_kurzer_stoerimpuls_ist_kein_druck);
    RUN_TEST(test_loslassen_und_wieder_druecken_sind_zwei_drucke);
    RUN_TEST(test_figur_wird_beim_ersten_lesen_aufgelegt);
    RUN_TEST(test_liegende_figur_meldet_sich_nicht_nochmal);
    RUN_TEST(test_einzelner_fehllesevorgang_ist_kein_abheben);
    RUN_TEST(test_figur_gilt_nach_der_haltezeit_als_abgehoben);
    RUN_TEST(test_andere_figur_ist_ab_und_auf);
    RUN_TEST(test_stand_kennt_stimme_symbol_und_titel);
    RUN_TEST(test_knopf_sagt_beim_spiel_stimmen_seine_stimme);
    RUN_TEST(test_knopf_ohne_spielwahl_spielt_den_klang);
    RUN_TEST(test_belegen_gilt_sofort_wird_gemeldet_und_klingt_zur_probe);
    RUN_TEST(test_belegen_mit_nichts_laesst_den_knopf_nur_leuchten);
    RUN_TEST(test_belegen_geht_nicht_wo_es_nicht_passt);
    RUN_TEST(test_probe_zeigt_den_knopf_ohne_meldung);
    RUN_TEST(test_vorspielen_spielt_eine_datei_ohne_meldung);
    RUN_TEST(test_stand_kennt_plaettchen_eigenen_klang_und_lob);
    RUN_TEST(test_plaettchen_umstecken_nimmt_den_klang_mit);
    RUN_TEST(test_plaettchen_abnehmen_und_unbekanntes);
    RUN_TEST(test_frage_spielt_den_klang_ohne_licht);
    RUN_TEST(test_richtig_leuchtet_und_lobt);
    RUN_TEST(test_daneben_wird_benannt_und_noch_einmal_gefragt);
    RUN_TEST(test_zufallsfrage_wechselt_das_plaettchen);
    RUN_TEST(test_frage_nur_wenn_das_spiel_an_ist_und_ein_plaettchen_steckt);
    RUN_TEST(test_die_box_fragt_nie_von_sich_aus_nach);
    RUN_TEST(test_ruhe_beendet_die_frage);
    RUN_TEST(test_ohne_frage_klingt_ein_knopf_wie_immer);
    return UNITY_END();
}
