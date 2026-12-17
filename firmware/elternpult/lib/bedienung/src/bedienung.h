#pragma once
// Bedienlogik des Elternpults, ohne Display und ohne Funk.
//
// Das Pult kennt nur, was das Spielgeraet zuletzt gemeldet hat. Ein Tippen
// erzeugt einen Befehl mit den kompletten Vorgaben (nicht nur der Aenderung):
// Geht einer verloren, macht der naechste alles wieder richtig.

#include <cstdint>

#include "pultfunk.h"

namespace ep {

enum class Taste : uint8_t {
    ton,      // stumm an/aus
    licht,    // Licht aus/an
    leiser,
    lauter,
    dunkler,
    heller,
    ruhe,     // jetzt Ruhe
    spiel_alle,
    spiel_licht,
    spiel_stimmen,
    spiel_kuckuck,
    spiel_tierlaute,
    spiel_finden,
};

class Bedienung {
   public:
    static constexpr uint32_t VERBINDUNG_MS = 6000;  // so lange gilt ein Zustand
    static constexpr uint8_t SCHRITT = 10;           // Prozent je Tippen

    void zustand(const pf::Zustand& z, uint32_t jetzt);
    bool verbunden(uint32_t jetzt) const;

    // Was die Anzeige zeigen soll: der letzte Zustand, mit den eigenen
    // Wunschvorgaben statt der gemeldeten.
    const pf::Zustand& anzeige() const;
    bool spiel_waehlbar(uint8_t spiel) const;

    // Aendert die Wunschvorgaben, auch ohne Verbindung. true, wenn dabei ein
    // Befehl zum Senden entstand (nur mit Verbindung). "Ruhe" gibt es nur mit
    // Verbindung: Eine Ruhe, die Minuten spaeter ankommt, waere eine Ueberraschung.
    bool tippe(Taste t, uint32_t jetzt, pf::Befehl& aus);

    // Das Pult ist die Quelle der Einstellungen. Weicht das, was das
    // Spielgeraet meldet, vom Wunsch ab, entsteht hoechstens alle
    // WIEDERHOLEN_MS ein Befehl mit dem Wunsch.
    static constexpr uint32_t WIEDERHOLEN_MS = 2000;
    bool abgleich(uint32_t jetzt, pf::Befehl& aus);
    const pf::Vorgaben& soll() const { return soll_; }
    bool synchron() const;
    // Gespeicherter Wunsch nach einem Neustart des Pults.
    void soll_laden(const pf::Vorgaben& v);

    // Belegung je Spiel, nur mit Verbindung: Eintrag `eintrag` der
    // Aufnahmeliste (pf::KEINE = nichts) auf Knopf `knopf`. Die Anzeige zeigt
    // es sofort; der naechste Zustand bestaetigt oder korrigiert es.
    bool belegen(uint8_t spiel, uint8_t knopf, uint8_t eintrag, uint32_t jetzt, pf::Befehl& aus);
    // Knopf an der Box zeigen, Licht und Ton wie im Spiel.
    bool probe(uint8_t spiel, uint8_t knopf, uint32_t jetzt, pf::Befehl& aus);
    // Eine Aufnahme an der Box anhoeren.
    bool vorspielen(uint8_t eintrag, uint32_t jetzt, pf::Befehl& aus);
    // Seite der Aufnahmeliste ab `ab` erbitten.
    bool liste(uint8_t ab, uint32_t jetzt, pf::Befehl& aus);

    // Plaettchen `eintrag` (pf::KEINE = abnehmen) auf Knopf `knopf`. Es gibt
    // jedes nur einmal: ein anderer Knopf verliert es, auch in der Anzeige.
    bool plaettchen(uint8_t knopf, uint8_t eintrag, uint32_t jetzt, pf::Befehl& aus);
    // Hoer und finde: nach dem Plaettchen auf `knopf` fragen, 0 = eines davon.
    bool fragen(uint8_t knopf, uint32_t jetzt, pf::Befehl& aus);
    bool plaettchenliste(uint8_t ab, uint32_t jetzt, pf::Befehl& aus);

   private:
    pf::Befehl befehl(pf::Befehlsart art, uint32_t jetzt);

    pf::Zustand z_;
    mutable pf::Zustand anzeige_;
    pf::Vorgaben soll_;
    uint32_t gesendet_ = 0;
    bool je_gesendet_ = false;
    bool hat_soll_ = false;
    bool hat_zustand_ = false;
    uint32_t zuletzt_ = 0;
    uint32_t nr_ = 0;
};

// Das Spielgeraet funkt auf dem Kanal seines WLANs. Das Pult sucht ihn,
// indem es die Kanaele durchgeht, bis eine Antwort kommt.
class Kanalsuche {
   public:
    static constexpr uint32_t WECHSEL_MS = 250;
    // So lange bleibt der zuletzt funktionierende Kanal nach einem Aussetzer.
    static constexpr uint32_t HALTEN_MS = 10000;
    uint8_t kanal(uint32_t jetzt, bool verbunden);

   private:
    uint8_t kanal_ = 1;
    bool begonnen_ = false;
    bool war_verbunden_ = false;
    uint32_t zuletzt_verbunden_ = 0;
    uint32_t seit_ = 0;
};

}  // namespace ep
