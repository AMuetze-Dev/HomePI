"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await, keine Fixtures.

**Die Regeln der Spielordnung stehen nicht hier.** Sie gehoeren dem
StaffelPilot und laufen im Pruefdienst - dieselben Dateien, nach denen die
Staffelleiter pruefen. Ein Trainer soll vor dem Spiel genau das sehen, was der
Staffelleiter danach sieht; zwei Fassungen derselben Regel wuerden
auseinanderlaufen, und dann waere "spielberechtigt" hier eine Behauptung, die
dort nicht gilt.

Hier steht, was aus den Befunden fuer den Trainer wird: je Spieler ein Urteil,
je Aufstellung eine Antwort, und was davon er sieht.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from cryptography.fernet import Fernet, InvalidToken
from homepi_core import ServiceError

# ── Fehler ────────────────────────────────────────────────────────────────


class UngueltigeEingabe(ServiceError):
    status = 422
    title = "Eingabe ungültig"


class AltersklasseGesperrt(ServiceError):
    status = 422
    title = "Altersklasse noch nicht prüfbar"


class MannschaftUnbekannt(ServiceError):
    status = 404
    title = "Mannschaft unbekannt"


class MannschaftDoppelt(ServiceError):
    status = 409
    title = "Mannschaft schon angelegt"


class SpielUnbekannt(ServiceError):
    status = 404
    title = "Spiel unbekannt"


class SpielDoppelt(ServiceError):
    status = 409
    title = "Spiel schon in der Liste"


class AuftragUnbekannt(ServiceError):
    status = 404
    title = "Auftrag unbekannt"


class AuftragAbgeschlossen(ServiceError):
    status = 409
    title = "Auftrag abgeschlossen"


class ZugangFehlt(ServiceError):
    status = 409
    title = "DFBnet-Zugang fehlt"


class SchluesselFehlt(ServiceError):
    status = 503
    title = "Schlüssel fehlt"


class SchluesselPasstNicht(ServiceError):
    status = 409
    title = "Schlüssel passt nicht"


class GegnerNochNicht(ServiceError):
    status = 409
    title = "Gegner noch nicht prüfbar"


class SpieleFehlen(ServiceError):
    status = 409
    title = "Noch keine Spiele"


class SpielerUnbekannt(ServiceError):
    status = 404
    title = "Spieler unbekannt"


class SimulationFehlt(ServiceError):
    status = 404
    title = "Noch kein Ergebnis"


class NurPruefdienst(ServiceError):
    status = 403
    title = "Nicht erlaubt"


# ── Altersklassen ─────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Altersklasse:
    schluessel: str
    name: str
    #: "erwachsene", "senioren" oder "junioren" - fuer die Gruppen der Auswahl.
    bereich: str
    #: Was die Regeln als Altersklasse der Staffel lesen (`Staffel.altersklasse`
    #: im Regelwerk des Pruefdienstes).
    regelwert: str
    freigegeben: bool
    #: Warum (noch) nicht - steht in der Auswahl und in der Fehlermeldung.
    hinweis: str = ""


_JUGEND_FOLGT = (
    "Für die Jugend sind noch keine Regeln hinterlegt (Spielrecht nach Jahrgang, "
    "Festspielen). Die Klasse lässt sich anlegen, sobald sie da sind."
)

#: Die Altersklassen als Daten, nicht als Fallunterscheidungen im Code. Eine
#: Jugendklasse freizugeben heisst: hier `freigegeben=True`, und im Regelwerk
#: des StaffelPilot die Regeln, die fuer sie gelten.
ALTERSKLASSEN: tuple[Altersklasse, ...] = (
    Altersklasse("herren", "Herren", "erwachsene", "maenner", True),
    Altersklasse("ue32", "Ü32", "senioren", "ue32", True),
    Altersklasse("ue35", "Ü35", "senioren", "ue35", True),
    Altersklasse("ue40", "Ü40", "senioren", "ue40", True),
    Altersklasse("ue50", "Ü50", "senioren", "ue50", True),
    Altersklasse(
        "frauen",
        "Frauen",
        "erwachsene",
        "frauen",
        False,
        "Für Frauenmannschaften sind die Regeln noch nicht abgeglichen.",
    ),
    *(
        Altersklasse(
            f"{b}_junioren",
            f"{b.upper()}-Junioren",
            "junioren",
            f"{b}_junioren",
            False,
            _JUGEND_FOLGT,
        )
        for b in "abcdefg"
    ),
)

_ALTERSKLASSE_JE_SCHLUESSEL = {k.schluessel: k for k in ALTERSKLASSEN}


def altersklasse(schluessel: str) -> Altersklasse:
    klasse = _ALTERSKLASSE_JE_SCHLUESSEL.get(schluessel)
    if klasse is None:
        raise UngueltigeEingabe(f"Die Altersklasse „{schluessel}“ gibt es nicht.")
    return klasse


def altersklasse_waehlbar(schluessel: str) -> Altersklasse:
    """Nur was freigegeben ist, laesst sich einer Mannschaft geben."""
    klasse = altersklasse(schluessel)
    if not klasse.freigegeben:
        raise AltersklasseGesperrt(f"{klasse.name}: {klasse.hinweis}")
    return klasse


# ── Spielkennung ──────────────────────────────────────────────────────────

#: DFBnet-Spielkennungen sind lange Gross-Ziffern-Folgen
#: (`02TK7M5HIG000000VS5489B3VVDH3E4E`). Kuerzer als 10 ist es keine.
_KENNUNG = re.compile(r"[0-9A-Z]{10,40}")


def spielkennung_aus(eingabe: str) -> str:
    """Die Kennung aus einem Link der Spielbericht-App, von fussball.de oder
    pur. Gesucht wird die letzte passende Folge: im Link der App steht sie
    hinter `report/`, bei fussball.de am Ende."""
    text = (eingabe or "").strip()
    if not text or len(text) > 250:
        raise UngueltigeEingabe("Bitte die Spielkennung oder den Link zum Spiel einfügen.")
    gefunden = _KENNUNG.findall(text)
    if not gefunden:
        raise UngueltigeEingabe(
            "Darin steht keine Spielkennung. Gemeint ist der Link aus der "
            "Spielbericht-App (…/match-report/report/…) oder die Kennung selbst."
        )
    return str(gefunden[-1])


# ── Hoehere Mannschaften ──────────────────────────────────────────────────

HOEHERE_HOECHSTENS = 5


def _name(text: str) -> str:
    return " ".join((text or "").split())


def hoehere_bereinigen(namen: Sequence[str], eigene: str) -> list[str]:
    """Ohne Leere, Doppelte und ohne die eigene Mannschaft.

    Die eigene darin waere jedes eigene Spiel ein Einsatz "oben" - und jeder
    Spieler in der Wartefrist.
    """
    eigen = _name(eigene).casefold()
    gesehen: set[str] = set()
    ergebnis: list[str] = []
    for roh in namen:
        name = _name(roh)
        schluessel = name.casefold()
        if not name or schluessel == eigen or schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        ergebnis.append(name)
    if len(ergebnis) > HOEHERE_HOECHSTENS:
        raise UngueltigeEingabe(
            f"Es lassen sich höchstens {HOEHERE_HOECHSTENS} höhere Mannschaften hinterlegen."
        )
    return ergebnis


def angaben_fuer_pruefung(
    mannschaft: Mapping[str, Any], spiel: Mapping[str, Any]
) -> dict[str, Any]:
    """Was der Pruefdienst fuer eine Pruefung braucht - eingefroren im Auftrag.

    Nicht bestaetigte hoehere Mannschaften gehen als `None`: dann schliesst
    das Regelwerk aus den Namen, wie beim StaffelPilot vor der Pflege. Eine
    bestaetigte leere Liste dagegen heisst "keine" und bleibt `[]`.
    """
    klasse = altersklasse(str(mannschaft.get("altersklasse") or "herren"))
    bestaetigt = bool(mannschaft.get("hoehere_bestaetigt"))
    return {
        "mannschaft": {
            "name": str(mannschaft.get("name") or ""),
            "altersklasse": klasse.regelwert,
            "spieltage": int(mannschaft.get("spieltage") or 0),
            "hoehere": list(mannschaft.get("hoehere") or []) if bestaetigt else None,
        },
        "spiel": dict(spiel),
    }


# ── Auswerten ─────────────────────────────────────────────────────────────

Urteil = Literal["spielberechtigt", "pruefen", "nicht_spielberechtigt"]
Gesamt = Literal["zulaessig", "pruefen", "nicht_zulaessig", "keine_aufstellung"]

_GEWICHT = {"hinweis": 0, "warnung": 1, "kritisch": 2}
_URTEIL: dict[int, Urteil] = {0: "spielberechtigt", 1: "pruefen", 2: "nicht_spielberechtigt"}
_GESAMT: dict[int, Gesamt] = {0: "zulaessig", 1: "pruefen", 2: "nicht_zulaessig"}

#: Was vor dem Spiel zu einer Regel dazugesagt werden muss. Die Regeln sind
#: fuer den Spielbericht danach geschrieben; vorher liest sich manches anders.
ERKLAERUNG_VOR_DEM_SPIEL = {
    "stammspieler_limit": (
        "Vor dem Spiel zählt jeder auf dem Spielbericht mit. Zulässig ist es, "
        "höchstens zwei davon tatsächlich einzusetzen - die übrigen dürfen auf "
        "der Bank sitzen, aber nicht eingewechselt werden."
    ),
    "regel_fehlerhaft": (
        "Eine Regel des Staffelleiters ließ sich nicht ausführen. Was sie prüft, "
        "ist hier ungeprüft - bitte dem Staffelleiter Bescheid geben."
    ),
}


def _gewicht(schwere: object) -> int:
    """Unbekannte Schwere zaehlt als Warnung: lieber einmal zu oft hinsehen."""
    return _GEWICHT.get(str(schwere), 1)


def _befund_aus(roh: Mapping[str, Any]) -> dict[str, Any]:
    schwere = str(roh.get("schwere") or "")
    regel = str(roh.get("regel") or "")
    return {
        "regel": regel,
        "regelname": str(roh.get("regelname") or regel),
        "schwere": schwere if schwere in _GEWICHT else "warnung",
        "paragraf": str(roh.get("paragraf") or ""),
        "text": str(roh.get("text") or ""),
        "person": str(roh.get("person") or ""),
        "erklaerung": ERKLAERUNG_VOR_DEM_SPIEL.get(regel, ""),
    }


def _nach_schwere(befunde: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(befunde, key=lambda b: -_gewicht(b["schwere"]))


def _reihenfolge(spieler: Mapping[str, Any]) -> tuple[int, int, str]:
    trikot = str(spieler.get("trikot") or "")
    nummer = int(trikot) if trikot.isdigit() else 999
    bank = 0 if spieler.get("aufstellung") == "startelf" else 1
    return (bank, nummer, str(spieler.get("name") or ""))


def _zusammenfassung(
    gesamt: Gesamt, anzahl: int, nicht: int, pruefen: int, mannschaft_schwer: int
) -> str:
    if gesamt == "keine_aufstellung":
        return (
            "In DFBnet steht für diese Mannschaft noch keine Aufstellung. Bitte "
            "zuerst im Spielbericht anlegen, dann erneut prüfen."
        )
    wort = "Spieler" if anzahl == 1 else "Spielern"
    if nicht:
        return f"{nicht} von {anzahl} {wort} nicht spielberechtigt."
    if pruefen:
        return f"{pruefen} von {anzahl} {'Spieler' if anzahl == 1 else 'Spielern'} bitte prüfen."
    if mannschaft_schwer:
        return (
            f"Alle {anzahl} Spieler sind einzeln spielberechtigt, aber die Aufstellung "
            "verstößt gegen eine Regel."
        )
    return f"Alle {anzahl} Spieler sind spielberechtigt."


def auswerten(roh: Mapping[str, Any]) -> dict[str, Any]:
    """Aus Spielern und Befunden des Pruefdienstes das, was der Trainer liest.

    Zuordnung zu einem Spieler ueber die Passnummer, sonst ueber den Namen -
    zwei Mueller in einer Elf gibt es. Was zu niemandem passt, geht nicht
    verloren, sondern steht bei der Mannschaft.
    """
    spieler: list[dict[str, Any]] = sorted(
        (
            {
                "name": str(s.get("name") or ""),
                "pass_nr": str(s.get("pass_nr") or ""),
                "trikot": str(s.get("trikot") or ""),
                "aufstellung": "bank" if s.get("aufstellung") == "bank" else "startelf",
                "befunde": [],
            }
            for s in roh.get("spieler") or []
        ),
        key=_reihenfolge,
    )
    nach_pass = {s["pass_nr"]: s for s in spieler if s["pass_nr"]}
    nach_name: dict[str, dict[str, Any]] = {}
    for s in spieler:
        nach_name.setdefault(_name(s["name"]).casefold(), s)

    mannschaft: list[dict[str, Any]] = []
    for befund_roh in roh.get("befunde") or []:
        befund = _befund_aus(befund_roh)
        pass_nr = str(befund_roh.get("pass_nr") or "")
        ziel = nach_pass.get(pass_nr) if pass_nr else None
        if ziel is None and befund["person"]:
            ziel = nach_name.get(_name(befund["person"]).casefold())
        if ziel is None:
            mannschaft.append(befund)
        else:
            ziel["befunde"].append(befund)

    nicht = pruefen = 0
    for s in spieler:
        s["befunde"] = _nach_schwere(s["befunde"])
        schwerstes = max((_gewicht(b["schwere"]) for b in s["befunde"]), default=0)
        s["urteil"] = _URTEIL[schwerstes]
        s["hinweis"] = (
            "Darf nicht eingewechselt werden."
            if s["aufstellung"] == "bank" and schwerstes == 2
            else ""
        )
        nicht += schwerstes == 2
        pruefen += schwerstes == 1

    mannschaft = _nach_schwere(mannschaft)
    mannschaft_schwer = max((_gewicht(b["schwere"]) for b in mannschaft), default=0)
    if not spieler:
        gesamt: Gesamt = "keine_aufstellung"
    else:
        gesamt = _GESAMT[max(mannschaft_schwer, 2 if nicht else 1 if pruefen else 0)]

    return {
        "gesamt": gesamt,
        "zusammenfassung": _zusammenfassung(
            gesamt, len(spieler), nicht, pruefen, mannschaft_schwer
        ),
        "spieler": spieler,
        "mannschaft": mannschaft,
        "unvollstaendig": any(b["regel"] == "regel_fehlerhaft" for b in mannschaft),
        "vorlaeufig": not bool(roh.get("hoehere_bestaetigt")),
        "entwurf": bool(roh.get("entwurf")),
    }


GegnerGesamt = Literal["sauber", "pruefen", "verstoss", "keine_aufstellung"]


def auswerten_gegner(roh: Mapping[str, Any]) -> dict[str, Any]:
    """Die Gegenpruefung, wie der Trainer sie liest: nur Befunde.

    Ohne `erklaerung` - die Saetze sind fuer *vor* dem Spiel geschrieben.
    """
    befunde = _nach_schwere(
        [{**_befund_aus(b), "erklaerung": ""} for b in roh.get("befunde") or []]
    )
    luecken = [str(text) for text in roh.get("luecken") or []]
    anzahl = int(roh.get("anzahl") or 0)
    kritisch = sum(_gewicht(b["schwere"]) == 2 for b in befunde)
    warnung = sum(_gewicht(b["schwere"]) == 1 for b in befunde)

    gesamt: GegnerGesamt
    if not anzahl:
        gesamt, satz = "keine_aufstellung", "DFBnet hat keine Aufstellung geliefert."
    elif kritisch:
        gesamt = "verstoss"
        satz = f"{kritisch} {'möglicher Verstoß' if kritisch == 1 else 'mögliche Verstöße'}."
    elif warnung:
        gesamt = "pruefen"
        satz = f"{warnung} {'Punkt' if warnung == 1 else 'Punkte'} bitte selbst prüfen."
    elif luecken:
        gesamt, satz = "sauber", "kein Verstoß gefunden, aber nicht alles ließ sich prüfen."
    else:
        gesamt, satz = "sauber", "kein Verstoß gefunden."

    return {
        "gegner": str(roh.get("gegner") or ""),
        "gesamt": gesamt,
        "zusammenfassung": f"{anzahl} Spieler geprüft, {satz}" if anzahl else satz,
        "befunde": befunde,
        "hoehere": list(roh.get("hoehere") or []),
        "luecken": luecken,
    }


# ── Spiele ────────────────────────────────────────────────────────────────


def _datum(spiel: Mapping[str, Any]) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(spiel.get("datum") or ""))
    except ValueError:
        return None


def gegner_pruefbar(spiel: Mapping[str, Any], heute: dt.date) -> None:
    """Vorher zeigt DFBnet die Aufstellung des Gegners nicht. Am Spieltag
    selbst entscheidet DFBnet - es sagt beim Lesen, ob sie frei ist."""
    datum = _datum(spiel)
    if datum is None or datum > heute:
        raise GegnerNochNicht("Der Gegner lässt sich erst ab dem Spieltag prüfen.")


def sortiert(spiele: Sequence[Mapping[str, Any]], heute: dt.date) -> list[Mapping[str, Any]]:
    """Kommende zuerst (das naechste oben), dann ohne Datum, dann Vergangene
    (das juengste oben)."""

    def schluessel(spiel: Mapping[str, Any]) -> tuple[int, int, str]:
        datum = _datum(spiel)
        uhrzeit = str(spiel.get("uhrzeit") or "")
        if datum is None:
            return (1, 0, "")
        if datum >= heute:
            return (0, datum.toordinal(), uhrzeit)
        return (2, -datum.toordinal(), uhrzeit)

    return sorted(spiele, key=schluessel)


def naechstes(spiele: Sequence[Mapping[str, Any]], heute: dt.date) -> str | None:
    for spiel in sortiert(spiele, heute):
        datum = _datum(spiel)
        if datum is not None and datum >= heute:
            return str(spiel["id"])
    return None


# ── Kaderplaner ───────────────────────────────────────────────────────────


def _anpfiff(spiel: Mapping[str, Any]) -> dt.datetime | None:
    datum = _datum(spiel)
    if datum is None:
        return None
    try:
        uhr = dt.time.fromisoformat(str(spiel.get("uhrzeit") or ""))
    except ValueError:
        uhr = dt.time(23, 59)
    return dt.datetime.combine(datum, uhr)


def kommende(spiele: Sequence[Mapping[str, Any]], jetzt: dt.datetime) -> list[Mapping[str, Any]]:
    """Was noch nicht angepfiffen ist, das naechste zuerst."""
    offen = [s for s in spiele if (a := _anpfiff(s)) is not None and a >= jetzt]
    return sorted(offen, key=lambda s: (str(s["datum"]), str(s.get("uhrzeit") or "")))


def spiel_fuer_kader(spiele: Sequence[Mapping[str, Any]], heute: dt.date) -> str | None:
    """Ueber welches Spiel die Spielerliste geholt wird. DFBnet zeigt sie nur
    an einem Spiel; fuer das naechste sind auch die Sperren die richtigen."""
    reihe = sortiert(spiele, heute)
    if not reihe:
        return None
    mit_datum = [s for s in reihe if _datum(s) is not None]
    return str((mit_datum or reihe)[0]["id"])


def kader_veraltet(
    geholt: dt.datetime, spiele: Sequence[Mapping[str, Any]], jetzt: dt.datetime
) -> bool:
    """Seitdem wurde gespielt - die Einsaetze fehlen in der Liste."""
    return any((a := _anpfiff(s)) is not None and geholt < a <= jetzt for s in spiele)


def _sortiername(name: str) -> str:
    """Özil steht bei O, nicht hinter Z."""
    zerlegt = unicodedata.normalize("NFKD", name.casefold())
    return "".join(z for z in zerlegt if not unicodedata.combining(z))


def _pass_nr(spieler: Mapping[str, Any]) -> str:
    return str(spieler.get("playerIdCardNumber") or "")


def spielerliste(kader: Mapping[Any, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Alle Spieler aller Listen, jeder einmal, mit seinen Mannschaften."""
    je_pass: dict[str, dict[str, Any]] = {}
    for mannschaft_id, daten in kader.items():
        for s in daten.get("spieler") or []:
            nummer = _pass_nr(s)
            if not nummer:
                continue
            nach, vor = str(s.get("lastName") or "").strip(), str(s.get("firstName") or "").strip()
            eintrag = je_pass.setdefault(
                nummer,
                {
                    "pass_nr": nummer,
                    "name": ", ".join(teil for teil in (nach, vor) if teil),
                    "mannschaften": [],
                },
            )
            eintrag["mannschaften"].append(mannschaft_id)
    return sorted(je_pass.values(), key=lambda s: (_sortiername(s["name"]), s["pass_nr"]))


def kader_eines(daten: Mapping[str, Any], pass_nr: str) -> dict[str, Any]:
    """Eine Spielerliste, auf den einen Spieler verkuerzt. `spieler` ist
    `None`, wenn er nicht darauf steht."""
    gefunden = next((s for s in daten.get("spieler") or [] if _pass_nr(s) == pass_nr), None)
    return {**daten, "spieler": gefunden}


def planer_hinweise(mannschaften: Sequence[Mapping[str, Any]]) -> list[str]:
    """Was der Trainer noch eintragen muss, damit die Antwort stimmt."""
    hinweise = [
        f"{m['name']}: Die höheren Mannschaften sind noch nicht bestätigt. Bis dahin "
        "wird aus den Namen geschlossen."
        for m in mannschaften
        if not m["hoehere_bestaetigt"]
    ]

    def fuehrt(unten: Mapping[str, Any], oben: Mapping[str, Any]) -> bool:
        return _name(oben["name"]).casefold() in {_name(h).casefold() for h in unten["hoehere"]}

    for i, a in enumerate(mannschaften):
        for b in mannschaften[i + 1 :]:
            if a["altersklasse"] != b["altersklasse"]:
                continue
            if not (a["hoehere_bestaetigt"] and b["hoehere_bestaetigt"]):
                continue
            if not fuehrt(a, b) and not fuehrt(b, a):
                hinweise.append(
                    f"{a['name']} und {b['name']} wirken nicht aufeinander: Keine ist bei "
                    "der anderen als höhere Mannschaft eingetragen."
                )
    return hinweise


_LISTE = {
    "nein": "Der Spieler steht nicht auf der Spielerliste dieser Mannschaft.",
    "unbekannt": "Die Spielerliste dieser Mannschaft ist noch nicht geholt.",
}


def _stammspieler_hinweis(stamm: Mapping[str, Any], befreit: bool) -> str:
    satz = (
        f"Stammspieler bei {stamm['mannschaft']} ({stamm['eigene']} von {stamm['spiele']} Spielen)"
    )
    if befreit:
        return f"{satz}, zählt als U23 aber nicht mit."
    return f"{satz}. Höchstens zwei davon dürfen eingesetzt werden."


def auswerten_simulation(roh: Mapping[str, Any]) -> dict[str, Any]:
    """Was die Seite zeigt: je Spiel ein Urteil, dazu ab wann er frei ist.

    Stammspieler zu sein ist fuer sich kein Verbot - ob es eines wird,
    entscheidet die ganze Aufstellung, und die kennt der Planer nicht.
    """
    spiele = []
    for s in roh["spiele"]:
        befunde = _nach_schwere([{**_befund_aus(b), "erklaerung": ""} for b in s["befunde"]])
        schwerstes = max((_gewicht(b["schwere"]) for b in befunde), default=0)
        hinweise = []
        if s["liste"] in _LISTE:
            hinweise.append(_LISTE[s["liste"]])
            schwerstes = max(schwerstes, 1)
        if s["stammspieler"]:
            hinweise.append(_stammspieler_hinweis(s["stammspieler"], bool(s["befreit"])))
        spiele.append(
            {
                "spiel_id": s["id"],
                "urteil": _URTEIL[schwerstes],
                "befunde": befunde,
                "hinweise": hinweise,
                "frei_ab": s["frei_ab"],
            }
        )
    return {
        "name": roh["name"],
        "u23": roh["u23"],
        "ab": roh["ab"],
        "spiele": spiele,
        "mannschaften": [
            {"mannschaft_id": m["id"], "frei_ab": m["frei_ab"]} for m in roh["mannschaften"]
        ],
    }


# ── Auftraege ─────────────────────────────────────────────────────────────

#: Was der Kaderplaner beauftragt. In der Pruefung erscheint es nicht.
ARTEN_DES_PLANERS = ("kader", "simulation")

AuftragZustand = Literal["angefordert", "laeuft", "fertig", "gescheitert"]
OFFEN: tuple[str, ...] = ("angefordert", "laeuft")


def ist_offen(zustand: str) -> bool:
    return zustand in OFFEN


def darf_abschliessen(zustand: str) -> None:
    if not ist_offen(zustand):
        raise AuftragAbgeschlossen(f"Der Auftrag ist schon {zustand}.")


#: Im Leerlauf haengt der Pruefdienst bis zu 25 Sekunden an einer Anfrage.
PRUEFDIENST_STILL_S = 90


def pruefdienst_zustand(
    jetzt: dt.datetime, zuletzt: dt.datetime | None, wartet: bool, konto_gesetzt: bool
) -> str:
    """bereit | still | fehlt."""
    if not konto_gesetzt:
        return "fehlt"
    if wartet:
        return "bereit"
    if zuletzt is None or (jetzt - zuletzt).total_seconds() > PRUEFDIENST_STILL_S:
        return "still"
    return "bereit"


DIENSTKONTO_VARIABLEN = ("SPIELRECHT_DIENSTKONTO", "STAFFELPILOT_DIENSTKONTO")


def dienstkonto_aus(umgebung: Mapping[str, str]) -> str:
    """Das Konto des Pruefdienstes - ohne eigene Angabe das des StaffelPilot.
    Es ist derselbe Dienst."""
    for name in DIENSTKONTO_VARIABLEN:
        wert = umgebung.get(name, "").strip()
        if wert:
            return wert
    return ""


def ist_dienstkonto(name: str, *, verwalter: bool, dienstkonto: str) -> bool:
    """Der Name **und** das Recht. Ein Trainer ist `nutzer` und kommt nie
    hierher - auch nicht, wenn er sich so nennt wie der Dienst."""
    gesucht = dienstkonto.strip().casefold()
    return bool(gesucht) and verwalter and name.casefold() == gesucht


# ── Zugangsdaten verschluesseln ───────────────────────────────────────────

SCHLUESSEL_VARIABLEN = ("SPIELRECHT_SCHLUESSEL", "STAFFELPILOT_SCHLUESSEL")


def schluessel_aus(umgebung: Mapping[str, str]) -> bytes:
    """Der Fernet-Schluessel. Lieber gar nichts speichern als ein Passwort im
    Klartext."""
    for name in SCHLUESSEL_VARIABLEN:
        roh = umgebung.get(name, "").strip()
        if roh:
            return roh.encode()
    raise SchluesselFehlt(
        "SPIELRECHT_SCHLUESSEL ist nicht gesetzt. Ohne Schlüssel werden hier keine "
        "Zugangsdaten abgelegt."
    )


def verschluesseln(klartext: str, schluessel: bytes) -> str:
    try:
        return Fernet(schluessel).encrypt(klartext.encode()).decode()
    except (ValueError, TypeError) as fehler:
        raise SchluesselFehlt(
            "Der Schlüssel ist kein gültiger Fernet-Schlüssel (32 Byte, urlsicher base64)."
        ) from fehler


def entschluesseln(token: str, schluessel: bytes) -> str:
    try:
        return Fernet(schluessel).decrypt(token.encode()).decode()
    except (InvalidToken, ValueError, TypeError) as fehler:
        raise SchluesselPasstNicht(
            "Die hinterlegten Zugangsdaten passen nicht zum Schlüssel. Zugang neu eintragen."
        ) from fehler
