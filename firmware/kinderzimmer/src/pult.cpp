#include "pult.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_random.h>

#include <cstring>

#include "logbuch.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

namespace pult {

namespace {

struct Roh {
    uint8_t mac[6];
    uint8_t laenge;
    uint8_t daten[pf::MAX_LAENGE];
};

QueueHandle_t eingang = nullptr;
pf::Schluessel schluessel;
pf::Befehlspruefer* pruefer = nullptr;
bool an = false;

// Laeuft in der WLAN-Aufgabe: nur kopieren, nichts entscheiden.
void empfangen(const uint8_t* mac, const uint8_t* daten, int laenge) {
    if (eingang == nullptr || laenge <= 0 || laenge > static_cast<int>(pf::MAX_LAENGE)) return;
    Roh r;
    std::memcpy(r.mac, mac, 6);
    r.laenge = static_cast<uint8_t>(laenge);
    std::memcpy(r.daten, daten, laenge);
    xQueueSend(eingang, &r, 0);
}

void als_peer(const uint8_t mac[6]) {
    if (esp_now_is_peer_exist(mac)) return;
    esp_now_peer_info_t p;
    std::memset(&p, 0, sizeof(p));
    std::memcpy(p.peer_addr, mac, 6);
    p.channel = 0;  // der Kanal, auf dem das WLAN gerade ist
    p.ifidx = WIFI_IF_STA;
    p.encrypt = false;  // signiert wird selbst, siehe pultfunk.h
    esp_now_add_peer(&p);
}

}  // namespace

bool beginnen() {
#ifndef PULT_SCHLUESSEL
    logbuch::schreibe("[pult] kein PULT_SCHLUESSEL in secrets.h, Funk zum Pult aus\n");
    return false;
#else
    if (!pf::schluessel_lesen(PULT_SCHLUESSEL, schluessel)) {
        logbuch::schreibe("[pult] PULT_SCHLUESSEL braucht 32 Hexzeichen, Funk zum Pult aus\n");
        return false;
    }
    // Der Wert aus der Vorlage ist kein Schluessel: Jeder kennt ihn.
    uint8_t oder = 0;
    for (uint8_t b : schluessel.bytes) oder |= b;
    if (oder == 0) {
        logbuch::schreibe("[pult] PULT_SCHLUESSEL ist noch der Beispielwert, Funk zum Pult aus\n");
        return false;
    }
    if (esp_now_init() != ESP_OK) {
        logbuch::schreibe("[pult] ESP-NOW startet nicht\n");
        return false;
    }
    eingang = xQueueCreate(8, sizeof(Roh));
    // Neue Sitzung je Start: Befehle aus einem frueheren Start gelten nicht.
    pruefer = new pf::Befehlspruefer(esp_random());
    esp_now_register_recv_cb(empfangen);
    an = true;
    logbuch::schreibe("[pult] Funk bereit, MAC %s\n", WiFi.macAddress().c_str());
    return true;
#endif
}

bool naechste(Eingang& e) {
    if (!an) return false;
    Roh r;
    while (xQueueReceive(eingang, &r, 0) == pdTRUE) {
        pf::Nachricht m;
        if (!pf::dekodiere(schluessel, r.daten, r.laenge, m)) continue;
        Eingang neu;
        std::memcpy(neu.mac, r.mac, 6);
        if (m.typ == pf::Typ::hallo) {
            neu.hallo = true;
        } else if (m.typ == pf::Typ::befehl && pruefer->annehmen(m.befehl)) {
            neu.befehl = true;
            neu.b = m.befehl;
        } else {
            continue;
        }
        e = neu;
        return true;
    }
    return false;
}

void antworte(const uint8_t mac[6], pf::Zustand z) {
    if (!an) return;
    z.sitzung = pruefer->sitzung();
    uint8_t puffer[pf::MAX_LAENGE];
    size_t n = pf::kodiere_zustand(schluessel, z, puffer, sizeof(puffer));
    if (n == 0) return;
    als_peer(mac);
    esp_now_send(mac, puffer, n);
}

}  // namespace pult
