#pragma once
// Ton ueber I2S an den MAX98357A. Eine eigene Aufgabe liest die Dateien aus
// dem Flash, deckelt die Lautstaerke und schiebt die Samples hinaus; die
// Hauptschleife bleibt dabei frei fuer Knoepfe und Licht. Kurze Aufnahmen
// sind WAV (22 050 Hz), Lieder und die Abendgeschichte MP3 (24 000 Hz, Helix).

#include <cstdint>
#include <string>
#include <vector>

namespace ton {

void beginnen();

// Bricht Laufendes ab und spielt `pfade` nacheinander. Fehlt eine Datei,
// geht es mit der naechsten weiter. `lautstaerke` in Prozent, Obergrenze.
// `ab_ms`: die erste Datei ab dieser Stelle. `schleife`: die erste Datei
// immer wieder, bis ein neuer Auftrag kommt (Kuckuck).
void spielen(uint32_t nr, const std::vector<std::string>& pfade, uint8_t lautstaerke,
             uint32_t ab_ms = 0, bool schleife = false);
void stoppen();
// Kurzer Ton ohne Datei, in dieser Lautstaerke (Prozent, Obergrenze).
void probeton(uint8_t lautstaerke);

// Ende einer Wiedergabe, die nicht abgebrochen wurde. true, solange es welche gibt.
bool fertig(uint32_t& nr);

}  // namespace ton
