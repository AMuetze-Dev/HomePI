// Belegung am Elternpult: wo welcher Knopf sitzt, die Aufnahmeliste,
// was ein Tippen auf einen Knopf oder eine Aufnahme sendet.
#include <unity.h>

#include <cstring>

#include "aufnahmen.h"
#include "bedienung.h"
#include "box.h"

using namespace ep;

void setUp() {}
void tearDown() {}

static uint8_t bit(uint8_t spiel) {
    return static_cast<uint8_t>(1 << (spiel - 1));
}

static pf::Zustand zustand(uint32_t sitzung = 7) {
    pf::Zustand z;
    z.sitzung = sitzung;
    z.spiele_aktiv = bit(pf::SPIEL_LICHT_UND_KLANG) | bit(pf::SPIEL_STIMMEN);
    z.knoepfe = 0xFF;
    z.liste_kennung = 0xABCD;
    z.liste_anzahl = 3;
    return z;
}

// --- Die Box von vorn --------------------------------------------------------

void test_knoepfe_sitzen_wie_an_der_box() {
    // Oben von links: 6 5 1 2, unten: 7 8 4 3.
    const uint8_t oben[] = {6, 5, 1, 2};
    const uint8_t unten[] = {7, 8, 4, 3};
    for (int i = 0; i < 4; ++i) {
        const Knopfplatz& o = platz(oben[i]);
        const Knopfplatz& u = platz(unten[i]);
        TEST_ASSERT_EQUAL_UINT8(oben[i], o.nummer);
        TEST_ASSERT_TRUE(o.y < u.y);
        TEST_ASSERT_EQUAL_INT16(o.x, u.x);
        if (i > 0) TEST_ASSERT_TRUE(platz(oben[i - 1]).x < o.x);
    }
}

void test_kappen_sind_rosa_und_blau_wie_an_der_box() {
    TEST_ASSERT_TRUE(platz(6).rosa);
    TEST_ASSERT_FALSE(platz(5).rosa);
    TEST_ASSERT_FALSE(platz(1).rosa);
    TEST_ASSERT_TRUE(platz(2).rosa);
    TEST_ASSERT_FALSE(platz(7).rosa);
    TEST_ASSERT_TRUE(platz(8).rosa);
    TEST_ASSERT_TRUE(platz(4).rosa);
    TEST_ASSERT_FALSE(platz(3).rosa);
}

void test_tippen_trifft_den_knopf_auch_knapp_daneben() {
    const Knopfplatz& p = platz(1);
    TEST_ASSERT_EQUAL_UINT8(1, knopf_bei(p.x, p.y));
    TEST_ASSERT_EQUAL_UINT8(1, knopf_bei(p.x + KNOPF_RADIUS + 2, p.y));
    TEST_ASSERT_EQUAL_UINT8(0, knopf_bei(0, 0));
}

void test_knopfspiel_wie_im_spielgeraet() {
    uint8_t beide = bit(pf::SPIEL_LICHT_UND_KLANG) | bit(pf::SPIEL_STIMMEN);
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_STIMMEN, knopfspiel(pf::SPIEL_STIMMEN, beide));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_LICHT_UND_KLANG, knopfspiel(pf::SPIEL_ALLE, beide));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_STIMMEN,
                            knopfspiel(pf::SPIEL_ALLE, bit(pf::SPIEL_STIMMEN)));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_ALLE, knopfspiel(pf::SPIEL_KUCKUCK, beide));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_ALLE, knopfspiel(pf::SPIEL_STIMMEN, 0));
}

// --- Gedrueckt an der Box ----------------------------------------------------

static pf::Zustand gedrueckt(uint32_t nr, uint8_t knopf) {
    pf::Zustand z = zustand();
    z.letztes.nr = nr;
    z.letztes.art = pf::EREIGNIS_KNOPF;
    z.letztes.knopf = knopf;
    return z;
}

void test_druck_an_der_box_leuchtet_kurz_auf() {
    Druck d;
    d.aufnehmen(gedrueckt(4, 1), 0);  // das Alte beim ersten Kontakt: nichts
    TEST_ASSERT_EQUAL_UINT8(0, d.leuchtet(0));
    d.aufnehmen(gedrueckt(5, 6), 1000);
    TEST_ASSERT_EQUAL_UINT8(6, d.leuchtet(1000));
    TEST_ASSERT_EQUAL_UINT8(6, d.leuchtet(1000 + Druck::LEUCHTEN_MS - 1));
    TEST_ASSERT_EQUAL_UINT8(0, d.leuchtet(1000 + Druck::LEUCHTEN_MS));
}

void test_derselbe_druck_zweimal_gemeldet_leuchtet_nicht_neu() {
    Druck d;
    d.aufnehmen(gedrueckt(4, 1), 0);
    d.aufnehmen(gedrueckt(5, 3), 1000);
    d.aufnehmen(gedrueckt(5, 3), 1000 + Druck::LEUCHTEN_MS);
    TEST_ASSERT_EQUAL_UINT8(0, d.leuchtet(1000 + Druck::LEUCHTEN_MS));
}

// --- Aufnahmeliste -----------------------------------------------------------

static pf::Liste seite(uint16_t kennung, uint8_t ab, uint8_t gesamt, uint8_t anzahl) {
    pf::Liste l;
    l.kennung = kennung;
    l.ab = ab;
    l.gesamt = gesamt;
    l.anzahl = anzahl;
    for (uint8_t i = 0; i < anzahl; ++i) {
        l.eintraege[i].stimme = (ab + i) % 2 == 1;
        l.eintraege[i].titel[0] = static_cast<char>('A' + ab + i);
    }
    return l;
}

void test_liste_wird_seitenweise_geholt() {
    Aufnahmen a;
    uint8_t ab = 99;
    TEST_ASSERT_TRUE(a.anfrage(0xAA, 10, 0, ab));
    TEST_ASSERT_EQUAL_UINT8(0, ab);
    a.aufnehmen(seite(0xAA, 0, 10, pf::LISTE_SEITE));
    TEST_ASSERT_TRUE(a.anfrage(0xAA, 10, 10, ab));
    TEST_ASSERT_EQUAL_UINT8(pf::LISTE_SEITE, ab);
    a.aufnehmen(seite(0xAA, pf::LISTE_SEITE, 10, 2));
    TEST_ASSERT_TRUE(a.vollstaendig(0xAA));
    TEST_ASSERT_FALSE(a.anfrage(0xAA, 10, 20, ab));
    TEST_ASSERT_EQUAL_UINT8(10, a.anzahl());
    TEST_ASSERT_EQUAL_STRING("J", a.eintrag(9).titel);
}

void test_anfrage_wird_nicht_im_takt_wiederholt() {
    Aufnahmen a;
    uint8_t ab;
    TEST_ASSERT_TRUE(a.anfrage(0xAA, 10, 1000, ab));
    TEST_ASSERT_FALSE(a.anfrage(0xAA, 10, 1000 + Aufnahmen::NOCHMAL_MS - 1, ab));
    TEST_ASSERT_TRUE(a.anfrage(0xAA, 10, 1000 + Aufnahmen::NOCHMAL_MS, ab));
}

void test_neue_kennung_verwirft_die_alte_liste() {
    Aufnahmen a;
    a.aufnehmen(seite(0xAA, 0, 2, 2));
    TEST_ASSERT_TRUE(a.vollstaendig(0xAA));
    TEST_ASSERT_FALSE(a.vollstaendig(0xBB));
    uint8_t ab;
    TEST_ASSERT_TRUE(a.anfrage(0xBB, 1, 0, ab));  // der Zustand nennt die neue
    TEST_ASSERT_EQUAL_UINT8(0, ab);
    a.aufnehmen(seite(0xBB, 0, 1, 1));
    TEST_ASSERT_EQUAL_UINT8(1, a.anzahl());
    // Eine verspaetete Seite der alten Liste mischt sich nicht ein.
    a.aufnehmen(seite(0xAA, 0, 2, 2));
    TEST_ASSERT_TRUE(a.vollstaendig(0xBB));
}

void test_leere_liste_ist_gleich_vollstaendig() {
    Aufnahmen a;
    uint8_t ab;
    TEST_ASSERT_FALSE(a.anfrage(0x11, 0, 0, ab));
    TEST_ASSERT_TRUE(a.vollstaendig(0x11));
}

void test_passende_art_steht_vorn() {
    Aufnahmen a;
    a.aufnehmen(seite(0xAA, 0, 5, 5));  // 0 K, 1 S, 2 K, 3 S, 4 K
    uint8_t reihe[8];
    size_t n = a.reihenfolge(true, reihe, sizeof(reihe));
    TEST_ASSERT_EQUAL(5, n);
    const uint8_t stimmen_zuerst[] = {1, 3, 0, 2, 4};
    TEST_ASSERT_EQUAL_UINT8_ARRAY(stimmen_zuerst, reihe, 5);
    a.reihenfolge(false, reihe, sizeof(reihe));
    const uint8_t klaenge_zuerst[] = {0, 2, 4, 1, 3};
    TEST_ASSERT_EQUAL_UINT8_ARRAY(klaenge_zuerst, reihe, 5);
}

// --- Befehle fuer die Belegung ----------------------------------------------

void test_belegen_sendet_spiel_knopf_eintrag_und_liste() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.belegen(pf::SPIEL_STIMMEN, 6, 2, 10, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::belegen, aus.art);
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_STIMMEN, aus.spiel);
    TEST_ASSERT_EQUAL_UINT8(6, aus.knopf);
    TEST_ASSERT_EQUAL_UINT8(2, aus.eintrag);
    TEST_ASSERT_EQUAL_HEX16(0xABCD, aus.liste_kennung);
    TEST_ASSERT_EQUAL_UINT32(7, aus.sitzung);
    // Sofort sichtbar, bevor das Spielgeraet es bestaetigt.
    TEST_ASSERT_EQUAL_UINT8(2, b.anzeige().stimme[5]);
}

void test_belegen_geht_nur_wo_es_passt() {
    Bedienung b;
    pf::Befehl aus;
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_STIMMEN, 1, 0, 0, aus));  // keine Verbindung
    pf::Zustand z = zustand();
    z.knoepfe = 0x01;
    z.symbole = 0x01;
    b.zustand(z, 0);
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_STIMMEN, 2, 0, 0, aus));          // nicht eingerichtet
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_LICHT_UND_KLANG, 1, 0, 0, aus));  // Symbol
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_KUCKUCK, 1, 0, 0, aus));          // kein Knopfspiel
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_STIMMEN, 1, 3, 0, aus));          // nicht in der Liste
    TEST_ASSERT_TRUE(b.belegen(pf::SPIEL_STIMMEN, 1, pf::KEINE, 0, aus));   // leeren
}

void test_probe_vorspielen_und_liste_sind_eigene_befehle() {
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    TEST_ASSERT_TRUE(b.probe(pf::SPIEL_STIMMEN, 3, 0, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::probe, aus.art);
    TEST_ASSERT_EQUAL_UINT8(3, aus.knopf);
    TEST_ASSERT_TRUE(b.vorspielen(1, 0, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::vorspielen, aus.art);
    TEST_ASSERT_EQUAL_UINT8(1, aus.eintrag);
    TEST_ASSERT_EQUAL_HEX16(0xABCD, aus.liste_kennung);
    TEST_ASSERT_TRUE(b.liste(8, 0, aus));
    TEST_ASSERT_EQUAL(pf::Befehlsart::liste, aus.art);
    TEST_ASSERT_EQUAL_UINT8(8, aus.eintrag);
    TEST_ASSERT_EQUAL_UINT32(3, aus.nr);  // die Nummern laufen weiter
}

void test_belegung_traegt_die_gewuenschten_vorgaben_mit() {
    // Auch ein Belegen-Befehl hat alle Vorgaben dabei; das Spielgeraet
    // wertet sie dort nicht aus, aber sie bleiben nie veraltet stehen.
    Bedienung b;
    b.zustand(zustand(), 0);
    pf::Befehl aus;
    b.tippe(Taste::leiser, 0, aus);
    b.belegen(pf::SPIEL_STIMMEN, 1, 0, 0, aus);
    TEST_ASSERT_EQUAL_UINT8(b.soll().lautstaerke, aus.vorgaben.lautstaerke);
}

// --- Plaettchen und Hoer und finde --------------------------------------------

static pf::Zustand mit_plaettchen() {
    pf::Zustand z = zustand();
    z.spiele_aktiv |= bit(pf::SPIEL_FINDEN);
    z.symbole_kennung = 0x5151;
    z.symbole_anzahl = 3;
    z.plaettchen[0] = 1;  // Knopf 1 traegt Plaettchen 1
    z.symbole = 0x01;
    return z;
}

void test_plaettchen_umstecken_sendet_knopf_eintrag_und_kennung() {
    Bedienung b;
    b.zustand(mit_plaettchen(), 0);
    pf::Befehl c;
    TEST_ASSERT_TRUE(b.plaettchen(3, 1, 10, c));
    TEST_ASSERT_EQUAL(pf::Befehlsart::plaettchen, c.art);
    TEST_ASSERT_EQUAL_UINT8(3, c.knopf);
    TEST_ASSERT_EQUAL_UINT8(1, c.eintrag);
    TEST_ASSERT_EQUAL_HEX16(0x5151, c.liste_kennung);
    // Sofort sichtbar: es gibt das Plaettchen nur einmal.
    TEST_ASSERT_EQUAL_UINT8(1, b.anzeige().plaettchen[2]);
    TEST_ASSERT_EQUAL_UINT8(pf::KEINE, b.anzeige().plaettchen[0]);
    TEST_ASSERT_EQUAL_HEX8(0x04, b.anzeige().symbole);
}

void test_plaettchen_abnehmen_macht_den_knopf_frei_zum_belegen() {
    Bedienung b;
    b.zustand(mit_plaettchen(), 0);
    pf::Befehl c;
    TEST_ASSERT_FALSE(b.belegen(pf::SPIEL_LICHT_UND_KLANG, 1, 2, 10, c));
    TEST_ASSERT_TRUE(b.plaettchen(1, pf::KEINE, 10, c));
    TEST_ASSERT_EQUAL_UINT8(pf::KEINE, b.anzeige().plaettchen[0]);
    TEST_ASSERT_TRUE(b.belegen(pf::SPIEL_LICHT_UND_KLANG, 1, 2, 11, c));
    TEST_ASSERT_FALSE(b.plaettchen(1, 3, 12, c));  // gibt es nicht
    TEST_ASSERT_FALSE(b.plaettchen(9, 0, 12, c));
}

void test_fragen_nur_mit_plaettchen_und_spiel() {
    Bedienung b;
    b.zustand(mit_plaettchen(), 0);
    pf::Befehl c;
    TEST_ASSERT_TRUE(b.fragen(0, 10, c));
    TEST_ASSERT_EQUAL(pf::Befehlsart::fragen, c.art);
    TEST_ASSERT_EQUAL_UINT8(0, c.knopf);
    TEST_ASSERT_TRUE(b.fragen(1, 11, c));
    TEST_ASSERT_EQUAL_UINT8(1, c.knopf);
    TEST_ASSERT_FALSE(b.fragen(2, 12, c));  // kein Plaettchen darauf
    pf::Zustand ohne = mit_plaettchen();
    ohne.spiele_aktiv = bit(pf::SPIEL_LICHT_UND_KLANG);
    b.zustand(ohne, 20);
    TEST_ASSERT_FALSE(b.fragen(0, 21, c));
    pf::Zustand leer = mit_plaettchen();
    leer.plaettchen[0] = pf::KEINE;
    b.zustand(leer, 30);
    TEST_ASSERT_FALSE(b.fragen(0, 31, c));
}

void test_plaettchenliste_ist_ein_eigener_befehl() {
    Bedienung b;
    b.zustand(mit_plaettchen(), 0);
    pf::Befehl c;
    TEST_ASSERT_TRUE(b.plaettchenliste(8, 10, c));
    TEST_ASSERT_EQUAL(pf::Befehlsart::plaettchenliste, c.art);
    TEST_ASSERT_EQUAL_UINT8(8, c.eintrag);
}

void test_hoer_und_finde_ist_ein_knopfspiel() {
    uint8_t aktiv = bit(pf::SPIEL_LICHT_UND_KLANG) | bit(pf::SPIEL_FINDEN);
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_FINDEN, knopfspiel(pf::SPIEL_FINDEN, aktiv));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_ALLE, knopfspiel(pf::SPIEL_FINDEN, bit(pf::SPIEL_STIMMEN)));
    Bedienung b;
    b.zustand(mit_plaettchen(), 0);
    pf::Befehl c;
    TEST_ASSERT_TRUE(b.tippe(Taste::spiel_finden, 10, c));
    TEST_ASSERT_EQUAL_UINT8(pf::SPIEL_FINDEN, c.vorgaben.spiel);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_knoepfe_sitzen_wie_an_der_box);
    RUN_TEST(test_kappen_sind_rosa_und_blau_wie_an_der_box);
    RUN_TEST(test_tippen_trifft_den_knopf_auch_knapp_daneben);
    RUN_TEST(test_knopfspiel_wie_im_spielgeraet);
    RUN_TEST(test_druck_an_der_box_leuchtet_kurz_auf);
    RUN_TEST(test_derselbe_druck_zweimal_gemeldet_leuchtet_nicht_neu);
    RUN_TEST(test_liste_wird_seitenweise_geholt);
    RUN_TEST(test_anfrage_wird_nicht_im_takt_wiederholt);
    RUN_TEST(test_neue_kennung_verwirft_die_alte_liste);
    RUN_TEST(test_leere_liste_ist_gleich_vollstaendig);
    RUN_TEST(test_passende_art_steht_vorn);
    RUN_TEST(test_belegen_sendet_spiel_knopf_eintrag_und_liste);
    RUN_TEST(test_belegen_geht_nur_wo_es_passt);
    RUN_TEST(test_probe_vorspielen_und_liste_sind_eigene_befehle);
    RUN_TEST(test_belegung_traegt_die_gewuenschten_vorgaben_mit);
    RUN_TEST(test_plaettchen_umstecken_sendet_knopf_eintrag_und_kennung);
    RUN_TEST(test_plaettchen_abnehmen_macht_den_knopf_frei_zum_belegen);
    RUN_TEST(test_fragen_nur_mit_plaettchen_und_spiel);
    RUN_TEST(test_plaettchenliste_ist_ein_eigener_befehl);
    RUN_TEST(test_hoer_und_finde_ist_ein_knopfspiel);
    return UNITY_END();
}
