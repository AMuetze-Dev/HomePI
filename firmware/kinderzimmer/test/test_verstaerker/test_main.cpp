// Verstaerker: wann er an- und abgeschaltet wird.
//
// Am echten Geraet verzerrte der Anfang jedes Tons: Der MAX98357A wurde
// nach jedem Ton abgeschaltet und beim naechsten sofort mit Samples
// beschickt, noch waehrend er anlief. Jetzt: erst Stille vorweg, und nach
// einem Ton bleibt er eine Weile an.
#include <unity.h>

#include "verstaerker.h"

using namespace kz;

void setUp() {}
void tearDown() {}

void test_am_anfang_aus() {
    Verstaerker v;
    TEST_ASSERT_FALSE(v.an());
}

void test_erster_ton_braucht_vorlauf() {
    Verstaerker v;
    TEST_ASSERT_EQUAL_UINT32(Verstaerker::VORLAUF_MS, v.beginne(1000));
    TEST_ASSERT_TRUE(v.an());
}

void test_laeuft_er_schon_kein_vorlauf() {
    Verstaerker v;
    v.beginne(1000);
    v.ende(1500);
    TEST_ASSERT_EQUAL_UINT32(0, v.beginne(2000));
}

void test_nach_dem_ton_bleibt_er_eine_weile_an() {
    Verstaerker v;
    v.beginne(1000);
    v.ende(1500);
    TEST_ASSERT_FALSE(v.abschalten(1500 + Verstaerker::NACHLAUF_MS - 1));
    TEST_ASSERT_TRUE(v.an());
    TEST_ASSERT_TRUE(v.abschalten(1500 + Verstaerker::NACHLAUF_MS));
    TEST_ASSERT_FALSE(v.an());
}

void test_waehrend_eines_tons_wird_nicht_abgeschaltet() {
    Verstaerker v;
    v.beginne(1000);
    TEST_ASSERT_FALSE(v.abschalten(1000 + 10 * Verstaerker::NACHLAUF_MS));
}

void test_abgeschaltet_braucht_der_naechste_wieder_vorlauf() {
    Verstaerker v;
    v.beginne(1000);
    v.ende(1500);
    v.abschalten(1500 + Verstaerker::NACHLAUF_MS);
    TEST_ASSERT_EQUAL_UINT32(Verstaerker::VORLAUF_MS, v.beginne(9000));
}

void test_nicht_an_heisst_nichts_abzuschalten() {
    Verstaerker v;
    TEST_ASSERT_FALSE(v.abschalten(100000));
}

void test_sofort_aus_bei_stopp_fuer_die_ruhe() {
    // "Jetzt Ruhe" oder ein Stopp: kein Nachlauf noetig, es soll still sein.
    Verstaerker v;
    v.beginne(1000);
    v.sofort_aus();
    TEST_ASSERT_FALSE(v.an());
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_am_anfang_aus);
    RUN_TEST(test_erster_ton_braucht_vorlauf);
    RUN_TEST(test_laeuft_er_schon_kein_vorlauf);
    RUN_TEST(test_nach_dem_ton_bleibt_er_eine_weile_an);
    RUN_TEST(test_waehrend_eines_tons_wird_nicht_abgeschaltet);
    RUN_TEST(test_abgeschaltet_braucht_der_naechste_wieder_vorlauf);
    RUN_TEST(test_nicht_an_heisst_nichts_abzuschalten);
    RUN_TEST(test_sofort_aus_bei_stopp_fuer_die_ruhe);
    return UNITY_END();
}
