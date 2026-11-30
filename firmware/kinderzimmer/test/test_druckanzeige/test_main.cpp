// Druckanzeige: Die RGB-LED auf dem ESP-Board leuchtet, solange ein Knopf
// gedrueckt ist. Zum Pruefen der Verdrahtung, sanft wie alles Licht am Geraet.
#include <unity.h>

#include "druckanzeige.h"

using namespace kz;

void setUp() {}
void tearDown() {}

static void laufe(Druckanzeige& d, bool gedrueckt, uint32_t von, uint32_t bis) {
    for (uint32_t t = von; t <= bis; t += 10) d.schritt(gedrueckt, t);
}

void test_ohne_druck_dunkel() {
    Druckanzeige d;
    laufe(d, false, 0, 1000);
    TEST_ASSERT_EQUAL_UINT8(0, d.farbe().r);
    TEST_ASSERT_EQUAL_UINT8(0, d.farbe().g);
}

void test_gedrueckt_wird_es_hell() {
    Druckanzeige d;
    laufe(d, true, 0, Druckanzeige::AN_MS + 20);
    TEST_ASSERT_GREATER_THAN_UINT8(0, d.farbe().r);
}

void test_es_springt_nicht_an() {
    Druckanzeige d;
    d.schritt(false, 0);
    d.schritt(true, 10);
    Farbe nach_einem_takt = d.farbe();
    laufe(d, true, 20, Druckanzeige::AN_MS + 20);
    TEST_ASSERT_LESS_THAN_UINT8(d.farbe().r, nach_einem_takt.r);
}

void test_losgelassen_blendet_es_aus() {
    Druckanzeige d;
    laufe(d, true, 0, 500);
    laufe(d, false, 510, 510 + Druckanzeige::AUS_MS + 20);
    TEST_ASSERT_EQUAL_UINT8(0, d.farbe().r);
}

void test_bleibt_hell_solange_gedrueckt() {
    Druckanzeige d;
    laufe(d, true, 0, 10000);
    TEST_ASSERT_GREATER_THAN_UINT8(0, d.farbe().r);
}

void test_helligkeit_bleibt_gedeckelt() {
    // Eine Pruef-LED, kein Licht fuers Kind: hoechstens HELLIGKEIT Prozent.
    Druckanzeige d;
    laufe(d, true, 0, 1000);
    Farbe voll = gedimmt(Druckanzeige::FARBE, Druckanzeige::HELLIGKEIT, 255);
    TEST_ASSERT_EQUAL_UINT8(voll.r, d.farbe().r);
    TEST_ASSERT_LESS_OR_EQUAL_UINT8(255 * Druckanzeige::HELLIGKEIT / 100, d.farbe().r);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_ohne_druck_dunkel);
    RUN_TEST(test_gedrueckt_wird_es_hell);
    RUN_TEST(test_es_springt_nicht_an);
    RUN_TEST(test_losgelassen_blendet_es_aus);
    RUN_TEST(test_bleibt_hell_solange_gedrueckt);
    RUN_TEST(test_helligkeit_bleibt_gedeckelt);
    return UNITY_END();
}
