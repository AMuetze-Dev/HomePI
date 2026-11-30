#include "verlauf.h"

#include <cstring>

namespace ep {

void Verlauf::aufnehmen(const pf::Zustand& z) {
    const pf::Letztes& l = z.letztes;
    if (l.art == pf::EREIGNIS_KEINES || l.nr == 0) return;
    // Schon da? Erkannt an Start und Nummer: beides zusammen ist eindeutig.
    if (anzahl_ > 0 && e_[0].start == z.start && e_[0].nr == l.nr) return;

    for (size_t i = (anzahl_ < GROESSE ? anzahl_ : GROESSE - 1); i > 0; --i) e_[i] = e_[i - 1];
    Eintrag neu;
    neu.start = z.start;
    neu.nr = l.nr;
    neu.uhrzeit = z.uhrzeit;
    neu.art = l.art;
    neu.knopf = l.knopf;
    std::memcpy(neu.text, l.text, sizeof(neu.text));
    neu.text[sizeof(neu.text) - 1] = '\0';
    e_[0] = neu;
    if (anzahl_ < GROESSE) ++anzahl_;
}

const Eintrag& Verlauf::eintrag(size_t i) const {
    return e_[i < anzahl_ ? i : 0];
}

}  // namespace ep
