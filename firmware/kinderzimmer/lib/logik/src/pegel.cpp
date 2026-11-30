#include "pegel.h"

namespace kz {

uint16_t faktor_q15(uint16_t prozent) {
    uint32_t p = prozent > 100 ? 100 : prozent;
    return static_cast<uint16_t>(p * 32767u / 100u);
}

int16_t skaliere(int16_t sample, uint16_t faktor) {
    // Ganzzahlige Division rundet zur Null hin: Der Betrag wird nie groesser.
    int32_t aus = static_cast<int32_t>(sample) * faktor / 32768;
    return static_cast<int16_t>(aus);
}

void skaliere_puffer(int16_t* samples, size_t anzahl, uint16_t faktor) {
    for (size_t i = 0; i < anzahl; ++i) samples[i] = skaliere(samples[i], faktor);
}

void einblenden(int16_t* samples, size_t anzahl, uint32_t schon, uint32_t rampe) {
    for (size_t i = 0; i < anzahl; ++i) {
        uint32_t k = schon + static_cast<uint32_t>(i);
        if (k >= rampe) return;
        samples[i] = static_cast<int16_t>(static_cast<int32_t>(samples[i]) * static_cast<int32_t>(k) /
                                          static_cast<int32_t>(rampe));
    }
}

uint32_t bytes_ab_ms(uint32_t ms, uint32_t daten_bytes) {
    uint64_t samples = static_cast<uint64_t>(ms) * 22050u / 1000u;
    uint64_t bytes = samples * 2u;
    return bytes >= daten_bytes ? 0 : static_cast<uint32_t>(bytes);
}

}  // namespace kz
