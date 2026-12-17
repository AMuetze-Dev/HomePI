#pragma once
// Die Box von vorn, wie das Pult sie zeichnet: acht runde Knoepfe in zwei
// Gruppen um den Stern, rosa und blaue Kappen wie am echten Geraet.
//
//   oben   6 5   1 2
//   unten  7 8   4 3
//
// Die LEDs sitzen nicht in den Knoepfen, sondern alle im Stern. Welcher
// Knopf welcher ist, zeigt das Pult deshalb selbst: Ein Druck an der Box
// leuchtet dort kurz auf.

#include <cstdint>

#include "pultfunk.h"

namespace ep {

struct Knopfplatz {
    uint8_t nummer;
    int16_t x, y;  // Mitte, in Bildschirmpunkten (320 x 240, quer)
    bool rosa;     // sonst blau
};

constexpr int16_t KNOPF_RADIUS = 21;
constexpr int16_t STERN_X = 160;
constexpr int16_t STERN_Y = 112;

// Die acht Plaetze, oben links beginnend.
const Knopfplatz* plaetze();
const Knopfplatz& platz(uint8_t nummer);
// Knopfnummer unter dem Finger, 0 = keiner. Etwas Rand zaehlt mit.
uint8_t knopf_bei(int x, int y);

// Welches Spiel ein Knopfdruck gerade bedient, wie im Spielgeraet:
// gewaehlt ist gewaehlt; bei "alle" Licht und Klang, sonst Stimmen.
// SPIEL_ALLE = keines (die Knoepfe haben in diesem Spiel nichts zu sagen).
uint8_t knopfspiel(uint8_t gewaehlt, uint8_t spiele_aktiv);

// Ein Druck an der Box, den das Pult kurz zeigt.
class Druck {
   public:
    static constexpr uint32_t LEUCHTEN_MS = 1500;
    void aufnehmen(const pf::Zustand& z, uint32_t jetzt);
    uint8_t leuchtet(uint32_t jetzt) const;  // Knopfnummer, 0 = keiner

   private:
    bool kennt_ = false;
    uint32_t nr_ = 0;
    uint8_t knopf_ = 0;
    uint32_t seit_ = 0;
};

}  // namespace ep
