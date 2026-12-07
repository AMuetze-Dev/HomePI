#pragma once
// Lautstaerke. `lautstaerke_max` ist eine harte Obergrenze: Die Samples
// werden linear mit hoechstens `prozent / 100` multipliziert. Die Leistung
// am Lautsprecher steigt mit dem Quadrat der Amplitude, liegt also immer
// unter der Grenze, nie darueber.

#include <cstddef>
#include <cstdint>

namespace kz {

// Faktor in Q15 (32767 = 1,0). Ueber 100 Prozent wird auf 100 gekappt.
uint16_t faktor_q15(uint16_t prozent);

int16_t skaliere(int16_t sample, uint16_t faktor);
void skaliere_puffer(int16_t* samples, size_t anzahl, uint16_t faktor);

// Weicher Einsatz: Die ersten `rampe` Samples einer Wiedergabe steigen von 0
// auf voll. `schon` = wie viele Samples vor diesem Block schon liefen. Setzt
// der Ton mitten in einer Datei ein (Kuckuck), knackt es sonst.
void einblenden(int16_t* samples, size_t anzahl, uint32_t schon, uint32_t rampe);

// Byte-Versatz im data-Block fuer eine Stelle in ms (Format 1: 22 050 Hz,
// mono, 16 Bit), auf ganze Samples gerundet. Hinter dem Ende: 0.
uint32_t bytes_ab_ms(uint32_t ms, uint32_t daten_bytes);

// Probeton: ein kurzer, weich ein- und ausgeblendeter Sinus ohne Datei. Er
// macht hoerbar, wie laut das Geraet nach einer Aenderung am Pult ist. Selbst
// nur halb ausgesteuert; die Lautstaerkegrenze kommt wie bei allem dazu.
constexpr uint32_t PROBETON_MS = 300;
constexpr uint32_t PROBETON_HZ = 660;
uint32_t probeton_samples();
// `ab`: Sample-Nummer im Ton, `anzahl`: wie viele ab dort.
void probeton(int16_t* aus, size_t anzahl, uint32_t ab);

}  // namespace kz
