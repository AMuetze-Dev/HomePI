#include "logbuch.h"

#include <Arduino.h>

#include <cstdarg>
#include <cstdio>

namespace logbuch {

namespace {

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
            Serial.printf("[log] %u Zeilen verloren\n", static_cast<unsigned>(weg));
        }
        Serial.print(z.text);
    }
}

}  // namespace

void beginnen() {
    if (zeilen != nullptr) return;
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
