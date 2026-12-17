#pragma once
// Funk zwischen Spielgeraet und Elternpult, per ESP-NOW.
//
// Ablauf: Das Pult ruft "hallo" (Rundruf, auf jedem WLAN-Kanal, bis es
// Antwort bekommt). Das Spielgeraet antwortet mit seinem Zustand. Befehle des
// Pults tragen die Sitzung aus dem letzten Zustand und eine steigende Nummer.
// Ohne Pult funkt das Spielgeraet nichts.
//
// Jede Nachricht endet mit 16 Byte HMAC-SHA256 ueber alles davor, mit einem
// Schluessel, den nur die beiden Geraete kennen (secrets.h). Ein fremdes
// Geraet kann so weder steuern noch einen Zustand vortaeuschen; ein
// mitgeschnittener Befehl gilt kein zweites Mal (Befehlspruefer).
//
// Aufbau: 'K' 'Z' VERSION TYP Nutzlast... HMAC[16]. Zahlen little-endian.

#include <cstddef>
#include <cstdint>

namespace pf {

// 2: Zustand mit Uhrzeit, Figur auf dem Leser, laufendem Ton, letztem
//    Ereignis; Spiele Kuckuck und Wer macht was?.
// 3: Belegung je Spiel im Zustand, Aufnahmeliste, Befehle belegen, probe,
//    vorspielen, liste. Beide Geraete gemeinsam flashen.
// 4: Plaettchen je Knopf und offene Frage im Zustand, Plaettchenliste,
//    Befehle plaettchen, fragen, plaettchenliste; Spiel Hoer und finde.
constexpr uint8_t VERSION = 4;
constexpr size_t MAX_LAENGE = 250;  // Obergrenze einer ESP-NOW-Nachricht
constexpr size_t SIGNATUR = 16;

// Spiele als Zahl. 0 heisst bei Vorgaben "alle, die der Pi erlaubt".
constexpr uint8_t SPIEL_ALLE = 0;
constexpr uint8_t SPIEL_LICHT_UND_KLANG = 1;
constexpr uint8_t SPIEL_STIMMEN = 2;
constexpr uint8_t SPIEL_KUCKUCK = 3;
constexpr uint8_t SPIEL_TIERLAUTE = 4;
constexpr uint8_t SPIEL_FINDEN = 5;
const char* spiel_name(uint8_t nummer);  // "" fuer SPIEL_ALLE und Unbekanntes
uint8_t spiel_nummer(const char* name);  // SPIEL_ALLE fuer Unbekanntes

struct Schluessel {
    uint8_t bytes[16] = {};
};
// 32 Hexzeichen.
bool schluessel_lesen(const char* hex, Schluessel& aus);

enum class Typ : uint8_t { hallo = 1, zustand = 2, befehl = 3, liste = 4 };

// Knoepfe am Spielgeraet. Belegungen zeigen auf einen Eintrag der
// Aufnahmeliste (Reihenfolge wie im Stand vom Pi); KEINE = nichts darauf.
constexpr uint8_t KNOEPFE = 8;
constexpr uint8_t KEINE = 0xFF;

// Kopiert hoechstens groesse-1 Byte und schneidet nie mitten in einem
// UTF-8-Zeichen ab. Das Ziel ist immer abgeschlossen.
void text_kopieren(char* ziel, size_t groesse, const char* quelle);

// Kennung der Aufnahmeliste: aendert sie sich, holt das Pult sie neu.
constexpr uint16_t LISTE_KENNUNG_START = 0x811C;
uint16_t liste_kennung_weiter(uint16_t kennung, const char* titel, bool stimme);

// Was die Eltern am Pult einstellen. Alles relativ zu den Grenzen vom Pi:
// 100 % ist die Grenze, mehr gibt es nicht.
struct Vorgaben {
    bool stumm = false;
    bool licht_aus = false;
    uint8_t lautstaerke = 100;  // Prozent von lautstaerke_max
    uint8_t helligkeit = 100;   // Prozent von helligkeit_max
    uint8_t spiel = SPIEL_ALLE;
};

// Ereignisse wie im Protokoll an den Pi, als Zahl.
constexpr uint8_t EREIGNIS_KEINES = 0;
constexpr uint8_t EREIGNIS_START = 1;
constexpr uint8_t EREIGNIS_KNOPF = 2;
constexpr uint8_t EREIGNIS_FIGUR_AUF = 3;
constexpr uint8_t EREIGNIS_FIGUR_AB = 4;
constexpr uint8_t EREIGNIS_SPIEL = 5;
constexpr uint8_t EREIGNIS_RUHE = 6;
constexpr uint8_t EREIGNIS_ABGLEICH = 7;
constexpr uint8_t EREIGNIS_BELEGUNG = 8;
constexpr uint8_t EREIGNIS_PLAETTCHEN = 9;
constexpr uint8_t EREIGNIS_FRAGE = 10;
const char* ereignis_name(uint8_t art);  // fuer die Anzeige, "" bei keinem

struct Letztes {
    uint32_t nr = 0;  // laufend je Start des Spielgeraets
    uint8_t art = EREIGNIS_KEINES;
    uint8_t knopf = 0;
    char text[21] = {};  // UID oder Spiel
};

struct Zustand {
    uint32_t sitzung = 0;  // Zufall je Start des Spielgeraets
    uint32_t start = 0;
    uint32_t laufzeit_s = 0;
    bool wlan = false;
    int8_t rssi = 0;
    bool pi = false;                       // letzte Anfrage an den Pi ging gut
    uint32_t sek_seit_pi = 0xFFFFFFFF;     // seit dem letzten Erfolg; 0xFFFFFFFF = nie
    uint16_t puffer = 0;                   // Ereignisse, die noch nicht beim Pi sind
    bool ruht = false;
    uint8_t spiel_jetzt = SPIEL_ALLE;      // zuletzt benutztes Spiel
    uint8_t spiele_aktiv = 0;              // Bitmaske: 1 << (nummer - 1)
    uint8_t lautstaerke_max = 0;
    uint8_t helligkeit_max = 0;
    Vorgaben vorgaben;
    char stand[17] = {};
    char firmware[12] = {};
    uint32_t uhrzeit = 0;   // Sekunden seit 1970 (UTC), 0 = unbekannt
    bool spielt = false;    // gerade laeuft Ton
    char figur[21] = {};    // UID auf dem Leser, leer = keine
    Letztes letztes;
    uint8_t knoepfe = 0;  // Bitmaske: Knopf n eingerichtet = 1 << (n - 1)
    uint8_t symbole = 0;  // Bitmaske: ein Symbol haelt den Klang fest
    uint8_t klang[KNOEPFE] = {KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE};
    uint8_t stimme[KNOEPFE] = {KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE};
    uint16_t liste_kennung = 0;
    uint8_t liste_anzahl = 0;
    // Plaettchen je Knopf: Eintrag der Plaettchenliste, KEINE = keines.
    uint8_t plaettchen[KNOEPFE] = {KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE, KEINE};
    uint16_t symbole_kennung = 0;
    uint8_t symbole_anzahl = 0;
    uint8_t frage = 0;  // Hoer und finde: gefragter Knopf, 0 = keine Frage offen
};

// vorgaben, ruhe: wie bisher. belegen: bei `spiel` liegt Eintrag `eintrag`
// auf `knopf` (KEINE = nichts). probe: Knopf zeigen, Licht und Ton wie im
// Spiel. vorspielen: Eintrag anhoeren. liste: Aufnahmeliste ab `eintrag`.
// plaettchen: Eintrag `eintrag` der Plaettchenliste steckt auf `knopf`
// (KEINE = abgenommen; liste_kennung = die der Plaettchen). fragen: Hoer und
// finde, nach dem Plaettchen auf `knopf` (0 = eines davon). plaettchenliste:
// Plaettchenliste ab `eintrag`.
enum class Befehlsart : uint8_t {
    vorgaben = 1,
    ruhe = 2,
    belegen = 3,
    probe = 4,
    vorspielen = 5,
    liste = 6,
    plaettchen = 7,
    fragen = 8,
    plaettchenliste = 9
};

struct Befehl {
    uint32_t sitzung = 0;
    uint32_t nr = 0;
    Befehlsart art = Befehlsart::vorgaben;
    Vorgaben vorgaben;  // bei Befehlsart::vorgaben
    uint8_t spiel = SPIEL_ALLE;
    uint8_t knopf = 0;
    uint8_t eintrag = KEINE;
    // Die Liste, auf die sich `eintrag` bezieht. Passt sie nicht mehr zu der
    // des Spielgeraets, gilt der Befehl nicht: der Eintrag waere ein anderer.
    uint16_t liste_kennung = 0;
};

// Eine Seite der Aufnahmeliste, Spielgeraet -> Pult.
constexpr uint8_t LISTE_SEITE = 8;
struct Listeneintrag {
    bool stimme = false;
    char titel[24] = {};
};
enum class ListenArt : uint8_t { aufnahmen = 0, plaettchen = 1 };
struct Liste {
    ListenArt art = ListenArt::aufnahmen;
    uint16_t kennung = 0;
    uint8_t ab = 0;
    uint8_t gesamt = 0;
    uint8_t anzahl = 0;
    Listeneintrag eintraege[LISTE_SEITE];
};

struct Nachricht {
    Typ typ = Typ::hallo;
    Zustand zustand;
    Befehl befehl;
    Liste liste;
};

// Liefern die Laenge oder 0, wenn `max` nicht reicht.
size_t kodiere_hallo(const Schluessel& k, uint8_t* aus, size_t max);
size_t kodiere_zustand(const Schluessel& k, const Zustand& z, uint8_t* aus, size_t max);
size_t kodiere_befehl(const Schluessel& k, const Befehl& b, uint8_t* aus, size_t max);
size_t kodiere_liste(const Schluessel& k, const Liste& l, uint8_t* aus, size_t max);

// false bei falscher Signatur, Laenge, Version oder Typ.
bool dekodiere(const Schluessel& k, const uint8_t* daten, size_t n, Nachricht& aus);

// Nimmt nur Befehle der eigenen Sitzung mit steigender Nummer an.
class Befehlspruefer {
   public:
    explicit Befehlspruefer(uint32_t sitzung) : sitzung_(sitzung) {}
    bool annehmen(const Befehl& b);
    uint32_t sitzung() const { return sitzung_; }

   private:
    uint32_t sitzung_;
    uint32_t letzte_nr_ = 0;
};

}  // namespace pf
