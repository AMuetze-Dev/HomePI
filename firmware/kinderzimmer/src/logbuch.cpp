#include "logbuch.h"

#include <Arduino.h>

#include <cstdarg>
#include <cstdio>

namespace logbuch {

namespace {

// Beide Buchsen: "USB" (Serial) und "UART" (Serial0, CH343). Welche am PC
// steckt, soll fuers Log egal sein. Nur diese Aufgabe schreibt, also haelt
// auch die langsame UART (115200) sonst nichts auf.
void hinaus(const char* text) {
    Serial.print(text);
#if ARDUINO_USB_CDC_ON_BOOT
    Serial0.print(text);
#endif
}

struct Zeile {
    char text[192];
};

QueueHandle_t zeilen = nullptr;
volatile uint32_t verloren = 0;

void aufgabe(void*) {
    Zeile z;
    for (;;) {
        if (xQueueReceive(zeilen, &z, portMAX_DELAY) != pdTRUE) continue;
        uint32_t weg = verloren;
        if (weg > 0) {
            verloren = 0;
            char hinweis[48];
            snprintf(hinweis, sizeof(hinweis), "[log] %u Zeilen verloren\n", static_cast<unsigned>(weg));
            hinaus(hinweis);
        }
        hinaus(z.text);
    }
}

}  // namespace

void beginnen() {
    if (zeilen != nullptr) return;
#if ARDUINO_USB_CDC_ON_BOOT
    Serial0.begin(115200);
#endif
    zeilen = xQueueCreate(32, sizeof(Zeile));
    xTaskCreatePinnedToCore(aufgabe, "log", 3072, nullptr, 1, nullptr, 1);
}

void schreibe(const char* format, ...) {
    if (zeilen == nullptr) return;
    Zeile z;
    va_list args;
    va_start(args, format);
    vsnprintf(z.text, sizeof(z.text), format, args);
    va_end(args);
    if (xQueueSend(zeilen, &z, 0) != pdTRUE) verloren = verloren + 1;
}

}  // namespace logbuch
