#pragma once
// Druckanzeige: Die RGB-LED auf dem ESP-Board leuchtet, solange ein Knopf
// gedrueckt ist. Sie dient zum Pruefen der Verdrahtung und sitzt spaeter im
// Gehaeuse. Trotzdem gilt hier, was fuer alles Licht am Geraet gilt: nur
// ueberblenden, nie springen, und gedeckelt.

#include <cstdint>

#include "blende.h"
#include "farbe.h"

namespace kz {

class Druckanzeige {
   public:
    static constexpr uint32_t AN_MS = 150;
    static constexpr uint32_t AUS_MS = 400;
    static constexpr uint8_t HELLIGKEIT = 20;  // Prozent
    static constexpr Farbe FARBE = {0xFF, 0xB0, 0x00};  // Bernstein, wie Knopf 1

    // `gedrueckt`: irgendein Knopf liegt gerade (entprellt) gedrueckt.
    void schritt(bool gedrueckt, uint32_t jetzt);
    Farbe farbe() const;

   private:
    Blende blende_;
    uint32_t letzter_ = 0;
    bool begonnen_ = false;
};

}  // namespace kz
