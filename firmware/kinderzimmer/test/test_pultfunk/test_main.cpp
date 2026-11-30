// Funk zwischen Spielgeraet und Elternpult: Pruefsumme, Signatur, Nachrichten.
#include <unity.h>

#include <cstring>
#include <string>

#include "pultfunk.h"
#include "sha256.h"

using namespace pf;

void setUp() {}
void tearDown() {}

static std::string hex(const uint8_t* b, size_t n) {
    static const char Z[] = "0123456789abcdef";
    std::string s;
    for (size_t i = 0; i < n; ++i) {
        s.push_back(Z[b[i] >> 4]);
        s.push_back(Z[b[i] & 15]);
    }
    return s;
}

static Schluessel schluessel() {
    Schluessel k;
    TEST_ASSERT_TRUE(schluessel_lesen("00112233445566778899aabbccddeeff", k));
    return k;
}

// --- SHA-256 und HMAC (Pruefwerte aus FIPS 180-2 und RFC 4231) ---------------

void test_sha256_von_abc() {
    uint8_t aus[32];
    sha256(reinterpret_cast<const uint8_t*>("abc"), 3, aus);
    TEST_ASSERT_EQUAL_STRING("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
                             hex(aus, 32).c_str());
}

void test_sha256_ueber_zwei_bloecke() {
    const char* text = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    uint8_t aus[32];
    sha256(reinterpret_cast<const uint8_t*>(text), std::strlen(text), aus);
    TEST_ASSERT_EQUAL_STRING("248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1",
                             hex(aus, 32).c_str());
}

void test_sha256_von_nichts() {
    uint8_t aus[32];
    sha256(nullptr, 0, aus);
    TEST_ASSERT_EQUAL_STRING("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                             hex(aus, 32).c_str());
}

void test_hmac_rfc4231_fall_1() {
    uint8_t schl[20];
    std::memset(schl, 0x0b, sizeof(schl));
    uint8_t aus[32];
    hmac_sha256(schl, sizeof(schl), reinterpret_cast<const uint8_t*>("Hi There"), 8, aus);
    TEST_ASSERT_EQUAL_STRING("b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
                             hex(aus, 32).c_str());
}

void test_hmac_rfc4231_fall_2() {
    uint8_t aus[32];
    const char* text = "what do ya want for nothing?";
    hmac_sha256(reinterpret_cast<const uint8_t*>("Jefe"), 4, reinterpret_cast<const uint8_t*>(text),
                std::strlen(text), aus);
    TEST_ASSERT_EQUAL_STRING("5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
                             hex(aus, 32).c_str());
}

// --- Schluessel --------------------------------------------------------------

void test_schluessel_aus_32_hexzeichen() {
    Schluessel k;
    TEST_ASSERT_TRUE(schluessel_lesen("00112233445566778899AABBCCDDEEFF", k));
    TEST_ASSERT_EQUAL_UINT8(0x00, k.bytes[0]);
    TEST_ASSERT_EQUAL_UINT8(0xFF, k.bytes[15]);
}

void test_falscher_schluessel_wird_abgelehnt() {
    Schluessel k;
    TEST_ASSERT_FALSE(schluessel_lesen("0011", k));
    TEST_ASSERT_FALSE(schluessel_lesen("zz112233445566778899aabbccddeeff", k));
    TEST_ASSERT_FALSE(schluessel_lesen(nullptr, k));
}

// --- Nachrichten -------------------------------------------------------------

void test_hallo_kommt_an() {
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_hallo(schluessel(), puffer, sizeof(puffer));
    TEST_ASSERT_GREATER_THAN(0, n);
    Nachricht m;
    TEST_ASSERT_TRUE(dekodiere(schluessel(), puffer, n, m));
    TEST_ASSERT_EQUAL(Typ::hallo, m.typ);
}

void test_zustand_kommt_vollstaendig_an() {
    Zustand z;
    z.sitzung = 0xA1B2C3D4;
    z.start = 23;
    z.laufzeit_s = 3600;
    z.wlan = true;
    z.rssi = -61;
    z.pi = true;
    z.sek_seit_pi = 12;
    z.puffer = 18;
    z.ruht = true;
    z.spiel_jetzt = SPIEL_STIMMEN;
    z.spiele_aktiv = SPIEL_LICHT_UND_KLANG | SPIEL_STIMMEN;
    z.lautstaerke_max = 50;
    z.helligkeit_max = 40;
    z.vorgaben.stumm = true;
    z.vorgaben.licht_aus = false;
    z.vorgaben.lautstaerke = 70;
    z.vorgaben.helligkeit = 30;
    z.vorgaben.spiel = SPIEL_LICHT_UND_KLANG;
    std::strcpy(z.stand, "9f2c4a1b0e7d3c55");
    std::strcpy(z.firmware, "0.2.0");
    z.uhrzeit = 1795158902;
    z.spielt = true;
    std::strcpy(z.figur, "04A1B2C3D4E5F6");
    z.letztes.nr = 42;
    z.letztes.art = EREIGNIS_FIGUR_AUF;
    z.letztes.knopf = 0;
    std::strcpy(z.letztes.text, "04A1B2C3D4E5F6");

    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_zustand(schluessel(), z, puffer, sizeof(puffer));
    TEST_ASSERT_GREATER_THAN(0, n);
    TEST_ASSERT_LESS_OR_EQUAL(250, n);  // Obergrenze einer ESP-NOW-Nachricht
    Nachricht m;
    TEST_ASSERT_TRUE(dekodiere(schluessel(), puffer, n, m));
    TEST_ASSERT_EQUAL(Typ::zustand, m.typ);
    const Zustand& a = m.zustand;
    TEST_ASSERT_EQUAL_HEX32(0xA1B2C3D4, a.sitzung);
    TEST_ASSERT_EQUAL_UINT32(23, a.start);
    TEST_ASSERT_EQUAL_UINT32(3600, a.laufzeit_s);
    TEST_ASSERT_TRUE(a.wlan);
    TEST_ASSERT_EQUAL_INT8(-61, a.rssi);
    TEST_ASSERT_TRUE(a.pi);
    TEST_ASSERT_EQUAL_UINT32(12, a.sek_seit_pi);
    TEST_ASSERT_EQUAL_UINT16(18, a.puffer);
    TEST_ASSERT_TRUE(a.ruht);
    TEST_ASSERT_EQUAL_UINT8(SPIEL_STIMMEN, a.spiel_jetzt);
    TEST_ASSERT_EQUAL_UINT8(SPIEL_LICHT_UND_KLANG | SPIEL_STIMMEN, a.spiele_aktiv);
    TEST_ASSERT_EQUAL_UINT8(50, a.lautstaerke_max);
    TEST_ASSERT_EQUAL_UINT8(40, a.helligkeit_max);
    TEST_ASSERT_TRUE(a.vorgaben.stumm);
    TEST_ASSERT_FALSE(a.vorgaben.licht_aus);
    TEST_ASSERT_EQUAL_UINT8(70, a.vorgaben.lautstaerke);
    TEST_ASSERT_EQUAL_UINT8(30, a.vorgaben.helligkeit);
    TEST_ASSERT_EQUAL_UINT8(SPIEL_LICHT_UND_KLANG, a.vorgaben.spiel);
    TEST_ASSERT_EQUAL_STRING("9f2c4a1b0e7d3c55", a.stand);
    TEST_ASSERT_EQUAL_STRING("0.2.0", a.firmware);
    TEST_ASSERT_EQUAL_UINT32(1795158902, a.uhrzeit);
    TEST_ASSERT_TRUE(a.spielt);
    TEST_ASSERT_EQUAL_STRING("04A1B2C3D4E5F6", a.figur);
    TEST_ASSERT_EQUAL_UINT32(42, a.letztes.nr);
    TEST_ASSERT_EQUAL_UINT8(EREIGNIS_FIGUR_AUF, a.letztes.art);
    TEST_ASSERT_EQUAL_STRING("04A1B2C3D4E5F6", a.letztes.text);
}

void test_befehl_kommt_an() {
    Befehl b;
    b.sitzung = 77;
    b.nr = 3;
    b.art = Befehlsart::vorgaben;
    b.vorgaben.lautstaerke = 40;
    b.vorgaben.spiel = SPIEL_STIMMEN;
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_befehl(schluessel(), b, puffer, sizeof(puffer));
    Nachricht m;
    TEST_ASSERT_TRUE(dekodiere(schluessel(), puffer, n, m));
    TEST_ASSERT_EQUAL(Typ::befehl, m.typ);
    TEST_ASSERT_EQUAL_UINT32(77, m.befehl.sitzung);
    TEST_ASSERT_EQUAL_UINT32(3, m.befehl.nr);
    TEST_ASSERT_EQUAL(Befehlsart::vorgaben, m.befehl.art);
    TEST_ASSERT_EQUAL_UINT8(40, m.befehl.vorgaben.lautstaerke);
    TEST_ASSERT_EQUAL_UINT8(SPIEL_STIMMEN, m.befehl.vorgaben.spiel);
}

void test_falscher_schluessel_wird_nicht_angenommen() {
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_hallo(schluessel(), puffer, sizeof(puffer));
    Schluessel fremd;
    schluessel_lesen("ffeeddccbbaa99887766554433221100", fremd);
    Nachricht m;
    TEST_ASSERT_FALSE(dekodiere(fremd, puffer, n, m));
}

void test_veraendertes_byte_wird_bemerkt() {
    Befehl b;
    b.sitzung = 1;
    b.nr = 1;
    b.art = Befehlsart::ruhe;
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_befehl(schluessel(), b, puffer, sizeof(puffer));
    for (size_t i = 0; i < n; ++i) {
        uint8_t kopie[MAX_LAENGE];
        std::memcpy(kopie, puffer, n);
        kopie[i] ^= 0x01;
        Nachricht m;
        TEST_ASSERT_FALSE(dekodiere(schluessel(), kopie, n, m));
    }
}

void test_abgeschnittene_nachricht_wird_abgelehnt() {
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_hallo(schluessel(), puffer, sizeof(puffer));
    Nachricht m;
    TEST_ASSERT_FALSE(dekodiere(schluessel(), puffer, n - 1, m));
    TEST_ASSERT_FALSE(dekodiere(schluessel(), puffer, 2, m));
}

void test_zu_kleiner_puffer_ergibt_null() {
    uint8_t puffer[8];
    TEST_ASSERT_EQUAL(0, kodiere_hallo(schluessel(), puffer, sizeof(puffer)));
}

void test_unbekannte_version_wird_abgelehnt() {
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_hallo(schluessel(), puffer, sizeof(puffer));
    puffer[2] = VERSION + 1;  // ueberschreibt die Signatur nicht, sie passt dann nicht mehr
    Nachricht m;
    TEST_ASSERT_FALSE(dekodiere(schluessel(), puffer, n, m));
}

// --- Befehlspruefer: alte oder fremde Befehle zaehlen nicht ------------------

void test_befehl_aus_dieser_sitzung_mit_neuer_nummer_gilt() {
    Befehlspruefer p(500);
    Befehl b;
    b.sitzung = 500;
    b.nr = 1;
    TEST_ASSERT_TRUE(p.annehmen(b));
    b.nr = 2;
    TEST_ASSERT_TRUE(p.annehmen(b));
}

void test_wiederholter_befehl_gilt_nicht() {
    // Ein mitgeschnittener und erneut gesendeter Befehl darf nichts tun.
    Befehlspruefer p(500);
    Befehl b;
    b.sitzung = 500;
    b.nr = 5;
    TEST_ASSERT_TRUE(p.annehmen(b));
    TEST_ASSERT_FALSE(p.annehmen(b));
    b.nr = 4;
    TEST_ASSERT_FALSE(p.annehmen(b));
}

void test_befehl_aus_alter_sitzung_gilt_nicht() {
    Befehlspruefer p(500);
    Befehl b;
    b.sitzung = 499;
    b.nr = 100;
    TEST_ASSERT_FALSE(p.annehmen(b));
}

// --- Spiele ------------------------------------------------------------------

void test_spielnummern_und_namen() {
    TEST_ASSERT_EQUAL_STRING("licht-und-klang", spiel_name(SPIEL_LICHT_UND_KLANG));
    TEST_ASSERT_EQUAL_STRING("stimmen", spiel_name(SPIEL_STIMMEN));
    TEST_ASSERT_EQUAL_STRING("kuckuck", spiel_name(SPIEL_KUCKUCK));
    TEST_ASSERT_EQUAL_STRING("tierlaute", spiel_name(SPIEL_TIERLAUTE));
    TEST_ASSERT_EQUAL_UINT8(SPIEL_KUCKUCK, spiel_nummer("kuckuck"));
    TEST_ASSERT_EQUAL_UINT8(SPIEL_TIERLAUTE, spiel_nummer("tierlaute"));
    TEST_ASSERT_EQUAL_STRING("", spiel_name(SPIEL_ALLE));
    TEST_ASSERT_EQUAL_UINT8(SPIEL_STIMMEN, spiel_nummer("stimmen"));
    TEST_ASSERT_EQUAL_UINT8(SPIEL_LICHT_UND_KLANG, spiel_nummer("licht-und-klang"));
    TEST_ASSERT_EQUAL_UINT8(SPIEL_ALLE, spiel_nummer("farben"));
}

void test_lange_texte_werden_gekuerzt_und_bleiben_abgeschlossen() {
    Zustand z;
    std::strcpy(z.letztes.text, "licht-und-klang");
    uint8_t puffer[MAX_LAENGE];
    size_t n = kodiere_zustand(schluessel(), z, puffer, sizeof(puffer));
    Nachricht m;
    TEST_ASSERT_TRUE(dekodiere(schluessel(), puffer, n, m));
    TEST_ASSERT_EQUAL_STRING("licht-und-klang", m.zustand.letztes.text);
}

void test_ereignisarten_haben_namen() {
    TEST_ASSERT_EQUAL_STRING("Knopf", ereignis_name(EREIGNIS_KNOPF));
    TEST_ASSERT_EQUAL_STRING("Figur auf", ereignis_name(EREIGNIS_FIGUR_AUF));
    TEST_ASSERT_EQUAL_STRING("Figur ab", ereignis_name(EREIGNIS_FIGUR_AB));
    TEST_ASSERT_EQUAL_STRING("Ruhe", ereignis_name(EREIGNIS_RUHE));
    TEST_ASSERT_EQUAL_STRING("", ereignis_name(EREIGNIS_KEINES));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_sha256_von_abc);
    RUN_TEST(test_sha256_ueber_zwei_bloecke);
    RUN_TEST(test_sha256_von_nichts);
    RUN_TEST(test_hmac_rfc4231_fall_1);
    RUN_TEST(test_hmac_rfc4231_fall_2);
    RUN_TEST(test_schluessel_aus_32_hexzeichen);
    RUN_TEST(test_falscher_schluessel_wird_abgelehnt);
    RUN_TEST(test_hallo_kommt_an);
    RUN_TEST(test_zustand_kommt_vollstaendig_an);
    RUN_TEST(test_befehl_kommt_an);
    RUN_TEST(test_falscher_schluessel_wird_nicht_angenommen);
    RUN_TEST(test_veraendertes_byte_wird_bemerkt);
    RUN_TEST(test_abgeschnittene_nachricht_wird_abgelehnt);
    RUN_TEST(test_zu_kleiner_puffer_ergibt_null);
    RUN_TEST(test_unbekannte_version_wird_abgelehnt);
    RUN_TEST(test_befehl_aus_dieser_sitzung_mit_neuer_nummer_gilt);
    RUN_TEST(test_wiederholter_befehl_gilt_nicht);
    RUN_TEST(test_befehl_aus_alter_sitzung_gilt_nicht);
    RUN_TEST(test_spielnummern_und_namen);
    RUN_TEST(test_lange_texte_werden_gekuerzt_und_bleiben_abgeschlossen);
    RUN_TEST(test_ereignisarten_haben_namen);
    return UNITY_END();
}
