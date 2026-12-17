#include "mp3.h"

namespace kz {

namespace {

// Layer III, Index 1..14. MPEG-1 und MPEG-2/2.5 haben eigene Tabellen.
const uint16_t BITRATE_MPEG1[15] = {0,   32,  40,  48,  56,  64,  80, 96,
                                    112, 128, 160, 192, 224, 256, 320};
const uint16_t BITRATE_MPEG2[15] = {0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160};
const uint32_t RATE_MPEG1[3] = {44100, 48000, 32000};

bool frame(const uint8_t* p, Mp3Info& info) {
    if (p[0] != 0xFF || (p[1] & 0xE0) != 0xE0) return false;
    uint8_t version = (p[1] >> 3) & 0x03;  // 0 = 2.5, 1 = reserviert, 2 = 2, 3 = 1
    uint8_t layer = (p[1] >> 1) & 0x03;    // 1 = Layer III
    uint8_t index = (p[2] >> 4) & 0x0F;
    uint8_t rate = (p[2] >> 2) & 0x03;
    if (version == 1 || layer != 1 || index == 0 || index == 15 || rate == 3) return false;
    info.kbit = version == 3 ? BITRATE_MPEG1[index] : BITRATE_MPEG2[index];
    uint32_t grund = RATE_MPEG1[rate];
    info.rate = version == 3 ? grund : (version == 2 ? grund / 2 : grund / 4);
    info.kanaele = ((p[3] >> 6) & 0x03) == 3 ? 1 : 2;
    return true;
}

}  // namespace

bool ist_wav(const uint8_t* kopf, size_t n) {
    return n >= 4 && kopf[0] == 'R' && kopf[1] == 'I' && kopf[2] == 'F' && kopf[3] == 'F';
}

bool mp3_lesen(const uint8_t* kopf, size_t n, Mp3Info& info) {
    if (ist_wav(kopf, n)) return false;
    size_t ab = 0;
    if (n >= 10 && kopf[0] == 'I' && kopf[1] == 'D' && kopf[2] == '3') {
        // Groesse "syncsafe": je Byte nur 7 Bit.
        uint32_t groesse = (uint32_t(kopf[6] & 0x7F) << 21) | (uint32_t(kopf[7] & 0x7F) << 14) |
                           (uint32_t(kopf[8] & 0x7F) << 7) | uint32_t(kopf[9] & 0x7F);
        ab = 10 + groesse;
    }
    for (size_t i = ab; i + 4 <= n; ++i) {
        Mp3Info gefunden;
        if (!frame(kopf + i, gefunden)) continue;
        gefunden.daten_ab = static_cast<uint32_t>(i);
        info = gefunden;
        return true;
    }
    return false;
}

uint32_t mp3_versatz(uint32_t ab_ms, uint16_t kbit) {
    return static_cast<uint32_t>(static_cast<uint64_t>(ab_ms) * kbit / 8);
}

}  // namespace kz
