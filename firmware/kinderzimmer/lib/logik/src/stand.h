#pragma once
// Der Stand: alles, was das Geraet vom Pi braucht, um allein zu spielen.
// Er kommt als Manifest (GET /kinderzimmer/geraet/stand, Format 1) und liegt
// im Flash, damit das Geraet ohne Pi mit dem letzten Stand weiterspielt.

#include <cstdint>
#include <string>
#include <vector>

#include "farbe.h"

namespace kz {

constexpr int FORMAT = 1;

struct Knopf {
    uint8_t nummer = 0;
    Farbe farbe;
    std::string klang;   // Licht und Klang: Aufnahme-ID, leer = kein Klang
    std::string stimme;  // Vertraute Stimmen: Aufnahme-ID, leer = nur Licht
    std::string symbol;  // Name des Plaettchens darauf; es haelt den Klang fest
    std::string plaettchen;     // Kennung des Plaettchens, leer = keines
    std::string eigener_klang;  // Klang ohne Plaettchen (zum Umstecken am Pult)
};

// Ein Plaettchen mit Bild (Magnet, austauschbar). Steckt es auf einem Knopf,
// gilt dessen Klang bei Licht und Klang und Hoer und finde.
struct Plaettchen {
    std::string id;
    std::string name;
    std::string klang;  // Aufnahme-ID oder leer
};

struct Figur {
    std::string uid;  // gross, ohne Trenner
    std::string name;
    std::string art;     // familie, tier, ... (wie beim Pi)
    std::string stimme;  // Aufnahme-ID oder leer
    std::string klang;   // Aufnahme-ID oder leer
};

struct Datei {
    std::string id;
    std::string sha256;  // klein geschrieben
    uint32_t bytes = 0;
    uint32_t dauer_ms = 0;
    std::string titel;    // fuers Elternpult
    bool stimme = false;  // sonst ein Klang
    bool mp3 = false;     // Lieder und die Abendgeschichte; sonst WAV
};

struct Stand {
    std::string stand;  // leer = noch nie abgeglichen
    uint8_t lautstaerke_max = 40;
    uint8_t helligkeit_max = 40;
    uint16_t ruhe_nach_min = 10;
    std::string startspiel = "licht-und-klang";
    std::vector<std::string> spiele_aktiv;
    std::vector<Knopf> knoepfe;
    std::vector<Figur> figuren;
    std::vector<Datei> dateien;
    std::vector<Plaettchen> symbole;
    std::string lob;  // Hoer und finde: nach dem richtigen Knopf, leer = nur Licht
    // Die Gute-Nacht-Geschichte fuer heute Abend (eine Datei aus `dateien`),
    // leer = keine ausgesucht. Die Figur der Art "geschichte" spielt sie.
    std::string abend;

    bool spiel_aktiv(const std::string& id) const;
    const Knopf* knopf(uint8_t nummer) const;
    const Figur* figur(const std::string& uid) const;  // gross oder klein
    const Datei* datei(const std::string& id) const;
    const Plaettchen* plaettchen(const std::string& id) const;
};

enum class LeseErgebnis { ok, kaputt, format_zu_neu };

// Bei allem ausser `ok` bleibt `aus` unberuehrt: Ein kaputtes oder zu
// neues Manifest ersetzt nie einen guten Stand.
LeseErgebnis stand_lesen(const std::string& json, Stand& aus);

// Erster Start ohne Pi: die Voreinstellungen des Pi (ein Knopf, Bernstein,
// kein Klang). Das Licht geht damit schon, der Ton kommt mit dem Abgleich.
Stand stand_vorgabe();

}  // namespace kz
