"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await, keine Fixtures. Genau deshalb laufen die
Tests dazu in Millisekunden - und nur deshalb benutzt man die rot-gruen-
Schleife wirklich. Alles, was I/O macht, gehoert in speicher.py.

Faustregel: Entscheidungen sind rein, Seiteneffekte sind dumm.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from homepi_core import ServiceError
from homepi_core.auth import VERWALTUNG, Rolle

# Liest eine Datei -- aber eine, die im Paket liegt und sich nie aendert,
# einmal gelesen und danach im Speicher. Das ist eine Tabelle von Konstanten
# in einer Textdatei und kein I/O im Sinn der Faustregel oben.
from . import texte
from .schemas import PruefdienstLage, Zusammenfassung


class StaffelUnbekannt(ServiceError):
    status = 404
    title = "Staffel unbekannt"


class SpielUnbekannt(ServiceError):
    status = 404
    title = "Spielbericht unbekannt"


class BefundUnbekannt(ServiceError):
    status = 404
    title = "Befund unbekannt"


class RegelUnbekannt(ServiceError):
    status = 404
    title = "Regel unbekannt"


class AuftragUnbekannt(ServiceError):
    status = 404
    title = "Auftrag unbekannt"


class SchonUnterwegs(ServiceError):
    status = 409
    title = "Es läuft schon einer"


class UebertragungUnbekannt(ServiceError):
    status = 404
    title = "Übertragung unbekannt"


class KeinZugang(ServiceError):
    status = 404
    title = "Kein DFBnet-Zugang hinterlegt"


class SchluesselFehlt(ServiceError):
    status = 503
    title = "Kein Schlüssel für die Zugangsdaten"


class SchluesselPasstNicht(ServiceError):
    status = 503
    title = "Die Zugangsdaten lassen sich nicht mehr lesen"


class StaffelVergeben(ServiceError):
    status = 409
    title = "Staffel bereits angelegt"


class NochOffeneBefunde(ServiceError):
    status = 409
    title = "Es sind noch Befunde offen"


class RegeldateiUnbekannt(ServiceError):
    status = 404
    title = "Regeldatei unbekannt"


class KeineEinsatzuebersicht(ServiceError):
    status = 404
    title = "Keine Einsatzübersicht vorhanden"


class KeinBlatt(ServiceError):
    status = 422
    title = "Das ist kein PDF"


class BlattZuGross(ServiceError):
    status = 413
    title = "Das PDF ist zu groß"


class AnsichtUnbekannt(ServiceError):
    status = 404
    title = "Keine Ansicht vorhanden"


class FallNichtAnlegbar(ServiceError):
    """Aus diesem Vorgang laesst sich kein Sportgerichtsfall anlegen.

    **Lieber hier als spaeter.** Eine vorgemerkte Zeile, der eine Pflichtangabe
    fehlt, scheitert erst draussen am Formular -- dann steht in der
    Warteschlange ein Fehler, dessen Ursache zwei Klicks entfernt in den
    Staffeleinstellungen liegt.
    """

    status = 409
    title = "Fall nicht anlegbar"


#: Was DFBnet im Erstellungsformular verlangt. Dieselben vier wie in
#: `fallanlage.Anlage.fehlende_felder` des Pruefdienstes -- hier, weil das
#: Artefakt sie kennt, bevor ein Browser startet.
def fall_pruefen(art: str, sportgericht: str, spielnummer: str, tatbestand: str) -> None:
    """Wirft, wenn ein Fall nicht vollstaendig angelegt werden koennte."""
    if art != "sportgericht":
        raise FallNichtAnlegbar(
            "Ein Sportgerichtsfall entsteht nur aus einem Vorgang der Art "
            f"'sportgericht'; dieser ist '{art}'."
        )
    fehlt = {
        "Sportgericht an der Staffel": sportgericht,
        "Spielnummer am Spielbericht": spielnummer,
        "Grund oder Text am Vorgang": tatbestand,
    }
    offen = [name for name, wert in fehlt.items() if not wert.strip()]
    if offen:
        raise FallNichtAnlegbar("Es fehlt noch: " + ", ".join(offen) + ".")


class BeispieldatenNichtErlaubt(ServiceError):
    """Ein Lauf wollte erfundene Spiele einspielen, und das war nicht gewollt.

    **Laut und nicht stillschweigend uebergangen.** Ein Prueflauf, der die
    Haelfte seiner Spiele verliert, sieht hinterher aus wie einer, bei dem
    nichts war -- und das ist die gefaehrlichste Zeile in der Warteschlange.
    Lieber ein abgebrochener Lauf mit einem Satz, der sagt, welcher Schalter
    fehlt.
    """

    status = 409
    title = "Beispieldaten sind nicht erlaubt"


class GrundFehlt(ServiceError):
    status = 422
    title = "Begruendung fehlt"


class SchonHinaus(ServiceError):
    status = 409
    title = "Dazu ist schon ein Schreiben hinausgegangen"


@dataclass(frozen=True, slots=True)
class BefundSicht:
    """Das Wenige, das die Regeln von einem Befund brauchen.

    Ein eigener Typ und nicht die Tabelle: so bleiben die Entscheidungen ohne
    Datenbank testbar, und eine Spalte mehr in `modelle.py` zwingt niemanden,
    die Tests anzufassen.
    """

    schwere: str
    entscheidung: str
    regel: str = ""
    titel: str = ""
    #: Fuer die Auswertung. Die Regeln selbst sehen nicht hinein.
    mannschaft: str = ""
    #: "2026-09". Der Monat und nicht der Tag: eine Saison hat zehn Monate
    #: und zweihundert Spieltage.
    monat: str = ""
    #: Womit der Aufrufer die Zeile wiederfindet, nachdem `sortiert` sie
    #: umgestellt hat. Undurchsichtig fuer die Regeln - sie sehen nur hinein,
    #: wenn jemand etwas falsch macht. Ueber (regel, titel) ging es nicht:
    #: zwei Spieler ohne Foto in einem Spiel haben denselben.
    schluessel: str = ""


@dataclass(frozen=True, slots=True)
class SpielSicht:
    abgehakt: bool
    befunde: list[BefundSicht] = field(default_factory=list)


# ── Abhaken ───────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Abhakbar:
    """Als eigener Typ statt als bool, damit der Grund an der Entscheidung
    haengt und der Router ihn weiterreichen kann, ohne ihn zu erraten."""

    erlaubt: bool
    offen: int = 0
    grund: str = ""


def darf_abgehakt_werden(befunde: Iterable[BefundSicht]) -> Abhakbar:
    """Die eine Zusage dieses Artefakts: nichts uebersehen.

    Ein Spielbericht gilt erst als erledigt, wenn zu **jedem** Befund eine
    Entscheidung vorliegt - gleich welcher Schwere. Auch ein Hinweis will
    gesehen worden sein; genau dafuer gibt es 'zur Kenntnis genommen'.
    """
    offen = sum(1 for b in befunde if b.entscheidung == "offen")
    if not offen:
        return Abhakbar(True)
    wort = "Befund braucht" if offen == 1 else "Befunde brauchen"
    return Abhakbar(False, offen, f"{offen} {wort} noch eine Entscheidung")


# ── Entscheidung ──────────────────────────────────────────────────────────


def entscheidung_pruefen(art: str, grund: str) -> str:
    """Gibt den bereinigten Grund zurueck oder wirft.

    'verworfen' heisst: kein Verstoss. Das ist die einzige Entscheidung, die
    einen Befund aus der Bearbeitung nimmt - ohne Begruendung waere sie ein
    halbes Jahr spaeter nicht mehr nachvollziehbar, und genau danach fragt ein
    Verein.
    """
    bereinigt = grund.strip()
    if art == "verworfen" and not bereinigt:
        raise GrundFehlt("Zum Verwerfen eines Befundes gehört eine Begründung")
    return bereinigt


def darf_zurueckgenommen_werden(vorgang_zustand: str | None) -> None:
    """Eine Entscheidung zurueckzunehmen geht - solange nichts hinaus ist.

    Ein Entwurf laesst sich verwerfen, und danach ist der Befund wieder offen.
    Ein **versandtes** Schreiben nicht: der Verein hat es, und ein Befund, der
    hier wieder "offen" heisst, waere eine Akte, die dem widerspricht, was
    draussen steht. Erst den Vorgang zuruueckholen, dann den Befund.
    """
    if vorgang_zustand in ("versandt", "erledigt"):
        raise SchonHinaus(
            "Zu diesem Befund ist ein Schreiben versandt. Erst den Vorgang "
            "zurueck in den Entwurf stellen oder verwerfen."
        )


# ── Ein zweiter Prueflauf ─────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class BefundSpur:
    """Woran ein Befund im naechsten Prueflauf wiederzuerkennen ist."""

    regel: str
    person: str
    mannschaft: str
    text: str
    mit_vorgang: bool = False

    @property
    def wer(self) -> tuple[str, str, str]:
        """Regel, Person und Mannschaft.

        Die Mannschaft, weil nicht jede Regel eine Person nennt: eine
        verspaetete Bestaetigung kann es je Spiel zweimal geben, und das
        Schreiben an den Heimverein gehoert nicht an den Befund des Gastes.
        """
        return (self.regel, self.person, self.mannschaft)


@dataclass(frozen=True, slots=True)
class Abgleich:
    """Was aus den Befunden des frueheren Laufs wird. Alles sind Stellen darin."""

    #: Je gemeldetem Befund der fruehere, der er ist -- oder `None`: ein neuer.
    weiter: list[int | None]
    #: Nicht mehr gemeldet, aber es haengt ein Vorgang daran.
    bleiben: list[int]
    #: Nicht mehr gemeldet, und nichts haengt daran.
    gehen: list[int]


def abgleichen(frueher: Sequence[BefundSpur], gemeldet: Sequence[BefundSpur]) -> Abgleich:
    """Die Befunde zweier Laeufe desselben Spiels einander zuordnen.

    Stehen zwei mit gleicher Regel, Person und Mannschaft da, entscheidet der
    Text. Was danach uebrig ist, gilt nur dann als dasselbe, wenn keiner am Text
    zu erkennen war und es gleich viele sind: dann hat die Regel neu formuliert.
    Sonst wird **nicht geraten** -- ein Befund zu viel faellt auf, ein Schreiben
    am falschen Befund nicht.
    """
    weiter: list[int | None] = [None] * len(gemeldet)
    for wer in {g.wer for g in gemeldet}:
        alte = [i for i, f in enumerate(frueher) if f.wer == wer]
        neue = [i for i, g in enumerate(gemeldet) if g.wer == wer]
        uebrig = list(alte)
        for n in neue:
            treffer = next((a for a in uebrig if frueher[a].text == gemeldet[n].text), None)
            if treffer is not None:
                weiter[n] = treffer
                uebrig.remove(treffer)
        if len(uebrig) == len(alte) == len(neue):
            for n, a in zip(neue, alte, strict=True):
                weiter[n] = a

    ohne = [i for i in range(len(frueher)) if i not in weiter]
    return Abgleich(
        weiter=weiter,
        bleiben=[i for i in ohne if frueher[i].mit_vorgang],
        gehen=[i for i in ohne if not frueher[i].mit_vorgang],
    )


# ── Reihenfolge ───────────────────────────────────────────────────────────

#: Kritisch zuerst. Ein Feldverweis darf nicht unter zwanzig Hinweisen
#: verschwinden - das war der Grund, aus dem es diese Sortierung gibt.
_GEWICHT = {"kritisch": 0, "warnung": 1, "hinweis": 2}


def sortiert(befunde: Iterable[BefundSicht]) -> list[BefundSicht]:
    """Schwere zuerst, offene vor entschiedenen, sonst wie eingegangen.

    Stabil: sonst springen Befunde gleicher Schwere bei jedem Laden umher, und
    man verliert die Stelle, an der man gerade war.
    """
    return sorted(
        befunde,
        key=lambda b: (_GEWICHT.get(b.schwere, 9), 0 if b.entscheidung == "offen" else 1),
    )


# ── Faelligkeit ───────────────────────────────────────────────────────────


def ist_faellig(datum: date, heute: date, tage: int) -> bool:
    """Ob ein Spiel in den Pruefzeitraum faellt.

    Nach vorn ist die Grenze scharf: ein Spiel in der Zukunft ist noch nicht
    gespielt, und ein Befund darauf waere eine Erfindung.
    """
    if datum > heute:
        return False
    return (heute - datum).days <= tage


# ── Zusammenfassung ───────────────────────────────────────────────────────


def zusammenfassen(
    spiele: Iterable[SpielSicht], staffeln_aktiv: int, vorgaenge_entwurf: int = 0
) -> Zusammenfassung:
    liste = list(spiele)
    offene_befunde = [b for s in liste for b in s.befunde if b.entscheidung == "offen"]
    return Zusammenfassung(
        spiele=len(liste),
        offen=sum(1 for s in liste if not s.abgehakt),
        abgehakt=sum(1 for s in liste if s.abgehakt),
        befunde_offen=len(offene_befunde),
        # Nur was noch offen ist: ein entschiedener Feldverweis ist keine
        # offene Arbeit mehr und darf die Zahl auf der Kachel nicht dauerhaft
        # rot halten.
        befunde_kritisch=sum(1 for b in offene_befunde if b.schwere == "kritisch"),
        staffeln_aktiv=staffeln_aktiv,
        vorgaenge_entwurf=vorgaenge_entwurf,
    )


# ── Einstellungen ─────────────────────────────────────────────────────────


class WertUnbrauchbar(ServiceError):
    status = 422
    title = "Einstellung unbrauchbar"


@dataclass(frozen=True, slots=True)
class Einstellungen:
    """Was ein Staffelleiter fuer sich eingestellt hat.

    Als eigener Typ und nicht als dict: so steht jede Voreinstellung genau
    einmal da, und ein Tippfehler im Schluessel faellt beim Uebersetzen auf
    und nicht erst, wenn ein Schreiben ohne Absender herauskommt.
    """

    staffelleiter: str = ""
    verband: str = ""
    absender: str = ""
    #: Wie weit zurueck ein Spiel noch in den Pruefzeitraum faellt.
    pruefzeitraum_tage: int = 30
    #: Wie lange ein Verein Zeit bekommt, auf ein Schreiben zu antworten.
    frist_tage: int = 14
    #: Ob der DFBnet-Dienst gerade etwas eintragen darf.
    #:
    #: **Auf einer frischen Installation steht das auf an.** Eine Freigabe in
    #: DFBnet ist eine Handlung nach aussen; sie soll nicht deshalb passieren,
    #: weil jemand die Software zum ersten Mal gestartet hat. Wer sie will,
    #: schaltet sie ein -- einmal, bewusst.
    uebertragung_pausiert: bool = True
    #: Ob der Pruefdienst seinen Browser zeigen soll, statt ihn zu verstecken.
    #:
    #: **Aus.** Ein Fenster, das sich von selbst oeffnet und durch DFBnet
    #: klickt, ist beim Zusehen schoen und bei der Arbeit im Weg: es nimmt den
    #: Vordergrund und faengt Tastendruecke ab. Wer zusehen will, schaltet es
    #: ein -- und wieder aus.
    #:
    #: Im Container gibt es keinen Bildschirm. Der Dienst versucht es dann
    #: trotzdem und faellt auf das unsichtbare Fenster zurueck, mit einer
    #: Zeile im Protokoll.
    browser_sichtbar: bool = False
    #: Ob erfundene Spiele in die Listen duerfen.
    #:
    #: **Aus.** Der Pruefdienst bringt eine Attrappe mit, die zu jeder Staffel
    #: Spiele erfindet -- gut zum Durchklicken, verheerend zwischen echten
    #: Spielen. Ein Spiel, das niemand bei DFBnet gesehen hat, darf nicht in
    #: einer Liste stehen, aus der Mahnungen entstehen.
    beispieldaten: bool = False
    #: Ob die Einrichtung abgehakt ist.
    #:
    #: **Aus.** Eine frische Installation hat weder Zugang noch Staffel, und
    #: ohne beides bleibt jede Liste leer -- ohne zu sagen, warum. Solange das
    #: aus ist und etwas fehlt, fuehrt die Oberflaeche durch die Einrichtung.
    #:
    #: Abgehakt wird am Ende des Weges oder wenn jemand ihn ueberspringt. Ein
    #: Weg, der sich nicht schliessen laesst, ist eine Sackgasse.
    einrichtung_erledigt: bool = False
    #: Der Satz unter jeder Mahnung, wenn ein eigener gewuenscht ist.
    #:
    #: Leer heisst: der mitgelieferte aus `vordrucke/texte.yaml`. Leer und
    #: nicht eine Kopie davon -- sonst haelt die erste Installation den
    #: damaligen Wortlaut fest, und eine spaetere Korrektur kaeme nie an.
    folgesatz: str = ""


#: Die Zahlen mit ihren Grenzen. Unten schaerfer als noetig: ein
#: Pruefzeitraum von null Tagen liefert stumm eine leere Liste, und man sucht
#: den Fehler dann im Prueflauf statt in den Einstellungen.
_ZAHLEN = {"pruefzeitraum_tage": (1, 365), "frist_tage": (1, 90)}
_TEXTE = ("staffelleiter", "verband", "absender", "folgesatz")
_WAHRHEITEN = (
    "uebertragung_pausiert",
    "browser_sichtbar",
    "beispieldaten",
    "einrichtung_erledigt",
)

#: Was als "ja" gilt. Geschrieben wird immer "true"; gelesen wird grosszuegig,
#: weil eine Zeile auch einmal von Hand in der Datenbank landet.
_JA = {"1", "true", "ja", "yes", "on"}


def einstellungen_aus(roh: Mapping[str, str]) -> Einstellungen:
    """Aus den rohen Zeichenketten der Tabelle geprueft Werte.

    Unbekannte Schluessel werden uebergangen und nicht bemaengelt: eine
    Einstellung, die es einmal gab, soll eine aeltere Installation nicht am
    Starten hindern.
    """
    felder: dict[str, object] = {s: roh.get(s, "").strip() for s in _TEXTE}
    for schluessel, (klein, gross) in _ZAHLEN.items():
        felder[schluessel] = _zahl(schluessel, roh.get(schluessel), klein, gross)
    for schluessel in _WAHRHEITEN:
        wert = roh.get(schluessel)
        vorgabe: bool = getattr(Einstellungen(), schluessel)
        felder[schluessel] = vorgabe if wert is None else str(wert).strip().lower() in _JA
    return Einstellungen(**felder)  # type: ignore[arg-type]


def _zahl(schluessel: str, wert: str | None, klein: int, gross: int) -> int:
    vorgabe: int = getattr(Einstellungen(), schluessel)
    if wert is None or not str(wert).strip():
        return vorgabe
    try:
        zahl = int(str(wert).strip())
    except ValueError:
        raise WertUnbrauchbar(f"{schluessel!r} braucht eine ganze Zahl, nicht {wert!r}") from None
    if not klein <= zahl <= gross:
        raise WertUnbrauchbar(f"{schluessel!r} muss zwischen {klein} und {gross} liegen")
    return zahl


# ── Mannschaften ──────────────────────────────────────────────────────────

#: Bis hierhin ist eine angehaengte Zahl eine Mannschaftsnummer. Darueber ist
#: sie eine Jahreszahl im Vereinsnamen: "Dresdner SC 1898" hat keine 1898
#: Mannschaften. Kein Verein dieser Spielklassen hat mehr als zwanzig.
NUMMER_GRENZE = 20


def verein_und_nummer(name: str) -> tuple[str, int]:
    """'SV Loschwitz 2' -> ('SV Loschwitz', 2), 'Dresdner SC 1898' -> (.., 1)."""
    teile = name.strip().rsplit(" ", 1)
    if len(teile) == 2 and teile[1].isdigit():
        nummer = int(teile[1])
        if 1 <= nummer <= NUMMER_GRENZE:
            return teile[0].strip(), nummer
    return name.strip(), 1


def hoehere_raten(namen: Iterable[str]) -> dict[str, list[str]]:
    """Welche Mannschaft welcher desselben Vereins untersteht.

    Geraten aus dem Namenszusatz, und das ist genau das: geraten. Bei einer
    Spielgemeinschaft steht der Verein oft gar nicht im Namen, und dann ist
    das Ergebnis falsch. Deshalb ist es ein Vorschlag, den die Oberflaeche zur
    Bestaetigung vorlegt, und keine Wahrheit.
    """
    zerlegt = [(n, *verein_und_nummer(n)) for n in namen]
    return {
        name: sorted(anderer for anderer, v, nr in zerlegt if v == verein and nr < nummer)
        for name, verein, nummer in zerlegt
    }


def hoehere_bereinigt(name: str, hoehere: Iterable[str], in_der_staffel: set[str]) -> list[str]:
    """Was ueber einer Mannschaft stehen darf.

    **Nichts aus derselben Staffel**: wer in derselben Liga spielt, steht
    nicht darueber. Auf dem Pi stand "USV TU Dresden" ueber "SG Gittersee",
    beide in der Stadtliga C -- angeboten hatte es die Oberflaeche. Die
    Stammspielerregel zaehlte daraufhin Ligaspiele als Einsaetze oben.
    Dazu nicht sie selbst, nichts Leeres, nichts doppelt.
    """
    gesehen: list[str] = []
    for roh in hoehere:
        text = (roh or "").strip()
        if text and text != name and text not in in_der_staffel and text not in gesehen:
            gesehen.append(text)
    return gesehen


def mannschaft_unsicher(ist_sg: bool, bestaetigt: bool) -> bool:
    """Ob die Zuordnung einen zweiten Blick wert ist.

    Eine Spielgemeinschaft traegt den Verein nicht im Namen -- der Schluss aus
    dem Namenszusatz greift dort ins Leere. Solange niemand hingesehen hat,
    ist das der Fall, der still das Falsche prueft.
    """
    return ist_sg and not bestaetigt


#: Woran eine Mannschaftsnummer am Namensende zu erkennen ist.
#:
#: "Dresdner SC 1898 3" -- die 3. Nicht die 1898: die steht mitten im Namen
#: und ist eine Jahreszahl. Deshalb nur ein- bis zweistellig und nur ganz am
#: Ende.
_NUMMER_AM_ENDE = re.compile(r"^(?P<stamm>.+?)\s+(?P<nummer>\d{1,2})$")


def hoehere_vorschlaege(name: str, ist_sg: bool = False) -> list[str]:
    """Welche Mannschaften desselben Vereins wahrscheinlich darueber stehen.

    Aus dem Namenszusatz abgeleitet: zu "Dresdner SC 1898 3" gehoeren
    "Dresdner SC 1898 2" und "Dresdner SC 1898". Die Erste traegt keine
    Nummer -- das ist die Schreibweise des Verbandes, nicht unsere Annahme.

    **Bei einer Spielgemeinschaft kommt nichts.** "SpG Kickers 2 / Hafen 2"
    gehoert zwei Vereinen; darueber stehen "FV Loebtauer Kickers" und "FV Hafen
    Dresden", und keiner der beiden Namen steckt im Namen der SG. Ein
    Vorschlag waere hier geraten, und ein falscher aendert still, wessen
    Einsaetze als Stammspieler zaehlen. Dafuer gibt es das Textfeld.

    Vorschlaege, keine Zuordnung: gespeichert wird nur, was jemand anklickt.
    """
    if ist_sg:
        return []
    treffer = _NUMMER_AM_ENDE.match((name or "").strip())
    if treffer is None:
        # Ohne Nummer ist es die Erste. Ueber ihr steht nichts.
        return []
    stamm = treffer.group("stamm").strip()
    nummer = int(treffer.group("nummer"))
    if not stamm or nummer < 2:
        return []
    # Absteigend: die naechsthoehere zuerst, die Erste zuletzt.
    hoehere = [f"{stamm} {n}" for n in range(nummer - 1, 1, -1)]
    hoehere.append(stamm)
    return hoehere


# ── Vorgaenge: Mahnung und Sportgerichtsfall ──────────────────────────────


class WegUnbekannt(ServiceError):
    status = 422
    title = "Unbekannter Weg"


class VorgangUnbekannt(ServiceError):
    status = 404
    title = "Vorgang unbekannt"


class VorgangVergeben(ServiceError):
    status = 409
    title = "Zu diesem Befund gibt es schon einen Vorgang"


class ZustandUnmoeglich(ServiceError):
    status = 409
    title = "Dieser Schritt ist von hier aus nicht möglich"


#: Was aus einem Befund werden kann. "kein" ist die Voreinstellung: die
#: meisten Befunde sind Hinweise und gehen nirgendwohin.
WEGE = ("kein", "mahnung", "sportgericht")

#: Vorwaerts und einmal zurueck. Weiter zurueck nicht: ein abgeschlossener
#: Vorgang, der wieder Entwurf wird, waere ein Schreiben, das ein Verein
#: schon in der Hand hat und das hier trotzdem als ungeschrieben gilt.
_ZUSTANDSWEGE: dict[str, tuple[str, ...]] = {
    "entwurf": ("versandt",),
    "versandt": ("erledigt", "entwurf"),
    "erledigt": ("versandt",),
}


def weg_pruefen(weg: str) -> str:
    if weg not in WEGE:
        raise WegUnbekannt(f"{weg!r} ist kein Weg; erlaubt sind {', '.join(WEGE)}")
    return weg


def art_aus_weg(weg: str) -> str:
    """Der Weg des Befundes bestimmt die Art des Vorgangs."""
    if weg_pruefen(weg) == "kein":
        raise WegUnbekannt("Zu einem Befund ohne Weg gehört kein Vorgang")
    return weg


def zustand_weiter(alt: str, neu: str) -> str:
    if neu not in _ZUSTANDSWEGE.get(alt, ()):
        moeglich = ", ".join(_ZUSTANDSWEGE.get(alt, ())) or "nichts"
        raise ZustandUnmoeglich(f"Von {alt!r} aus geht nur: {moeglich}")
    return neu


def aktenzeichen(saison: str, laufnummer: int) -> str:
    """Fortlaufend je Saison, gleich lang und damit sortierbar.

    Eine **innere** Nummer: das Aktenzeichen, das draussen gilt, vergibt das
    Sportgericht. Diese hier sortiert die Liste und steht auf keinem Schreiben.

    Der Schraegstrich der Saison wird zum Bindestrich: das Aktenzeichen steht
    auch in Dateinamen, und ein Schraegstrich ist dort ein Verzeichnis.
    """
    return f"{_saisonkern(saison)}-{laufnummer:04d}"


def _saisonkern(saison: str) -> str:
    return saison.strip().replace("/", "-") or "ohne-saison"


def zaehlerschluessel(saison: str) -> str:
    """Unter welchem Schluessel die letzte Nummer der Saison beim Konto steht."""
    return f"_aktenzeichen_{_saisonkern(saison)}"


def naechste_laufnummer(saison: str, vergebene: Iterable[str], zuletzt: int) -> int:
    """Eine Nummer gibt es einmal. Auch die eines verworfenen Vorgangs.

    Weitergezaehlt wird ab der hoechsten, die je vergeben wurde (`zuletzt`), und
    nicht ab der Anzahl: von zwei Vorgaengen den ersten zu verwerfen, vergaebe
    sonst die Nummer des zweiten noch einmal. `vergebene` zaehlt mit, weil es
    Schreiben gibt, die aelter sind als der Zaehler.
    """
    muster = re.compile(rf"{re.escape(_saisonkern(saison))}-(\d+)")
    treffer = (muster.fullmatch(a) for a in vergebene)
    return max([zuletzt, *(int(t[1]) for t in treffer if t)]) + 1


#: Der Halbgeviertstrich zwischen Heim und Gast. So steht die Paarung auf
#: jedem Spielberichtsbogen. `ruff` haelt ihn fuer einen verunglueckten
#: Bindestrich; er ist keiner, und ein Bindestrich saehe neben einem Namen
#: wie "Meissen-West" nach einer Worttrennung aus.
STRICH = " – "  # noqa: RUF001 - genau dieses Zeichen ist gemeint


@dataclass(frozen=True, slots=True)
class Schreiben:
    empfaenger: str
    betreff: str
    text: str


@dataclass(frozen=True, slots=True)
class Anlass:
    """Woraus ein Schreiben entsteht - alles, was darin vorkommt.

    Ein Typ statt zwoelf Parameter: die Reihenfolge von zwoelf gleichartigen
    Zeichenketten verwechselt man, und heim und gast zu vertauschen faellt in
    keinem Test auf, der nur zaehlt.
    """

    staffel: str
    saison: str
    heim: str
    gast: str
    spieldatum: date
    dfbnet_id: str
    titel: str
    sachverhalt: str
    verein: str
    betroffener: str
    grund: str
    #: Die Kennung der Regel. An ihr haengt der Satz, der im Schreiben steht --
    #: fuer denselben Verstoss jedes Mal derselbe.
    regel: str = ""
    #: Was in die Platzhalter des Satzes geht. Was hier fehlt, laesst den
    #: Satzteil verschwinden, statt eine Luecke zu hinterlassen.
    einzelheiten: Mapping[str, str] = field(default_factory=dict)
    #: Die Saetze aus der Regeluebersicht, falls dort welche stehen. Ohne sie
    #: gelten die mitgelieferten.
    vorlage: texte.Vorlage | None = None


#: Woran ein erfundenes Spiel zu erkennen ist.
#:
#: Der Pruefdienst setzt diesen Praefix in `leser.BeispielLeser` -- eine
#: Attrappe, die sich selbst benennt. Dieselbe Zeichenkette steht damit in
#: zwei Diensten, und das ist Absicht: dieses Artefakt huetet die scharfen
#: Daten und darf sich dafuer nicht darauf verlassen, dass der andere Dienst
#: ehrlich ist. Aendert der Praefix dort, faellt es hier auf -- ein
#: Beispielspiel kommt durch, und der Test dazu wird rot.
BEISPIEL_PRAEFIX = "DEMO-"


def ist_beispiel(dfbnet_id: str) -> bool:
    """Ein erfundenes Spiel, das nie bei DFBnet stand."""
    return dfbnet_id.startswith(BEISPIEL_PRAEFIX)


def beispieldaten_pruefen(kennungen: Iterable[str], erlaubt: bool) -> None:
    """Wirft, wenn erfundene Spiele in eine scharfe Ansicht wollten.

    Der Schalter steht in den Einstellungen und ist **aus**. Wer durchklicken
    will, schaltet ihn ein -- einmal, bewusst. So kann ein Prueflauf, der
    versehentlich mit der Attrappe als Leser laeuft, die Liste echter Spiele
    nicht mehr verunreinigen.
    """
    if erlaubt:
        return
    erfunden = sorted({k for k in kennungen if ist_beispiel(k)})
    if not erfunden:
        return
    raise BeispieldatenNichtErlaubt(
        f"{len(erfunden)} erfundene Spiele ({', '.join(erfunden[:3])}"
        f"{' …' if len(erfunden) > 3 else ''}) wurden abgewiesen. "
        "Der Prüfdienst läuft mit der Attrappe als Leser. Entweder ihn auf "
        "DFBnet umstellen oder in den Einstellungen „Beispieldaten annehmen“ "
        "einschalten."
    )


class AnsichtZuGross(ServiceError):
    status = 413
    title = "Das Abbild ist zu gross"


#: Wie gross ein Abbild hoechstens sein darf.
#:
#: Gemessen am 22.10.2026: die Spielberichtssuche wiegt als JPEG 85 KiB. Zwei
#: Megabyte sind also das Zwanzigfache und trotzdem eine Grenze -- ohne sie
#: legte ein Dienst, der versehentlich ein PNG in voller Hoehe schickt, die
#: Datenbank mit Bildern zu, die niemand ansieht.
ANSICHT_GRENZE = 2 * 1024 * 1024

#: Welche Abbilder es gibt. Zwei verschiedene Aussagen: das eine veraltet im
#: Sekundentakt, das andere ist der Beweis, woran es lag.
ANSICHT_ARTEN = ("aktuell", "fehler")


def ansicht_pruefen(art: str, bild: bytes) -> None:
    """Wirft, wenn das Abbild nicht angenommen werden kann."""
    if art not in ANSICHT_ARTEN:
        raise AnsichtUnbekannt(f"'{art}' ist keine Ansicht; es gibt {', '.join(ANSICHT_ARTEN)}")
    if not bild:
        raise AnsichtZuGross("Das Abbild ist leer")
    if len(bild) > ANSICHT_GRENZE:
        raise AnsichtZuGross(
            f"Das Abbild ist {len(bild) // 1024} KiB gross; erlaubt sind "
            f"{ANSICHT_GRENZE // 1024} KiB"
        )


#: Ein Blatt mit sieben Seiten wiegt rund 200 KiB.
BLATT_GRENZE = 8 * 1024 * 1024


def blatt_pruefen(pdf: bytes) -> None:
    """Wirft, wenn das hier keine Einsatzübersicht sein kann."""
    if len(pdf) > BLATT_GRENZE:
        raise BlattZuGross(
            f"Das PDF ist {len(pdf) // 1024} KiB groß; erlaubt sind {BLATT_GRENZE // 1024} KiB"
        )
    if not pdf.startswith(b"%PDF-"):
        raise KeinBlatt("Die Einsatzübersicht muss ein PDF sein")


#: Wo vermerkt steht, dass die mitgelieferten Regeln uebergeben wurden.
#:
#: Ein eigener Schluessel in derselben Tabelle wie die Einstellungen, aber
#: **keine Einstellung**: er gehoert nicht in das Formular, weil er nichts
#: entscheidet, sondern etwas festhaelt. Der Unterstrich sagt das, und
#: `einstellungen_aus` uebergeht unbekannte Schluessel ohnehin.
VORLAGEN_VERMERK = "_vorlagen_uebernommen"


def vorlagen_auswaehlen(
    angeboten: Iterable[str],
    vorhanden: Iterable[str],
    schon_geschehen: bool,
) -> list[str]:
    """Welche der angebotenen Vorlagen das Artefakt uebernimmt.

    Der Pruefdienst bringt neun Regeldateien mit. Sie lagen bisher nur in
    seinem Ordner: die Oberflaeche zeigte "Keine eigenen Regeldateien",
    obwohl neun liefen -- und zu bearbeiten gab es nichts.

    **Einmal.** Wer eine Regel loescht, soll sie los sein; ein Dienst, der sie
    beim naechsten Lauf wieder anbietet, holt sie zurueck. Deshalb der
    Vermerk, und deshalb entscheidet nicht der Dienst, sondern das Artefakt:
    der Ordner ueberlebt kein neues Abbild, die Datenbank schon.

    **Nie ueber etwas drueber.** Was schon dasteht, bleibt stehen -- auch wenn
    eine neuere Fassung die Vorlage geaendert hat. Eine Aktualisierung, die
    eine von Hand geschaerfte Regel zuruecksetzt, ist schlimmer als eine
    veraltete Vorlage, weil sie nichts sagt. Das ist die zweite Sperre neben
    dem Vermerk: fiele der aus, griffe noch diese.
    """
    if schon_geschehen:
        return []
    schon_da = set(vorhanden)
    # Sortiert, weil der Lader nach Namen sortiert: "10_" vor "20_", und eine
    # "90_eigene.py" soll am Ende gezielt etwas ersetzen koennen.
    return sorted(name for name in angeboten if name not in schon_da)


#: Die Schritte der Einrichtung, in dieser Reihenfolge.
EINRICHTUNG_SCHRITTE = ("zugang", "staffeln", "fertig")


def einrichtung_schritt(*, zugang: bool, staffeln: int, erledigt: bool) -> str:
    """Wo der Staffelleiter bei der Einrichtung steht.

    Zwei Dinge muessen stehen, bevor dieses Artefakt irgendetwas kann: ein
    DFBnet-Zugang und mindestens eine Staffel. Fehlt eines, bleibt die
    Spielpruefung leer -- und sagt nicht, warum.

    Die Reihenfolge ist nicht beliebig: ohne Zugang laesst sich keine Staffel
    holen. Von Hand angelegte Staffeln ersetzen ihn nicht, denn ohne ihn liest
    der Pruefdienst keinen einzigen Spielbericht.

    Die Entscheidung steht hier und nicht in der Oberflaeche: sonst
    beantwortet jede Ansicht sie selbst, und zwei von ihnen antworten
    irgendwann verschieden.
    """
    if erledigt:
        return "fertig"
    if not zugang:
        return "zugang"
    if staffeln <= 0:
        return "staffeln"
    return "fertig"


def gefaltet(text: str) -> str:
    """Einen Staffelnamen auf das reduzieren, was zu vergleichen lohnt.

    DFBnet schreibt dieselbe Klasse in zwei Masken verschieden: in der
    Spielplanbearbeitung "1.Kreisklasse", in der Spielberichtssuche
    "1. Kreisklasse". Wer das Leerzeichen mitvergleicht, legt beim Abgleich
    eine zweite Staffel an -- und die erste behaelt die Spielberichte.

    Genau das ist am 21.10.2026 passiert: drei angelegt, null aufgefrischt,
    und danach standen sechs Staffeln da, wo drei gehoeren.
    """
    ohne_zeichen = re.sub(r"[^\w\s]", " ", (text or "").strip().lower())
    return re.sub(r"\s+", " ", ohne_zeichen).strip()


def _tag(datum: date) -> str:
    return datum.strftime("%d.%m.%Y")


def vorgang_entwurf(
    art: str, anlass: Anlass, einstellungen: Einstellungen, heute: date
) -> Schreiben:
    """Der Entwurf, Wort fuer Wort aus der Vorlage.

    **Kein erzeugter Text.** Gleiche Eingabe, gleicher Ausgang - das ist der
    Grund, aus dem hier eine Vorlage steht und kein Sprachmodell: ein
    Schreiben an einen Verein muss ein halbes Jahr spaeter noch erklaerbar
    sein, und zwar Satz fuer Satz.

    **Und es geht hier auch nichts hinaus.** Der Text landet in der
    Oberflaeche, wird von dort kopiert und von einem Menschen abgeschickt.
    """
    frist = heute + timedelta(days=einstellungen.frist_tage)
    partie = f"{anlass.heim}{STRICH}{anlass.gast}"
    kopf = (
        f"Spiel:        {partie}\n"
        f"Spieltag:     {_tag(anlass.spieldatum)}\n"
        f"Spielnummer:  {anlass.dfbnet_id}\n"
        f"Staffel:      {anlass.staffel} ({anlass.saison})"
    )
    unterschrift = (
        "Mit freundlichen Grüßen\n"
        f"{einstellungen.staffelleiter or '(Staffelleiter in den Einstellungen eintragen)'}\n"
        f"Staffelleiter {anlass.staffel}"
        + (f"\n{einstellungen.verband}" if einstellungen.verband else "")
    )
    betroffen = anlass.betroffener or anlass.verein

    # Der Satz zum Vergehen, in der Sprache des Verbandes und mit Paragraf.
    # Die eigenen Angaben stehen hinter den Einzelheiten des Befundes: wen der
    # Staffelleiter als Betroffenen eingetragen hat, gilt gegen das, was die
    # Regel gefunden hatte.
    bausteine = texte.bausteine_fuer(
        anlass.regel,
        {
            **dict(anlass.einzelheiten),
            "person": betroffen,
            "verein": anlass.verein,
            "heim": anlass.heim,
            "gast": anlass.gast,
            "datum": _tag(anlass.spieldatum),
        },
        anlass.vorlage,
    )
    # Kennt die Vorlage die Regel nicht, bleibt es beim Text des Befundes. Der
    # sagt, was war -- nur eben so, wie die Pruefung es formuliert, und nicht,
    # wie ein Schreiben an einen Verein es tut.
    sachverhalt = (
        f"Im Spiel {partie} am {_tag(anlass.spieldatum)} {bausteine.sachverhalt}"
        if bausteine.sachverhalt
        else anlass.sachverhalt
    )
    hinweis = f"{bausteine.hinweis}\n\n" if bausteine.hinweis else ""

    if art == "mahnung":
        betreff = f"Mahnung {partie} am {_tag(anlass.spieldatum)}"
        # Der Satz, der eine Mahnung zur Mahnung macht. Ohne ihn waere sie
        # eine Notiz, und ein spaeterer Sportgerichtsantrag beruft sich auf ihn.
        folge = texte.folgesatz(einstellungen.folgesatz)
        text = (
            "Sehr geehrte Damen und Herren,\n\n"
            "bei der Prüfung des Spielberichts wurde Folgendes festgestellt:\n\n"
            f"{kopf}\n\n"
            f"Feststellung: {anlass.titel}\n"
            f"{sachverhalt}\n\n"
            f"{hinweis}"
            f"Betroffen:    {betroffen}\n"
            f"Grund:        {anlass.grund}\n\n"
            f"Wir bitten um Abstellung und um eine Stellungnahme bis zum {_tag(frist)}.\n\n"
            + (f"{folge}\n\n" if folge else "")
            + f"{unterschrift}"
        )
    else:
        betreff = f"Antrag an das Sportgericht{STRICH}{partie} am {_tag(anlass.spieldatum)}"
        text = (
            "Antrag auf Eröffnung eines Verfahrens\n\n"
            f"{kopf}\n\n"
            f"Betroffener:  {betroffen}\n"
            f"Verein:       {anlass.verein}\n"
            f"Tatbestand:   {anlass.titel}\n"
            f"Grund:        {anlass.grund}\n\n"
            f"Sachverhalt:\n{sachverhalt}\n\n"
            f"{hinweis}"
            f"Die Stellungnahme des Vereins wird bis zum {_tag(frist)} erbeten.\n\n"
            f"{unterschrift}"
        )
    return Schreiben(empfaenger=einstellungen.absender, betreff=betreff, text=text)


# ── Auftraege ─────────────────────────────────────────────────────────────

# Welche Arten es gibt, steht als `AuftragArt` in schemas.py und wird von
# Pydantic geprueft, bevor irgendetwas hier ankommt. Eine zweite Liste an
# dieser Stelle waere dieselbe Tatsache doppelt -- und irgendwann verschieden.

#: Solange einer davon offen ist, wird kein zweiter angenommen.
OFFENE_ZUSTAENDE = ("angefordert", "laeuft")

#: Der Weg eines Auftrags. Nur vorwaerts: ein beendeter Lauf laesst sich nicht
#: fortsetzen, er wird neu angefordert.
_AUFTRAGSWEGE: dict[str, tuple[str, ...]] = {
    # "fertig" gleich von hier aus: ein Prueflauf, fuer den es nichts zu
    # pruefen gibt, ist fertig, ohne je einen Schritt gemeldet zu haben.
    "angefordert": ("laeuft", "fertig", "abgebrochen", "gescheitert"),
    "laeuft": ("fertig", "abgebrochen", "gescheitert"),
    "fertig": (),
    "abgebrochen": (),
    "gescheitert": (),
}


def darf_angefordert_werden(offene: int) -> None:
    """Je Konto einer nach dem anderen.

    Zwei Laeufe gleichzeitig hiessen zwei Browser an derselben Anmeldung, und
    der zweite wirft den ersten hinaus - mitten in einem halb gelesenen
    Spielbericht. Die Auftraege verschiedener Konten stehen einander nicht im
    Weg; der Pruefdienst arbeitet sie der Reihe nach ab.
    """
    if offene:
        raise SchonUnterwegs("Es ist bereits ein Auftrag unterwegs. Erst abwarten oder abbrechen.")


def auftrag_weiter(alt: str, neu: str) -> str:
    if neu not in _AUFTRAGSWEGE.get(alt, ()):
        moeglich = ", ".join(_AUFTRAGSWEGE.get(alt, ())) or "nichts"
        raise ZustandUnmoeglich(f"Von {alt!r} aus geht nur: {moeglich}")
    return neu


def ist_beendet(zustand: str) -> bool:
    return not _AUFTRAGSWEGE.get(zustand, ())


def darf_fortschreiben(zustand: str) -> None:
    """Ein beendeter Auftrag nimmt nichts mehr an.

    Eine spaete Meldung eines Dienstes, der sich schon abgemeldet hat, wuerde
    sonst den Endstand ueberschreiben -- und im Protokoll staende nach
    "fertig" noch, was er angeblich gerade tut.
    """
    if ist_beendet(zustand):
        raise ZustandUnmoeglich(f"Der Auftrag ist {zustand}; er nimmt nichts mehr an")


def fortschritt_pruefen(wert: int) -> int:
    """Zwischen 0 und 100.

    Abgeschnitten statt abgelehnt: ein Dienst, der sich verrechnet, soll
    deswegen nicht mitten im Lauf stehenbleiben -- die Zahl ist eine Anzeige,
    kein Ergebnis.
    """
    return max(0, min(100, wert))


# ── Uebertragung nach DFBnet ──────────────────────────────────────────────

#: Der Weg einer Uebertragung. "fehler" geht zurueck auf "offen" - das ist
#: das Wiederholen.
_UEBERTRAGUNGSWEGE: dict[str, tuple[str, ...]] = {
    "offen": ("laeuft", "fertig", "fehler"),
    "laeuft": ("fertig", "fehler"),
    "fehler": ("offen", "laeuft", "selbst"),
    "fertig": (),
    # Der Staffelleiter hat es in DFBnet selbst geregelt. Zurueck geht es nur
    # ueber ein erneutes Abhaken -- der Rueckweg nach einem Fehlgriff.
    "selbst": ("offen",),
}

#: Was ein erneutes Abhaken wieder vormerkt.
NEU_VORMERKBAR: tuple[str, ...] = ("fehler", "selbst")

#: Was sich noch zurueckziehen laesst, wenn ein Lauf an dem Spiel einen offenen
#: Befund hinterlaesst. Eine gescheiterte gehoert dazu: "alle wiederholen"
#: schickte sie sonst doch noch hinaus. Eine laufende nicht -- der Pruefdienst
#: ist in DFBnet schon dabei und muss melden koennen, was herauskam.
ZURUECKZIEHBAR: tuple[str, ...] = ("offen", "fehler")

#: Was nur hinausgeht, solange das Spiel abgehakt ist. Die Fallanlage nicht: sie
#: wird am Vorgang vorgemerkt, oft lange bevor der Bericht fertig ist.
NUR_ABGEHAKT: tuple[str, ...] = ("prueferfreigabe",)


def uebertragung_weiter(alt: str, neu: str) -> str:
    if neu not in _UEBERTRAGUNGSWEGE.get(alt, ()):
        moeglich = ", ".join(_UEBERTRAGUNGSWEGE.get(alt, ())) or "nichts"
        raise ZustandUnmoeglich(f"Von {alt!r} aus geht nur: {moeglich}")
    return neu


def darf_wiederholt_werden(zustand: str) -> None:
    """Wiederholt wird, was gescheitert ist.

    Eine erledigte Uebertragung noch einmal zu fahren hiesse, dieselbe
    Freigabe zweimal in DFBnet einzutragen -- und das sieht dort aus wie zwei
    Vorgaenge zu einem Spiel.
    """
    if zustand != "fehler":
        raise ZustandUnmoeglich(
            f"Wiederholt wird, was gescheitert ist; diese steht auf {zustand!r}"
        )


def selbst_pruefen(aktion: str, zustand: str) -> str:
    """Der neue Zustand, wenn der Staffelleiter "Selbst geprueft" sagt.

    Nur fuer Gescheitertes: bei allem anderen ist der Pruefdienst noch dran
    oder schon fertig. Und nicht fuer die Fallanlage -- ihr Aktenzeichen
    fehlte danach am Vorgang, und ohne das gibt es keine Mail an den
    Sportrichter.
    """
    if aktion != "prueferfreigabe":
        raise ZustandUnmoeglich(
            "Eine Fallanlage lässt sich nicht selbst bestätigen: ihr Aktenzeichen fehlte dann."
        )
    if zustand != "fehler":
        raise ZustandUnmoeglich(
            f"Selbst bestätigt wird, was gescheitert ist; diese steht auf {zustand!r}"
        )
    return uebertragung_weiter(zustand, "selbst")


def fehler_teilen(meldung: str) -> tuple[str, str]:
    """Grund und Einzelheiten. Der Pruefdienst trennt sie mit einem Umbruch.

    Der Grund ist fuer den Staffelleiter; Knoepfe und Adressen braucht nur,
    wer den Fehler im Programm sucht.
    """
    grund, _, einzelheiten = meldung.strip().partition("\n")
    return grund.strip() or "Der Prüfdienst hat keinen Grund genannt.", einzelheiten.strip()


def bericht_adresse(dfbnet_id: str) -> str:
    """Wo der Spielbericht in DFBnet steht -- dieselbe wie im Pruefdienst."""
    return (
        f"https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/{dfbnet_id}?dmg_company=DFBNET"
    )


# ── Zugangsdaten verschluesseln ───────────────────────────────────────────

#: Woher der Schluessel kommt. Umgebung und nicht Datenbank: sonst laege er
#: neben dem, was er schuetzt.
SCHLUESSEL_VARIABLE = "STAFFELPILOT_SCHLUESSEL"


def schluessel_aus(umgebung: Mapping[str, str]) -> bytes:
    """Der Fernet-Schluessel, oder ein klarer Abbruch.

    Lieber gar nichts speichern als ein Passwort im Klartext. Ein fehlender
    Schluessel ist ein Betriebsproblem und wird als solches gemeldet (503),
    nicht als Eingabefehler des Staffelleiters.
    """
    roh = umgebung.get(SCHLUESSEL_VARIABLE, "").strip()
    if not roh:
        raise SchluesselFehlt(
            f"{SCHLUESSEL_VARIABLE} ist nicht gesetzt. Ohne Schlüssel werden hier "
            "keine Zugangsdaten abgelegt."
        )
    return roh.encode()


def verschluesseln(klartext: str, schluessel: bytes) -> str:
    try:
        return str(Fernet(schluessel).encrypt(klartext.encode()).decode())
    except (ValueError, TypeError, InvalidToken) as fehler:
        raise SchluesselFehlt(
            f"{SCHLUESSEL_VARIABLE} ist kein gültiger Fernet-Schlüssel (32 Byte, urlsicher base64)."
        ) from fehler


def entschluesseln(token: str, schluessel: bytes) -> str:
    """Zurueck in den Klartext -- oder eine ehrliche Fehlermeldung.

    Ein vertauschter Schluessel darf nicht wie ein falsches Passwort aussehen:
    sonst sucht jemand stundenlang bei DFBnet nach einem Fehler, der in der
    Umgebung steht.
    """
    try:
        return str(Fernet(schluessel).decrypt(token.encode()).decode())
    except (InvalidToken, ValueError, TypeError) as fehler:
        raise SchluesselPasstNicht(
            f"Die hinterlegten Zugangsdaten passen nicht zu {SCHLUESSEL_VARIABLE}. "
            "Entweder wurde der Schlüssel ersetzt, oder die Daten stammen aus einer "
            "anderen Installation. Zugangsdaten neu eintragen."
        ) from fehler


# ── Auswertung ────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Posten:
    """Eine Zeile der Auswertung: Name, wie oft, wie viel davon offen."""

    name: str
    anzahl: int
    offen: int


@dataclass(frozen=True, slots=True)
class Auswertung:
    befunde: int
    offen: int
    nach_schwere: list[Posten]
    nach_regel: list[Posten]
    nach_mannschaft: list[Posten]
    nach_monat: list[Posten]


#: Wie viele Zeilen je Gruppe. Eine Liste mit achtzig Vereinen ist keine
#: Auswertung mehr, sondern wieder die Liste, aus der sie entstanden ist.
GRENZE = 12


def _zaehlen(paare: Iterable[tuple[str, bool]], grenze: int | None = GRENZE) -> list[Posten]:
    """Nach Haeufigkeit, bei Gleichstand nach Namen.

    Der Name als zweiter Schluessel ist kein Schoenheitsfehler: ohne ihn
    tauschen zwei gleich haeufige Zeilen bei jedem Laden die Plaetze, und man
    verliert die Stelle, an der man gerade liest.
    """
    gesamt: dict[str, int] = {}
    offen: dict[str, int] = {}
    for name, ist_offen in paare:
        gesamt[name] = gesamt.get(name, 0) + 1
        offen[name] = offen.get(name, 0) + (1 if ist_offen else 0)

    geordnet = sorted(gesamt.items(), key=lambda paar: (-paar[1], paar[0]))
    if grenze is not None:
        geordnet = geordnet[:grenze]
    return [Posten(name=name, anzahl=anzahl, offen=offen[name]) for name, anzahl in geordnet]


def auswerten(befunde: Iterable[BefundSicht]) -> Auswertung:
    """Was in dieser Saison aufgelaufen ist, gruppiert.

    Rein, also ohne Datenbank: die Gruppierung in SQL zu schreiben waere vier
    Abfragen und dieselbe Entscheidung an vier Stellen -- und keine davon
    liesse sich in Millisekunden pruefen.
    """
    liste = list(befunde)
    return Auswertung(
        befunde=len(liste),
        offen=sum(1 for b in liste if b.entscheidung == "offen"),
        # Die Schweren sind drei, und alle drei sollen dastehen - auch die mit
        # null. "keine kritischen" ist eine Aussage, eine fehlende Zeile nicht.
        nach_schwere=[
            Posten(
                name=schwere,
                anzahl=sum(1 for b in liste if b.schwere == schwere),
                offen=sum(1 for b in liste if b.schwere == schwere and b.entscheidung == "offen"),
            )
            for schwere in ("kritisch", "warnung", "hinweis")
        ],
        nach_regel=_zaehlen((b.regel, b.entscheidung == "offen") for b in liste if b.regel),
        nach_mannschaft=_zaehlen(
            (b.mannschaft, b.entscheidung == "offen") for b in liste if b.mannschaft
        ),
        # Die Monate ohne Grenze und in der Zeit sortiert: eine Saison hat
        # zehn, und "welcher Monat war der schlimmste" ist nicht die Frage.
        nach_monat=sorted(
            _zaehlen(((b.monat, b.entscheidung == "offen") for b in liste if b.monat), None),
            key=lambda p: p.name,
        ),
    )


# ── Das Mahnungsformular ──────────────────────────────────────────────────

#: Wie die Altersklasse der Staffel auf dem Formular heisst.
MANNSCHAFTSART = {
    "maenner": "Herren",
    "frauen": "Frauen",
    "ue32": "Herren Ü32",
    "ue35": "Herren Ü35",
    "ue40": "Herren Ü40",
}


def mannschaftsart_fuer(altersklasse: str, aus_dfbnet: str = "") -> str:
    """Was in das Feld "Mannschaftsart" gehoert.

    Was DFBnet am Spielbericht fuehrt, hat Vorrang: es ist die Angabe des
    Verbandes selbst. Fehlt sie, wird aus der Altersklasse der Staffel
    uebersetzt -- und ist die unbekannt, bleibt das Feld leer, damit es auf
    dem Formular als Luecke auffaellt.
    """
    if aus_dfbnet.strip():
        return aus_dfbnet.strip()
    return MANNSCHAFTSART.get((altersklasse or "").strip().lower(), "")


def betreff_fuer(heim: str, gast: str, datum: date | None) -> str:
    """Die Betreffzeile eines Schreibens: das Spiel und sein Tag.

    Ohne Nummer. Ein Aktenzeichen vergibt das Sportgericht; die eigene
    Zaehlung daneben zu stellen hiesse, dass jemand sie dafuer haelt.
    """
    teile = [f"{heim} - {gast}"] if heim or gast else []
    if datum is not None:
        teile.append(datum.strftime("%d.%m.%Y"))
    return " | ".join(teile)


_UMLAUTE = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
)


def _als_dateiname(text: str) -> str:
    """Nur Buchstaben, Ziffern und Striche. Vereinsnamen tragen Schraegstriche
    und Umlaute, und der Name steht in einem HTTP-Kopf."""
    return re.sub(r"[^A-Za-z0-9]+", "-", text.translate(_UMLAUTE)).strip("-") or "unbekannt"


def mahnung_dateiname(heim: str, gast: str, datum: date) -> str:
    """Nach dem Spiel: daran findet man sie unter zwanzig im Ordner wieder, und
    der Tag vorn sortiert sie."""
    return f"Mahnung_{datum.isoformat()}_{_als_dateiname(heim)}_{_als_dateiname(gast)}.pdf"


def einsatzuebersicht_dateiname(mannschaft: str, datum: date) -> str:
    """Nach der Mannschaft: daran sucht, wer sie weitergeben soll."""
    return f"Einsatzuebersicht_{_als_dateiname(mannschaft)}_{datum.isoformat()}.pdf"


# ── Regelsatz je Staffelleiter ────────────────────────────────────────────
#
# Jeder Staffelleiter schaltet die Regeln fuer sich selbst und stellt ihre
# Parameter ein -- die Frist am Spieltag, die Kulanz. **Gespeichert wird nur,
# was von der Vorgabe abweicht.** Leer heisst: die Vorgabe gilt. Sonst hielte
# das erste Speichern den heutigen Stand fest, und eine spaeter geaenderte
# Vorgabe kaeme bei niemandem mehr an.


class ParameterUngueltig(ServiceError):
    status = 422
    title = "Wert nicht zulässig"


_UHRZEIT = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


@dataclass(frozen=True)
class ParameterSicht:
    """Was eine Regel einstellbar macht -- so, wie der Pruefdienst es meldet."""

    schluessel: str
    art: str
    vorgabe: int | str
    name: str = ""
    kleinst: int | None = None
    groesst: int | None = None


def wert_pruefen(parameter: ParameterSicht, wert: object) -> int | str:
    """Ein Wert fuer diesen Parameter -- geprueft und vereinheitlicht.

    Die Meldung nennt, was zulaessig ist: "zwischen 0 und 24" hilft, "ungueltig"
    nicht.
    """
    if parameter.art == "uhrzeit":
        treffer = _UHRZEIT.match(wert.strip()) if isinstance(wert, str) else None
        if treffer is None:
            raise ParameterUngueltig("Bitte eine Uhrzeit wie 18:00 angeben.")
        return f"{int(treffer.group(1)):02d}:{treffer.group(2)}"

    zahl = _ganze_zahl(wert)
    if zahl is None:
        raise ParameterUngueltig("Bitte eine ganze Zahl angeben.")
    unten, oben = parameter.kleinst, parameter.groesst
    if (unten is not None and zahl < unten) or (oben is not None and zahl > oben):
        if unten is not None and oben is not None:
            raise ParameterUngueltig(f"Bitte einen Wert zwischen {unten} und {oben} angeben.")
        if unten is not None:
            raise ParameterUngueltig(f"Bitte mindestens {unten} angeben.")
        raise ParameterUngueltig(f"Bitte höchstens {oben} angeben.")
    return zahl


def _ganze_zahl(wert: object) -> int | None:
    # `bool` ist in Python eine Zahl -- als Kulanz waere `True` eine Stunde,
    # die niemand eingegeben hat.
    if isinstance(wert, bool):
        return None
    if isinstance(wert, int):
        return wert
    if isinstance(wert, str) and re.fullmatch(r"\s*-?\d+\s*", wert):
        return int(wert)
    return None


def eigene_werte(
    parameter: Iterable[ParameterSicht], eingang: Mapping[str, object]
) -> dict[str, int | str]:
    """Was von den Vorgaben abweicht -- nur das wird gespeichert.

    Leer und `None` heissen "Vorgabe". Ein Wert gleich der Vorgabe ebenso:
    gespeichert hielte er den heutigen Stand fest.
    """
    bekannt = {p.schluessel: p for p in parameter}
    werte: dict[str, int | str] = {}
    for schluessel, roh in eingang.items():
        p = bekannt.get(schluessel)
        if p is None:
            raise ParameterUngueltig(f"Diese Regel kennt keinen Wert „{schluessel}“.")
        if roh is None or (isinstance(roh, str) and not roh.strip()):
            continue
        try:
            wert = wert_pruefen(p, roh)
        except ParameterUngueltig as fehler:
            raise ParameterUngueltig(f"{p.name or p.schluessel}: {fehler.detail}") from fehler
        if wert != p.vorgabe:
            werte[schluessel] = wert
    return werte


def wirksam_aktiv(vorgabe: bool, eigen: bool | None) -> bool:
    """Ob eine Regel fuer diesen Staffelleiter prueft."""
    return vorgabe if eigen is None else eigen


def eigene_wahl(vorgabe: bool, gewuenscht: bool) -> bool | None:
    """Was zu speichern ist. `None`, wenn es der Vorgabe entspricht."""
    return None if gewuenscht == vorgabe else gewuenscht


def gueltige_werte(
    parameter: Iterable[ParameterSicht], eigene: Mapping[str, object]
) -> dict[str, int | str]:
    """Die gespeicherten Werte, die heute noch passen.

    Ein veralteter -- die Regel hat den Parameter nicht mehr, oder die Grenzen
    sind enger geworden -- faellt heraus. Ein Prueflauf soll an einer alten
    Einstellung nicht scheitern, und im Feld soll nicht stehen, wonach niemand
    mehr prueft.
    """
    werte: dict[str, int | str] = {}
    for p in parameter:
        if p.schluessel in eigene:
            with suppress(ParameterUngueltig):
                werte[p.schluessel] = wert_pruefen(p, eigene[p.schluessel])
    return werte


def wirksame_werte(
    parameter: Iterable[ParameterSicht], eigene: Mapping[str, object]
) -> dict[str, int | str]:
    """Alle Parameter einer Regel mit dem Wert, der gilt."""
    bekannt = list(parameter)
    return {p.schluessel: p.vorgabe for p in bekannt} | gueltige_werte(bekannt, eigene)


def regelsatz_aus(
    katalog: Iterable[tuple[str, bool]],
    parameter: Mapping[str, Iterable[ParameterSicht]],
    wahl: Mapping[str, tuple[bool | None, Mapping[str, object]]],
) -> tuple[list[str], dict[str, dict[str, int | str]]]:
    """Was der Prueflauf an einer Staffel braucht: was aus ist, welche Werte gelten.

    `katalog` sind (Schluessel, Vorgabe) je Regel, `wahl` die Abweichungen des
    Staffelleiters. Die Werte stehen vollstaendig da, mit Vorgaben aufgefuellt.
    """
    aus: list[str] = []
    werte: dict[str, dict[str, int | str]] = {}
    for schluessel, vorgabe in katalog:
        eigen_aktiv, eigene = wahl.get(schluessel, (None, {}))
        if not wirksam_aktiv(vorgabe, eigen_aktiv):
            aus.append(schluessel)
        definitionen = list(parameter.get(schluessel, ()))
        if definitionen:
            werte[schluessel] = wirksame_werte(definitionen, eigene)
    return sorted(aus), werte


def ist_angepasst(
    eigen_aktiv: bool | None, eigene: Mapping[str, object], parameter: Iterable[ParameterSicht]
) -> bool:
    """Ob der Staffelleiter an dieser Regel etwas anders hat als die Vorgabe."""
    return eigen_aktiv is not None or bool(gueltige_werte(parameter, eigene))


# ── Wer was sieht ─────────────────────────────────────────────────────────
#
# Eine Staffel gehoert dem, der sie anlegt, und mit ihr alles, was daran haengt.
# Die Rolle aendert daran nichts: ein Verwalter betreibt das Artefakt, er
# liest nicht die Berichte der anderen.
#
# Die eine Ausnahme ist der Pruefdienst. Er ist kein Mensch, muss fuer alle
# arbeiten -- und wird deshalb **benannt** und nicht an der Rolle erkannt.


class KontoFremd(ServiceError):
    status = 403
    title = "Nicht erlaubt"


class KontoFehlt(ServiceError):
    status = 422
    title = "Konto fehlt"


class RegelnNurBetreiber(ServiceError):
    status = 403
    title = "Nicht erlaubt"


def darf_regeln_schreiben(rechte: Mapping[str, Rolle], *, ist_dienst: bool) -> bool:
    """Regeldateien schreibt nur, wer die ganze Installation verwaltet.

    Sie sind Programmcode: der Pruefdienst fuehrt sie mit seinem Konto und
    seiner Umgebung aus. Wer sie schreibt, kommt an dessen Passwort und
    darueber an die DFBnet-Zugaenge ALLER Staffelleiter
    (Sicherheitspruefung am 03.12.2026). "Verwalten" im StaffelPilot reicht
    deshalb nicht - es braucht zusaetzlich "Verwalten" in der Verwaltung.
    Der Pruefdienst selbst darf: er bietet nur seine mitgelieferten Vorlagen
    an, die ohnehin in seinem Abbild liegen.
    """
    if ist_dienst:
        return True

    def hat(artefakt: str) -> bool:
        rolle = rechte.get(artefakt)
        return rolle is not None and rolle.deckt(Rolle.VERWALTER)

    return hat("staffelpilot") and hat(VERWALTUNG)


def pruefe_regeln_schreiben(rechte: Mapping[str, Rolle], *, ist_dienst: bool) -> None:
    if not darf_regeln_schreiben(rechte, ist_dienst=ist_dienst):
        raise RegelnNurBetreiber(
            "Regeldateien sind Programmcode, der im Prüfdienst läuft. Ändern darf sie "
            "nur, wer auch die Verwaltung bedient."
        )


class NurPruefdienst(ServiceError):
    status = 403
    title = "Nicht erlaubt"


#: Welches Konto der Pruefdienst ist. Steht beim Gateway in der Umgebung, also
#: dort, wo auch der Schluessel fuer die Zugangsdaten steht. Nicht gesetzt
#: heisst: niemand.
DIENSTKONTO_VARIABLE = "STAFFELPILOT_DIENSTKONTO"


def ist_dienstkonto(name: str, *, verwalter: bool, dienstkonto: str) -> bool:
    """Der Name **und** das Recht.

    Der Name allein reichte nicht: wer dem Konto das Recht entzieht, soll ihm
    damit auch den Blick auf alles nehmen.
    """
    gesucht = dienstkonto.strip().casefold()
    return bool(gesucht) and verwalter and name.casefold() == gesucht


#: Im Leerlauf fragt der Pruefdienst hoechstens alle 30 Sekunden nach
#: (`wartezeit` dort). Das Dreifache ist kein Takt mehr, sondern ein Ausfall.
PRUEFDIENST_STILL_S = 90


def schalter_aus_kopf(wert: str | None) -> bool | None:
    """ "1" an, "0" aus, alles andere: nichts gesagt."""
    if wert == "1":
        return True
    if wert == "0":
        return False
    return None


def pruefdienst_lage(
    *,
    dienstkonto: str,
    zuletzt: datetime | None,
    gateway_seit: datetime,
    jetzt: datetime,
) -> PruefdienstLage:
    """Holt jemand den Auftrag ab -- oder wartet der Staffelleiter umsonst?

    Nie gesehen heisst erst dann "still", wenn das Gateway lange genug laeuft,
    um ihn gesehen haben zu muessen: nach einem Neustart weiss es noch nichts.
    """
    if not dienstkonto.strip():
        return "fehlt"
    grenze = timedelta(seconds=PRUEFDIENST_STILL_S)
    bezug = zuletzt if zuletzt is not None else gateway_seit
    return "bereit" if jetzt - bezug <= grenze else "still"


@dataclass(frozen=True, slots=True)
class Blick:
    """Mit wessen Augen diese Anfrage sieht.

    `konto=None` heisst *alles*, und das gibt es nur beim Pruefdienst.
    """

    konto: UUID | None
    dienst: bool = False


def blick_fuer(*, ich: UUID, ist_dienst: bool, konto: UUID | None) -> Blick:
    """Ein Mensch sieht sich; der Pruefdienst alles oder genau ein Konto."""
    if ist_dienst:
        return Blick(konto=konto, dienst=True)
    if konto is not None and konto != ich:
        raise KontoFremd("Für ein anderes Konto arbeitet nur der Prüfdienst.")
    return Blick(konto=ich)


def konto_von(blick: Blick) -> UUID:
    """Einstellungen, Sätze und Zugang gehören jemandem -- also braucht es ihn."""
    if blick.konto is None:
        raise KontoFehlt("Es fehlt, für welches Konto: ?konto=<Kennung>")
    return blick.konto


def name_frei(name: str, vorhandene: Iterable[str]) -> None:
    """Zwei eigene Staffeln desselben Namens hält niemand auseinander."""
    if name in set(vorhandene):
        raise StaffelVergeben(f"Eine Staffel namens '{name}' gibt es bereits")


def kennung_aus_referenz(referenz: str) -> UUID:
    """Worauf sich eine Übertragung bezieht. Was keine Kennung ist, gibt es nicht."""
    try:
        return UUID(referenz)
    except ValueError as fehler:
        raise UebertragungUnbekannt(f"Dazu gibt es nichts: {referenz!r}") from fehler


def freigegebene(roh: Mapping[UUID, Mapping[str, str]]) -> set[UUID]:
    """Wessen Übertragungen hinaus dürfen -- je Konto, und ab Werk keine."""
    return {
        konto for konto, werte in roh.items() if not einstellungen_aus(werte).uebertragung_pausiert
    }


# ── Kartenstatistik ───────────────────────────────────────────────────────
#
# Gewuenscht am 30.11.2026: unter "Statistik" die erfassten Karten, je
# Mannschaft und aufklappbar bis zum Spieler. Sie stehen auch in DFBnet, aber
# hier werden sie ohnehin nachgehalten (§ 58, Verwarnungszaehler).

#: § 58 (2) a): die fuenfte Verwarnung sperrt, danach je fuenf weitere.
VERWARNUNGEN_JE_SPERRE = 5


@dataclass(frozen=True)
class KarteSicht:
    art: str
    mannschaft: str
    person: str
    pass_nr: str


@dataclass
class SpielerKarten:
    person: str
    pass_nr: str
    gelb: int = 0
    gelbrot: int = 0
    rot: int = 0

    @property
    def vorwarnung(self) -> bool:
        """Die naechste Gelbe sperrt -- 4, 9, 14 ... (§ 58 (2) b): nach jeder
        Sperre wieder fuenf). Pokal und Meisterschaft stehen hier zusammen;
        genau getrennt zaehlt die Regel im Pruefdienst."""
        return self.gelb % VERWARNUNGEN_JE_SPERRE == VERWARNUNGEN_JE_SPERRE - 1


@dataclass
class MannschaftKarten:
    mannschaft: str
    gelb: int = 0
    gelbrot: int = 0
    rot: int = 0
    spieler: list[SpielerKarten] = field(default_factory=list)


def _farbe(art: str) -> str:
    text = (art or "").lower()
    if "gelb" in text and "rot" in text:
        return "gelbrot"
    if "rot" in text:
        return "rot"
    return "gelb"


def kartenstatistik(karten: Iterable[KarteSicht]) -> list[MannschaftKarten]:
    """Je Mannschaft gezaehlt, darunter je Spieler nach Passnummer.

    Nach Passnummer und nicht nach Namen: dieselbe Person heisst im Bericht mal
    "Mueller, Max" und mal "Müller, Max". Der erste Name gilt fuer die Anzeige.
    Die meisten Karten zuerst -- danach fragt ein Verein.
    """
    je_mannschaft: dict[str, MannschaftKarten] = {}
    je_spieler: dict[tuple[str, str], SpielerKarten] = {}
    for karte in karten:
        zeile = je_mannschaft.setdefault(karte.mannschaft, MannschaftKarten(karte.mannschaft))
        schluessel = (karte.mannschaft, karte.pass_nr or karte.person)
        spieler = je_spieler.get(schluessel)
        if spieler is None:
            spieler = SpielerKarten(person=karte.person, pass_nr=karte.pass_nr)
            je_spieler[schluessel] = spieler
            zeile.spieler.append(spieler)
        farbe = _farbe(karte.art)
        setattr(zeile, farbe, getattr(zeile, farbe) + 1)
        setattr(spieler, farbe, getattr(spieler, farbe) + 1)

    def summe(x: MannschaftKarten | SpielerKarten) -> int:
        return x.gelb + x.gelbrot + x.rot

    for zeile in je_mannschaft.values():
        zeile.spieler.sort(key=lambda s: (-summe(s), s.person))
    return sorted(je_mannschaft.values(), key=lambda z: (-summe(z), z.mannschaft))
