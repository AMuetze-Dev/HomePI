#pragma once
// Log, das nie aufhaelt.
//
// Ueber die USB-Buchse blieb das Geraet haengen: Las am PC niemand mit,
// wartete eine Logzeile, und mit ihr jede Aufgabe, die gerade schrieb, auch
// die Hauptschleife. Hier legt jede Aufgabe ihre Zeile nur in eine
// Warteschlange (ohne zu warten). Eine eigene Aufgabe mit niedrigster
// Prioritaet schreibt hinaus. Haengt die Schnittstelle, haengt nur sie;
// volle Warteschlange = Zeile faellt weg.

namespace logbuch {

void beginnen();
void schreibe(const char* format, ...) __attribute__((format(printf, 1, 2)));

}  // namespace logbuch
