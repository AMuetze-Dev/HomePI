#pragma once
// Das Spielgeraet: Eingaben rein, Licht, Ton und Protokoll raus.
//
// Phase 1 kennt zwei Spiele, die sich nicht in die Quere kommen, weil sie an
// verschiedenen Eingaben haengen:
//   licht-und-klang  Knopf -> sofort Licht in der Knopffarbe und sein Klang
//   stimmen          Figur auflegen -> Stimme, dann Klang der Figur
// Beide antworten, solange sie in `spiele_aktiv` stehen. Welches zuletzt
// benutzt wurde, steht als Ereignis "spiel" im Tagebuch.
//
// Paedagogische Leitlinien, die hier Code geworden sind: sofort und immer
// gleich (6), nie von sich aus (7), kein Blinken, Licht und Ton hart
// gedeckelt (8). Siehe modules/kinderzimmer/AGENTS.md.

#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "blende.h"
#include "farbe.h"
#include "protokoll.h"
#include "stand.h"

namespace kz {

struct Meldung {
    Art art = Art::start;
    uint8_t knopf = 0;
    std::string uid;
    std::string spiel;
    std::string aufnahme;  // bei belegung
    std::string symbol;    // bei plaettchen und frage
};

// Vorgaben vom Elternpult. Sie wirken nur unterhalb der Grenzen vom Pi:
// 100 % ist die Grenze, mehr wird auf 100 gekappt.
struct Pultvorgaben {
    bool stumm = false;
    bool licht_aus = false;
    uint8_t lautstaerke = 100;  // Prozent von lautstaerke_max
    uint8_t helligkeit = 100;   // Prozent von helligkeit_max
    std::string spiel;          // leer = alle, die der Pi erlaubt
};

struct Ausgabe {
    std::vector<Meldung> meldungen;
    bool ton_stoppen = false;  // laufenden Ton abbrechen (vor einem neuen)
    bool ton_starten = false;
    std::vector<std::string> ton;  // Aufnahme-IDs, nacheinander
    uint32_t ton_nr = 0;           // Kennung fuer wiedergabe_ende()
    uint32_t ton_ab_ms = 0;        // erste Datei ab dieser Stelle (Kuckuck)
    bool ton_schleife = false;     // erste Datei immer wieder (Kuckuck)
    bool probeton = false;         // kurzer Ton in der neuen Lautstaerke (Pult)
};

class Spielgeraet {
   public:
    static constexpr uint8_t LEDS = 8;
    static constexpr uint32_t AN_MS = 150;              // Aufblenden: sofort, aber weich
    static constexpr uint32_t NACHLEUCHTEN_MS = 2000;   // nach dem Klang
    static constexpr uint32_t AUS_MS = 1200;            // Abblenden
    static constexpr uint32_t RUHE_AUS_MS = 3000;       // Abblenden in die Ruhe
    static constexpr uint32_t ABGLEICH_PAUSE_MS = 15000;
    static constexpr uint32_t LAENGSTER_TAKT_MS = 50;   // laengere Luecken werden kein Sprung

    explicit Spielgeraet(Stand stand);

    Ausgabe start(uint32_t jetzt);
    Ausgabe knopf(uint8_t nummer, uint32_t jetzt);
    Ausgabe figur_auf(const std::string& uid, uint32_t jetzt);
    Ausgabe figur_ab(uint32_t jetzt);
    void wiedergabe_ende(uint32_t ton_nr, uint32_t jetzt);
    Ausgabe tick(uint32_t jetzt);

    // Vom Elternpult. Stumm bricht einen laufenden Ton ab, Licht aus blendet
    // ab, eine andere Spielwahl erscheint als Ereignis "spiel".
    Ausgabe pult(Pultvorgaben vorgaben, uint32_t jetzt);
    const Pultvorgaben& pult() const { return pult_; }
    // Wie nach ruhe_nach_min, nur sofort. Der naechste Druck weckt.
    Ausgabe jetzt_ruhe(uint32_t jetzt);
    const std::string& aktuelles_spiel() const { return aktuelles_spiel_; }

    // Vom Elternpult: bei diesem Spiel liegt diese Aufnahme auf dem Knopf
    // (leer = nichts). Gilt sofort, klingt zur Probe und geht als Ereignis
    // "belegung" an den Pi, der es in seine Einstellungen uebernimmt. Ein
    // Symbol auf dem Knopf haelt den Klang bei Licht und Klang fest.
    Ausgabe belegen(const std::string& spiel, uint8_t knopf, const std::string& id,
                    uint32_t jetzt);
    // Vom Elternpult: zeigt einen Knopf, Licht und Ton wie beim Druck im
    // Spiel, aber ohne Meldung - es hat ja kein Kind gedrueckt.
    Ausgabe probe(const std::string& spiel, uint8_t knopf, uint32_t jetzt);
    // Vom Elternpult: eine Aufnahme anhoeren, bevor sie auf einen Knopf kommt.
    Ausgabe vorspielen(const std::string& id, uint32_t jetzt);
    // Welches Knopfspiel ein Druck gerade bedient. nullptr = keines.
    const char* knopfspiel() const;

    // Vom Elternpult: dieses Plaettchen steckt jetzt auf dem Knopf (leer =
    // abgenommen). Der Knopf klingt sofort danach, ein Knopf, der es vorher
    // trug, wieder wie er selbst. Geht als "plaettchen" an den Pi.
    Ausgabe plaettchen(uint8_t knopf, const std::string& id, uint32_t jetzt);

    // Hoer und finde, vom Elternpult: Die Box spielt den Klang des
    // Plaettchens auf `knopf` (0 = eines davon, nicht zweimal dasselbe), ohne
    // Licht. Richtig gedrueckt: Licht und Lob. Daneben: was sie gedrueckt
    // hat, dann die Frage noch einmal. Nie von sich aus (Leitlinie 7).
    Ausgabe frage(uint8_t knopf, uint32_t jetzt);
    uint8_t offene_frage() const { return frage_; }

    // Gilt ab der naechsten Handlung. Nur aufrufen, wenn darf_abgleichen().
    void neuer_stand(Stand stand);
    const Stand& stand() const { return stand_; }

    // Kein Ton, keine Figur, eine Weile nichts gedrueckt: Jetzt stoert ein
    // Abgleich niemanden.
    bool darf_abgleichen(uint32_t jetzt) const;
    bool ruht() const { return ruht_; }
    bool spielt() const { return spielt_; }
    const std::string& figur() const { return figur_; }  // UID auf dem Leser

    Farbe led(uint8_t index) const;
    // Grenze vom Pi mal Anteil vom Pult; stumm = 0.
    uint8_t lautstaerke() const;

   private:
    void handlung(uint32_t jetzt);
    bool spiel_erlaubt(const char* spiel) const;
    void leuchte(uint8_t nummer, const Knopf& k, uint32_t jetzt);
    Ausgabe finden_druck(uint8_t nummer, const Knopf& k, uint32_t jetzt);
    bool kann_fragen(const Knopf& k) const;
    uint32_t zufall();
    static const std::string& belegung(const Knopf& k, const char* spiel);
    // Welches Spiel bedient eine aufgelegte Figur? nullptr = keines.
    const char* figurenspiel(const Figur& f) const;
    void kuckuck_merken(uint32_t jetzt);
    // Rituale: Zahnbuerste und "Gute Nacht". nullptr = keine Ritualfigur.
    const std::string* ritualton(const Figur& f) const;
    void ritual_merken(uint32_t jetzt);
    void alles_abblenden(uint32_t dauer_ms);
    void spielwechsel(const char* spiel, Ausgabe& a);
    void ton_stoppen(Ausgabe& a);
    void ton_starten(std::vector<std::string> ids, int led, Ausgabe& a);

    Stand stand_;
    Pultvorgaben pult_;
    Blende blende_[LEDS];
    Farbe farbe_[LEDS];
    bool haelt_[LEDS] = {};
    uint32_t halten_bis_[LEDS] = {};

    bool spielt_ = false;
    uint32_t ton_nr_ = 0;
    int led_zum_ton_ = -1;

    std::string figur_;

    // Kuckuck: wo das Lied jeder Figur stand, als sie weggenommen wurde.
    bool kuckuck_laeuft_ = false;
    std::string kuckuck_uid_;
    uint32_t kuckuck_ab_ = 0;
    uint32_t kuckuck_seit_ = 0;
    uint32_t kuckuck_dauer_ = 0;
    std::map<std::string, uint32_t> kuckuck_stellen_;
    // Rituale: wo Lied oder Geschichte stand, als die Figur ging. Je Datei,
    // damit eine neue Abendgeschichte von vorn beginnt.
    bool ritual_laeuft_ = false;
    std::string ritual_uid_;
    std::string ritual_id_;
    uint32_t ritual_ab_ = 0;
    uint32_t ritual_seit_ = 0;
    std::map<std::string, uint32_t> ritual_stellen_;
    std::string aktuelles_spiel_;
    bool hatte_handlung_ = false;
    uint32_t letzte_handlung_ = 0;
    bool ruht_ = false;
    uint32_t letzter_takt_ = 0;

    // Hoer und finde
    uint8_t frage_ = 0;
    uint8_t letzte_frage_ = 0;
    uint32_t zufall_ = 0x2545F491u;
};

}  // namespace kz
