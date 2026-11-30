// Phase 2: Kuckuck und "Wer macht was?" (tierlaute), dazu die Wahl, welches
// Figurenspiel eine aufgelegte Figur bedient.
#include <unity.h>

#include <string>

#include "spielgeraet.h"
#include "stand.h"

using namespace kz;

void setUp() {}
void tearDown() {}

static const char* MANIFEST = R"({
  "format": 1, "stand": "s2",
  "einstellungen": {
    "lautstaerke_max": 50, "helligkeit_max": 40, "ruhe_nach_min": 10,
    "startspiel": "licht-und-klang",
    "spiele_aktiv": ["licht-und-klang", "stimmen", "kuckuck", "tierlaute"],
    "knoepfe": [{"nummer": 1, "farbe": "#FFB000", "klang": "k1"}]
  },
  "figuren": [
    {"uid": "AAAA0001", "name": "Oma", "art": "familie", "farbe": null, "form": null,
     "menge": null, "stimme": "oma-stimme", "klang": "oma-lied"},
    {"uid": "BBBB0002", "name": "Kuh", "art": "tier", "farbe": null, "form": null,
     "menge": null, "stimme": "kuh-wort", "klang": "muh"}
  ],
  "dateien": [
    {"id": "oma-lied", "sha256": "a", "bytes": 441000, "dauer_ms": 10000},
    {"id": "muh", "sha256": "b", "bytes": 44100, "dauer_ms": 1000}
  ]
})";

static Stand stand(const std::string& json = MANIFEST) {
    Stand s;
    TEST_ASSERT_EQUAL(LeseErgebnis::ok, stand_lesen(json, s));
    return s;
}

static std::string nur(const char* spiele) {
    std::string json = MANIFEST;
    const char* alt = R"(["licht-und-klang", "stimmen", "kuckuck", "tierlaute"])";
    json.replace(json.find(alt), std::string(alt).size(), spiele);
    return json;
}

static bool hat_spiel(const Ausgabe& a, const char* spiel) {
    for (const auto& m : a.meldungen)
        if (m.art == Art::spiel && m.spiel == spiel) return true;
    return false;
}

static Pultvorgaben gewaehlt(const char* spiel) {
    Pultvorgaben v;
    v.spiel = spiel;
    return v;
}

// --- Stand: Art der Figur -------------------------------------------------------

void test_art_der_figur_wird_gelesen() {
    Stand s = stand();
    TEST_ASSERT_EQUAL_STRING("tier", s.figur("BBBB0002")->art.c_str());
    TEST_ASSERT_EQUAL_STRING("familie", s.figur("AAAA0001")->art.c_str());
}

// --- Welches Figurenspiel? ----------------------------------------------------

void test_alle_aktiv_tierfigur_spielt_wer_macht_was() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    TEST_ASSERT_TRUE(hat_spiel(a, "tierlaute"));
}

void test_alle_aktiv_andere_figur_spielt_stimmen() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    TEST_ASSERT_TRUE(hat_spiel(a, "stimmen"));
}

void test_kuckuck_nur_wenn_gewaehlt_oder_einziges_figurenspiel() {
    {
        Spielgeraet g(stand());
        g.start(0);
        TEST_ASSERT_FALSE(hat_spiel(g.figur_auf("AAAA0001", 1000), "kuckuck"));
    }
    {
        Spielgeraet g(stand(nur(R"(["licht-und-klang", "kuckuck"])")));
        g.start(0);
        TEST_ASSERT_TRUE(hat_spiel(g.figur_auf("AAAA0001", 1000), "kuckuck"));
    }
    {
        Spielgeraet g(stand());
        g.pult(gewaehlt("kuckuck"), 0);
        g.start(0);
        Ausgabe a = g.figur_auf("BBBB0002", 1000);
        TEST_ASSERT_TRUE(a.ton_starten);
        TEST_ASSERT_TRUE(a.ton_schleife);
    }
}

void test_ohne_tierlaute_spielt_die_tierfigur_stimmen() {
    Spielgeraet g(stand(nur(R"(["stimmen"])")));
    g.start(0);
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    TEST_ASSERT_EQUAL_STRING("kuh-wort", a.ton[0].c_str());
}

void test_spielwahl_licht_und_klang_laesst_figuren_still() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("licht-und-klang"), 0);
    g.start(0);
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    TEST_ASSERT_FALSE(a.ton_starten);
}

// --- Wer macht was? -----------------------------------------------------------

void test_tierlaute_erst_das_geraeusch_dann_die_stimme() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("BBBB0002", 1000);
    TEST_ASSERT_EQUAL(2, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
    TEST_ASSERT_EQUAL_STRING("kuh-wort", a.ton[1].c_str());
    TEST_ASSERT_FALSE(a.ton_schleife);
}

// --- Kuckuck ------------------------------------------------------------------

void test_kuckuck_spielt_das_lied_in_schleife_von_vorn() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    TEST_ASSERT_EQUAL(1, a.ton.size());
    TEST_ASSERT_EQUAL_STRING("oma-lied", a.ton[0].c_str());
    TEST_ASSERT_TRUE(a.ton_schleife);
    TEST_ASSERT_EQUAL_UINT32(0, a.ton_ab_ms);
}

void test_kuckuck_figur_weg_lied_haelt_an() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    g.figur_auf("AAAA0001", 1000);
    Ausgabe a = g.figur_ab(4000);
    TEST_ASSERT_TRUE(a.ton_stoppen);
    TEST_ASSERT_FALSE(g.spielt());
}

void test_kuckuck_figur_zurueck_lied_geht_weiter_wo_es_war() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    g.figur_auf("AAAA0001", 1000);
    g.figur_ab(4000);  // 3 s gespielt
    Ausgabe a = g.figur_auf("AAAA0001", 9000);
    TEST_ASSERT_TRUE(a.ton_starten);
    TEST_ASSERT_EQUAL_UINT32(3000, a.ton_ab_ms);
}

void test_kuckuck_position_laeuft_ueber_das_ende_hinaus_im_kreis() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    g.figur_auf("AAAA0001", 0);
    g.figur_ab(12500);  // Lied 10 s lang: 2,5 s im zweiten Durchgang
    Ausgabe a = g.figur_auf("AAAA0001", 20000);
    TEST_ASSERT_EQUAL_UINT32(2500, a.ton_ab_ms);
}

void test_kuckuck_andere_figur_beginnt_ihr_eigenes_lied_von_vorn() {
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    g.figur_auf("AAAA0001", 0);
    g.figur_ab(3000);
    Ausgabe a = g.figur_auf("BBBB0002", 4000);
    TEST_ASSERT_EQUAL_STRING("muh", a.ton[0].c_str());
    TEST_ASSERT_EQUAL_UINT32(0, a.ton_ab_ms);
}

void test_kuckuck_ruhe_haelt_das_lied_an() {
    // "Kurz, mit Ende": Auch eine liegende Figur spielt nicht ewig.
    Spielgeraet g(stand());
    g.pult(gewaehlt("kuckuck"), 0);
    g.start(0);
    g.figur_auf("AAAA0001", 0);
    Ausgabe a = g.tick(10 * 60000);
    TEST_ASSERT_TRUE(a.ton_stoppen);
    TEST_ASSERT_TRUE(g.ruht());
}

void test_stimmen_spielt_nicht_in_schleife() {
    Spielgeraet g(stand());
    g.start(0);
    Ausgabe a = g.figur_auf("AAAA0001", 1000);
    TEST_ASSERT_FALSE(a.ton_schleife);
    TEST_ASSERT_EQUAL_UINT32(0, a.ton_ab_ms);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_art_der_figur_wird_gelesen);
    RUN_TEST(test_alle_aktiv_tierfigur_spielt_wer_macht_was);
    RUN_TEST(test_alle_aktiv_andere_figur_spielt_stimmen);
    RUN_TEST(test_kuckuck_nur_wenn_gewaehlt_oder_einziges_figurenspiel);
    RUN_TEST(test_ohne_tierlaute_spielt_die_tierfigur_stimmen);
    RUN_TEST(test_spielwahl_licht_und_klang_laesst_figuren_still);
    RUN_TEST(test_tierlaute_erst_das_geraeusch_dann_die_stimme);
    RUN_TEST(test_kuckuck_spielt_das_lied_in_schleife_von_vorn);
    RUN_TEST(test_kuckuck_figur_weg_lied_haelt_an);
    RUN_TEST(test_kuckuck_figur_zurueck_lied_geht_weiter_wo_es_war);
    RUN_TEST(test_kuckuck_position_laeuft_ueber_das_ende_hinaus_im_kreis);
    RUN_TEST(test_kuckuck_andere_figur_beginnt_ihr_eigenes_lied_von_vorn);
    RUN_TEST(test_kuckuck_ruhe_haelt_das_lied_an);
    RUN_TEST(test_stimmen_spielt_nicht_in_schleife);
    return UNITY_END();
}
