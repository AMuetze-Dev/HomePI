#include "aufnahmen.h"

namespace ep {

void Aufnahmen::neu(uint16_t kennung, uint8_t gesamt) {
    kennung_ = kennung;
    kennt_ = true;
    gesamt_ = gesamt > MAX ? MAX : gesamt;
    da_ = 0;
    gefragt_ = false;
}

void Aufnahmen::aufnehmen(const pf::Liste& l) {
    // Welche Liste gilt, sagt der Zustand (ueber anfrage). Eine verspaetete
    // Seite einer anderen Liste zaehlt nicht.
    if (!kennt_) neu(l.kennung, l.gesamt);
    if (l.kennung != kennung_) return;
    // Nur lueckenlos anhaengen; eine doppelte Seite schadet nicht.
    if (l.ab > da_) return;
    for (uint8_t i = 0; i < l.anzahl; ++i) {
        size_t ziel = static_cast<size_t>(l.ab) + i;
        if (ziel >= gesamt_) break;
        e_[ziel] = l.eintraege[i];
        if (ziel + 1 > da_) da_ = static_cast<uint8_t>(ziel + 1);
    }
    gefragt_ = false;
}

bool Aufnahmen::vollstaendig(uint16_t kennung) const {
    return kennt_ && kennung == kennung_ && da_ >= gesamt_;
}

bool Aufnahmen::anfrage(uint16_t kennung, uint8_t gesamt, uint32_t jetzt, uint8_t& ab) {
    if (!kennt_ || kennung != kennung_) neu(kennung, gesamt);
    if (da_ >= gesamt_) return false;
    if (gefragt_ && jetzt - gefragt_um_ < NOCHMAL_MS) return false;
    gefragt_ = true;
    gefragt_um_ = jetzt;
    ab = da_;
    return true;
}

size_t Aufnahmen::reihenfolge(bool stimmen_zuerst, uint8_t* aus, size_t max) const {
    size_t n = 0;
    for (int runde = 0; runde < 2; ++runde) {
        bool gesucht = runde == 0 ? stimmen_zuerst : !stimmen_zuerst;
        for (uint8_t i = 0; i < da_ && n < max; ++i)
            if (e_[i].stimme == gesucht) aus[n++] = i;
    }
    return n;
}

}  // namespace ep
