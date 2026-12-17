#pragma once
// ESP-NOW zum Spielgeraet. Das Pult ruft "hallo", erst auf jedem Kanal der
// Reihe nach, dann einmal je Sekunde auf dem gefundenen.

#include <cstdint>

#include "pultfunk.h"

namespace funk {

constexpr uint32_t HALLO_MS = 1000;

// false ohne gueltigen PULT_SCHLUESSEL oder wenn ESP-NOW nicht startet.
bool beginnen();
void schritt(uint32_t jetzt, bool verbunden);
// Naechste gueltige Nachricht vom Spielgeraet: ein Zustand oder eine Seite
// der Aufnahmeliste. false, wenn nichts mehr wartet.
bool naechste(pf::Nachricht& aus);
void senden(const pf::Befehl& b);
uint8_t kanal();

}  // namespace funk
