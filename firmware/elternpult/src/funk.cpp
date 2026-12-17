#include "funk.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

#include <cstring>

#include "bedienung.h"

#if __has_include("secrets.h")
#include "secrets.h"
#endif

namespace funk {

namespace {

struct Roh {
    uint8_t mac[6];
    uint8_t laenge;
    uint8_t daten[pf::MAX_LAENGE];
};

const uint8_t RUNDRUF[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

QueueHandle_t eingang = nullptr;
pf::Schluessel schluessel;
ep::Kanalsuche suche;
uint8_t kanal_ = 0;
uint32_t letztes_hallo = 0;
bool an = false;

// Funkstatistik fuer das serielle Log, alle 30 s.
volatile uint32_t zahl_empfangen = 0;
volatile uint32_t zahl_hallo_ok = 0;
volatile uint32_t zahl_hallo_fehler = 0;
uint32_t zahl_zustand = 0;
uint32_t zahl_kanalwechsel = 0;
uint32_t statistik_seit = 0;

void gesendet(const uint8_t*, esp_now_send_status_t status) {
    // Rundruf bekommt keine Bestaetigung; "ok" heisst hier: hinausgefunkt.
    if (status == ESP_NOW_SEND_SUCCESS)
        zahl_hallo_ok = zahl_hallo_ok + 1;
    else
        zahl_hallo_fehler = zahl_hallo_fehler + 1;
}

uint8_t spielgeraet[6] = {};
bool spielgeraet_bekannt = false;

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
    p.channel = 0;  // jeweils der aktuelle Kanal
    p.ifidx = WIFI_IF_STA;
    p.encrypt = false;  // signiert wird selbst
    esp_now_add_peer(&p);
}

void setze_kanal(uint8_t k) {
    if (k == kanal_) return;
    // Ohne WLAN-Verbindung laesst sich der Kanal nur so zuverlaessig stellen.
    esp_wifi_set_promiscuous(true);
    esp_wifi_set_channel(k, WIFI_SECOND_CHAN_NONE);
    esp_wifi_set_promiscuous(false);
    kanal_ = k;
    ++zahl_kanalwechsel;
}

void hallo() {
    uint8_t puffer[pf::MAX_LAENGE];
    size_t n = pf::kodiere_hallo(schluessel, puffer, sizeof(puffer));
    if (n > 0) esp_now_send(RUNDRUF, puffer, n);
}

}  // namespace

bool beginnen() {
#ifndef PULT_SCHLUESSEL
    Serial.println("[funk] kein PULT_SCHLUESSEL in secrets.h");
    return false;
#else
    if (!pf::schluessel_lesen(PULT_SCHLUESSEL, schluessel)) {
        Serial.println("[funk] PULT_SCHLUESSEL braucht 32 Hexzeichen");
        return false;
    }
    uint8_t oder = 0;
    for (uint8_t b : schluessel.bytes) oder |= b;
    if (oder == 0) {
        Serial.println("[funk] PULT_SCHLUESSEL ist noch der Beispielwert");
        return false;
    }
    WiFi.mode(WIFI_STA);
    WiFi.disconnect();
    if (esp_now_init() != ESP_OK) {
        Serial.println("[funk] ESP-NOW startet nicht");
        return false;
    }
    eingang = xQueueCreate(12, sizeof(Roh));
    esp_now_register_recv_cb(empfangen);
    esp_now_register_send_cb(gesendet);
    als_peer(RUNDRUF);
    an = true;
    Serial.printf("[funk] bereit, MAC %s\n", WiFi.macAddress().c_str());
    return true;
#endif
}

void schritt(uint32_t jetzt, bool verbunden) {
    if (!an) return;
    uint8_t k = suche.kanal(jetzt, verbunden);
    bool neuer_kanal = k != kanal_;
    setze_kanal(k);
    // Beim Suchen ein Hallo je Kanal, verbunden eins je Sekunde.
    if (neuer_kanal || jetzt - letztes_hallo >= HALLO_MS) {
        hallo();
        letztes_hallo = jetzt;
    }
    if (jetzt - statistik_seit >= 30000) {
        statistik_seit = jetzt;
        Serial.printf("[funk] 30 s: %u Zustaende empfangen (%u Pakete), %u hallo gesendet / %u "
                      "fehlgeschlagen, %u Kanalwechsel, Kanal %u, %s\n",
                      static_cast<unsigned>(zahl_zustand), static_cast<unsigned>(zahl_empfangen),
                      static_cast<unsigned>(zahl_hallo_ok), static_cast<unsigned>(zahl_hallo_fehler),
                      static_cast<unsigned>(zahl_kanalwechsel), kanal_,
                      verbunden ? "verbunden" : "sucht");
        zahl_zustand = zahl_empfangen = zahl_hallo_ok = zahl_hallo_fehler = zahl_kanalwechsel = 0;
    }
}

bool naechste(pf::Nachricht& aus) {
    if (!an) return false;
    Roh r;
    while (xQueueReceive(eingang, &r, 0) == pdTRUE) {
        pf::Nachricht m;
        if (!pf::dekodiere(schluessel, r.daten, r.laenge, m)) continue;
        if (m.typ != pf::Typ::zustand && m.typ != pf::Typ::liste) continue;
        std::memcpy(spielgeraet, r.mac, 6);
        spielgeraet_bekannt = true;
        als_peer(spielgeraet);
        if (m.typ == pf::Typ::zustand) ++zahl_zustand;
        aus = m;
        return true;
    }
    return false;
}

void senden(const pf::Befehl& b) {
    if (!an || !spielgeraet_bekannt) return;
    uint8_t puffer[pf::MAX_LAENGE];
    size_t n = pf::kodiere_befehl(schluessel, b, puffer, sizeof(puffer));
    if (n > 0) esp_now_send(spielgeraet, puffer, n);
}

uint8_t kanal() {
    return kanal_;
}

}  // namespace funk
