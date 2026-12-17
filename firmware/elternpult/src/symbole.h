#pragma once
// Farben und Symbole des Elternpults, im Stil der Box: warmes Weiss, rosa und
// hellblaue Kappen, ein gelber Stern. Gezeichnet mit geglaetteten Formen,
// ohne Bilddateien - so bleibt jedes Symbol in jeder Groesse scharf.

#define LGFX_USE_V1
#include <LovyanGFX.hpp>

namespace sym {

struct Farben {
    uint32_t grund, karte, schatten, linie, gitter, sockel;
    uint32_t rosa, rosa_ring, rosa_hell, blau, blau_ring, blau_hell;
    uint32_t stern, stern_hell, minze, minze_hell;
    uint32_t text, leise, gut, schlecht;
};

// Einmal nach createSprite: die Farben in der Farbtiefe des Bildes.
void farben_setzen(LGFX_Sprite& b);
const Farben& f();

// Spielsymbole, Mitte (x, y), Groesse r (etwa der Radius).
void spiel(LGFX_Sprite& b, uint8_t spiel, int x, int y, int r, uint32_t farbe);
// Belegung auf einer Kappe oder in einer Zeile.
void note(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void stimme(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void schloss(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void leer(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void haken(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void abspielen(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
// Hoer und finde: eine Lupe. Ein Plaettchen: Karte mit Rand, innen frei
// fuer den Anfangsbuchstaben.
void lupe(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void plaettchen(LGFX_Sprite& b, int x, int y, int r, uint32_t rand, uint32_t innen);
// Bedienung.
void lautsprecher(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool stumm);
void sonne(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool aus);
void mond(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, uint32_t grund);
void zurueck(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void pfeil(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe, bool hoch);
void info(LGFX_Sprite& b, int x, int y, int r, uint32_t farbe);
void stern(LGFX_Sprite& b, int x, int y, int r_aussen, int r_innen, uint32_t farbe);

// Karte mit weichem Schatten.
void karte(LGFX_Sprite& b, int x, int y, int w, int h, int r, uint32_t farbe);
// Eine Kappe der Box: Schattenring, Kappe, Glanzpunkt.
void kappe(LGFX_Sprite& b, int x, int y, int r, bool rosa, bool blass);

}  // namespace sym
