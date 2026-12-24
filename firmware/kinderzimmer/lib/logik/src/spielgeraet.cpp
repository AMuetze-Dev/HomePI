#include "spielgeraet.h"

#include <map>
#include <utility>

namespace kz {

namespace {
const char* const LICHT_UND_KLANG = "licht-und-klang";
const char* const STIMMEN = "stimmen";
const char* const KUCKUCK = "kuckuck";
const char* const TIERLAUTE = "tierlaute";
const char* const FINDEN = "finden";
const char* const RITUALE = "rituale";
constexpr size_t KUCKUCK_STELLEN_MAX = 32;
}  // namespace

Spielgeraet::Spielgeraet(Stand stand) : stand_(std::move(stand)) {}

Ausgabe Spielgeraet::start(uint32_t jetzt) {
    Ausgabe a;
    letzter_takt_ = jetzt;
    // Die gespeicherten Vorgaben vom Pult kommen vor dem Start, ihre Ausgabe
    // spielt niemand: Beim Einschalten laeuft kein Klang.
    spielt_ = false;
    a.meldungen.push_back({Art::start, 0, "", "", ""});
    // Eine Spielwahl vom Pult schlaegt das Startspiel vom Pi.
    bool gewaehlt = !pult_.spiel.empty() && stand_.spiel_aktiv(pult_.spiel);
    aktuelles_spiel_ = gewaehlt ? pult_.spiel : stand_.startspiel;
    a.meldungen.push_back({Art::spiel, 0, "", aktuelles_spiel_, ""});
    return a;
}

void Spielgeraet::handlung(uint32_t jetzt) {
    hatte_handlung_ = true;
    letzte_handlung_ = jetzt;
    ruht_ = false;
}

void Spielgeraet::spielwechsel(const char* spiel, Ausgabe& a) {
    if (aktuelles_spiel_ == spiel) return;
    aktuelles_spiel_ = spiel;
    a.meldungen.push_back({Art::spiel, 0, "", aktuelles_spiel_, ""});
}

void Spielgeraet::ton_stoppen(Ausgabe& a) {
    if (!spielt_) return;
    spielt_ = false;
    ++ton_nr_;  // ein verspaetetes Ende des alten Tons gilt nicht mehr
    a.ton_stoppen = true;
    a.ton_nr = ton_nr_;
}

void Spielgeraet::ton_starten(std::vector<std::string> ids, int led, Ausgabe& a) {
    ton_stoppen(a);
    led_zum_ton_ = -1;
    if (ids.empty()) return;
    ++ton_nr_;
    spielt_ = true;
    led_zum_ton_ = led;
    a.ton_starten = true;
    a.ton = std::move(ids);
    a.ton_nr = ton_nr_;
}

const char* Spielgeraet::knopfspiel() const {
    // Eine offene Frage nimmt den naechsten Druck als Antwort.
    if (frage_ != 0) return FINDEN;
    // Am Pult gewaehlt: genau dieses, falls es eines mit Knoepfen ist.
    if (!pult_.spiel.empty()) {
        for (const char* s : {LICHT_UND_KLANG, STIMMEN, FINDEN})
            if (pult_.spiel == s && stand_.spiel_aktiv(s)) return s;
        return nullptr;
    }
    if (stand_.spiel_aktiv(LICHT_UND_KLANG)) return LICHT_UND_KLANG;
    if (stand_.spiel_aktiv(STIMMEN)) return STIMMEN;
    return nullptr;
}

const std::string& Spielgeraet::belegung(const Knopf& k, const char* spiel) {
    return std::string(spiel) == STIMMEN ? k.stimme : k.klang;
}

void Spielgeraet::leuchte(uint8_t nummer, const Knopf& k, uint32_t jetzt) {
    int idx = nummer >= 1 && nummer <= LEDS ? nummer - 1 : -1;
    for (int i = 0; i < LEDS; ++i) {
        if (i == idx) continue;
        blende_[i].ziel(0, AUS_MS);
        haelt_[i] = false;
    }
    if (idx >= 0 && !pult_.licht_aus) {
        farbe_[idx] = k.farbe;
        blende_[idx].ziel(255, AN_MS);
        haelt_[idx] = true;
        halten_bis_[idx] = jetzt + NACHLEUCHTEN_MS;
    }
}

Ausgabe Spielgeraet::knopf(uint8_t nummer, uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    kuckuck_merken(jetzt);
    const Knopf* k = stand_.knopf(nummer);
    const char* spiel = k != nullptr ? knopfspiel() : nullptr;
    if (spiel != nullptr) spielwechsel(spiel, a);
    a.meldungen.push_back({Art::knopf, nummer, "", "", ""});
    if (spiel == nullptr) return a;

    if (spiel == FINDEN && frage_ != 0) {
        Ausgabe f = finden_druck(nummer, *k, jetzt);
        a.ton_stoppen = f.ton_stoppen;
        a.ton_starten = f.ton_starten;
        a.ton = std::move(f.ton);
        a.ton_nr = f.ton_nr;
        return a;
    }
    leuchte(nummer, *k, jetzt);
    // Ein Ritual laeuft: Der Knopf leuchtet, aber er schneidet weder das
    // Zaehneputzlied noch die Gute-Nacht-Geschichte ab.
    if (ritual_laeuft_ && spielt_) return a;
    std::vector<std::string> ids;
    const std::string& id = belegung(*k, spiel);
    if (!id.empty() && !pult_.stumm) ids.push_back(id);
    ton_starten(std::move(ids), nummer - 1, a);
    return a;
}

Ausgabe Spielgeraet::finden_druck(uint8_t nummer, const Knopf& k, uint32_t jetzt) {
    Ausgabe a;
    const Knopf* gesucht = stand_.knopf(frage_);
    leuchte(nummer, k, jetzt);
    std::vector<std::string> ids;
    if (nummer == frage_) {
        // Gefunden: noch einmal der Klang, dann euer Lob. Immer dasselbe.
        frage_ = 0;
        if (!k.klang.empty()) ids.push_back(k.klang);
        if (!stand_.lob.empty()) ids.push_back(stand_.lob);
    } else {
        // Daneben: benennen, was sie gedrueckt hat, und noch einmal fragen.
        if (!k.plaettchen.empty() && !k.klang.empty()) ids.push_back(k.klang);
        if (gesucht != nullptr && !gesucht->klang.empty()) ids.push_back(gesucht->klang);
    }
    if (pult_.stumm) ids.clear();
    ton_starten(std::move(ids), nummer - 1, a);
    return a;
}

bool Spielgeraet::kann_fragen(const Knopf& k) const {
    return !k.plaettchen.empty() && !k.klang.empty();
}

uint32_t Spielgeraet::zufall() {
    // xorshift32: reicht, um nicht immer dasselbe Plaettchen zu fragen.
    zufall_ ^= zufall_ << 13;
    zufall_ ^= zufall_ >> 17;
    zufall_ ^= zufall_ << 5;
    return zufall_;
}

Ausgabe Spielgeraet::frage(uint8_t nummer, uint32_t jetzt) {
    Ausgabe a;
    if (!stand_.spiel_aktiv(FINDEN)) return a;
    if (nummer == 0) {
        std::vector<uint8_t> moeglich;
        for (const auto& k : stand_.knoepfe)
            if (kann_fragen(k)) moeglich.push_back(k.nummer);
        if (moeglich.size() > 1) {
            std::vector<uint8_t> ohne;
            for (uint8_t n : moeglich)
                if (n != letzte_frage_) ohne.push_back(n);
            moeglich = ohne;
        }
        if (moeglich.empty()) return a;
        zufall_ ^= jetzt;
        nummer = moeglich[zufall() % moeglich.size()];
    }
    const Knopf* k = stand_.knopf(nummer);
    if (k == nullptr || !kann_fragen(*k)) return a;
    handlung(jetzt);
    spielwechsel(FINDEN, a);
    frage_ = nummer;
    letzte_frage_ = nummer;
    a.meldungen.push_back({Art::frage, nummer, "", FINDEN, "", k->plaettchen});
    // Kein Licht: es soll hinhoeren, nicht hinsehen.
    for (int i = 0; i < LEDS; ++i) {
        blende_[i].ziel(0, AUS_MS);
        haelt_[i] = false;
    }
    std::vector<std::string> ids;
    if (!pult_.stumm) ids.push_back(k->klang);
    ton_starten(std::move(ids), -1, a);
    return a;
}

Ausgabe Spielgeraet::plaettchen(uint8_t nummer, const std::string& id, uint32_t jetzt) {
    Ausgabe a;
    Knopf* ziel = nullptr;
    for (auto& k : stand_.knoepfe)
        if (k.nummer == nummer) ziel = &k;
    if (ziel == nullptr) return a;
    const Plaettchen* p = id.empty() ? nullptr : stand_.plaettchen(id);
    if (!id.empty() && p == nullptr) return a;
    if (p != nullptr) {
        // Ein Plaettchen gibt es nur einmal.
        for (auto& k : stand_.knoepfe) {
            if (&k == ziel || k.plaettchen != id) continue;
            k.plaettchen.clear();
            k.symbol.clear();
            k.klang = k.eigener_klang;
            if (frage_ == k.nummer) frage_ = 0;
        }
        ziel->plaettchen = p->id;
        ziel->symbol = p->name;
        ziel->klang = p->klang;
    } else {
        ziel->plaettchen.clear();
        ziel->symbol.clear();
        ziel->klang = ziel->eigener_klang;
        if (frage_ == nummer) frage_ = 0;
    }
    a.meldungen.push_back({Art::plaettchen, nummer, "", "", "", id});
    Ausgabe zeigen = probe(LICHT_UND_KLANG, nummer, jetzt);
    a.ton_stoppen = zeigen.ton_stoppen;
    a.ton_starten = zeigen.ton_starten;
    a.ton = std::move(zeigen.ton);
    a.ton_nr = zeigen.ton_nr;
    return a;
}

Ausgabe Spielgeraet::belegen(const std::string& spiel, uint8_t nummer, const std::string& id,
                             uint32_t jetzt) {
    Ausgabe a;
    if (spiel != LICHT_UND_KLANG && spiel != STIMMEN) return a;
    Knopf* k = nullptr;
    for (auto& kandidat : stand_.knoepfe)
        if (kandidat.nummer == nummer) k = &kandidat;
    if (k == nullptr) return a;
    if (!id.empty() && stand_.datei(id) == nullptr) return a;
    if (spiel == LICHT_UND_KLANG && !k->symbol.empty()) return a;
    (spiel == STIMMEN ? k->stimme : k->klang) = id;
    a.meldungen.push_back({Art::belegung, nummer, "", spiel, id});
    Ausgabe zeigen = probe(spiel, nummer, jetzt);
    a.ton_stoppen = zeigen.ton_stoppen;
    a.ton_starten = zeigen.ton_starten;
    a.ton = std::move(zeigen.ton);
    a.ton_nr = zeigen.ton_nr;
    return a;
}

Ausgabe Spielgeraet::probe(const std::string& spiel, uint8_t nummer, uint32_t jetzt) {
    Ausgabe a;
    const Knopf* k = stand_.knopf(nummer);
    if (k == nullptr || (spiel != LICHT_UND_KLANG && spiel != STIMMEN && spiel != FINDEN)) return a;
    leuchte(nummer, *k, jetzt);
    std::vector<std::string> ids;
    const std::string& id = belegung(*k, spiel.c_str());
    if (!id.empty() && !pult_.stumm) ids.push_back(id);
    ton_starten(std::move(ids), nummer - 1, a);
    return a;
}

Ausgabe Spielgeraet::vorspielen(const std::string& id, uint32_t) {
    Ausgabe a;
    if (pult_.stumm || stand_.datei(id) == nullptr) return a;
    ton_starten({id}, -1, a);
    return a;
}

const char* Spielgeraet::figurenspiel(const Figur& f) const {
    // Am Pult gewaehlt: genau dieses Spiel, falls es eines mit Figuren ist.
    if (!pult_.spiel.empty()) {
        for (const char* s : {STIMMEN, TIERLAUTE, KUCKUCK})
            if (pult_.spiel == s && stand_.spiel_aktiv(s)) return s;
        return nullptr;
    }
    // Sonst nach der Art der Figur. Kuckuck nur, wenn es das einzige ist:
    // ein Lied in Schleife ist eine bewusste Wahl, keine Voreinstellung.
    if (f.art == "tier" && stand_.spiel_aktiv(TIERLAUTE)) return TIERLAUTE;
    if (stand_.spiel_aktiv(STIMMEN)) return STIMMEN;
    if (stand_.spiel_aktiv(TIERLAUTE)) return TIERLAUTE;
    if (stand_.spiel_aktiv(KUCKUCK)) return KUCKUCK;
    return nullptr;
}

void Spielgeraet::kuckuck_merken(uint32_t jetzt) {
    if (!kuckuck_laeuft_) return;
    kuckuck_laeuft_ = false;
    uint32_t stelle = kuckuck_ab_ + (jetzt - kuckuck_seit_);
    stelle = kuckuck_dauer_ > 0 ? stelle % kuckuck_dauer_ : 0;
    if (kuckuck_stellen_.size() >= KUCKUCK_STELLEN_MAX) kuckuck_stellen_.clear();
    kuckuck_stellen_[kuckuck_uid_] = stelle;
}

const std::string* Spielgeraet::ritualton(const Figur& f) const {
    if (!stand_.spiel_aktiv(RITUALE)) return nullptr;
    if (f.art == "geschichte") return &stand_.abend;
    if (f.art == "ritual") return f.klang.empty() ? &f.stimme : &f.klang;
    return nullptr;
}

void Spielgeraet::ritual_merken(uint32_t jetzt) {
    if (!ritual_laeuft_) return;
    ritual_laeuft_ = false;
    uint32_t stelle = ritual_ab_ + (jetzt - ritual_seit_);
    const Datei* d = stand_.datei(ritual_id_);
    if (d != nullptr && d->dauer_ms > 0 && stelle >= d->dauer_ms) stelle = 0;
    if (ritual_stellen_.size() >= KUCKUCK_STELLEN_MAX) ritual_stellen_.clear();
    ritual_stellen_[ritual_id_] = stelle;
}

Ausgabe Spielgeraet::figur_auf(const std::string& uid, uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    kuckuck_merken(jetzt);
    ritual_merken(jetzt);
    figur_ = uid;
    const Figur* f = stand_.figur(uid);
    const std::string* ritual = f != nullptr ? ritualton(*f) : nullptr;
    if (ritual != nullptr) {
        // In jedem Spiel, auch wenn am Pult etwas anderes gewaehlt ist: Zum
        // Zaehneputzen und zum Schlafen soll niemand erst umschalten muessen.
        spielwechsel(RITUALE, a);
        a.meldungen.push_back({Art::figur_auf, 0, uid, "", ""});
        if (ritual->empty() || pult_.stumm || stand_.datei(*ritual) == nullptr) {
            ton_starten({}, -1, a);
            return a;
        }
        auto gemerkt = ritual_stellen_.find(*ritual);
        uint32_t ab = gemerkt == ritual_stellen_.end() ? 0 : gemerkt->second;
        ton_starten({*ritual}, -1, a);
        a.ton_ab_ms = ab;
        ritual_laeuft_ = true;
        ritual_uid_ = uid;
        ritual_id_ = *ritual;
        ritual_ab_ = ab;
        ritual_seit_ = jetzt;
        return a;
    }
    const char* spiel = f != nullptr ? figurenspiel(*f) : nullptr;
    if (spiel != nullptr) spielwechsel(spiel, a);
    a.meldungen.push_back({Art::figur_auf, 0, uid, "", ""});
    if (spiel == nullptr) return a;

    std::vector<std::string> ids;
    if (spiel == KUCKUCK) {
        // Ein Lied, solange die Figur liegt; zurueckgelegt geht es weiter.
        if (f->klang.empty() || pult_.stumm) {
            ton_starten({}, -1, a);
            return a;
        }
        auto gemerkt = kuckuck_stellen_.find(f->uid);
        uint32_t ab = gemerkt == kuckuck_stellen_.end() ? 0 : gemerkt->second;
        ton_starten({f->klang}, -1, a);
        a.ton_schleife = true;
        a.ton_ab_ms = ab;
        const Datei* d = stand_.datei(f->klang);
        kuckuck_laeuft_ = true;
        kuckuck_uid_ = f->uid;
        kuckuck_ab_ = ab;
        kuckuck_seit_ = jetzt;
        kuckuck_dauer_ = d != nullptr ? d->dauer_ms : 0;
        return a;
    }
    if (!pult_.stumm) {
        // Stimmen: erst die vertraute Stimme, dann der Klang.
        // Wer macht was?: erst das Geraeusch, dann eure Stimme dazu.
        const std::string& erst = spiel == TIERLAUTE ? f->klang : f->stimme;
        const std::string& dann = spiel == TIERLAUTE ? f->stimme : f->klang;
        if (!erst.empty()) ids.push_back(erst);
        if (!dann.empty()) ids.push_back(dann);
    }
    ton_starten(std::move(ids), -1, a);
    return a;
}

Ausgabe Spielgeraet::figur_ab(uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    if (figur_.empty()) return a;
    // Kuckuck: Figur weg, Lied haelt an. Die anderen Spiele lassen den Satz
    // zu Ende sprechen.
    if (kuckuck_laeuft_ && kuckuck_uid_ == figur_) {
        kuckuck_merken(jetzt);
        ton_stoppen(a);
    }
    // Rituale ebenso: Figur weg, Lied oder Geschichte haelt an.
    if (ritual_laeuft_ && ritual_uid_ == figur_) {
        ritual_merken(jetzt);
        ton_stoppen(a);
    }
    a.meldungen.push_back({Art::figur_ab, 0, figur_, "", ""});
    figur_.clear();
    return a;
}

void Spielgeraet::wiedergabe_ende(uint32_t ton_nr, uint32_t jetzt) {
    if (!spielt_ || ton_nr != ton_nr_) return;
    spielt_ = false;
    if (ritual_laeuft_) {
        // Zu Ende gehoert: Das naechste Mal beginnt es von vorn. Und die Ruhe
        // zaehlt ab hier - eine Geschichte ist keine Zeit ohne Handlung.
        ritual_laeuft_ = false;
        ritual_stellen_.erase(ritual_id_);
        letzte_handlung_ = jetzt;
    }
    if (led_zum_ton_ >= 0) halten_bis_[led_zum_ton_] = jetzt + NACHLEUCHTEN_MS;
}

Ausgabe Spielgeraet::tick(uint32_t jetzt) {
    Ausgabe a;
    uint32_t dt = jetzt - letzter_takt_;
    if (dt > LAENGSTER_TAKT_MS) dt = LAENGSTER_TAKT_MS;
    letzter_takt_ = jetzt;

    uint32_t ruhe_ms = static_cast<uint32_t>(stand_.ruhe_nach_min) * 60000u;
    bool ritual_klingt = ritual_laeuft_ && spielt_;
    if (hatte_handlung_ && !ruht_ && !ritual_klingt && jetzt - letzte_handlung_ >= ruhe_ms) {
        ruht_ = true;
        frage_ = 0;
        a.meldungen.push_back({Art::ruhe, 0, "", "", ""});
        kuckuck_merken(jetzt);
        ton_stoppen(a);
        a.ton_stoppen = true;
        alles_abblenden(RUHE_AUS_MS);
    }

    for (int i = 0; i < LEDS; ++i) {
        if (!haelt_[i]) continue;
        bool klingt = spielt_ && led_zum_ton_ == i;
        if (!klingt && static_cast<int32_t>(jetzt - halten_bis_[i]) >= 0) {
            blende_[i].ziel(0, AUS_MS);
            haelt_[i] = false;
        }
    }
    for (auto& b : blende_) b.schritt(dt);
    return a;
}

bool Spielgeraet::spiel_erlaubt(const char* spiel) const {
    return stand_.spiel_aktiv(spiel) && (pult_.spiel.empty() || pult_.spiel == spiel);
}

void Spielgeraet::alles_abblenden(uint32_t dauer_ms) {
    for (int i = 0; i < LEDS; ++i) {
        blende_[i].ziel(0, dauer_ms);
        haelt_[i] = false;
    }
}

Ausgabe Spielgeraet::pult(Pultvorgaben vorgaben, uint32_t jetzt) {
    Ausgabe a;
    if (vorgaben.stumm && !pult_.stumm) {
        kuckuck_merken(jetzt);
        ritual_merken(jetzt);
    }
    if (vorgaben.lautstaerke > 100) vorgaben.lautstaerke = 100;
    bool neue_lautstaerke = vorgaben.lautstaerke != pult_.lautstaerke;
    if (vorgaben.lautstaerke > 100) vorgaben.lautstaerke = 100;
    if (vorgaben.helligkeit > 100) vorgaben.helligkeit = 100;
    if (vorgaben.stumm && !pult_.stumm) ton_stoppen(a);
    if (vorgaben.licht_aus && !pult_.licht_aus) alles_abblenden(AUS_MS);
    bool neues_spiel = !vorgaben.spiel.empty() && vorgaben.spiel != pult_.spiel;
    pult_ = std::move(vorgaben);
    if (neues_spiel && stand_.spiel_aktiv(pult_.spiel)) spielwechsel(pult_.spiel.c_str(), a);
    // Neue Lautstaerke am Pult: ein kurzer Ton in genau dieser Lautstaerke.
    // Nicht ueber einen laufenden Klang, nicht stumm. In Ruhe ja, ohne zu
    // wecken: Die Eltern haben bewusst eingestellt.
    if (neue_lautstaerke && !spielt_ && lautstaerke() > 0) {
        // Gibt es eine Datei fuer den Klang von Knopf 1, klingt die Probe so:
        // Das ist der Klang, den das Kind am haeufigsten hoert. Sonst der Sinus.
        const Knopf* eins = stand_.knopf(1);
        if (eins != nullptr && !eins->klang.empty() && stand_.datei(eins->klang) != nullptr)
            ton_starten({eins->klang}, -1, a);
        else
            a.probeton = true;
    }
    return a;
}

Ausgabe Spielgeraet::jetzt_ruhe(uint32_t jetzt) {
    Ausgabe a;
    if (ruht_) return a;
    ruht_ = true;
    frage_ = 0;
    kuckuck_merken(jetzt);
    ritual_merken(jetzt);
    a.meldungen.push_back({Art::ruhe, 0, "", "", ""});
    ton_stoppen(a);
    a.ton_stoppen = true;
    alles_abblenden(RUHE_AUS_MS);
    return a;
}

uint8_t Spielgeraet::lautstaerke() const {
    if (pult_.stumm) return 0;
    return static_cast<uint8_t>(stand_.lautstaerke_max * pult_.lautstaerke / 100);
}

void Spielgeraet::neuer_stand(Stand stand) {
    stand_ = std::move(stand);
    // Steckt das gefragte Plaettchen nicht mehr, gilt die Frage nicht mehr.
    const Knopf* k = stand_.knopf(frage_);
    if (frage_ != 0 && (k == nullptr || !kann_fragen(*k))) frage_ = 0;
}

bool Spielgeraet::darf_abgleichen(uint32_t jetzt) const {
    if (spielt_ || !figur_.empty()) return false;
    if (!hatte_handlung_ || ruht_) return true;
    return jetzt - letzte_handlung_ >= ABGLEICH_PAUSE_MS;
}

Farbe Spielgeraet::led(uint8_t index) const {
    if (index >= LEDS) return {};
    uint16_t helligkeit = static_cast<uint16_t>(stand_.helligkeit_max * pult_.helligkeit / 100);
    return gedimmt(farbe_[index], helligkeit, blende_[index].stufe());
}

}  // namespace kz
