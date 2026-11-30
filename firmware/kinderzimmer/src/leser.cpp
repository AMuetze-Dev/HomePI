#include "leser.h"

#include <Adafruit_PN532.h>
#include <Arduino.h>
#include <Wire.h>

#include <cstring>

#include "pins.h"
#include "uid.h"
#include "logbuch.h"

namespace leser {

namespace {

struct Nachricht {
    bool ab = false;
    bool auf = false;
    char uid[24] = {};
};

QueueHandle_t nachrichten = nullptr;
// Ohne Reset-Leitung (PIN_NFC_RST = -1): Das Modul fuehrt RSTPDN nicht
// heraus. Die Bibliothek ueberspringt den Reset dann.
Adafruit_PN532 nfc(PIN_NFC_IRQ, PIN_NFC_RST, &Wire);

constexpr uint8_t PN532_ADRESSE = 0x24;

// Antwortet jemand auf der I2C-Adresse? endTransmission() meldet ein
// fehlendes ACK still. Die Bibliothek dagegen schreibt bei fehlendem Leser
// je Versuch rund zwanzig Fehlerzeilen ins Log. Ein schlafender PN532
// verschluckt das erste Anklopfen beim Aufwachen, daher dreimal.
bool antwortet() {
    for (int i = 0; i < 3; ++i) {
        Wire.beginTransmission(PN532_ADRESSE);
        if (Wire.endTransmission() == 0) return true;
        vTaskDelay(pdMS_TO_TICKS(50));
    }
    return false;
}

bool einrichten() {
    if (!antwortet()) return false;
    if (!nfc.begin()) return false;
    uint32_t version = nfc.getFirmwareVersion();
    if (version == 0) return false;
    logbuch::schreibe("[leser] PN5%02X, Firmware %u.%u\n", static_cast<unsigned>((version >> 24) & 0xFF),
                  static_cast<unsigned>((version >> 16) & 0xFF),
                  static_cast<unsigned>((version >> 8) & 0xFF));
    nfc.SAMConfig();
    return true;
}

// Ruhepegel von SDA und SCL vor Wire.begin(), mit internem Pull-down
// gemessen: HIGH nur, wenn ein externer Pull-up zieht, also das Modul Strom
// hat und die Leitung ankommt.
bool sda_hoch = false;
bool scl_hoch = false;

void ruhepegel_messen() {
    pinMode(PIN_NFC_SDA, INPUT_PULLDOWN);
    pinMode(PIN_NFC_SCL, INPUT_PULLDOWN);
    delay(2);
    sda_hoch = digitalRead(PIN_NFC_SDA) == HIGH;
    scl_hoch = digitalRead(PIN_NFC_SCL) == HIGH;
}

// Einmal, wenn der Leser beim Start fehlt: Wer antwortet ueberhaupt am Bus?
void diagnose() {
    logbuch::schreibe("[leser] Ruhepegel ohne ESP-Pull-up: SDA %s, SCL %s%s\n", sda_hoch ? "HIGH" : "LOW",
                      scl_hoch ? "HIGH" : "LOW",
                      (sda_hoch && scl_hoch) ? "" : " (LOW: kein Modul-Pull-up, also kein Strom oder Leitung fehlt)");
    char gefunden[128] = "";
    size_t n = 0;
    for (uint8_t adresse = 1; adresse < 127; ++adresse) {
        Wire.beginTransmission(adresse);
        if (Wire.endTransmission() == 0 && n + 6 < sizeof(gefunden))
            n += snprintf(gefunden + n, sizeof(gefunden) - n, " 0x%02X", adresse);
    }
    if (n == 0)
        logbuch::schreibe("[leser] am I2C-Bus antwortet niemand. PN532 im I2C-Modus? "
                          "(SW1 ON, SW2 OFF, danach Strom einmal aus und an)\n");
    else
        logbuch::schreibe("[leser] am I2C-Bus antworten:%s (PN532 waere 0x24)\n", gefunden);
}

void aufgabe(void*) {
    bool diagnose_gemacht = false;
    while (!einrichten()) {
        if (!diagnose_gemacht) {
            diagnose();
            diagnose_gemacht = true;
        }
        logbuch::schreibe("[leser] kein PN532 gefunden, neuer Versuch in 5 s\n");
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
    kz::Praesenz praesenz;
    for (;;) {
        uint8_t uid[10];
        uint8_t laenge = 0;
        std::string gelesen;
        if (nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &laenge, 80))
            gelesen = kz::uid_hex(uid, laenge);
        kz::Wechsel w = praesenz.melde(gelesen, millis());
        if (w.ab || w.auf) {
            Nachricht n;
            n.ab = w.ab;
            n.auf = w.auf;
            std::strncpy(n.uid, w.uid.c_str(), sizeof(n.uid) - 1);
            xQueueSend(nachrichten, &n, 0);
        }
        vTaskDelay(pdMS_TO_TICKS(40));
    }
}

}  // namespace

void beginnen() {
    ruhepegel_messen();
    Wire.begin(PIN_NFC_SDA, PIN_NFC_SCL);
    nachrichten = xQueueCreate(8, sizeof(Nachricht));
    xTaskCreatePinnedToCore(aufgabe, "leser", 4096, nullptr, 3, nullptr, 0);
}

bool wechsel(kz::Wechsel& w) {
    Nachricht n;
    if (xQueueReceive(nachrichten, &n, 0) != pdTRUE) return false;
    w.ab = n.ab;
    w.auf = n.auf;
    w.uid = n.uid;
    return true;
}

}  // namespace leser
