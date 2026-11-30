#pragma once
// Pinbelegung, ESP32-S3 DevKitC-1 N16R8. Verdrahtung: README.md.
//
// Frei gelassen: 0 3 45 46 (Strapping), 19 20 (USB), 26-37 (Flash und
// Octal-PSRAM), 43 44 (USB-Seriell an der Buchse "UART"), 48/38 (RGB-LED
// auf dem Board, je nach Revision).

#include <cstdint>

// MAX98357A, I2S
constexpr int PIN_I2S_BCLK = 4;
constexpr int PIN_I2S_LRC = 5;
constexpr int PIN_I2S_DIN = 6;
constexpr int PIN_VERSTAERKER_AN = 7;  // SD: HIGH = an, LOW = aus (kein Rauschen in der Stille)

// PN532 (Modul mit 4er-Leiste SCL/SDA/VCC/GND und 8er-Leiste fuer SPI).
// SDA, SCL von der 4er-Leiste, IRQ von der 8er-Leiste. RSTO bleibt frei:
// Es ist der Reset-AUSGANG des PN532, kein Eingang zum Zuruecksetzen.
constexpr int PIN_NFC_SDA = 8;
constexpr int PIN_NFC_SCL = 9;
constexpr int PIN_NFC_IRQ = 10;
constexpr int PIN_NFC_RST = -1;  // nicht verbunden

// WS2812B, eine LED je Knopf, in Reihe. LED 1 sitzt unter Knopf 1.
constexpr int PIN_LEDS = 47;

// RGB-LED auf dem DevKitC (WS2812), je nach Board-Revision an GPIO 48 (v1.0)
// oder 38 (v1.1). Beide werden angesteuert; der freie Pin stoert nicht.
constexpr int PIN_BORD_LED_A = 48;
constexpr int PIN_BORD_LED_B = 38;

// Mikroschalter gegen GND, interner Pull-up. Knopf 1 bis 8.
constexpr uint8_t KNOPF_ANZAHL = 8;
constexpr int PIN_KNOPF[KNOPF_ANZAHL] = {12, 13, 14, 15, 16, 21, 39, 40};

// GPIO 17 und 18 sind frei. Das Elternpult haengt nicht am Kabel, es funkt
// (ESP-NOW, siehe src/pult.cpp und firmware/elternpult).
