// Ton: Lautstaerke hart deckeln, WAV-Kopf pruefen.
#include <unity.h>

#include <cstring>
#include <vector>

#include "pegel.h"
#include "wav.h"

using namespace kz;

void setUp() {}
void tearDown() {}

// --- Pegel -------------------------------------------------------------------

void test_hundert_prozent_laesst_das_sample_fast_unveraendert() {
    uint16_t f = faktor_q15(100);
    TEST_ASSERT_INT16_WITHIN(1, 10000, skaliere(10000, f));
    TEST_ASSERT_INT16_WITHIN(1, -32768, skaliere(-32768, f));
}

void test_fuenfzig_prozent_halbiert() {
    uint16_t f = faktor_q15(50);
    TEST_ASSERT_INT16_WITHIN(1, 5000, skaliere(10000, f));
    TEST_ASSERT_INT16_WITHIN(1, -5000, skaliere(-10000, f));
}

void test_ueber_hundert_wird_auf_hundert_gekappt() {
    TEST_ASSERT_EQUAL_UINT16(faktor_q15(100), faktor_q15(180));
}

void test_null_ist_stumm() {
    TEST_ASSERT_EQUAL_INT16(0, skaliere(32767, faktor_q15(0)));
}

void test_kein_sample_ueberschreitet_die_obergrenze() {
    // Fuer jede Obergrenze und jedes Sample: |aus| <= |ein| * p / 100.
    for (int p = 0; p <= 100; p += 5) {
        uint16_t f = faktor_q15(static_cast<uint8_t>(p));
        for (int s = -32768; s <= 32767; s += 257) {
            int aus = skaliere(static_cast<int16_t>(s), f);
            long grenze = (static_cast<long>(s < 0 ? -s : s) * p) / 100 + 1;
            TEST_ASSERT_TRUE((aus < 0 ? -aus : aus) <= grenze);
        }
    }
}

void test_puffer_wird_ganz_skaliert() {
    int16_t puffer[4] = {1000, -1000, 2000, -2000};
    skaliere_puffer(puffer, 4, faktor_q15(50));
    TEST_ASSERT_INT16_WITHIN(1, 500, puffer[0]);
    TEST_ASSERT_INT16_WITHIN(1, -500, puffer[1]);
    TEST_ASSERT_INT16_WITHIN(1, 1000, puffer[2]);
    TEST_ASSERT_INT16_WITHIN(1, -1000, puffer[3]);
}

// --- WAV ---------------------------------------------------------------------

static void le16(std::vector<uint8_t>& v, uint16_t x) {
    v.push_back(x & 0xFF);
    v.push_back(x >> 8);
}
static void le32(std::vector<uint8_t>& v, uint32_t x) {
    for (int i = 0; i < 4; ++i) v.push_back((x >> (8 * i)) & 0xFF);
}
static void kennung(std::vector<uint8_t>& v, const char* s) {
    v.insert(v.end(), s, s + 4);
}

static std::vector<uint8_t> wav(uint16_t format, uint16_t kanaele, uint32_t rate, uint16_t bits,
                                uint32_t daten, bool mit_list = false) {
    std::vector<uint8_t> v;
    kennung(v, "RIFF");
    le32(v, 36 + daten + (mit_list ? 12 : 0));
    kennung(v, "WAVE");
    kennung(v, "fmt ");
    le32(v, 16);
    le16(v, format);
    le16(v, kanaele);
    le32(v, rate);
    le32(v, rate * kanaele * bits / 8);
    le16(v, kanaele * bits / 8);
    le16(v, bits);
    if (mit_list) {
        kennung(v, "LIST");
        le32(v, 4);
        kennung(v, "INFO");
    }
    kennung(v, "data");
    le32(v, daten);
    return v;
}

void test_passendes_wav_wird_erkannt() {
    auto kopf = wav(1, 1, 22050, 16, 44100);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::keiner, wav_lesen(kopf.data(), kopf.size(), info));
    TEST_ASSERT_EQUAL_UINT32(44, info.daten_ab);
    TEST_ASSERT_EQUAL_UINT32(44100, info.daten_bytes);
}

void test_fremde_bloecke_werden_uebersprungen() {
    auto kopf = wav(1, 1, 22050, 16, 1000, true);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::keiner, wav_lesen(kopf.data(), kopf.size(), info));
    TEST_ASSERT_EQUAL_UINT32(56, info.daten_ab);
}

void test_stereo_wird_abgelehnt() {
    auto kopf = wav(1, 2, 22050, 16, 1000);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::falsches_format, wav_lesen(kopf.data(), kopf.size(), info));
}

void test_andere_rate_wird_abgelehnt() {
    auto kopf = wav(1, 1, 44100, 16, 1000);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::falsches_format, wav_lesen(kopf.data(), kopf.size(), info));
}

void test_kein_pcm_wird_abgelehnt() {
    auto kopf = wav(3, 1, 22050, 16, 1000);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::falsches_format, wav_lesen(kopf.data(), kopf.size(), info));
}

void test_kein_riff_ist_kaputt() {
    auto kopf = wav(1, 1, 22050, 16, 1000);
    kopf[0] = 'X';
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::kaputt, wav_lesen(kopf.data(), kopf.size(), info));
}

void test_abgeschnittener_kopf_ist_kaputt() {
    auto kopf = wav(1, 1, 22050, 16, 1000);
    WavInfo info;
    TEST_ASSERT_EQUAL(WavFehler::kaputt, wav_lesen(kopf.data(), 30, info));
}

// --- Einblenden und Stelle in der Datei ----------------------------------------

void test_einblenden_beginnt_bei_null_und_steigt() {
    int16_t puffer[8];
    for (auto& s : puffer) s = 10000;
    einblenden(puffer, 8, 0, 8);
    TEST_ASSERT_EQUAL_INT16(0, puffer[0]);
    for (int i = 1; i < 8; ++i) TEST_ASSERT_GREATER_OR_EQUAL_INT16(puffer[i - 1], puffer[i]);
    TEST_ASSERT_LESS_THAN_INT16(10000, puffer[7]);
}

void test_einblenden_laesst_den_rest_unberuehrt() {
    int16_t puffer[4] = {10000, 10000, 10000, 10000};
    einblenden(puffer, 4, 100, 50);  // schon 100 Samples gespielt, Rampe vorbei
    for (auto s : puffer) TEST_ASSERT_EQUAL_INT16(10000, s);
}

void test_einblenden_ueber_mehrere_bloecke_ist_stetig() {
    int16_t a[4], b[4];
    for (int i = 0; i < 4; ++i) a[i] = b[i] = 20000;
    einblenden(a, 4, 0, 8);
    einblenden(b, 4, 4, 8);
    TEST_ASSERT_GREATER_OR_EQUAL_INT16(a[3], b[0]);
    TEST_ASSERT_LESS_THAN_INT16(20000, b[3]);
}

void test_stelle_in_bytes_ist_auf_ganze_samples_gerundet() {
    // 22 050 Hz mono 16 Bit: 1 s = 44 100 Byte.
    TEST_ASSERT_EQUAL_UINT32(44100, bytes_ab_ms(1000, 1000000));
    TEST_ASSERT_EQUAL_UINT32(0, bytes_ab_ms(0, 1000000));
    TEST_ASSERT_EQUAL_UINT32(0, bytes_ab_ms(1, 1000000) % 2);
}

void test_stelle_hinter_dem_ende_beginnt_von_vorn() {
    TEST_ASSERT_EQUAL_UINT32(0, bytes_ab_ms(5000, 44100));
}

// --- Probeton: ein kurzer, weicher Ton ohne Datei --------------------------------

void test_probeton_hat_die_vereinbarte_laenge() {
    TEST_ASSERT_EQUAL_UINT32(PROBETON_MS * 22050u / 1000u, probeton_samples());
}

void test_probeton_beginnt_und_endet_leise() {
    int16_t anfang[8], ende[8];
    probeton(anfang, 8, 0);
    probeton(ende, 8, probeton_samples() - 8);
    for (int i = 0; i < 4; ++i) {
        TEST_ASSERT_INT16_WITHIN(800, 0, anfang[i]);
        TEST_ASSERT_INT16_WITHIN(800, 0, ende[7 - i]);
    }
}

void test_probeton_bleibt_unter_der_vollen_aussteuerung() {
    // Zusaetzlich zur Lautstaerkegrenze: der Ton selbst ist nur halb laut.
    int16_t puffer[256];
    int16_t groesstes = 0;
    for (uint32_t ab = 0; ab < probeton_samples(); ab += 256) {
        size_t n = probeton_samples() - ab < 256 ? probeton_samples() - ab : 256;
        probeton(puffer, n, ab);
        for (size_t i = 0; i < n; ++i) {
            int16_t b = puffer[i] < 0 ? static_cast<int16_t>(-puffer[i]) : puffer[i];
            if (b > groesstes) groesstes = b;
        }
    }
    TEST_ASSERT_GREATER_THAN_INT16(8000, groesstes);
    TEST_ASSERT_LESS_OR_EQUAL_INT16(16384, groesstes);
}

void test_probeton_schwingt() {
    // Mitten im Ton wechselt das Vorzeichen: es ist ein Ton, keine Gleichspannung.
    int16_t puffer[64];
    probeton(puffer, 64, probeton_samples() / 2);
    bool plus = false, minus = false;
    for (auto s : puffer) {
        plus = plus || s > 1000;
        minus = minus || s < -1000;
    }
    TEST_ASSERT_TRUE(plus && minus);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_hundert_prozent_laesst_das_sample_fast_unveraendert);
    RUN_TEST(test_fuenfzig_prozent_halbiert);
    RUN_TEST(test_ueber_hundert_wird_auf_hundert_gekappt);
    RUN_TEST(test_null_ist_stumm);
    RUN_TEST(test_kein_sample_ueberschreitet_die_obergrenze);
    RUN_TEST(test_puffer_wird_ganz_skaliert);
    RUN_TEST(test_einblenden_beginnt_bei_null_und_steigt);
    RUN_TEST(test_einblenden_laesst_den_rest_unberuehrt);
    RUN_TEST(test_einblenden_ueber_mehrere_bloecke_ist_stetig);
    RUN_TEST(test_stelle_in_bytes_ist_auf_ganze_samples_gerundet);
    RUN_TEST(test_stelle_hinter_dem_ende_beginnt_von_vorn);
    RUN_TEST(test_probeton_hat_die_vereinbarte_laenge);
    RUN_TEST(test_probeton_beginnt_und_endet_leise);
    RUN_TEST(test_probeton_bleibt_unter_der_vollen_aussteuerung);
    RUN_TEST(test_probeton_schwingt);
    RUN_TEST(test_passendes_wav_wird_erkannt);
    RUN_TEST(test_fremde_bloecke_werden_uebersprungen);
    RUN_TEST(test_stereo_wird_abgelehnt);
    RUN_TEST(test_andere_rate_wird_abgelehnt);
    RUN_TEST(test_kein_pcm_wird_abgelehnt);
    RUN_TEST(test_kein_riff_ist_kaputt);
    RUN_TEST(test_abgeschnittener_kopf_ist_kaputt);
    return UNITY_END();
}
