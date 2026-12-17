// MP3-Kopf: Lieder und die Abendgeschichte liegen als MP3 im Flash. Der
// Decoder braucht davon nichts zu wissen; die Tonausgabe aber schon: welche
// Abtastrate der Verstaerker bekommt und wo "ab 30 s" im File liegt.
#include <unity.h>

#include <cstdint>
#include <vector>

#include "mp3.h"

using namespace kz;

void setUp() {}
void tearDown() {}

// So schreibt der Pi (lameenc): MPEG-2, Layer III, 64 kbit/s, 24 000 Hz, mono.
static const uint8_t PI_KOPF[] = {0xFF, 0xF3, 0x84, 0xC0, 0, 0, 0, 0};

void test_der_kopf_vom_pi_wird_gelesen() {
    Mp3Info info;
    TEST_ASSERT_TRUE(mp3_lesen(PI_KOPF, sizeof(PI_KOPF), info));
    TEST_ASSERT_EQUAL_UINT32(0, info.daten_ab);
    TEST_ASSERT_EQUAL_UINT16(64, info.kbit);
    TEST_ASSERT_EQUAL_UINT32(24000, info.rate);
    TEST_ASSERT_EQUAL_UINT8(1, info.kanaele);
}

void test_mpeg1_stereo_wird_gelesen() {
    const uint8_t kopf[] = {0xFF, 0xFB, 0x90, 0x00};
    Mp3Info info;
    TEST_ASSERT_TRUE(mp3_lesen(kopf, sizeof(kopf), info));
    TEST_ASSERT_EQUAL_UINT16(128, info.kbit);
    TEST_ASSERT_EQUAL_UINT32(44100, info.rate);
    TEST_ASSERT_EQUAL_UINT8(2, info.kanaele);
}

void test_ein_id3_kopf_wird_uebersprungen() {
    // ID3v2 mit 10 Byte Kopf und 20 Byte Inhalt (Groesse "syncsafe").
    std::vector<uint8_t> datei = {'I', 'D', '3', 4, 0, 0, 0, 0, 0, 20};
    datei.resize(30, 0);
    datei.insert(datei.end(), PI_KOPF, PI_KOPF + sizeof(PI_KOPF));
    Mp3Info info;
    TEST_ASSERT_TRUE(mp3_lesen(datei.data(), datei.size(), info));
    TEST_ASSERT_EQUAL_UINT32(30, info.daten_ab);
    TEST_ASSERT_EQUAL_UINT32(24000, info.rate);
}

void test_muell_vor_dem_ersten_frame_wird_uebersprungen() {
    const uint8_t kopf[] = {0x00, 0x12, 0xFF, 0x00, 0xFF, 0xF3, 0x84, 0xC0};
    Mp3Info info;
    TEST_ASSERT_TRUE(mp3_lesen(kopf, sizeof(kopf), info));
    TEST_ASSERT_EQUAL_UINT32(4, info.daten_ab);
}

void test_ein_wav_ist_kein_mp3() {
    const uint8_t kopf[] = {'R', 'I', 'F', 'F', 0x24, 0, 0, 0, 'W', 'A', 'V', 'E'};
    Mp3Info info;
    TEST_ASSERT_TRUE(ist_wav(kopf, sizeof(kopf)));
    TEST_ASSERT_FALSE(mp3_lesen(kopf, sizeof(kopf), info));
    TEST_ASSERT_FALSE(ist_wav(PI_KOPF, sizeof(PI_KOPF)));
}

void test_ungueltige_werte_sind_kein_kopf() {
    const uint8_t frei[] = {0xFF, 0xF3, 0x04, 0xC0};      // Bitrate "frei"
    const uint8_t schlecht[] = {0xFF, 0xF3, 0xF4, 0xC0};  // Bitrate 15 verboten
    const uint8_t rate[] = {0xFF, 0xF3, 0x8C, 0xC0};      // Abtastrate 3 verboten
    const uint8_t layer2[] = {0xFF, 0xF5, 0x84, 0xC0};    // Layer II
    Mp3Info info;
    TEST_ASSERT_FALSE(mp3_lesen(frei, sizeof(frei), info));
    TEST_ASSERT_FALSE(mp3_lesen(schlecht, sizeof(schlecht), info));
    TEST_ASSERT_FALSE(mp3_lesen(rate, sizeof(rate), info));
    TEST_ASSERT_FALSE(mp3_lesen(layer2, sizeof(layer2), info));
    TEST_ASSERT_FALSE(mp3_lesen(PI_KOPF, 3, info));
}

void test_ab_einer_stelle_liegt_bei_gleicher_bitrate_im_verhaeltnis() {
    // 64 kbit/s sind 8 Byte je Millisekunde.
    TEST_ASSERT_EQUAL_UINT32(240000, mp3_versatz(30000, 64));
    TEST_ASSERT_EQUAL_UINT32(0, mp3_versatz(0, 64));
    TEST_ASSERT_EQUAL_UINT32(0, mp3_versatz(30000, 0));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_der_kopf_vom_pi_wird_gelesen);
    RUN_TEST(test_mpeg1_stereo_wird_gelesen);
    RUN_TEST(test_ein_id3_kopf_wird_uebersprungen);
    RUN_TEST(test_muell_vor_dem_ersten_frame_wird_uebersprungen);
    RUN_TEST(test_ein_wav_ist_kein_mp3);
    RUN_TEST(test_ungueltige_werte_sind_kein_kopf);
    RUN_TEST(test_ab_einer_stelle_liegt_bei_gleicher_bitrate_im_verhaeltnis);
    return UNITY_END();
}
