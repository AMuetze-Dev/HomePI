#pragma once
// Wann der MAX98357A an- und abgeschaltet wird (SD-Pin).
//
// Aus in der Stille, damit nichts rauscht. Aber: Nach dem Einschalten laeuft
// er kurz an, und Samples in dieser Zeit klingen verzerrt. Darum Stille
// vorweg (VORLAUF_MS) und nach einem Ton noch NACHLAUF_MS an, damit
// schnelles Nachdruecken nicht jedes Mal neu anlaeuft.

#include <cstdint>

namespace kz {

class Verstaerker {
   public:
    static constexpr uint32_t VORLAUF_MS = 40;
    static constexpr uint32_t NACHLAUF_MS = 3000;

    // Ein Ton beginnt. Liefert, wie viele ms Stille vorweg gespielt werden.
    uint32_t beginne(uint32_t jetzt);
    // Der Ton ist zu Ende (nicht abgebrochen).
    void ende(uint32_t jetzt);
    // true = jetzt abschalten (Nachlauf vorbei, kein Ton).
    bool abschalten(uint32_t jetzt);
    // Stopp oder Ruhe: sofort aus.
    void sofort_aus();
    bool an() const { return an_; }

   private:
    bool an_ = false;
    bool spielt_ = false;
    uint32_t ende_ = 0;
};

}  // namespace kz
