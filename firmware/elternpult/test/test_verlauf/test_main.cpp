// Verlauf: die letzten Ereignisse des Spielgeraets auf der Seite "Zustand".
#include <unity.h>

#include <cstring>

#include "bedienung.h"
#include "verlauf.h"

using namespace ep;

void setUp() {}
void tearDown() {}

static pf::Zustand mit(uint32_t start, uint32_t nr, uint8_t art, const char* text = "",
                       uint32_t uhrzeit = 1000) {
    pf::Zustand z;
    z.start = start;
    z.uhrzeit = uhrzeit;
    z.letztes.nr = nr;
    z.letztes.art = art;
    std::strcpy(z.letztes.text, text);
    return z;
}

void test_leer_am_anfang() {
    Verlauf v;
    TEST_ASSERT_EQUAL(0, v.anzahl());
}

void test_neues_ereignis_kommt_oben_hin() {
    Verlauf v;
    v.aufnehmen(mit(1, 3, pf::EREIGNIS_KNOPF));
    v.aufnehmen(mit(1, 4, pf::EREIGNIS_FIGUR_AUF, "791393E6"));
    TEST_ASSERT_EQUAL(2, v.anzahl());
    TEST_ASSERT_EQUAL_UINT8(pf::EREIGNIS_FIGUR_AUF, v.eintrag(0).art);
    TEST_ASSERT_EQUAL_STRING("791393E6", v.eintrag(0).text);
    TEST_ASSERT_EQUAL_UINT8(pf::EREIGNIS_KNOPF, v.eintrag(1).art);
}

void test_gleiches_ereignis_zweimal_gemeldet_steht_einmal_da() {
    // Der Zustand kommt jede Sekunde, das letzte Ereignis bleibt oft gleich.
    Verlauf v;
    v.aufnehmen(mit(1, 3, pf::EREIGNIS_KNOPF));
    v.aufnehmen(mit(1, 3, pf::EREIGNIS_KNOPF));
    TEST_ASSERT_EQUAL(1, v.anzahl());
}

void test_neustart_des_spielgeraets_zaehlt_neu() {
    Verlauf v;
    v.aufnehmen(mit(1, 9, pf::EREIGNIS_KNOPF));
    v.aufnehmen(mit(2, 1, pf::EREIGNIS_START));
    TEST_ASSERT_EQUAL(2, v.anzahl());
    TEST_ASSERT_EQUAL_UINT8(pf::EREIGNIS_START, v.eintrag(0).art);
}

void test_ohne_ereignis_nichts() {
    Verlauf v;
    v.aufnehmen(mit(1, 0, pf::EREIGNIS_KEINES));
    TEST_ASSERT_EQUAL(0, v.anzahl());
}

void test_aelteste_fallen_hinten_raus() {
    Verlauf v;
    for (uint32_t i = 1; i <= Verlauf::GROESSE + 3; ++i) v.aufnehmen(mit(1, i, pf::EREIGNIS_KNOPF));
    TEST_ASSERT_EQUAL(Verlauf::GROESSE, v.anzahl());
    TEST_ASSERT_EQUAL_UINT32(Verlauf::GROESSE + 3, v.eintrag(0).nr);
    TEST_ASSERT_EQUAL_UINT32(4, v.eintrag(Verlauf::GROESSE - 1).nr);
}

void test_uhrzeit_wird_mitgemerkt() {
    Verlauf v;
    v.aufnehmen(mit(1, 3, pf::EREIGNIS_RUHE, "", 1795158902));
    TEST_ASSERT_EQUAL_UINT32(1795158902, v.eintrag(0).uhrzeit);
}

// --- Neue Spiele am Pult ---------------------------------------------------------

void test_kuckuck_und_tierlaute_lassen_sich_waehlen() {
    Bedienung b;
    pf::Zustand z;
    z.sitzung = 1;
    z.spiele_aktiv = 0x0F;
    b.zustand(z, 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.tippe(Taste::spiel_kuckuck, 1, aus));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_KUCKUCK, aus.vorgaben.spiel);
    TEST_ASSERT_TRUE(b.tippe(Taste::spiel_tierlaute, 2, aus));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_TIERLAUTE, aus.vorgaben.spiel);
}

void test_abgeschaltetes_spiel_der_phase_2_ist_nicht_waehlbar() {
    Bedienung b;
    pf::Zustand z;
    z.sitzung = 1;
    z.spiele_aktiv = 0x03;  // nur Phase 1
    b.zustand(z, 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.tippe(Taste::spiel_kuckuck, 1, aus));
    TEST_ASSERT_FALSE(b.spiel_waehlbar(pf::SPIEL_TIERLAUTE));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_leer_am_anfang);
    RUN_TEST(test_neues_ereignis_kommt_oben_hin);
    RUN_TEST(test_gleiches_ereignis_zweimal_gemeldet_steht_einmal_da);
    RUN_TEST(test_neustart_des_spielgeraets_zaehlt_neu);
    RUN_TEST(test_ohne_ereignis_nichts);
    RUN_TEST(test_aelteste_fallen_hinten_raus);
    RUN_TEST(test_uhrzeit_wird_mitgemerkt);
    RUN_TEST(test_kuckuck_und_tierlaute_lassen_sich_waehlen);
    RUN_TEST(test_abgeschaltetes_spiel_der_phase_2_ist_nicht_waehlbar);
    return UNITY_END();
}
