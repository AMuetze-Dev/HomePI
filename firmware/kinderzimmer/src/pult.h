#pragma once
// Funk zum Elternpult (ESP-NOW). Das Pult ist ein eigenes Geraet mit
// Display, ausser Reichweite des Kindes. Es ruft "hallo", das Spielgeraet
// antwortet mit seinem Zustand; Befehle vom Pult gelten nur mit gueltiger
// Signatur, aus der laufenden Sitzung und mit neuer Nummer.
//
// Ohne PULT_SCHLUESSEL in secrets.h bleibt der Funk aus.

#include <cstdint>

#include "pultfunk.h"

namespace pult {

// Nach WiFi.mode(WIFI_STA). false, wenn kein Schluessel da ist oder
// ESP-NOW nicht startet.
bool beginnen();

struct Eingang {
    bool hallo = false;
    bool befehl = false;
    pf::Befehl b;
    uint8_t mac[6] = {};
};

// Naechste gueltige Nachricht vom Pult. Ungueltiges wird still verworfen.
bool naechste(Eingang& e);

// Zustand an das Pult. `z.sitzung` setzt diese Datei.
void antworte(const uint8_t mac[6], pf::Zustand z);

// Eine Seite der Aufnahmeliste an das Pult.
void antworte_liste(const uint8_t mac[6], const pf::Liste& l);

// Alle 30 s eine Zeile Funkstatistik ins Log, solange ein Pult funkt.
void statistik(uint32_t jetzt);

}  // namespace pult
