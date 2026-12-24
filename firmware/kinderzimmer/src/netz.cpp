#include "netz.h"

#include <Arduino.h>
#include <HTTPClient.h>
#include <LittleFS.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <WiFiClientSecure.h>
#include <mbedtls/sha256.h>
#include <time.h>

#include <cstring>

#include "abgleich.h"
#include "ablage.h"
#include "versand.h"
#include "zertifikate.h"

#if __has_include("secrets.h")
#include "secrets.h"
#include "logbuch.h"
#else
#error "include/secrets.h fehlt. Vorlage kopieren: cp include/secrets.beispiel.h include/secrets.h"
#endif

namespace netz {

namespace {

// PI_ADRESSE ist die Adresse des Artefakts, so wie die Website sie unter
// Kinderzimmer -> Geraete anzeigt (".../api/kinderzimmer"). Angehaengt wird
// nur noch der Geraeteteil.
const char* const PFAD_STAND = "/geraet/stand";
const char* const PFAD_DATEIEN = "/geraet/dateien/";
const char* const PFAD_EREIGNISSE = "/geraet/ereignisse";

constexpr uint32_t ERSTER_VERSUCH_OFFLINE_MS = 15000;  // so lange darf das WLAN beim Start brauchen
constexpr uint32_t ABGLEICH_WARTEN_MS = 60000;           // nach einem gescheiterten Abgleich
constexpr size_t FLASH_RESERVE = 64 * 1024;              // fuer Puffer und Stand
constexpr uint32_t WLAN_VERSUCH_MS = 30000;              // ohne WLAN: so oft neu versuchen
// In jeder Spielpause einmal je Minute nachfragen, ob es Neues gibt. Meist
// antwortet der Pi 304 ohne Inhalt. Ohne das kaeme eine abends ausgesuchte
// Geschichte erst nach dem naechsten Knopfdruck auf die Box.
constexpr uint32_t NACHFRAGE_MS = 60000;

// Ereignis als festes Paket fuer die Warteschlange (keine std::string darin).
struct Paket {
    uint32_t start, nr, ms;
    kz::Art art;
    uint8_t knopf;
    char zeit[32];
    char uid[24];
    char spiel[44];
};

QueueHandle_t eingang = nullptr;
TaskHandle_t aufgabe_ = nullptr;
SemaphoreHandle_t sperre = nullptr;

ablage::FlashPuffer puffer;
kz::Versand* versand = nullptr;
uint32_t start_ = 0;
uint32_t naechster_versand_ = 0;

// Unter `sperre`:
std::string stand_aktuell_;      // damit spielt das Geraet
std::string stand_vorbereitet_;  // geladen, wartet auf eine Spielpause
kz::Stand bereit_;
bool ist_bereit_ = false;
kz::Stand zum_aufraeumen_;  // der Stand, mit dem jetzt gespielt wird
bool aufraeumen_ = false;

// Fuer das Elternpult, ohne Sperre gelesen: einzelne Werte, die nur diese
// Aufgabe schreibt.
volatile bool pi_ok_ = false;
volatile uint32_t pi_zuletzt_ms_ = 0;  // 0 = noch nie erreicht
volatile uint32_t wartend_ = 0;

void pi_erreicht(bool ok) {
    pi_ok_ = ok;
    if (ok) pi_zuletzt_ms_ = millis() == 0 ? 1 : millis();
}

volatile bool darf_ = true;
volatile bool klingt_ = false;
volatile bool abgleich_noetig_ = true;  // der Start gleicht immer ab
uint32_t abgleich_ab_ = 0;
uint32_t letzte_nachfrage_ = 0;

WiFiClient klar;
WiFiClientSecure sicher;

struct Sperre {
    Sperre() { xSemaphoreTake(sperre, portMAX_DELAY); }
    ~Sperre() { xSemaphoreGive(sperre); }
};

bool ist_https() {
    return std::strncmp(PI_ADRESSE, "https://", 8) == 0;
}

WiFiClient& client() {
    if (ist_https()) return sicher;
    return klar;
}

bool oeffnen(HTTPClient& http, const String& pfad) {
    http.setConnectTimeout(5000);
    http.setTimeout(10000);
    http.setReuse(false);
    if (!http.begin(client(), String(PI_ADRESSE) + pfad)) return false;
    http.addHeader("Authorization", String("Bearer ") + GERAET_TOKEN);
    return true;
}

bool bekannt(const std::string& stand) {
    Sperre s;
    return stand == stand_aktuell_ || stand == stand_vorbereitet_;
}

// Warteschlange -> Versand. Nur diese Aufgabe fasst `versand` an.
void aufnehmen() {
    Paket p;
    while (xQueueReceive(eingang, &p, 0) == pdTRUE) {
        kz::Ereignis e;
        e.start = p.start;
        e.nr = p.nr;
        e.ms = p.ms;
        e.art = p.art;
        e.knopf = p.knopf;
        e.zeit = p.zeit;
        e.uid = p.uid;
        e.spiel = p.spiel;
        versand->neu(e);
    }
}

std::string hex(const uint8_t* b, size_t n) {
    static const char Z[] = "0123456789abcdef";
    std::string s;
    for (size_t i = 0; i < n; ++i) {
        s.push_back(Z[b[i] >> 4]);
        s.push_back(Z[b[i] & 15]);
    }
    return s;
}

// --- Abgleich ------------------------------------------------------------

bool laden(const kz::Datei& d) {
    HTTPClient http;
    if (!oeffnen(http, String(PFAD_DATEIEN) + d.id.c_str())) return false;
    int code = http.GET();
    if (code != 200) {
        logbuch::schreibe("[netz] Datei %s: HTTP %d\n", d.id.c_str(), code);
        http.end();
        return false;
    }
    int laenge = http.getSize();
    std::string ziel = ablage::zwischenpfad(d.sha256);
    File f = LittleFS.open(ziel.c_str(), "w");
    if (!f) {
        http.end();
        return false;
    }
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts_ret(&ctx, 0);
    WiFiClient* strom = http.getStreamPtr();
    uint8_t puffer[1024];
    uint32_t gesamt = 0;
    uint32_t zuletzt = millis();
    bool ok = true;
    while (laenge < 0 || gesamt < static_cast<uint32_t>(laenge)) {
        // Drueckt jemand waehrend des Ladens, hat der Klang Vorrang.
        if (klingt_) {
            delay(20);
            zuletzt = millis();
            continue;
        }
        size_t da = strom->available();
        if (da == 0) {
            if (!http.connected() || millis() - zuletzt > 10000) break;
            delay(2);
            continue;
        }
        size_t n = strom->readBytes(puffer, da < sizeof(puffer) ? da : sizeof(puffer));
        if (f.write(puffer, n) != n) {
            ok = false;
            break;
        }
        mbedtls_sha256_update_ret(&ctx, puffer, n);
        gesamt += n;
        zuletzt = millis();
    }
    uint8_t summe[32];
    mbedtls_sha256_finish_ret(&ctx, summe);
    mbedtls_sha256_free(&ctx);
    f.close();
    http.end();

    ok = ok && gesamt == d.bytes && kz::sha_gleich(hex(summe, 32), d.sha256);
    if (!ok) {
        logbuch::schreibe("[netz] Datei %s unvollstaendig oder falsch (%u Bytes)\n", d.id.c_str(),
                      static_cast<unsigned>(gesamt));
        LittleFS.remove(ziel.c_str());
    }
    return ok;
}

void abgleichen() {
    abgleich_noetig_ = false;
    letzte_nachfrage_ = millis();
    HTTPClient http;
    if (!oeffnen(http, PFAD_STAND)) return;
    std::string hat;
    {
        Sperre s;
        hat = stand_vorbereitet_.empty() ? stand_aktuell_ : stand_vorbereitet_;
    }
    if (!hat.empty()) http.addHeader("If-None-Match", String("\"") + hat.c_str() + "\"");
    int code = http.GET();
    String rumpf = code == 200 ? http.getString() : String();
    http.end();
    pi_erreicht(code == 200 || code == 304);
    if (code == 304) return;  // nichts Neues
    if (code != 200) {
        logbuch::schreibe("[netz] Stand: HTTP %d\n", code);
        abgleich_noetig_ = true;
        abgleich_ab_ = millis() + ABGLEICH_WARTEN_MS;
        return;
    }

    kz::Stand neu;
    std::string json(rumpf.c_str(), rumpf.length());
    kz::LeseErgebnis erg = kz::stand_lesen(json, neu);
    if (erg == kz::LeseErgebnis::format_zu_neu) {
        // Vertrag: alten Stand behalten und melden. Gemeldet wird hier ueber
        // die serielle Schnittstelle; der Pi sieht es am alten Stand im Kopf.
        logbuch::schreibe("[netz] Der Pi liefert ein neueres Format. Der alte Stand bleibt.\n");
        return;
    }
    if (erg != kz::LeseErgebnis::ok) {
        logbuch::schreibe("[netz] Stand nicht lesbar\n");
        abgleich_noetig_ = true;
        abgleich_ab_ = millis() + ABGLEICH_WARTEN_MS;
        return;
    }
    if (bekannt(neu.stand)) return;

    kz::Plan plan = kz::plane_abgleich(neu, [](const std::string& sha) { return ablage::vorhanden(sha); });
    if (plan.bytes + FLASH_RESERVE > ablage::frei()) {
        logbuch::schreibe("[netz] Zu wenig Flash: %u KB noetig, %u KB frei. Der alte Stand bleibt.\n",
                      static_cast<unsigned>(plan.bytes / 1024),
                      static_cast<unsigned>(ablage::frei() / 1024));
        return;
    }
    logbuch::schreibe("[netz] Abgleich auf %s: %u Dateien, %u KB\n", neu.stand.c_str(),
                  static_cast<unsigned>(plan.laden.size()), static_cast<unsigned>(plan.bytes / 1024));

    // Erst alles in den Zwischenordner. Der alte Stand spielt derweil weiter.
    ablage::zwischenordner_leeren();
    for (const auto& d : plan.laden) {
        aufnehmen();
        if (!laden(d)) {
            ablage::zwischenordner_leeren();
            abgleich_noetig_ = true;
            abgleich_ab_ = millis() + ABGLEICH_WARTEN_MS;
            return;
        }
    }
    // Dann umschalten. Neue Dateien stoeren die alten nicht (Name = Pruefsumme).
    for (const auto& d : plan.laden) ablage::uebernehmen(d.sha256);
    if (!ablage::stand_schreiben(json)) {
        logbuch::schreibe("[netz] Stand liess sich nicht speichern\n");
        abgleich_noetig_ = true;
        abgleich_ab_ = millis() + ABGLEICH_WARTEN_MS;
        return;
    }
    Sperre s;
    bereit_ = neu;
    ist_bereit_ = true;
    stand_vorbereitet_ = neu.stand;
}

void aufraeumen(const kz::Stand& stand) {
    for (const auto& sha : kz::ueberfluessig(stand, ablage::vorhandene())) {
        logbuch::schreibe("[netz] weg: %s\n", sha.c_str());
        ablage::entferne(sha);
    }
}

// --- Versand -------------------------------------------------------------

void senden() {
    kz::Stapel stapel = versand->stapel();
    if (stapel.ereignisse.empty()) {
        versand->erfolg(stapel);  // nur kaputte Zeilen
        return;
    }
    std::string stand;
    {
        Sperre s;
        stand = stand_aktuell_;
    }
    std::string rumpf = kz::sendung(start_, millis(), FIRMWARE, stand, stapel.ereignisse);

    HTTPClient http;
    int code = -1;
    String antwort;
    if (oeffnen(http, PFAD_EREIGNISSE)) {
        http.addHeader("Content-Type", "application/json");
        code = http.POST(reinterpret_cast<uint8_t*>(const_cast<char*>(rumpf.data())), rumpf.size());
        if (code == 200) antwort = http.getString();
        http.end();
    }

    // 400/422 heisst: Der Pi war da, nur der Inhalt passte ihm nicht.
    pi_erreicht(code == 200 || code == 400 || code == 422);
    if (code == 200) {
        versand->erfolg(stapel);
        std::string neu;
        if (kz::antwort_lesen(antwort.c_str(), neu) && !bekannt(neu)) {
            // Bis zur naechsten Spielpause kommt diese Antwort oefter: nur
            // einmal je Stand ins Log.
            static std::string gemeldet;
            if (neu != gemeldet) logbuch::schreibe("[netz] Der Pi hat einen neuen Stand: %s\n", neu.c_str());
            gemeldet = neu;
            abgleich_noetig_ = true;
            abgleich_ab_ = 0;
        }
    } else if (code == 400 || code == 422) {
        // Der Pi lehnt den Inhalt ab. Ein zweiter Versuch aendert daran nichts,
        // und ein haengender Stapel hielte alle folgenden auf.
        logbuch::schreibe("[netz] Ereignisse abgelehnt (HTTP %d), %u verworfen\n", code,
                      static_cast<unsigned>(stapel.ereignisse.size()));
        versand->erfolg(stapel);
    } else {
        logbuch::schreibe("[netz] Ereignisse: HTTP %d, %u im Flash\n", code,
                      static_cast<unsigned>(puffer.anzahl() + stapel.aus_ram));
        versand->fehlschlag(stapel, klingt_);
        naechster_versand_ = millis() + versand->wartezeit_ms();
    }
}

// --- Aufgabe -------------------------------------------------------------

bool uhr_gestellt() {
    return time(nullptr) > 1704067200;
}

void aufgabe(void*) {
    // Warum das WLAN fehlt, soll im Log stehen, nicht nur, dass es fehlt.
    WiFi.onEvent(
        [](WiFiEvent_t, WiFiEventInfo_t info) {
            uint8_t grund = info.wifi_sta_disconnected.reason;
            logbuch::schreibe("[netz] WLAN getrennt: %s (%u)\n",
                              WiFi.disconnectReasonName(static_cast<wifi_err_reason_t>(grund)), grund);
        },
        ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    // Angemeldet heisst: Das Passwort stimmt. Kommt danach keine Adresse,
    // liegt es an der Adressvergabe (DHCP) im Router.
    WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) { logbuch::schreibe("[netz] WLAN angemeldet, warte auf Adresse\n"); },
                 ARDUINO_EVENT_WIFI_STA_CONNECTED);
    WiFi.mode(WIFI_STA);
    // Kein staendiges Wiederverbinden: Jeder Versuch sucht alle Kanaele ab,
    // und solange er sucht, verliert das Elternpult (ESP-NOW) den Faden.
    // Deshalb hoechstens alle WLAN_VERSUCH_MS ein Versuch.
    WiFi.setAutoReconnect(false);
    WiFi.setSleep(false);  // siehe main.cpp: sonst hoert das Pult kaum etwas
    WiFi.begin(WLAN_NAME, WLAN_PASSWORT);
    uint32_t letzter_versuch = millis();
    bool jemals_verbunden = false;
    bool ntp_gestartet = false;
    uint32_t verbunden_seit = 0;

    for (;;) {
        aufnehmen();

        bool aufraeumen_jetzt = false;
        kz::Stand behalten;
        {
            Sperre s;
            if (aufraeumen_) {
                aufraeumen_ = false;
                aufraeumen_jetzt = true;
                // Was gespielt wird und was schon fuer danach bereitliegt.
                behalten = zum_aufraeumen_;
                if (ist_bereit_)
                    behalten.dateien.insert(behalten.dateien.end(), bereit_.dateien.begin(),
                                            bereit_.dateien.end());
            }
        }
        if (aufraeumen_jetzt) aufraeumen(behalten);

        if (WiFi.status() != WL_CONNECTED) {
            verbunden_seit = 0;
            // Ohne Verbindung sofort in den Flash: Ausschalten kostet dann nichts.
            if (jemals_verbunden || millis() > ERSTER_VERSUCH_OFFLINE_MS) versand->offline(klingt_);
            wartend_ = versand->wartend();
            pi_ok_ = false;
            if (millis() - letzter_versuch >= WLAN_VERSUCH_MS) {
                WiFi.disconnect();
                WiFi.begin(WLAN_NAME, WLAN_PASSWORT);
                letzter_versuch = millis();
            }
            ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000));
            continue;
        }
        if (!jemals_verbunden) {
            logbuch::schreibe("[netz] WLAN verbunden, %s\n", WiFi.localIP().toString().c_str());
        }
        jemals_verbunden = true;
        if (verbunden_seit == 0) verbunden_seit = millis();
        if (!ntp_gestartet) {
            configTime(0, 0, "pool.ntp.org", "time.cloudflare.com");
            ntp_gestartet = true;
        }
        // TLS prueft die Gueltigkeit des Zertifikats; ohne Uhr scheitert das.
        // Zehn Sekunden auf NTP warten, dann trotzdem versuchen.
        if (ist_https() && !uhr_gestellt() && millis() - verbunden_seit < 10000) {
            ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(250));
            continue;
        }

        if (!abgleich_noetig_ && millis() - letzte_nachfrage_ >= NACHFRAGE_MS) abgleich_noetig_ = true;
        if (abgleich_noetig_ && darf_ && static_cast<int32_t>(millis() - abgleich_ab_) >= 0)
            abgleichen();

        aufnehmen();
        // Nach einem Fehlschlag: was wegen eines Klangs liegen blieb, nachholen.
        if (versand->wartezeit_ms() > 0) versand->offline(klingt_);
        wartend_ = versand->wartend();
        if (versand->offen() && static_cast<int32_t>(millis() - naechster_versand_) >= 0) {
            senden();
            continue;  // gleich weiter, falls mehr als ein Stapel wartet
        }
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000));
    }
}

}  // namespace

void beginnen(uint32_t start, const kz::Stand& stand) {
    start_ = start;
    stand_aktuell_ = stand.stand;
    sperre = xSemaphoreCreateMutex();
    eingang = xQueueCreate(128, sizeof(Paket));
    versand = new kz::Versand(puffer);
    if (ist_https()) {
#ifdef PI_CA_ZERTIFIKAT
        sicher.setCACert(PI_CA_ZERTIFIKAT);
#else
        sicher.setCACert(LETSENCRYPT_WURZELN);
#endif
    }
    // Reste eines abgebrochenen Abgleichs und Dateien, die keiner mehr braucht.
    ablage::zwischenordner_leeren();
    aufraeumen(stand);
    logbuch::schreibe("[netz] %u Ereignisse warten im Flash\n", static_cast<unsigned>(puffer.anzahl()));
    xTaskCreatePinnedToCore(aufgabe, "netz", 12288, nullptr, 2, &aufgabe_, 0);
}

void melde(const kz::Ereignis& e) {
    Paket p;
    std::memset(&p, 0, sizeof(p));
    p.start = e.start;
    p.nr = e.nr;
    p.ms = e.ms;
    p.art = e.art;
    p.knopf = e.knopf;
    std::strncpy(p.zeit, e.zeit.c_str(), sizeof(p.zeit) - 1);
    std::strncpy(p.uid, e.uid.c_str(), sizeof(p.uid) - 1);
    std::strncpy(p.spiel, e.spiel.c_str(), sizeof(p.spiel) - 1);
    if (xQueueSend(eingang, &p, 0) != pdTRUE) logbuch::schreibe("[netz] Warteschlange voll, Ereignis fehlt\n");
    if (aufgabe_ != nullptr) xTaskNotifyGive(aufgabe_);
}

void darf_abgleichen(bool ja) {
    darf_ = ja;
}

void klingt(bool ja) {
    klingt_ = ja;
}

bool neuer_stand(kz::Stand& aus) {
    Sperre s;
    if (!ist_bereit_) return false;
    aus = bereit_;
    ist_bereit_ = false;
    return true;
}

void stand_uebernommen(const kz::Stand& stand) {
    {
        Sperre s;
        stand_aktuell_ = stand.stand;
        if (!ist_bereit_) stand_vorbereitet_.clear();
        zum_aufraeumen_ = stand;
        aufraeumen_ = true;
    }
    if (aufgabe_ != nullptr) xTaskNotifyGive(aufgabe_);
}

Zustand zustand() {
    Zustand z;
    z.wlan = WiFi.status() == WL_CONNECTED;
    z.rssi = z.wlan ? static_cast<int8_t>(WiFi.RSSI()) : 0;
    z.pi = pi_ok_;
    uint32_t zuletzt = pi_zuletzt_ms_;
    z.sek_seit_pi = zuletzt == 0 ? 0xFFFFFFFF : (millis() - zuletzt) / 1000;
    z.wartend = wartend_;
    return z;
}

std::string uhrzeit() {
    return kz::iso_utc(static_cast<int64_t>(time(nullptr)));
}

}  // namespace netz
