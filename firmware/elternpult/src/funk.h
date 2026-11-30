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
// Ein gueltiger Zustand vom Spielgeraet seit dem letzten Aufruf.
bool zustand(pf::Zustand& aus);
void senden(const pf::Befehl& b);
uint8_t kanal();

}  // namespace funk
