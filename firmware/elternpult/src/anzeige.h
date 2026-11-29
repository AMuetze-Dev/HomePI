#pragma once
// Display und Touch des Elternpults (LCDwiki E32R28T, ESP32-32E N4).
// Pins laut https://www.lcdwiki.com/2.8inch_ESP32-32E-7789:
//   LCD  SPI: SCK 14, MOSI 13, MISO 12, CS 15, DC 2, Reset = EN, Licht 21
//   Touch XPT2046, eigener SPI: CLK 25, MOSI 32, MISO 39, CS 33, IRQ 36
//
// Den Controller nennt LCDwiki je nach Revision verschieden: ILI9341 oder
// ST7789P3 (E32R28T-1). Unser Board von Elegoo hat einen ILI9341; mit ST7789
// blieb es weiss. Fuer die andere Revision: -DPULT_PANEL_ST7789. Stimmen die
// Farben nicht (Negativ): -DPULT_FARBEN_UMKEHREN.

#define LGFX_USE_V1
#include <LovyanGFX.hpp>

class Anzeige : public lgfx::LGFX_Device {
   public:
    Anzeige();

   private:
#ifdef PULT_PANEL_ST7789
    lgfx::Panel_ST7789 panel_;
#else
    lgfx::Panel_ILI9341 panel_;
#endif
    lgfx::Bus_SPI bus_;
    lgfx::Light_PWM licht_;
    lgfx::Touch_XPT2046 touch_;
};
