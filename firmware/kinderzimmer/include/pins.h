#pragma once
// Pinbelegung, ESP32-S3 DevKitC-1 N16R8. Verdrahtung: README.md.
//
// Jede Gruppe liegt als Block nebeneinander auf einer Stiftleiste, damit sie
// als ein Kabelbuendel an den ESP geht (Stand 07.12.2026):
//   linke Leiste   Pin 4-7 Audio, 9-11 NFC, 17-20 Knoepfe 5-8, 21 5V, 22 GND
//   rechte Leiste  Pin 1 GND, 4-7 Knoepfe 1-4, 17 LED-Daten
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
constexpr int PIN_NFC_IRQ = 16;
constexpr int PIN_NFC_SDA = 17;
constexpr int PIN_NFC_SCL = 18;
constexpr int PIN_NFC_RST = -1;  // nicht verbunden

// WS2812B in Reihe, alle zeigen dasselbe: die Farbe des Knopfs, der gerade
// leuchtet. Sie sitzen nicht unter den Knoepfen, sondern gemeinsam im
// Gehaeuse (Stern). LED_ANZAHL darf groesser sein als verbaut: Fehlende
// stoeren nicht, ueberzaehlige am Ende der Kette bleiben dunkel.
constexpr int PIN_LEDS = 47;
constexpr uint8_t LED_ANZAHL = 3;

// RGB-LED auf dem DevKitC (WS2812), je nach Board-Revision an GPIO 48 (v1.0)
// oder 38 (v1.1). Beide werden angesteuert; der freie Pin stoert nicht.
constexpr int PIN_BORD_LED_A = 48;
constexpr int PIN_BORD_LED_B = 38;

// Mikroschalter gegen GND, interner Pull-up. Knopf 1 bis 8.
// 1-4 rechte Leiste (GND an deren Pin 1), 5-8 linke Leiste (GND an Pin 22).
constexpr uint8_t KNOPF_ANZAHL = 8;
constexpr int PIN_KNOPF[KNOPF_ANZAHL] = {1, 2, 42, 41, 11, 12, 13, 14};

// Frei und ohne Sonderrolle: 8, 9, 10, 15, 21, 39, 40. Das Elternpult haengt
// nicht am Kabel, es funkt
// (ESP-NOW, siehe src/pult.cpp und firmware/elternpult).
