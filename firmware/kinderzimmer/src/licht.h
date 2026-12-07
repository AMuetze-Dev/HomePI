#pragma once
// WS2812B, gemeinsam im Gehaeuse (nicht unter den Knoepfen). Farbe, Blende
// und Helligkeitsgrenze rechnet
// das Spielgeraet; hier wird nur hinausgeschrieben.

#include "spielgeraet.h"

namespace licht {

void beginnen();
void zeigen(const kz::Spielgeraet& geraet);
// RGB-LED auf dem ESP-Board (Druckanzeige).
void bord(kz::Farbe farbe);

}  // namespace licht
