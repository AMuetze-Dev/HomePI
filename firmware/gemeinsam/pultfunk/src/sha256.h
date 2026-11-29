#pragma once
// SHA-256 und HMAC-SHA256, ohne Abhaengigkeiten. Auf dem ESP32 gaebe es
// mbedtls, auf dem PC fuer die Tests nicht; so rechnen beide gleich.

#include <cstddef>
#include <cstdint>

namespace pf {

void sha256(const uint8_t* daten, size_t n, uint8_t aus[32]);
void hmac_sha256(const uint8_t* schluessel, size_t schluessel_n, const uint8_t* daten, size_t n,
                 uint8_t aus[32]);

}  // namespace pf
