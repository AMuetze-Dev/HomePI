#include "licht.h"

#include <Adafruit_NeoPixel.h>

#include "pins.h"

namespace licht {

namespace {
Adafruit_NeoPixel leds(LED_ANZAHL, PIN_LEDS, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel bord_a(1, PIN_BORD_LED_A, NEO_GRB + NEO_KHZ800);
Adafruit_NeoPixel bord_b(1, PIN_BORD_LED_B, NEO_GRB + NEO_KHZ800);
uint32_t bord_zuletzt = 0xFFFFFFFF;
uint32_t zuletzt = 0;
}  // namespace

void beginnen() {
    leds.begin();
    bord_a.begin();
    bord_b.begin();
    bord({0, 0, 0});
    leds.clear();
    leds.show();
}

// Das Spielgeraet rechnet weiter je Knopf ein Licht. Die LEDs sitzen aber
// gemeinsam im Gehaeuse und zeigen alle dieselbe Farbe: die des Knopfs, der
// gerade leuchtet (kz::gemeinsam).
void zeigen(const kz::Spielgeraet& geraet) {
    kz::Farbe knoepfe[kz::Spielgeraet::LEDS];
    for (uint8_t i = 0; i < kz::Spielgeraet::LEDS; ++i) knoepfe[i] = geraet.led(i);
    kz::Farbe f = kz::gemeinsam(knoepfe, kz::Spielgeraet::LEDS);
    uint32_t c = Adafruit_NeoPixel::Color(f.r, f.g, f.b);
    if (c == zuletzt) return;
    zuletzt = c;
    leds.fill(c);
    leds.show();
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
