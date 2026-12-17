#include "bedienung.h"

namespace ep {

namespace {

uint8_t hoch(uint8_t wert, uint8_t schritt) {
    return wert + schritt > 100 ? 100 : static_cast<uint8_t>(wert + schritt);
}

uint8_t runter(uint8_t wert, uint8_t schritt) {
    return wert < schritt ? 0 : static_cast<uint8_t>(wert - schritt);
}

bool gleich(const pf::Vorgaben& a, const pf::Vorgaben& b) {
    return a.stumm == b.stumm && a.licht_aus == b.licht_aus && a.lautstaerke == b.lautstaerke &&
           a.helligkeit == b.helligkeit && a.spiel == b.spiel;
}

}  // namespace

void Bedienung::zustand(const pf::Zustand& z, uint32_t jetzt) {
    // Neuer Start des Spielgeraets: neue Sitzung, die Nummern beginnen neu.
    if (!hat_zustand_ || z.sitzung != z_.sitzung) nr_ = 0;
    z_ = z;
    hat_zustand_ = true;
    zuletzt_ = jetzt;
    // Noch nie etwas eingestellt: Dann gilt, was das Spielgeraet hat.
    if (!hat_soll_) {
        soll_ = z.vorgaben;
        hat_soll_ = true;
    }
}

bool Bedienung::verbunden(uint32_t jetzt) const {
    return hat_zustand_ && jetzt - zuletzt_ < VERBINDUNG_MS;
}

bool Bedienung::spiel_waehlbar(uint8_t spiel) const {
    if (spiel == pf::SPIEL_ALLE || !hat_zustand_) return true;
    return (z_.spiele_aktiv & (1 << (spiel - 1))) != 0;
}

pf::Befehl Bedienung::befehl(pf::Befehlsart art, uint32_t jetzt) {
    pf::Befehl b;
    b.art = art;
    b.sitzung = z_.sitzung;
    b.nr = ++nr_;
    b.vorgaben = soll_;
    gesendet_ = jetzt;
    je_gesendet_ = true;
    return b;
}

bool Bedienung::tippe(Taste t, uint32_t jetzt, pf::Befehl& aus) {
    bool verbunden_jetzt = verbunden(jetzt);
    if (t == Taste::ruhe) {
        if (!verbunden_jetzt) return false;
        aus = befehl(pf::Befehlsart::ruhe, jetzt);
        anzeige_.ruht = true;
        z_.ruht = true;
        return true;
    }
    pf::Vorgaben v = soll_;
    switch (t) {
        case Taste::ton:
            v.stumm = !v.stumm;
            break;
        case Taste::licht:
            v.licht_aus = !v.licht_aus;
            break;
        case Taste::leiser:
            v.lautstaerke = runter(v.lautstaerke, SCHRITT);
            break;
        case Taste::lauter:
            v.lautstaerke = hoch(v.lautstaerke, SCHRITT);
            break;
        case Taste::dunkler:
            v.helligkeit = runter(v.helligkeit, SCHRITT);
            break;
        case Taste::heller:
            v.helligkeit = hoch(v.helligkeit, SCHRITT);
            break;
        case Taste::spiel_alle:
            v.spiel = pf::SPIEL_ALLE;
            break;
        case Taste::spiel_licht:
            if (!spiel_waehlbar(pf::SPIEL_LICHT_UND_KLANG)) return false;
            v.spiel = pf::SPIEL_LICHT_UND_KLANG;
            break;
        case Taste::spiel_stimmen:
            if (!spiel_waehlbar(pf::SPIEL_STIMMEN)) return false;
            v.spiel = pf::SPIEL_STIMMEN;
            break;
        case Taste::spiel_kuckuck:
            if (!spiel_waehlbar(pf::SPIEL_KUCKUCK)) return false;
            v.spiel = pf::SPIEL_KUCKUCK;
            break;
        case Taste::spiel_tierlaute:
            if (!spiel_waehlbar(pf::SPIEL_TIERLAUTE)) return false;
            v.spiel = pf::SPIEL_TIERLAUTE;
            break;
        case Taste::spiel_finden:
            if (!spiel_waehlbar(pf::SPIEL_FINDEN)) return false;
            v.spiel = pf::SPIEL_FINDEN;
            break;
        case Taste::ruhe:
            break;
    }
    soll_ = v;
    hat_soll_ = true;
    if (!verbunden_jetzt) return false;  // geht beim naechsten Kontakt raus
    aus = befehl(pf::Befehlsart::vorgaben, jetzt);
    return true;
}

bool Bedienung::synchron() const {
    return !hat_zustand_ || gleich(soll_, z_.vorgaben);
}

bool Bedienung::abgleich(uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt) || synchron()) return false;
    if (je_gesendet_ && jetzt - gesendet_ < WIEDERHOLEN_MS) return false;
    aus = befehl(pf::Befehlsart::vorgaben, jetzt);
    return true;
}

bool Bedienung::belegen(uint8_t spiel, uint8_t knopf, uint8_t eintrag, uint32_t jetzt,
                        pf::Befehl& aus) {
    if (!verbunden(jetzt)) return false;
    if (spiel != pf::SPIEL_LICHT_UND_KLANG && spiel != pf::SPIEL_STIMMEN) return false;
    if (knopf < 1 || knopf > pf::KNOEPFE) return false;
    uint8_t bit = static_cast<uint8_t>(1u << (knopf - 1));
    if ((z_.knoepfe & bit) == 0) return false;
    if (spiel == pf::SPIEL_LICHT_UND_KLANG && (z_.symbole & bit) != 0) return false;
    if (eintrag != pf::KEINE && eintrag >= z_.liste_anzahl) return false;
    aus = befehl(pf::Befehlsart::belegen, jetzt);
    aus.spiel = spiel;
    aus.knopf = knopf;
    aus.eintrag = eintrag;
    aus.liste_kennung = z_.liste_kennung;
    (spiel == pf::SPIEL_STIMMEN ? z_.stimme : z_.klang)[knopf - 1] = eintrag;
    return true;
}

bool Bedienung::probe(uint8_t spiel, uint8_t knopf, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt)) return false;
    aus = befehl(pf::Befehlsart::probe, jetzt);
    aus.spiel = spiel;
    aus.knopf = knopf;
    return true;
}

bool Bedienung::vorspielen(uint8_t eintrag, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt) || eintrag >= z_.liste_anzahl) return false;
    aus = befehl(pf::Befehlsart::vorspielen, jetzt);
    aus.eintrag = eintrag;
    aus.liste_kennung = z_.liste_kennung;
    return true;
}

bool Bedienung::liste(uint8_t ab, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt)) return false;
    aus = befehl(pf::Befehlsart::liste, jetzt);
    aus.eintrag = ab;
    aus.liste_kennung = z_.liste_kennung;
    return true;
}

bool Bedienung::plaettchen(uint8_t knopf, uint8_t eintrag, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt) || knopf < 1 || knopf > pf::KNOEPFE) return false;
    if ((z_.knoepfe & (1u << (knopf - 1))) == 0) return false;
    if (eintrag != pf::KEINE && eintrag >= z_.symbole_anzahl) return false;
    aus = befehl(pf::Befehlsart::plaettchen, jetzt);
    aus.knopf = knopf;
    aus.eintrag = eintrag;
    aus.liste_kennung = z_.symbole_kennung;
    for (uint8_t i = 0; i < pf::KNOEPFE; ++i) {
        bool hier = i == knopf - 1;
        if (!hier && (eintrag == pf::KEINE || z_.plaettchen[i] != eintrag)) continue;
        z_.plaettchen[i] = hier ? eintrag : pf::KEINE;
        uint8_t b = static_cast<uint8_t>(1u << i);
        if (z_.plaettchen[i] == pf::KEINE) {
            z_.symbole &= static_cast<uint8_t>(~b);
            if (z_.frage == i + 1) z_.frage = 0;
        } else {
            z_.symbole |= b;
        }
    }
    return true;
}

bool Bedienung::fragen(uint8_t knopf, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt) || !spiel_waehlbar(pf::SPIEL_FINDEN)) return false;
    if (knopf > pf::KNOEPFE) return false;
    if (knopf == 0) {
        bool eines = false;
        for (uint8_t p : z_.plaettchen) eines = eines || p != pf::KEINE;
        if (!eines) return false;
    } else if (z_.plaettchen[knopf - 1] == pf::KEINE) {
        return false;
    }
    aus = befehl(pf::Befehlsart::fragen, jetzt);
    aus.knopf = knopf;
    return true;
}

bool Bedienung::plaettchenliste(uint8_t ab, uint32_t jetzt, pf::Befehl& aus) {
    if (!verbunden(jetzt)) return false;
    aus = befehl(pf::Befehlsart::plaettchenliste, jetzt);
    aus.eintrag = ab;
    aus.liste_kennung = z_.symbole_kennung;
    return true;
}

void Bedienung::soll_laden(const pf::Vorgaben& v) {
    soll_ = v;
    hat_soll_ = true;
}

const pf::Zustand& Bedienung::anzeige() const {
    anzeige_ = z_;
    anzeige_.vorgaben = soll_;
    return anzeige_;
}

uint8_t Kanalsuche::kanal(uint32_t jetzt, bool verbunden) {
    if (!begonnen_) {
        begonnen_ = true;
        seit_ = jetzt;
        return kanal_;
    }
    if (verbunden) {
        seit_ = jetzt;
        war_verbunden_ = true;
        zuletzt_verbunden_ = jetzt;
        return kanal_;
    }
    // Nach einem Aussetzer erst eine Weile auf dem bekannten Kanal bleiben.
    if (war_verbunden_ && jetzt - zuletzt_verbunden_ <= HALTEN_MS) {
        seit_ = jetzt;
        return kanal_;
    }
    while (jetzt - seit_ >= WECHSEL_MS) {
        kanal_ = kanal_ >= 13 ? 1 : static_cast<uint8_t>(kanal_ + 1);
        seit_ += WECHSEL_MS;
    }
    return kanal_;
}

}  // namespace ep
