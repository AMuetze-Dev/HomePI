// Spielgeraet fuer das HomePI-Artefakt "kinderzimmer", Phase 1.
//
// Diese Datei verbindet nur: Knoepfe und Leser liefern Eingaben an das
// Spielgeraet (lib/logik), dessen Ausgaben gehen an Licht, Ton und Netz.
// Entscheidungen fallen in lib/logik und sind dort getestet.
//
// Reihenfolge je Eingabe: erst reagieren (Ton, Licht), dann protokollieren.
// Ein Baby wartet nicht auf das WLAN.

#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>

#include <cstring>
#include <memory>

#include "ablage.h"
#include "druckanzeige.h"
#include "entpreller.h"
#include "leser.h"
#include "licht.h"
#include "netz.h"
#include "pins.h"
#include "protokoll.h"
#include "pult.h"
#include "spielgeraet.h"
#include "ton.h"
#include "logbuch.h"

namespace {

std::unique_ptr<kz::Spielgeraet> geraet;
std::unique_ptr<kz::Protokoll> protokoll;
kz::Entpreller knoepfe[KNOPF_ANZAHL];
kz::Druckanzeige druckanzeige;
uint32_t start_nr = 0;
pf::Letztes letztes;  // fuer das Elternpult

// Startzaehler im NVS, steigt bei jedem Einschalten.
uint32_t naechster_start() {
    Preferences p;
    p.begin("kinderzimmer", false);
    uint32_t start = p.getUInt("start", 0) + 1;
    p.putUInt("start", start);
    p.end();
    return start;
}

// Ein Knopf wurde gedrueckt: das Pult soll es gleich sehen, nicht erst beim
// naechsten Hallo. So laesst sich dort pruefen, welcher Knopf welcher ist.
bool zustand_schieben = false;
uint8_t pult_mac[6] = {};
bool pult_bekannt = false;

void melde(kz::Art art, uint8_t knopf = 0, const std::string& uid = "",
           const std::string& spiel = "", const std::string& aufnahme = "",
           const std::string& symbol = "") {
    kz::Ereignis e = protokoll->neu(art, millis(), netz::uhrzeit());
    e.knopf = knopf;
    e.uid = uid;
    e.spiel = spiel;
    e.aufnahme = aufnahme;
    e.symbol = symbol;
    // Im Monitor sichtbar, auch ohne Pi: jeder Knopf, jede Figur samt UID.
    logbuch::schreibe("[ereignis] %s\n", kz::logzeile(e).c_str());
    // Fuers Pult: kz::Art zaehlt ab 0 (start), pf::EREIGNIS_* ab 1.
    letztes.nr = e.nr;
    letztes.art = static_cast<uint8_t>(static_cast<uint8_t>(art) + 1);
    letztes.knopf = knopf;
    std::string text = uid.empty() ? spiel : uid;
    if (art == kz::Art::plaettchen || art == kz::Art::frage) {
        const kz::Plaettchen* p = geraet->stand().plaettchen(symbol);
        text = p != nullptr ? p->name : "";
    }
    pf::text_kopieren(letztes.text, sizeof(letztes.text), text.c_str());
    if (art == kz::Art::knopf || art == kz::Art::belegung || art == kz::Art::plaettchen ||
        art == kz::Art::frage)
        zustand_schieben = true;
    netz::melde(e);
}

// --- Elternpult -------------------------------------------------------------

kz::Pultvorgaben aus_funk(const pf::Vorgaben& v) {
    kz::Pultvorgaben p;
    p.stumm = v.stumm;
    p.licht_aus = v.licht_aus;
    p.lautstaerke = v.lautstaerke;
    p.helligkeit = v.helligkeit;
    p.spiel = pf::spiel_name(v.spiel);
    return p;
}

pf::Vorgaben fuer_funk(const kz::Pultvorgaben& p) {
    pf::Vorgaben v;
    v.stumm = p.stumm;
    v.licht_aus = p.licht_aus;
    v.lautstaerke = p.lautstaerke;
    v.helligkeit = p.helligkeit;
    v.spiel = pf::spiel_nummer(p.spiel.c_str());
    return v;
}

// Vorgaben vom Pult ueberdauern einen Neustart. "Jetzt Ruhe" nicht: Nach dem
// Einschalten ist das Geraet wach.
kz::Pultvorgaben vorgaben_laden() {
    Preferences p;
    p.begin("kinderzimmer", true);
    pf::Vorgaben v;
    v.stumm = p.getBool("p_stumm", false);
    v.licht_aus = p.getBool("p_licht_aus", false);
    v.lautstaerke = p.getUChar("p_laut", 100);
    v.helligkeit = p.getUChar("p_hell", 100);
    v.spiel = p.getUChar("p_spiel", pf::SPIEL_ALLE);
    p.end();
    return aus_funk(v);
}

void vorgaben_speichern(const pf::Vorgaben& v) {
    Preferences p;
    p.begin("kinderzimmer", false);
    p.putBool("p_stumm", v.stumm);
    p.putBool("p_licht_aus", v.licht_aus);
    p.putUChar("p_laut", v.lautstaerke);
    p.putUChar("p_hell", v.helligkeit);
    p.putUChar("p_spiel", v.spiel);
    p.end();
}

// Die Aufnahmeliste fuers Pult ist die Reihenfolge der Dateien im Stand.
// Mehr als 254 Eintraege kann der Funk nicht zaehlen (KEINE = 255).
size_t liste_anzahl(const kz::Stand& s) {
    return s.dateien.size() < pf::KEINE ? s.dateien.size() : pf::KEINE - 1;
}

uint16_t liste_kennung(const kz::Stand& s) {
    uint16_t k = pf::LISTE_KENNUNG_START;
    for (size_t i = 0; i < liste_anzahl(s); ++i)
        k = pf::liste_kennung_weiter(k, s.dateien[i].titel.c_str(), s.dateien[i].stimme);
    return k;
}

uint8_t eintrag_von(const kz::Stand& s, const std::string& id) {
    if (id.empty()) return pf::KEINE;
    for (size_t i = 0; i < liste_anzahl(s); ++i)
        if (s.dateien[i].id == id) return static_cast<uint8_t>(i);
    return pf::KEINE;
}

// Eintrag -> Aufnahme-ID. false, wenn er nicht (mehr) passt.
bool id_von(const kz::Stand& s, uint8_t eintrag, uint16_t kennung, std::string& id) {
    if (kennung != liste_kennung(s)) return false;
    if (eintrag == pf::KEINE) {
        id.clear();
        return true;
    }
    if (eintrag >= liste_anzahl(s)) return false;
    id = s.dateien[eintrag].id;
    return true;
}

pf::Liste listenseite(const kz::Stand& s, uint8_t ab) {
    pf::Liste l;
    l.kennung = liste_kennung(s);
    l.gesamt = static_cast<uint8_t>(liste_anzahl(s));
    l.ab = ab;
    for (size_t i = ab; i < liste_anzahl(s) && l.anzahl < pf::LISTE_SEITE; ++i) {
        pf::Listeneintrag& e = l.eintraege[l.anzahl++];
        e.stimme = s.dateien[i].stimme;
        // Ohne Titel (Pi vor Version 0.4 der Box): wenigstens durchgezaehlt.
        std::string titel = s.dateien[i].titel;
        if (titel.empty()) titel = "Aufnahme " + std::to_string(i + 1);
        pf::text_kopieren(e.titel, sizeof(e.titel), titel.c_str());
    }
    return l;
}

// Die Plaettchenliste fuers Pult: Reihenfolge wie im Stand (nach Namen).
size_t symbole_anzahl(const kz::Stand& s) {
    return s.symbole.size() < pf::KEINE ? s.symbole.size() : pf::KEINE - 1;
}

uint16_t symbole_kennung(const kz::Stand& s) {
    uint16_t k = pf::LISTE_KENNUNG_START;
    for (size_t i = 0; i < symbole_anzahl(s); ++i)
        k = pf::liste_kennung_weiter(k, s.symbole[i].name.c_str(), !s.symbole[i].klang.empty());
    return k;
}

uint8_t symbol_eintrag(const kz::Stand& s, const std::string& id) {
    if (id.empty()) return pf::KEINE;
    for (size_t i = 0; i < symbole_anzahl(s); ++i)
        if (s.symbole[i].id == id) return static_cast<uint8_t>(i);
    return pf::KEINE;
}

bool symbol_von(const kz::Stand& s, uint8_t eintrag, uint16_t kennung, std::string& id) {
    if (kennung != symbole_kennung(s)) return false;
    if (eintrag == pf::KEINE) {
        id.clear();
        return true;
    }
    if (eintrag >= symbole_anzahl(s)) return false;
    id = s.symbole[eintrag].id;
    return true;
}

pf::Liste symbolseite(const kz::Stand& s, uint8_t ab) {
    pf::Liste l;
    l.art = pf::ListenArt::plaettchen;
    l.kennung = symbole_kennung(s);
    l.gesamt = static_cast<uint8_t>(symbole_anzahl(s));
    l.ab = ab;
    for (size_t i = ab; i < symbole_anzahl(s) && l.anzahl < pf::LISTE_SEITE; ++i) {
        pf::Listeneintrag& e = l.eintraege[l.anzahl++];
        // "stimme" heisst hier: das Plaettchen hat einen Klang.
        e.stimme = !s.symbole[i].klang.empty();
        pf::text_kopieren(e.titel, sizeof(e.titel), s.symbole[i].name.c_str());
    }
    return l;
}

pf::Zustand zustand_fuers_pult() {
    pf::Zustand z;
    netz::Zustand n = netz::zustand();
    const kz::Stand& s = geraet->stand();
    z.start = start_nr;
    z.laufzeit_s = millis() / 1000;
    z.wlan = n.wlan;
    z.rssi = n.rssi;
    z.pi = n.pi;
    z.sek_seit_pi = n.sek_seit_pi;
    z.puffer = static_cast<uint16_t>(n.wartend > 0xFFFF ? 0xFFFF : n.wartend);
    z.ruht = geraet->ruht();
    z.spiel_jetzt = pf::spiel_nummer(geraet->aktuelles_spiel().c_str());
    if (s.spiel_aktiv("licht-und-klang")) z.spiele_aktiv |= 1 << (pf::SPIEL_LICHT_UND_KLANG - 1);
    if (s.spiel_aktiv("stimmen")) z.spiele_aktiv |= 1 << (pf::SPIEL_STIMMEN - 1);
    if (s.spiel_aktiv("kuckuck")) z.spiele_aktiv |= 1 << (pf::SPIEL_KUCKUCK - 1);
    if (s.spiel_aktiv("tierlaute")) z.spiele_aktiv |= 1 << (pf::SPIEL_TIERLAUTE - 1);
    if (s.spiel_aktiv("finden")) z.spiele_aktiv |= 1 << (pf::SPIEL_FINDEN - 1);
    z.lautstaerke_max = s.lautstaerke_max;
    z.helligkeit_max = s.helligkeit_max;
    z.vorgaben = fuer_funk(geraet->pult());
    std::strncpy(z.stand, s.stand.c_str(), sizeof(z.stand) - 1);
    std::strncpy(z.firmware, netz::FIRMWARE, sizeof(z.firmware) - 1);
    time_t uhr = time(nullptr);
    z.uhrzeit = uhr > 1704067200 ? static_cast<uint32_t>(uhr) : 0;  // vor NTP: unbekannt
    z.spielt = geraet->spielt();
    std::strncpy(z.figur, geraet->figur().c_str(), sizeof(z.figur) - 1);
    z.letztes = letztes;
    for (const auto& k : s.knoepfe) {
        if (k.nummer < 1 || k.nummer > pf::KNOEPFE) continue;
        uint8_t bit = static_cast<uint8_t>(1u << (k.nummer - 1));
        z.knoepfe |= bit;
        if (!k.symbol.empty()) z.symbole |= bit;
        z.klang[k.nummer - 1] = eintrag_von(s, k.klang);
        z.stimme[k.nummer - 1] = eintrag_von(s, k.stimme);
        z.plaettchen[k.nummer - 1] = symbol_eintrag(s, k.plaettchen);
    }
    z.liste_kennung = liste_kennung(s);
    z.liste_anzahl = static_cast<uint8_t>(liste_anzahl(s));
    z.symbole_kennung = symbole_kennung(s);
    z.symbole_anzahl = static_cast<uint8_t>(symbole_anzahl(s));
    z.frage = geraet->offene_frage();
    return z;
}

void verarbeite(const kz::Ausgabe& a);

void pult_bedienen(uint32_t jetzt) {
    pult::Eingang e;
    while (pult::naechste(e)) {
        if (e.befehl && e.b.art == pf::Befehlsart::liste) {
            // Statt des Zustands: die naechste Seite der Aufnahmeliste.
            pult::antworte_liste(e.mac, listenseite(geraet->stand(), e.b.eintrag));
            continue;
        }
        if (e.befehl && e.b.art == pf::Befehlsart::plaettchenliste) {
            pult::antworte_liste(e.mac, symbolseite(geraet->stand(), e.b.eintrag));
            continue;
        }
        if (e.befehl) {
            std::string id;
            const char* spiel = pf::spiel_name(e.b.spiel);
            if (e.b.art == pf::Befehlsart::ruhe) {
                logbuch::schreibe("[pult] Jetzt Ruhe\n");
                verarbeite(geraet->jetzt_ruhe(jetzt));
            } else if (e.b.art == pf::Befehlsart::belegen) {
                if (id_von(geraet->stand(), e.b.eintrag, e.b.liste_kennung, id)) {
                    logbuch::schreibe("[pult] Knopf %u bei %s: %s\n", e.b.knopf, spiel,
                                      id.empty() ? "nichts" : id.c_str());
                    verarbeite(geraet->belegen(spiel, e.b.knopf, id, jetzt));
                } else {
                    logbuch::schreibe("[pult] Belegung zu alter Liste verworfen\n");
                }
            } else if (e.b.art == pf::Befehlsart::plaettchen) {
                if (symbol_von(geraet->stand(), e.b.eintrag, e.b.liste_kennung, id)) {
                    logbuch::schreibe("[pult] Plaettchen auf Knopf %u: %s\n", e.b.knopf,
                                      id.empty() ? "keines" : id.c_str());
                    verarbeite(geraet->plaettchen(e.b.knopf, id, jetzt));
                } else {
                    logbuch::schreibe("[pult] Plaettchen zu alter Liste verworfen\n");
                }
            } else if (e.b.art == pf::Befehlsart::fragen) {
                logbuch::schreibe("[pult] Hoer und finde: Knopf %u\n", e.b.knopf);
                verarbeite(geraet->frage(e.b.knopf, jetzt));
            } else if (e.b.art == pf::Befehlsart::probe) {
                verarbeite(geraet->probe(spiel, e.b.knopf, jetzt));
            } else if (e.b.art == pf::Befehlsart::vorspielen) {
                if (id_von(geraet->stand(), e.b.eintrag, e.b.liste_kennung, id) && !id.empty())
                    verarbeite(geraet->vorspielen(id, jetzt));
            } else {
                verarbeite(geraet->pult(aus_funk(e.b.vorgaben), jetzt));
                // Gespeichert wird, was das Geraet daraus gemacht hat (gekappt).
                pf::Vorgaben gilt = fuer_funk(geraet->pult());
                vorgaben_speichern(gilt);
                logbuch::schreibe("[pult] Ton %s %u %%, Licht %s %u %%, Spiel %s\n",
                              gilt.stumm ? "stumm" : "an", gilt.lautstaerke,
                              gilt.licht_aus ? "aus" : "an", gilt.helligkeit,
                              gilt.spiel == pf::SPIEL_ALLE ? "alle" : pf::spiel_name(gilt.spiel));
            }
        }
        // Auf jedes Hallo und jeden Befehl: der Zustand danach.
        pult::antworte(e.mac, zustand_fuers_pult());
        std::memcpy(pult_mac, e.mac, sizeof(pult_mac));
        pult_bekannt = true;
        zustand_schieben = false;
    }
    if (zustand_schieben && pult_bekannt) pult::antworte(pult_mac, zustand_fuers_pult());
    zustand_schieben = false;
}

void verarbeite(const kz::Ausgabe& a) {
    if (a.ton_stoppen) ton::stoppen();
    if (a.probeton) ton::probeton(geraet->lautstaerke());
    if (a.ton_starten) {
        netz::klingt(true);  // vor melde(): sonst schreibt das Netz schon
        std::vector<std::string> pfade;
        for (const auto& id : a.ton) {
            const kz::Datei* d = geraet->stand().datei(id);
            if (d != nullptr) pfade.push_back(ablage::pfad(d->sha256));
        }
        // Auch ohne Datei geht der Auftrag an den Ton: Er meldet dann gleich
        // das Ende, und das Licht blendet wie gewohnt aus.
        ton::spielen(a.ton_nr, pfade, geraet->lautstaerke(), a.ton_ab_ms, a.ton_schleife);
    }
    for (const auto& m : a.meldungen) melde(m.art, m.knopf, m.uid, m.spiel, m.aufnahme, m.symbol);
}

}  // namespace

void setup() {
#if ARDUINO_USB_CDC_ON_BOOT
    // Log ueber die USB-Buchse. Ohne PC verwirft der Treiber sofort. Haengt
    // ein PC dran, der nicht mitliest, wartet eine Zeile hoechstens 20 ms
    // (Vorgabe: 100 ms). 0 waere schoener, zerstueckelt in dieser
    // Arduino-Version aber die Zeilen. Der grosse Puffer faengt Schuebe ab.
    Serial.setTxBufferSize(4096);
    Serial.setTxTimeoutMs(20);
#endif
    Serial.begin(115200);
    // Ab hier schreibt keine Aufgabe mehr selbst auf die Schnittstelle.
    logbuch::beginnen();
#if ARDUINO_USB_CDC_ON_BOOT
    // Nur am PC: kurz warten, damit der Monitor nach dem Flashen die
    // Startzeilen noch mitbekommt. Am Netzteil gibt es keinen Host, keine Pause.
    if (Serial) delay(1500);
#endif
    delay(50);
    uint32_t start = naechster_start();
    start_nr = start;
    logbuch::schreibe("\n[kinderzimmer] Firmware %s, Start %u\n", netz::FIRMWARE, static_cast<unsigned>(start));

    for (int pin : PIN_KNOPF) pinMode(pin, INPUT_PULLUP);
    licht::beginnen();
    ablage::beginnen();
    ton::beginnen();

    // Ohne Pi mit dem letzten Stand; ohne jeden Stand mit den Vorgaben.
    kz::Stand stand;
    if (ablage::stand_laden(stand)) {
        logbuch::schreibe("[kinderzimmer] Stand %s aus dem Flash\n", stand.stand.c_str());
    } else {
        stand = kz::stand_vorgabe();
        logbuch::schreibe("[kinderzimmer] Noch kein Stand, spiele mit den Vorgaben\n");
    }

    protokoll.reset(new kz::Protokoll(start));
    geraet.reset(new kz::Spielgeraet(stand));
    // Gespeicherte Vorgaben vom Pult vor dem Start setzen. Was pult() dabei
    // meldet, faellt weg: start() meldet gleich "start" und das richtige Spiel.
    geraet->pult(vorgaben_laden(), 0);
    // ESP-NOW braucht das WLAN im Stationsmodus; netz verbindet danach.
    WiFi.mode(WIFI_STA);
    // Kein Funk-Stromsparen: Mit WLAN-Verbindung schlaeft der Empfaenger sonst
    // zwischen den Beacons des Routers und verpasst die meisten Rundrufe des
    // Pults (gemessen: 1-6 von 30). Das Geraet haengt am Netzteil.
    WiFi.setSleep(false);
    pult::beginnen();
    netz::beginnen(start, stand);
    leser::beginnen();
    verarbeite(geraet->start(millis()));
    // Wachhund: Steht die Hauptschleife laenger als 5 s, startet das Geraet
    // neu. Lieber kurz neu als ein Spielzeug, das nicht mehr reagiert.
    enableLoopWDT();
}

void loop() {
    uint32_t jetzt = millis();

    bool irgendeiner = false;
    for (uint8_t i = 0; i < KNOPF_ANZAHL; ++i) {
        if (knoepfe[i].schritt(digitalRead(PIN_KNOPF[i]) == LOW, jetzt))
            verarbeite(geraet->knopf(i + 1, jetzt));
        irgendeiner = irgendeiner || knoepfe[i].gedrueckt();
    }
    // Board-LED leuchtet, solange ein Knopf gedrueckt ist: zum Pruefen der Verdrahtung.
    druckanzeige.schritt(irgendeiner, jetzt);
    licht::bord(druckanzeige.farbe());

    kz::Wechsel w;
    while (leser::wechsel(w)) {
        if (w.ab) verarbeite(geraet->figur_ab(jetzt));
        if (w.auf) verarbeite(geraet->figur_auf(w.uid, jetzt));
    }

    uint32_t nr;
    while (ton::fertig(nr)) geraet->wiedergabe_ende(nr, jetzt);

    pult_bedienen(jetzt);
    pult::statistik(jetzt);

    verarbeite(geraet->tick(jetzt));
    licht::zeigen(*geraet);

    // Neuer Stand nur in einer Spielpause, nie mitten im Spiel.
    bool pause = geraet->darf_abgleichen(jetzt);
    netz::darf_abgleichen(pause);
    netz::klingt(geraet->spielt());
    kz::Stand neu;
    if (pause && netz::neuer_stand(neu)) {
        logbuch::schreibe("[kinderzimmer] Spiele ab jetzt mit Stand %s\n", neu.stand.c_str());
        geraet->neuer_stand(neu);
        netz::stand_uebernommen(neu);
        melde(kz::Art::abgleich);
    }

    delay(5);
}
