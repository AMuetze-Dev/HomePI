#include "pult.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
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

// Funkstatistik, alle 30 s ins Log, solange ein Pult funkt. Gezaehlt wird in
// der WLAN-Aufgabe, gelesen in der Hauptschleife: einzelne Woerter, kein Lock.
volatile uint32_t zahl_empfangen = 0;
volatile uint32_t zahl_gesendet_ok = 0;
volatile uint32_t zahl_gesendet_fehler = 0;
uint32_t zahl_gueltig = 0;
uint32_t zahl_hallo = 0;
uint32_t zahl_befehl = 0;
uint32_t statistik_seit = 0;

void gesendet(const uint8_t*, esp_now_send_status_t status) {
    if (status == ESP_NOW_SEND_SUCCESS)
        zahl_gesendet_ok = zahl_gesendet_ok + 1;
    else
        zahl_gesendet_fehler = zahl_gesendet_fehler + 1;
}

// Laeuft in der WLAN-Aufgabe: nur kopieren, nichts entscheiden.
void empfangen(const uint8_t* mac, const uint8_t* daten, int laenge) {
    zahl_empfangen = zahl_empfangen + 1;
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
    esp_now_register_send_cb(gesendet);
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
        ++zahl_gueltig;
        if (m.typ == pf::Typ::hallo) ++zahl_hallo;
        if (m.typ == pf::Typ::befehl) ++zahl_befehl;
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

void statistik(uint32_t jetzt) {
    if (!an || jetzt - statistik_seit < 30000) return;
    statistik_seit = jetzt;
    uint32_t empfangen_jetzt = zahl_empfangen;
    if (empfangen_jetzt == 0 && zahl_gesendet_ok + zahl_gesendet_fehler == 0) return;
    uint8_t kanal = 0;
    wifi_second_chan_t zweiter;
    esp_wifi_get_channel(&kanal, &zweiter);
    wifi_ps_type_t sparen = WIFI_PS_NONE;
    esp_wifi_get_ps(&sparen);
    logbuch::schreibe(
        "[pult] 30 s: %u empfangen, %u gueltig (%u hallo, %u befehl), Antworten %u ok / %u "
        "fehlgeschlagen, Kanal %u, Stromsparen %s\n",
        static_cast<unsigned>(empfangen_jetzt), static_cast<unsigned>(zahl_gueltig),
        static_cast<unsigned>(zahl_hallo), static_cast<unsigned>(zahl_befehl),
        static_cast<unsigned>(zahl_gesendet_ok), static_cast<unsigned>(zahl_gesendet_fehler),
        static_cast<unsigned>(kanal), sparen == WIFI_PS_NONE ? "aus" : "an");
    zahl_empfangen = 0;
    zahl_gesendet_ok = 0;
    zahl_gesendet_fehler = 0;
    zahl_gueltig = zahl_hallo = zahl_befehl = 0;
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

void antworte_liste(const uint8_t mac[6], const pf::Liste& l) {
    if (!an) return;
    uint8_t puffer[pf::MAX_LAENGE];
    size_t n = pf::kodiere_liste(schluessel, l, puffer, sizeof(puffer));
    if (n == 0) return;
    als_peer(mac);
    esp_now_send(mac, puffer, n);
}

}  // namespace pult
