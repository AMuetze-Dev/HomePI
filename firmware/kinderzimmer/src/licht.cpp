#include "licht.h"

#include <Adafruit_NeoPixel.h>

#include "pins.h"

namespace licht {

namespace {
Adafruit_NeoPixel leds(kz::Spielgeraet::LEDS, PIN_LEDS, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel bord_a(1, PIN_BORD_LED_A, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel bord_b(1, PIN_BORD_LED_B, NEO_GRB + NEO_KHZ800);
uint32_t bord_zuletzt = 0xFFFFFFFF;
uint32_t zuletzt[kz::Spielgeraet::LEDS] = {};
}  // namespace

void beginnen() {
    leds.begin();
    bord_a.begin();
    bord_b.begin();
    bord({0, 0, 0});
    leds.clear();
    leds.show();
}

void zeigen(const kz::Spielgeraet& geraet) {
    bool geaendert = false;
    for (uint8_t i = 0; i < kz::Spielgeraet::LEDS; ++i) {
        kz::Farbe f = geraet.led(i);
        uint32_t c = Adafruit_NeoPixel::Color(f.r, f.g, f.b);
        if (c != zuletzt[i]) {
            leds.setPixelColor(i, c);
            zuletzt[i] = c;
            geaendert = true;
        }
    }
    if (geaendert) leds.show();
}

void bord(kz::Farbe f) {
    uint32_t c = Adafruit_NeoPixel::Color(f.r, f.g, f.b);
    if (c == bord_zuletzt) return;
    bord_zuletzt = c;
    bord_a.setPixelColor(0, c);
    bord_a.show();
    bord_b.setPixelColor(0, c);
    bord_b.show();
}

}  // namespace licht
