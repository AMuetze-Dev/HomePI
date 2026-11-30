// Bedienung des Elternpults: wann es verbunden ist, was ein Tippen sendet.
#include <unity.h>

#include "bedienung.h"

using namespace ep;

void setUp() {}
void tearDown() {}

static pf::Zustand zustand(uint32_t sitzung = 7) {
    pf::Zustand z;
    z.sitzung = sitzung;
    z.spiele_aktiv = (1 << (pf::SPIEL_LICHT_UND_KLANG - 1)) | (1 << (pf::SPIEL_STIMMEN - 1));
    z.lautstaerke_max = 50;
    z.helligkeit_max = 40;
    return z;
}

// --- Verbindung --------------------------------------------------------------

void test_ohne_zustand_nicht_verbunden_und_kein_befehl() {
    Bedienung b;
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.verbunden(0));
    TEST_ASSERT_FALSE(b.tippe(Taste::ton, 0, aus));
}

void test_verbunden_bis_der_zustand_veraltet() {
    Bedienung b;
    b.zustand(zustand(), 1000);
    TEST_ASSERT_TRUE(b.verbunden(1000 + Bedienung::VERBINDUNG_MS - 1));
    TEST_ASSERT_FALSE(b.verbunden(1000 + Bedienung::VERBINDUNG_MS));
}

// --- Tasten ------------------------------------------------------------------

void test_ton_schaltet_stumm_und_sendet_den_ganzen_rest_mit() {
    Bedienung b;
    pf::Zustand z = zustand();
    z.vorgaben.lautstaerke = 60;
    b.zustand(z, 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.tippe(Taste::ton, 10, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::vorgaben, aus.art);
    TEST_ASSERT_EQUAL_UINT32(7, aus.sitzung);
    TEST_ASSERT_EQUAL_UINT32(1, aus.nr);
    TEST_ASSERT_TRUE(aus.vorgaben.stumm);
    TEST_ASSERT_EQUAL_UINT8(60, aus.vorgaben.lautstaerke);
    TEST_ASSERT_TRUE(b.tippe(Taste::ton, 20, aus));
    TEST_ASSERT_FALSE(aus.vorgaben.stumm);
    TEST_ASSERT_EQUAL_UINT32(2, aus.nr);
}

void test_anzeige_zeigt_das_getippte_sofort() {
    // Bis der naechste Zustand kommt, soll der Knopf schon umgeschaltet aussehen.
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    b.tippe(Taste::licht, 10, aus);
    TEST_ASSERT_TRUE(b.anzeige().vorgaben.licht_aus);
}

void test_lauter_und_leiser_in_zehnerschritten_innerhalb_0_bis_100() {
    Bedienung b;
    b.zustand(zustand(), 0);  // Vorgabe 100 %
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.tippe(Taste::lauter, 1, aus));
    TEST_ASSERT_EQUAL_UINT8(100, aus.vorgaben.lautstaerke);
    b.tippe(Taste::leiser, 2, aus);
    TEST_ASSERT_EQUAL_UINT8(90, aus.vorgaben.lautstaerke);
    for (int i = 0; i < 15; ++i) b.tippe(Taste::leiser, 3, aus);
    TEST_ASSERT_EQUAL_UINT8(0, aus.vorgaben.lautstaerke);
    b.tippe(Taste::dunkler, 4, aus);
    TEST_ASSERT_EQUAL_UINT8(90, aus.vorgaben.helligkeit);
    b.tippe(Taste::heller, 5, aus);
    TEST_ASSERT_EQUAL_UINT8(100, aus.vorgaben.helligkeit);
}

void test_spielwahl_nur_fuer_spiele_die_der_pi_erlaubt() {
    Bedienung b;
    pf::Zustand z = zustand();
    z.spiele_aktiv = 1 << (pf::SPIEL_LICHT_UND_KLANG - 1);
    b.zustand(z, 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.spiel_waehlbar(pf::SPIEL_STIMMEN));
    TEST_ASSERT_FALSE(b.tippe(Taste::spiel_stimmen, 1, aus));
    TEST_ASSERT_TRUE(b.tippe(Taste::spiel_licht, 2, aus));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_LICHT_UND_KLANG, aus.vorgaben.spiel);
    TEST_ASSERT_TRUE(b.tippe(Taste::spiel_alle, 3, aus));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_ALLE, aus.vorgaben.spiel);
}

void test_ruhe_ist_ein_eigener_befehl() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.tippe(Taste::ruhe, 1, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::ruhe, aus.art);
}

void test_neue_sitzung_zaehlt_wieder_ab_eins() {
    // Das Spielgeraet wurde neu gestartet: neue Sitzung, neue Nummern.
    Bedienung b;
    b.zustand(zustand(7), 0);
    pf::Befehl aus;
    b.tippe(Taste::ton, 1, aus);
    b.tippe(Taste::ton, 2, aus);
    b.zustand(zustand(8), 3);
    b.tippe(Taste::ton, 4, aus);
    TEST_ASSERT_EQUAL_UINT32(8, aus.sitzung);
    TEST_ASSERT_EQUAL_UINT32(1, aus.nr);
}

void test_nach_verbindungsverlust_kein_befehl() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.tippe(Taste::ton, Bedienung::VERBINDUNG_MS + 1, aus));
}

// --- Offline einstellen, beim naechsten Kontakt abgleichen ---------------------
// Das Pult ist die Quelle der Einstellungen. Was dort eingestellt ist, schickt
// es, bis das Spielgeraet genau das meldet.

void test_offline_getippt_aendert_die_wunschvorgaben() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.tippe(Taste::ton, Bedienung::VERBINDUNG_MS + 1, aus));
    TEST_ASSERT_TRUE(b.soll().stumm);
    TEST_ASSERT_TRUE(b.anzeige().vorgaben.stumm);
    TEST_ASSERT_FALSE(b.synchron());
}

void test_beim_naechsten_kontakt_geht_der_wunsch_raus() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    uint32_t spaeter = Bedienung::VERBINDUNG_MS + 1;
    b.tippe(Taste::licht, spaeter, aus);
    b.tippe(Taste::leiser, spaeter, aus);
    b.zustand(zustand(), spaeter + 1000);  // meldet noch die alten Werte
    TEST_ASSERT_TRUE(b.abgleich(spaeter + 1000, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::vorgaben, aus.art);
    TEST_ASSERT_TRUE(aus.vorgaben.licht_aus);
    TEST_ASSERT_EQUAL_UINT8(90, aus.vorgaben.lautstaerke);
}

void test_abgleich_wiederholt_sich_erst_nach_einer_pause() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    b.tippe(Taste::ton, 10, aus);  // gesendet, aber noch nicht bestaetigt
    TEST_ASSERT_FALSE(b.abgleich(10 + Bedienung::WIEDERHOLEN_MS - 1, aus));
    b.zustand(zustand(), 20);  // Befehl ging verloren: altes Bild
    TEST_ASSERT_TRUE(b.abgleich(10 + Bedienung::WIEDERHOLEN_MS, aus));
    TEST_ASSERT_TRUE(aus.vorgaben.stumm);
}

void test_bestaetigter_wunsch_braucht_keinen_abgleich() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    b.tippe(Taste::ton, 10, aus);
    pf::Zustand bestaetigt = zustand();
    bestaetigt.vorgaben.stumm = true;
    b.zustand(bestaetigt, 50);
    TEST_ASSERT_TRUE(b.synchron());
    TEST_ASSERT_FALSE(b.abgleich(10 + 10 * Bedienung::WIEDERHOLEN_MS, aus));
}

void test_ohne_eigenen_wunsch_gilt_was_das_spielgeraet_meldet() {
    // Allererster Kontakt, am Pult noch nie etwas eingestellt.
    Bedienung b;
    pf::Zustand z = zustand();
    z.vorgaben.lautstaerke = 60;
    b.zustand(z, 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.abgleich(Bedienung::WIEDERHOLEN_MS, aus));
    TEST_ASSERT_EQUAL_UINT8(60, b.soll().lautstaerke);
}

void test_gespeicherter_wunsch_setzt_sich_durch() {
    // Nach einem Neustart des Pults: Der gespeicherte Wunsch gilt.
    Bedienung b;
    pf::Vorgaben gespeichert;
    gespeichert.helligkeit = 30;
    b.soll_laden(gespeichert);
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.abgleich(0, aus));
    TEST_ASSERT_EQUAL_UINT8(30, aus.vorgaben.helligkeit);
}

void test_ruhe_geht_nur_mit_verbindung_und_wird_nicht_nachgeholt() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.tippe(Taste::ruhe, Bedienung::VERBINDUNG_MS + 1, aus));
    b.zustand(zustand(), Bedienung::VERBINDUNG_MS + 2);
    TEST_ASSERT_FALSE(b.abgleich(Bedienung::VERBINDUNG_MS + 2, aus));
}

void test_vor_dem_ersten_kontakt_sind_alle_spiele_waehlbar() {
    Bedienung b;
    pf::Befehl aus;
    b.tippe(Taste::spiel_stimmen, 0, aus);
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_STIMMEN, b.soll().spiel);
}

// --- Kanalsuche --------------------------------------------------------------

void test_ohne_verbindung_wandert_der_kanal_durch_1_bis_13() {
    Kanalsuche k;
    TEST_ASSERT_EQUAL_UINT8(1, k.kanal(0, false));
    TEST_ASSERT_EQUAL_UINT8(1, k.kanal(Kanalsuche::WECHSEL_MS - 1, false));
    TEST_ASSERT_EQUAL_UINT8(2, k.kanal(Kanalsuche::WECHSEL_MS, false));
    uint32_t t = Kanalsuche::WECHSEL_MS;
    for (int i = 0; i < 11; ++i) k.kanal(t += Kanalsuche::WECHSEL_MS, false);
    TEST_ASSERT_EQUAL_UINT8(13, k.kanal(t, false));
    TEST_ASSERT_EQUAL_UINT8(1, k.kanal(t + Kanalsuche::WECHSEL_MS, false));
}

void test_nach_einem_aussetzer_bleibt_der_bekannte_kanal_erst_stehen() {
    // Ein paar verlorene Antworten sind kein Umzug des WLANs. Erst nach
    // HALTEN_MS ohne Antwort beginnt die Suche.
    Kanalsuche k;
    k.kanal(0, false);
    k.kanal(Kanalsuche::WECHSEL_MS, false);  // Kanal 2
    k.kanal(10000, true);                     // verbunden auf 2
    TEST_ASSERT_EQUAL_UINT8(2, k.kanal(10000 + Kanalsuche::HALTEN_MS - 1, false));
    TEST_ASSERT_EQUAL_UINT8(2, k.kanal(10000 + Kanalsuche::HALTEN_MS, false));
    TEST_ASSERT_EQUAL_UINT8(3, k.kanal(10000 + Kanalsuche::HALTEN_MS + Kanalsuche::WECHSEL_MS, false));
}

void test_mit_verbindung_bleibt_der_kanal() {
    Kanalsuche k;
    k.kanal(0, false);
    k.kanal(Kanalsuche::WECHSEL_MS, false);  // Kanal 2
    TEST_ASSERT_EQUAL_UINT8(2, k.kanal(10 * Kanalsuche::WECHSEL_MS, true));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_ohne_zustand_nicht_verbunden_und_kein_befehl);
    RUN_TEST(test_verbunden_bis_der_zustand_veraltet);
    RUN_TEST(test_ton_schaltet_stumm_und_sendet_den_ganzen_rest_mit);
    RUN_TEST(test_anzeige_zeigt_das_getippte_sofort);
    RUN_TEST(test_lauter_und_leiser_in_zehnerschritten_innerhalb_0_bis_100);
    RUN_TEST(test_spielwahl_nur_fuer_spiele_die_der_pi_erlaubt);
    RUN_TEST(test_ruhe_ist_ein_eigener_befehl);
    RUN_TEST(test_neue_sitzung_zaehlt_wieder_ab_eins);
    RUN_TEST(test_nach_verbindungsverlust_kein_befehl);
    RUN_TEST(test_offline_getippt_aendert_die_wunschvorgaben);
    RUN_TEST(test_beim_naechsten_kontakt_geht_der_wunsch_raus);
    RUN_TEST(test_abgleich_wiederholt_sich_erst_nach_einer_pause);
    RUN_TEST(test_bestaetigter_wunsch_braucht_keinen_abgleich);
    RUN_TEST(test_ohne_eigenen_wunsch_gilt_was_das_spielgeraet_meldet);
    RUN_TEST(test_gespeicherter_wunsch_setzt_sich_durch);
    RUN_TEST(test_ruhe_geht_nur_mit_verbindung_und_wird_nicht_nachgeholt);
    RUN_TEST(test_vor_dem_ersten_kontakt_sind_alle_spiele_waehlbar);
    RUN_TEST(test_ohne_verbindung_wandert_der_kanal_durch_1_bis_13);
    RUN_TEST(test_mit_verbindung_bleibt_der_kanal);
    RUN_TEST(test_nach_einem_aussetzer_bleibt_der_bekannte_kanal_erst_stehen);
    return UNITY_END();
}
