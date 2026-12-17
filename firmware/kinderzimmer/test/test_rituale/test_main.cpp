// Rituale: Die Zahnbuerste spielt das Zaehneputzlied, die Figur "Gute Nacht"
// die Geschichte, die die Eltern fuer heute Abend ausgesucht haben. Beide in
// jedem Spiel, beide halten an, wenn die Figur geht, und machen weiter, wenn
// sie zurueckkommt.
#include <unity.h>

#include <string>

#include "spielgeraet.h"
#include "stand.h"

using namespace kz;

void setUp() {}
void tearDown() {}

static const char* MANIFEST = R"({
  "format": 1, "stand": "r1",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "stimmen", "rituale"],
    "knoepfe": [{"nummer": 1, "farbe": "#FFB000", "klang": "glocke"}]
  },
  "figuren": [
    {"uid": "AAAA0001", "name": "Zahnbuerste", "art": "ritual", "farbe": null, "form": null,
     "menge": null, "stimme": null, "klang": "putzlied"},
    {"uid": "BBBB0002", "name": "Gute Nacht", "art": "geschichte", "farbe": null,
     "form": null, "menge": null, "stimme": null, "klang": null},
    {"uid": "CCCC0003", "name": "Oma", "art": "familie", "farbe": null, "form": null,
     "menge": null, "stimme": "oma", "klang": null}
  ],
  "dateien": [
    {"id": "glocke", "sha256": "a", "bytes": 44100, "dauer_ms": 1000, "art": "klang"},
    {"id": "putzlied", "sha256": "b", "bytes": 1440000, "dauer_ms": 180000,
     "art": "lied", "typ": "mp3"},
    {"id": "oma", "sha256": "c", "bytes": 44100, "dauer_ms": 1000, "art": "stimme"},
    {"id": "delfin", "sha256": "d", "bytes": 4000000, "dauer_ms": 480000,
     "art": "geschichte", "typ": "mp3", "titel": "Der kleine Delfin"}
  ],
  "abend": "delfin"
})";

static std::string ersetze(std::string json, const std::string& alt, const std::string& neu) {
    json.replace(json.find(alt), alt.size(), neu);
    return json;
}

static Stand stand(const std::string& json = MANIFEST) {
    Stand s;
    TEST_ASSERT_EQUAL(LeseErgebnis::ok, stand_lesen(json, s));
    return s;
}

static Spielgeraet geraet(const std::string& json = MANIFEST) {
    Spielgeraet g(stand(json));
    g.start(0);
    return g;
}

static void spielt(const Ausgabe& a, const char* id, uint32_t ab_ms = 0) {
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING(id, a.ton[0].c_str());
    TEST_ASSERT_EQUAL_UINT32(ab_ms, a.ton_ab_ms);
    TEST_ASSERT_FALSE(a.ton_schleife);
}

// --- Stand ------------------------------------------------------------------------

void test_typ_und_abendgeschichte_werden_gelesen() {
    Stand s = stand();
    TEST_ASSERT_TRUE(s.datei("putzlied")->mp3);
    TEST_ASSERT_TRUE(s.datei("delfin")->mp3);
    TEST_ASSERT_FALSE(s.datei("glocke")->mp3);
    TEST_ASSERT_EQUAL_STRING("delfin", s.abend.c_str());
}

void test_ohne_typ_ist_es_ein_wav_und_ohne_abend_keine_geschichte() {
    Stand s = stand(ersetze(ersetze(MANIFEST, R"(, "typ": "mp3"})", "}"), R"("abend": "delfin")",
                            R"("abend": null)"));
    TEST_ASSERT_FALSE(s.datei("putzlied")->mp3);
    TEST_ASSERT_TRUE(s.abend.empty());
}

void test_eine_abendgeschichte_ohne_datei_gilt_nicht() {
    Stand s = stand(ersetze(MANIFEST, R"("abend": "delfin")", R"("abend": "weg")"));
    TEST_ASSERT_TRUE(s.abend.empty());
}

// --- Zahnbuerste -----------------------------------------------------------------

void test_die_zahnbuerste_spielt_ihr_lied_einmal() {
    Spielgeraet g = geraet();
    spielt(g.figur_auf("AAAA0001", 1000), "putzlied");
}

void test_ein_ritual_spielt_in_jedem_spiel() {
    Spielgeraet g = geraet();
    Pultvorgaben v;
    v.spiel = "licht-und-klang";
    g.pult(v, 500);
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    spielt(a, "putzlied");
    bool gemeldet = false;
    for (const auto& m : a.meldungen) gemeldet |= m.art == Art::spiel && m.spiel == "rituale";
    TEST_ASSERT_TRUE(gemeldet);
}

void test_ausgeschaltete_rituale_spielen_nicht() {
    Spielgeraet g = geraet(ersetze(MANIFEST, R"(, "rituale"])", "]"));
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    TEST_ASSERT_FALSE(a.ton_starten);
}

void test_figur_weg_haelt_an_zurueck_geht_es_weiter() {
    Spielgeraet g = geraet();
    g.figur_auf("AAAA0001", 1000);
    Ausgabe weg = g.figur_ab(31000);
    TEST_ASSERT_TRUE(weg.ton_stoppen);
    spielt(g.figur_auf("AAAA0001", 40000), "putzlied", 30000);
}

void test_zu_ende_gespielt_beginnt_es_wieder_von_vorn() {
    Spielgeraet g = geraet();
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    g.wiedergabe_ende(a.ton_nr, 181000);
    g.figur_ab(182000);
    spielt(g.figur_auf("AAAA0001", 190000), "putzlied", 0);
}

void test_ein_knopf_unterbricht_kein_ritual() {
    Spielgeraet g = geraet();
    g.figur_auf("AAAA0001", 1000);
    Ausgabe druck = g.knopf(1, 2000);
    TEST_ASSERT_FALSE(druck.ton_stoppen);
    TEST_ASSERT_FALSE(druck.ton_starten);
    TEST_ASSERT_TRUE(g.spielt());
    // Das Licht antwortet trotzdem: Der Knopf tut etwas, nur der Ton bleibt.
    for (uint32_t t = 2000; t <= 2200; t += 20) g.tick(t);
    Farbe f = g.led(0);
    TEST_ASSERT_TRUE(f.r + f.g + f.b > 0);
}

void test_stumm_spielt_kein_ritual() {
    Spielgeraet g = geraet();
    Pultvorgaben v;
    v.stumm = true;
    g.pult(v, 500);
    TEST_ASSERT_FALSE(g.figur_auf("AAAA0001", 1000).ton_starten);
}

// --- Gute Nacht ------------------------------------------------------------------

void test_gute_nacht_spielt_die_abendgeschichte() {
    Spielgeraet g = geraet();
    spielt(g.figur_auf("BBBB0002", 1000), "delfin");
}

void test_ohne_abendgeschichte_bleibt_gute_nacht_still() {
    Spielgeraet g = geraet(ersetze(MANIFEST, R"("abend": "delfin")", R"("abend": null)"));
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    TEST_ASSERT_FALSE(a.ton_starten);
    TEST_ASSERT_EQUAL(Art::figur_auf, a.meldungen.back().art);
}

void test_eine_neue_abendgeschichte_beginnt_von_vorn() {
    Spielgeraet g = geraet();
    g.figur_auf("BBBB0002", 1000);
    g.figur_ab(61000);
    std::string neu = ersetze(ersetze(MANIFEST, R"("abend": "delfin")", R"("abend": "mond")"),
                              R"("id": "delfin")", R"("id": "mond")");
    g.neuer_stand(stand(neu));
    spielt(g.figur_auf("BBBB0002", 70000), "mond", 0);
}

void test_waehrend_der_geschichte_wird_es_nicht_still() {
    // Ruhe nach 10 Minuten ohne Handlung - eine Geschichte von 8 Minuten,
    // eine Pause dazwischen, das darf sie nicht abschneiden.
    Spielgeraet g = geraet();
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    for (uint32_t t = 1000; t < 1000 + 11 * 60000; t += 1000) {
        Ausgabe takt = g.tick(t);
        TEST_ASSERT_FALSE(takt.ton_stoppen);
    }
    TEST_ASSERT_FALSE(g.ruht());
    // Erst ab dem Ende zaehlt die Ruhe.
    uint32_t ende = 1000 + 11 * 60000;
    g.wiedergabe_ende(a.ton_nr, ende);
    g.tick(ende + 9 * 60000);
    TEST_ASSERT_FALSE(g.ruht());
    g.tick(ende + 10 * 60000);
    TEST_ASSERT_TRUE(g.ruht());
}

void test_andere_figuren_spielen_weiter_wie_bisher() {
    Spielgeraet g = geraet();
    Ausgabe a = g.figur_auf("CCCC0003", 1000);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_STRING("oma", a.ton[0].c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_typ_und_abendgeschichte_werden_gelesen);
    RUN_TEST(test_ohne_typ_ist_es_ein_wav_und_ohne_abend_keine_geschichte);
    RUN_TEST(test_eine_abendgeschichte_ohne_datei_gilt_nicht);
    RUN_TEST(test_die_zahnbuerste_spielt_ihr_lied_einmal);
    RUN_TEST(test_ein_ritual_spielt_in_jedem_spiel);
    RUN_TEST(test_ausgeschaltete_rituale_spielen_nicht);
    RUN_TEST(test_figur_weg_haelt_an_zurueck_geht_es_weiter);
    RUN_TEST(test_zu_ende_gespielt_beginnt_es_wieder_von_vorn);
    RUN_TEST(test_ein_knopf_unterbricht_kein_ritual);
    RUN_TEST(test_stumm_spielt_kein_ritual);
    RUN_TEST(test_gute_nacht_spielt_die_abendgeschichte);
    RUN_TEST(test_ohne_abendgeschichte_bleibt_gute_nacht_still);
    RUN_TEST(test_eine_neue_abendgeschichte_beginnt_von_vorn);
    RUN_TEST(test_waehrend_der_geschichte_wird_es_nicht_still);
    RUN_TEST(test_andere_figuren_spielen_weiter_wie_bisher);
    return UNITY_END();
}
