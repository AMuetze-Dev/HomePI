#pragma once
// Die Aufnahmen, die das Spielgeraet kennt, in seiner Reihenfolge. Das Pult
// holt sie seitenweise (acht je Nachricht) und haelt sie, bis sich die
// Kennung im Zustand aendert: dann hat der Pi etwas aufgenommen oder geloescht.

#include <cstddef>
#include <cstdint>

#include "pultfunk.h"

namespace ep {

class Aufnahmen {
   public:
    static constexpr size_t MAX = 254;            // mehr zaehlt der Funk nicht
    static constexpr uint32_t NOCHMAL_MS = 600;   // Antwort verloren? neu fragen

    void aufnehmen(const pf::Liste& l);
    // Fehlt noch etwas von der Liste `kennung` mit `gesamt` Eintraegen?
    // Dann true und die Seite, ab der gefragt wird - hoechstens alle NOCHMAL_MS.
    bool anfrage(uint16_t kennung, uint8_t gesamt, uint32_t jetzt, uint8_t& ab);
    bool vollstaendig(uint16_t kennung) const;

    uint8_t anzahl() const { return da_; }
    const pf::Listeneintrag& eintrag(uint8_t i) const { return e_[i]; }
    // Alle Eintraege, die passende Art zuerst, sonst in Listenfolge.
    size_t reihenfolge(bool stimmen_zuerst, uint8_t* aus, size_t max) const;

   private:
    void neu(uint16_t kennung, uint8_t gesamt);

    pf::Listeneintrag e_[MAX];
    uint16_t kennung_ = 0;
    bool kennt_ = false;
    uint8_t gesamt_ = 0;
    uint8_t da_ = 0;  // so viele von vorn sind angekommen
    bool gefragt_ = false;
    uint32_t gefragt_um_ = 0;
};

}  // namespace ep
