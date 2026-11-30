#include "druckanzeige.h"

namespace kz {

void Druckanzeige::schritt(bool gedrueckt, uint32_t jetzt) {
    uint32_t dt = begonnen_ ? jetzt - letzter_ : 0;
    // Wie beim Spielgeraet: Eine lange Luecke wird kein Sprung.
    if (dt > 50) dt = 50;
    begonnen_ = true;
    letzter_ = jetzt;
    blende_.ziel(gedrueckt ? 255 : 0, gedrueckt ? AN_MS : AUS_MS);
    blende_.schritt(dt);
}

Farbe Druckanzeige::farbe() const {
    return gedimmt(FARBE, HELLIGKEIT, blende_.stufe());
}

}  // namespace kz
