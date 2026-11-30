#include "pultfunk.h"

#include <cstring>

#include "sha256.h"

namespace pf {

namespace {

constexpr size_t KOPF = 4;  // 'K' 'Z' VERSION TYP

// Schreibt fortlaufend in einen Puffer; merkt sich, ob er reichte.
struct Schreiber {
    uint8_t* p;
    size_t max;
    size_t n = 0;
    bool ok = true;

    void u8(uint8_t x) {
        if (n + 1 > max) {
            ok = false;
            return;
        }
        p[n++] = x;
    }
    void u16(uint16_t x) {
        u8(static_cast<uint8_t>(x));
        u8(static_cast<uint8_t>(x >> 8));
    }
    void u32(uint32_t x) {
        for (int i = 0; i < 4; ++i) u8(static_cast<uint8_t>(x >> (8 * i)));
    }
    void text(const char* s, size_t feste_laenge) {
        size_t l = std::strlen(s);
        for (size_t i = 0; i < feste_laenge; ++i) u8(i < l ? static_cast<uint8_t>(s[i]) : 0);
    }
};

struct Leser {
    const uint8_t* p;
    size_t n;
    size_t pos = 0;
    bool ok = true;

    uint8_t u8() {
        if (pos + 1 > n) {
            ok = false;
            return 0;
        }
        return p[pos++];
    }
    uint16_t u16() {
        uint16_t a = u8();
        return static_cast<uint16_t>(a | (u8() << 8));
    }
    uint32_t u32() {
        uint32_t x = 0;
        for (int i = 0; i < 4; ++i) x |= uint32_t(u8()) << (8 * i);
        return x;
    }
    void text(char* aus, size_t feste_laenge) {
        for (size_t i = 0; i < feste_laenge; ++i) aus[i] = static_cast<char>(u8());
        aus[feste_laenge - 1] = '\0';
    }
};

void schreibe_vorgaben(Schreiber& s, const Vorgaben& v) {
    s.u8(static_cast<uint8_t>((v.stumm ? 1 : 0) | (v.licht_aus ? 2 : 0)));
    s.u8(v.lautstaerke);
    s.u8(v.helligkeit);
    s.u8(v.spiel);
}

Vorgaben lies_vorgaben(Leser& l) {
    Vorgaben v;
    uint8_t schalter = l.u8();
    v.stumm = (schalter & 1) != 0;
    v.licht_aus = (schalter & 2) != 0;
    v.lautstaerke = l.u8();
    v.helligkeit = l.u8();
    v.spiel = l.u8();
    return v;
}

void kopf(Schreiber& s, Typ typ) {
    s.u8('K');
    s.u8('Z');
    s.u8(VERSION);
    s.u8(static_cast<uint8_t>(typ));
}

size_t unterschreiben(const Schluessel& k, Schreiber& s) {
    if (!s.ok || s.n + SIGNATUR > s.max) return 0;
    uint8_t mac[32];
    hmac_sha256(k.bytes, sizeof(k.bytes), s.p, s.n, mac);
    std::memcpy(s.p + s.n, mac, SIGNATUR);
    return s.n + SIGNATUR;
}

// Vergleich in fester Zeit, damit die Laufzeit nichts ueber die Signatur verraet.
bool gleich(const uint8_t* a, const uint8_t* b, size_t n) {
    uint8_t d = 0;
    for (size_t i = 0; i < n; ++i) d |= static_cast<uint8_t>(a[i] ^ b[i]);
    return d == 0;
}

int ziffer(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

}  // namespace

const char* spiel_name(uint8_t nummer) {
    switch (nummer) {
        case SPIEL_LICHT_UND_KLANG:
            return "licht-und-klang";
        case SPIEL_STIMMEN:
            return "stimmen";
        case SPIEL_KUCKUCK:
            return "kuckuck";
        case SPIEL_TIERLAUTE:
            return "tierlaute";
        default:
            return "";
    }
}

const char* ereignis_name(uint8_t art) {
    switch (art) {
        case EREIGNIS_START:
            return "Start";
        case EREIGNIS_KNOPF:
            return "Knopf";
        case EREIGNIS_FIGUR_AUF:
            return "Figur auf";
        case EREIGNIS_FIGUR_AB:
            return "Figur ab";
        case EREIGNIS_SPIEL:
            return "Spiel";
        case EREIGNIS_RUHE:
            return "Ruhe";
        case EREIGNIS_ABGLEICH:
            return "Abgleich";
        default:
            return "";
    }
}

uint8_t spiel_nummer(const char* name) {
    if (name == nullptr) return SPIEL_ALLE;
    if (std::strcmp(name, "licht-und-klang") == 0) return SPIEL_LICHT_UND_KLANG;
    if (std::strcmp(name, "stimmen") == 0) return SPIEL_STIMMEN;
    if (std::strcmp(name, "kuckuck") == 0) return SPIEL_KUCKUCK;
    if (std::strcmp(name, "tierlaute") == 0) return SPIEL_TIERLAUTE;
    return SPIEL_ALLE;
}

bool schluessel_lesen(const char* hex, Schluessel& aus) {
    if (hex == nullptr || std::strlen(hex) != 32) return false;
    Schluessel k;
    for (int i = 0; i < 16; ++i) {
        int hoch = ziffer(hex[2 * i]);
        int tief = ziffer(hex[2 * i + 1]);
        if (hoch < 0 || tief < 0) return false;
        k.bytes[i] = static_cast<uint8_t>(hoch * 16 + tief);
    }
    aus = k;
    return true;
}

size_t kodiere_hallo(const Schluessel& k, uint8_t* aus, size_t max) {
    Schreiber s{aus, max};
    kopf(s, Typ::hallo);
    return unterschreiben(k, s);
}

size_t kodiere_zustand(const Schluessel& k, const Zustand& z, uint8_t* aus, size_t max) {
    Schreiber s{aus, max};
    kopf(s, Typ::zustand);
    s.u32(z.sitzung);
    s.u32(z.start);
    s.u32(z.laufzeit_s);
    s.u8(static_cast<uint8_t>((z.wlan ? 1 : 0) | (z.pi ? 2 : 0) | (z.ruht ? 4 : 0) |
                              (z.spielt ? 8 : 0)));
    s.u8(static_cast<uint8_t>(z.rssi));
    s.u32(z.sek_seit_pi);
    s.u16(z.puffer);
    s.u8(z.spiel_jetzt);
    s.u8(z.spiele_aktiv);
    s.u8(z.lautstaerke_max);
    s.u8(z.helligkeit_max);
    schreibe_vorgaben(s, z.vorgaben);
    s.text(z.stand, sizeof(z.stand));
    s.text(z.firmware, sizeof(z.firmware));
    s.u32(z.uhrzeit);
    s.text(z.figur, sizeof(z.figur));
    s.u32(z.letztes.nr);
    s.u8(z.letztes.art);
    s.u8(z.letztes.knopf);
    s.text(z.letztes.text, sizeof(z.letztes.text));
    return unterschreiben(k, s);
}

size_t kodiere_befehl(const Schluessel& k, const Befehl& b, uint8_t* aus, size_t max) {
    Schreiber s{aus, max};
    kopf(s, Typ::befehl);
    s.u32(b.sitzung);
    s.u32(b.nr);
    s.u8(static_cast<uint8_t>(b.art));
    schreibe_vorgaben(s, b.vorgaben);
    return unterschreiben(k, s);
}

bool dekodiere(const Schluessel& k, const uint8_t* daten, size_t n, Nachricht& aus) {
    if (daten == nullptr || n < KOPF + SIGNATUR || n > MAX_LAENGE) return false;
    uint8_t mac[32];
    hmac_sha256(k.bytes, sizeof(k.bytes), daten, n - SIGNATUR, mac);
    if (!gleich(mac, daten + n - SIGNATUR, SIGNATUR)) return false;
    if (daten[0] != 'K' || daten[1] != 'Z' || daten[2] != VERSION) return false;

    Leser l{daten + KOPF, n - SIGNATUR - KOPF};
    Nachricht m;
    m.typ = static_cast<Typ>(daten[3]);
    switch (m.typ) {
        case Typ::hallo:
            break;
        case Typ::zustand: {
            Zustand& z = m.zustand;
            z.sitzung = l.u32();
            z.start = l.u32();
            z.laufzeit_s = l.u32();
            uint8_t schalter = l.u8();
            z.wlan = (schalter & 1) != 0;
            z.pi = (schalter & 2) != 0;
            z.ruht = (schalter & 4) != 0;
            z.spielt = (schalter & 8) != 0;
            z.rssi = static_cast<int8_t>(l.u8());
            z.sek_seit_pi = l.u32();
            z.puffer = l.u16();
            z.spiel_jetzt = l.u8();
            z.spiele_aktiv = l.u8();
            z.lautstaerke_max = l.u8();
            z.helligkeit_max = l.u8();
            z.vorgaben = lies_vorgaben(l);
            l.text(z.stand, sizeof(z.stand));
            l.text(z.firmware, sizeof(z.firmware));
            z.uhrzeit = l.u32();
            l.text(z.figur, sizeof(z.figur));
            z.letztes.nr = l.u32();
            z.letztes.art = l.u8();
            z.letztes.knopf = l.u8();
            l.text(z.letztes.text, sizeof(z.letztes.text));
            break;
        }
        case Typ::befehl: {
            Befehl& b = m.befehl;
            b.sitzung = l.u32();
            b.nr = l.u32();
            uint8_t art = l.u8();
            if (art != static_cast<uint8_t>(Befehlsart::vorgaben) &&
                art != static_cast<uint8_t>(Befehlsart::ruhe))
                return false;
            b.art = static_cast<Befehlsart>(art);
            b.vorgaben = lies_vorgaben(l);
            break;
        }
        default:
            return false;
    }
    // Zu kurz oder zu lang fuer seinen Typ: verworfen.
    if (!l.ok || l.pos != l.n) return false;
    aus = m;
    return true;
}

bool Befehlspruefer::annehmen(const Befehl& b) {
    if (b.sitzung != sitzung_ || b.nr <= letzte_nr_) return false;
    letzte_nr_ = b.nr;
    return true;
}

}  // namespace pf
