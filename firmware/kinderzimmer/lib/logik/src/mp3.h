#pragma once
// MP3-Kopf lesen. Lieder und die Abendgeschichte kommen vom Pi als MP3
// (MPEG-2, Layer III, 64 kbit/s, 24 000 Hz, mono): Als WAV fuellte eine
// Geschichte von zehn Minuten 26 MB, mehr als der ganze Flash.
//
// Den Ton dekodiert Helix (src/ton.cpp). Hier steht nur, was die Tonausgabe
// vorher wissen muss: die Abtastrate fuer den Verstaerker und wo eine Stelle
// im File liegt, wenn es nach dem Wegnehmen der Figur weitergeht.

#include <cstddef>
#include <cstdint>

namespace kz {

struct Mp3Info {
    uint32_t daten_ab = 0;  // erster Frame, nach einem ID3-Kopf
    uint16_t kbit = 0;
    uint32_t rate = 0;
    uint8_t kanaele = 0;
};

// Sucht in den ersten `n` Bytes den ersten Frame (Layer III). false: keiner.
bool mp3_lesen(const uint8_t* kopf, size_t n, Mp3Info& info);

// "RIFF" am Anfang: eine Aufnahme im alten Format, kein MP3.
bool ist_wav(const uint8_t* kopf, size_t n);

// Byte-Versatz fuer `ab_ms` bei konstanter Bitrate. Der Decoder sucht ab
// dort den naechsten Frame selbst.
uint32_t mp3_versatz(uint32_t ab_ms, uint16_t kbit);

}  // namespace kz
