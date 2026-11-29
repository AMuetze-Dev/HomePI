#include "spielgeraet.h"

#include <utility>

namespace kz {

namespace {
const char* const LICHT_UND_KLANG = "licht-und-klang";
const char* const STIMMEN = "stimmen";
}  // namespace

Spielgeraet::Spielgeraet(Stand stand) : stand_(std::move(stand)) {}

Ausgabe Spielgeraet::start(uint32_t jetzt) {
    Ausgabe a;
    letzter_takt_ = jetzt;
    a.meldungen.push_back({Art::start, 0, "", ""});
    // Eine Spielwahl vom Pult schlaegt das Startspiel vom Pi.
    bool gewaehlt = !pult_.spiel.empty() && stand_.spiel_aktiv(pult_.spiel);
    aktuelles_spiel_ = gewaehlt ? pult_.spiel : stand_.startspiel;
    a.meldungen.push_back({Art::spiel, 0, "", aktuelles_spiel_});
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
    a.meldungen.push_back({Art::spiel, 0, "", aktuelles_spiel_});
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

Ausgabe Spielgeraet::knopf(uint8_t nummer, uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    const Knopf* k = stand_.knopf(nummer);
    bool aktiv = spiel_erlaubt(LICHT_UND_KLANG) && k != nullptr;
    if (aktiv) spielwechsel(LICHT_UND_KLANG, a);
    a.meldungen.push_back({Art::knopf, nummer, "", ""});
    if (!aktiv) return a;

    int idx = nummer >= 1 && nummer <= LEDS ? nummer - 1 : -1;
    for (int i = 0; i < LEDS; ++i) {
        if (i == idx) continue;
        blende_[i].ziel(0, AUS_MS);
        haelt_[i] = false;
    }
    if (idx >= 0 && !pult_.licht_aus) {
        farbe_[idx] = k->farbe;
        blende_[idx].ziel(255, AN_MS);
        haelt_[idx] = true;
        halten_bis_[idx] = jetzt + NACHLEUCHTEN_MS;
    }

    std::vector<std::string> ids;
    if (!k->klang.empty() && !pult_.stumm) ids.push_back(k->klang);
    ton_starten(std::move(ids), idx, a);
    return a;
}

Ausgabe Spielgeraet::figur_auf(const std::string& uid, uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    figur_ = uid;
    const Figur* f = stand_.figur(uid);
    bool aktiv = spiel_erlaubt(STIMMEN) && f != nullptr;
    if (aktiv) spielwechsel(STIMMEN, a);
    a.meldungen.push_back({Art::figur_auf, 0, uid, ""});
    if (!aktiv) return a;

    std::vector<std::string> ids;
    if (!pult_.stumm) {
        if (!f->stimme.empty()) ids.push_back(f->stimme);
        if (!f->klang.empty()) ids.push_back(f->klang);
    }
    ton_starten(std::move(ids), -1, a);
    return a;
}

Ausgabe Spielgeraet::figur_ab(uint32_t jetzt) {
    Ausgabe a;
    handlung(jetzt);
    if (figur_.empty()) return a;
    a.meldungen.push_back({Art::figur_ab, 0, figur_, ""});
    figur_.clear();
    return a;
}

void Spielgeraet::wiedergabe_ende(uint32_t ton_nr, uint32_t jetzt) {
    if (!spielt_ || ton_nr != ton_nr_) return;
    spielt_ = false;
    if (led_zum_ton_ >= 0) halten_bis_[led_zum_ton_] = jetzt + NACHLEUCHTEN_MS;
}

Ausgabe Spielgeraet::tick(uint32_t jetzt) {
    Ausgabe a;
    uint32_t dt = jetzt - letzter_takt_;
    if (dt > LAENGSTER_TAKT_MS) dt = LAENGSTER_TAKT_MS;
    letzter_takt_ = jetzt;

    uint32_t ruhe_ms = static_cast<uint32_t>(stand_.ruhe_nach_min) * 60000u;
    if (hatte_handlung_ && !ruht_ && jetzt - letzte_handlung_ >= ruhe_ms) {
        ruht_ = true;
        a.meldungen.push_back({Art::ruhe, 0, "", ""});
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

Ausgabe Spielgeraet::pult(Pultvorgaben vorgaben, uint32_t) {
    Ausgabe a;
    if (vorgaben.lautstaerke > 100) vorgaben.lautstaerke = 100;
    if (vorgaben.helligkeit > 100) vorgaben.helligkeit = 100;
    if (vorgaben.stumm && !pult_.stumm) ton_stoppen(a);
    if (vorgaben.licht_aus && !pult_.licht_aus) alles_abblenden(AUS_MS);
    bool neues_spiel = !vorgaben.spiel.empty() && vorgaben.spiel != pult_.spiel;
    pult_ = std::move(vorgaben);
    if (neues_spiel && stand_.spiel_aktiv(pult_.spiel)) spielwechsel(pult_.spiel.c_str(), a);
    return a;
}

Ausgabe Spielgeraet::jetzt_ruhe(uint32_t) {
    Ausgabe a;
    if (ruht_) return a;
    ruht_ = true;
    a.meldungen.push_back({Art::ruhe, 0, "", ""});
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
