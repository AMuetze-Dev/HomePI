#pragma once
// Ein Ereignis als festes Paket fuer die FreeRTOS-Warteschlange zwischen
// Hauptschleife und Netz. Sie kopiert Bytes, std::string geht darin nicht.
//
// Ein neues Feld in Ereignis gehoert auch hierher, sonst kommt es nie beim
// Pi an: Ohne `aufnahme` hiess dort jede Belegung vom Pult "geleert".

#include <cstdint>
#include <cstring>
#include <string>

#include "protokoll.h"

namespace kz {

struct Paket {
    uint32_t start, nr, ms;
    Art art;
    uint8_t knopf;
    char zeit[32];
    char uid[24];
    char spiel[44];
    char aufnahme[40];  // UUID: 36 Zeichen
    char symbol[40];
};

template <size_t N>
void in_feld(char (&feld)[N], const std::string& text) {
    std::strncpy(feld, text.c_str(), N - 1);
}

inline Paket packen(const Ereignis& e) {
    Paket p;
    std::memset(&p, 0, sizeof(p));
    p.start = e.start;
    p.nr = e.nr;
    p.ms = e.ms;
    p.art = e.art;
    p.knopf = e.knopf;
    in_feld(p.zeit, e.zeit);
    in_feld(p.uid, e.uid);
    in_feld(p.spiel, e.spiel);
    in_feld(p.aufnahme, e.aufnahme);
    in_feld(p.symbol, e.symbol);
    return p;
}

inline Ereignis auspacken(const Paket& p) {
    Ereignis e;
    e.start = p.start;
    e.nr = p.nr;
    e.ms = p.ms;
    e.art = p.art;
    e.knopf = p.knopf;
    e.zeit = p.zeit;
    e.uid = p.uid;
    e.spiel = p.spiel;
    e.aufnahme = p.aufnahme;
    e.symbol = p.symbol;
    return e;
}

}  // namespace kz
