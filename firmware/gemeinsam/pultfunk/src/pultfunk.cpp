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
        case SPIEL_FINDEN:
            return "finden";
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
        case EREIGNIS_BELEGUNG:
            return "Belegt";
        case EREIGNIS_PLAETTCHEN:
            return "Plättchen";
        case EREIGNIS_FRAGE:
            return "Frage";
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
    if (std::strcmp(name, "finden") == 0) return SPIEL_FINDEN;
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
    s.u8(z.knoepfe);
    s.u8(z.symbole);
    for (uint8_t x : z.klang) s.u8(x);
    for (uint8_t x : z.stimme) s.u8(x);
    s.u16(z.liste_kennung);
    s.u8(z.liste_anzahl);
    for (uint8_t x : z.plaettchen) s.u8(x);
    s.u16(z.symbole_kennung);
    s.u8(z.symbole_anzahl);
    s.u8(z.frage);
    return unterschreiben(k, s);
}

size_t kodiere_befehl(const Schluessel& k, const Befehl& b, uint8_t* aus, size_t max) {
    Schreiber s{aus, max};
    kopf(s, Typ::befehl);
    s.u32(b.sitzung);
    s.u32(b.nr);
    s.u8(static_cast<uint8_t>(b.art));
    schreibe_vorgaben(s, b.vorgaben);
    s.u8(b.spiel);
    s.u8(b.knopf);
    s.u8(b.eintrag);
    s.u16(b.liste_kennung);
    return unterschreiben(k, s);
}

size_t kodiere_liste(const Schluessel& k, const Liste& l, uint8_t* aus, size_t max) {
    if (l.anzahl > LISTE_SEITE) return 0;
    Schreiber s{aus, max};
    kopf(s, Typ::liste);
    s.u8(static_cast<uint8_t>(l.art));
    s.u16(l.kennung);
    s.u8(l.ab);
    s.u8(l.gesamt);
    s.u8(l.anzahl);
    for (uint8_t i = 0; i < l.anzahl; ++i) {
        s.u8(l.eintraege[i].stimme ? 1 : 0);
        s.text(l.eintraege[i].titel, sizeof(l.eintraege[i].titel));
    }
    return unterschreiben(k, s);
}

void text_kopieren(char* ziel, size_t groesse, const char* quelle) {
    if (groesse == 0) return;
    size_t n = 0;
    if (quelle != nullptr) {
        size_t l = std::strlen(quelle);
        n = l < groesse - 1 ? l : groesse - 1;
        // Abgeschnitten? Dann zurueck bis vor den Anfang des angeschnittenen
        // Zeichens: Folgebytes sind 10xxxxxx.
        if (n < l)
            while (n > 0 && (static_cast<uint8_t>(quelle[n]) & 0xC0) == 0x80) --n;
        std::memcpy(ziel, quelle, n);
    }
    ziel[n] = '\0';
}

uint16_t liste_kennung_weiter(uint16_t kennung, const char* titel, bool stimme) {
    // FNV-1a, auf 16 Bit gefaltet. Kein Schutz, nur ein Fingerabdruck.
    uint32_t h = 2166136261u ^ kennung;
    auto mische = [&h](uint8_t b) {
        h ^= b;
        h *= 16777619u;
    };
    for (const char* p = titel; p != nullptr && *p; ++p) mische(static_cast<uint8_t>(*p));
    mische(0);
    mische(stimme ? 1 : 2);
    return static_cast<uint16_t>((h >> 16) ^ (h & 0xFFFF));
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
            z.knoepfe = l.u8();
            z.symbole = l.u8();
            for (uint8_t& x : z.klang) x = l.u8();
            for (uint8_t& x : z.stimme) x = l.u8();
            z.liste_kennung = l.u16();
            z.liste_anzahl = l.u8();
            for (uint8_t& x : z.plaettchen) x = l.u8();
            z.symbole_kennung = l.u16();
            z.symbole_anzahl = l.u8();
            z.frage = l.u8();
            break;
        }
        case Typ::befehl: {
            Befehl& b = m.befehl;
            b.sitzung = l.u32();
            b.nr = l.u32();
            uint8_t art = l.u8();
            if (art < static_cast<uint8_t>(Befehlsart::vorgaben) ||
                art > static_cast<uint8_t>(Befehlsart::plaettchenliste))
                return false;
            b.art = static_cast<Befehlsart>(art);
            b.vorgaben = lies_vorgaben(l);
            b.spiel = l.u8();
            b.knopf = l.u8();
            b.eintrag = l.u8();
            b.liste_kennung = l.u16();
            break;
        }
        case Typ::liste: {
            Liste& li = m.liste;
            uint8_t art = l.u8();
            if (art > static_cast<uint8_t>(ListenArt::plaettchen)) return false;
            li.art = static_cast<ListenArt>(art);
            li.kennung = l.u16();
            li.ab = l.u8();
            li.gesamt = l.u8();
            li.anzahl = l.u8();
            if (li.anzahl > LISTE_SEITE) return false;
            for (uint8_t i = 0; i < li.anzahl; ++i) {
                li.eintraege[i].stimme = l.u8() != 0;
                l.text(li.eintraege[i].titel, sizeof(li.eintraege[i].titel));
            }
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
