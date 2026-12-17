#include "box.h"

namespace ep {

namespace {

constexpr int16_t LINKS_A = 72, LINKS_B = 124, RECHTS_A = 196, RECHTS_B = 248;
constexpr int16_t OBEN = 85, UNTEN = 139;

const Knopfplatz PLAETZE[8] = {
    {6, LINKS_A, OBEN, true},   {5, LINKS_B, OBEN, false},  {1, RECHTS_A, OBEN, false},
    {2, RECHTS_B, OBEN, true},  {7, LINKS_A, UNTEN, false}, {8, LINKS_B, UNTEN, true},
    {4, RECHTS_A, UNTEN, true}, {3, RECHTS_B, UNTEN, false},
};

bool aktiv(uint8_t spiel, uint8_t maske) {
    return spiel != pf::SPIEL_ALLE && (maske & (1 << (spiel - 1))) != 0;
}

}  // namespace

const Knopfplatz* plaetze() {
    return PLAETZE;
}

const Knopfplatz& platz(uint8_t nummer) {
    for (const auto& p : PLAETZE)
        if (p.nummer == nummer) return p;
    return PLAETZE[0];
}

uint8_t knopf_bei(int x, int y) {
    constexpr int r = KNOPF_RADIUS + 6;
    for (const auto& p : PLAETZE) {
        int dx = x - p.x, dy = y - p.y;
        if (dx * dx + dy * dy <= r * r) return p.nummer;
    }
    return 0;
}

uint8_t knopfspiel(uint8_t gewaehlt, uint8_t spiele_aktiv) {
    if (gewaehlt != pf::SPIEL_ALLE) {
        bool knopfspiel = gewaehlt == pf::SPIEL_LICHT_UND_KLANG || gewaehlt == pf::SPIEL_STIMMEN ||
                          gewaehlt == pf::SPIEL_FINDEN;
        return knopfspiel && aktiv(gewaehlt, spiele_aktiv) ? gewaehlt : pf::SPIEL_ALLE;
    }
    if (aktiv(pf::SPIEL_LICHT_UND_KLANG, spiele_aktiv)) return pf::SPIEL_LICHT_UND_KLANG;
    if (aktiv(pf::SPIEL_STIMMEN, spiele_aktiv)) return pf::SPIEL_STIMMEN;
    return pf::SPIEL_ALLE;
}

void Druck::aufnehmen(const pf::Zustand& z, uint32_t jetzt) {
    bool neu = !kennt_ || z.letztes.nr != nr_;
    // Beim ersten Kontakt ist das letzte Ereignis alt: merken, nicht zeigen.
    if (neu && kennt_ && z.letztes.art == pf::EREIGNIS_KNOPF && z.letztes.knopf != 0) {
        knopf_ = z.letztes.knopf;
        seit_ = jetzt;
    }
    kennt_ = true;
    nr_ = z.letztes.nr;
}

uint8_t Druck::leuchtet(uint32_t jetzt) const {
    if (knopf_ == 0 || jetzt - seit_ >= LEUCHTEN_MS) return 0;
    return knopf_;
}

}  // namespace ep
