#pragma once
// Die letzten Ereignisse des Spielgeraets, fuer die Seite "Zustand".
//
// Das Spielgeraet meldet im Zustand nur sein letztes Ereignis, einmal je
// Sekunde. Der Verlauf sammelt daraus, was neu ist. Mehrere Ereignisse in
// derselben Sekunde erscheinen deshalb nur mit dem letzten; das Tagebuch
// auf dem Pi hat alle.

#include <cstddef>
#include <cstdint>

#include "pultfunk.h"

namespace ep {

struct Eintrag {
    uint32_t start = 0;
    uint32_t nr = 0;
    uint32_t uhrzeit = 0;  // 0 = unbekannt
    uint8_t art = pf::EREIGNIS_KEINES;
    uint8_t knopf = 0;
    char text[21] = {};
};

class Verlauf {
   public:
    static constexpr size_t GROESSE = 6;

    void aufnehmen(const pf::Zustand& z);
    size_t anzahl() const { return anzahl_; }
    // 0 = das neueste.
    const Eintrag& eintrag(size_t i) const;

   private:
    Eintrag e_[GROESSE];
    size_t anzahl_ = 0;
};

}  // namespace ep
