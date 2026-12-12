"""Die Schiri-Ansetzung: was DFBnet liefert, in der Form des Artefakts.

Rein -- kein Browser, kein HTTP. Der Browser (`schiri_browser`) sammelt die
JSON-Antworten, die die Seite "Meine Spiele" ohnehin laedt; hier wird daraus
die Liste, die `PUT /schiedsrichter/spiele` erwartet.

Warum die Antworten und nicht die Seite: Name, Anschrift und Spielort stehen
dort in Dialogen, die man einzeln oeffnen muesste. In den Antworten der
Schnittstelle (`api.dfbnet.org/api/referee/...`) steht alles auf einmal --
und ein Lesen ohne Klicken kann nichts aus Versehen bestaetigen.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

#: Rolle in DFBnet -> Rolle auf der Quittung. Beobachter und Paten fehlen mit
#: Absicht: sie stehen nicht auf der Quittung des Gespanns.
ROLLEN = {"REFEREE": "SR", "ASSISTANT_1": "SRA1", "ASSISTANT_2": "SRA2"}

#: Pfadenden der Antworten, die gebraucht werden.
TERMINE = "/appointment/with-action-state"
SPIELE = "/api/referee/match"
ORTE = "/venue/query"
MANNSCHAFTEN = "/club-team/query"

Daten = dict[str, Any]


class AnmeldungAbgelehnt(RuntimeError):
    """DFBnet hat Kennung oder Passwort nicht angenommen."""


@dataclass
class Funde:
    """Was die Seite bisher geladen hat, je Art nach Kennung."""

    termine: dict[str, Daten] = field(default_factory=dict)
    spiele: dict[str, Daten] = field(default_factory=dict)
    orte: dict[str, Daten] = field(default_factory=dict)
    mannschaften: dict[str, Daten] = field(default_factory=dict)
    #: Ob die Liste der Ansetzungen ueberhaupt kam -- leer ist auch eine
    #: Antwort, nicht da ist keine.
    termine_gesehen: bool = False
    #: Wie oft die Liste kam -- nach dem Filterwechsel kommt sie neu.
    termin_antworten: int = 0

    def nehmen(self, adresse: str, daten: Any) -> None:
        """Eine Antwort einsortieren. Fremdes und Unerwartetes faellt weg."""
        if "api.dfbnet.org/api/referee/" not in adresse or not isinstance(daten, list):
            return
        pfad = adresse.split("?", 1)[0]
        ziel = None
        if pfad.endswith(TERMINE):
            ziel = self.termine
            self.termine_gesehen = True
            self.termin_antworten += 1
        elif pfad.endswith(SPIELE):
            ziel = self.spiele
        elif pfad.endswith(ORTE):
            ziel = self.orte
        elif pfad.endswith(MANNSCHAFTEN):
            ziel = self.mannschaften
        if ziel is None:
            return
        for eintrag in daten:
            if isinstance(eintrag, dict) and eintrag.get("id"):
                ziel[str(eintrag["id"])] = eintrag

    def fehlt(self) -> bool:
        """Ob noch etwas aussteht, das die Seite gleich nachladen wird."""
        if not self.termine_gesehen:
            return True
        for kennung in self.termine:
            spiel = self.spiele.get(kennung)
            if spiel is None:
                return True
            if spiel.get("venueId") and spiel["venueId"] not in self.orte:
                return True
            for seite in ("homeTeamId", "guestTeamId"):
                if spiel.get(seite) and spiel[seite] not in self.mannschaften:
                    return True
        return False


# ── Spielklasse ───────────────────────────────────────────────────────────

_STADT = (
    (r"kreisoberliga", "Stadtoberliga"),
    (r"kreisliga\s*\(?a\)?", "Stadtliga A"),
    (r"kreisliga\s*\(?b\)?", "Stadtliga B"),
    (r"kreisliga\s*\(?c\)?", "Stadtliga C"),
    (r"kreisklasse", "Stadtklasse"),
)


def _stadtstufe(stufe: str) -> str:
    """Die Kreisstufe in DFBnet, wie der SVFD sie nennt."""
    text = stufe.casefold()
    for muster, name in _STADT:
        if re.search(muster, text):
            return name
    return ""


def _ist_landesebene(text: str) -> bool:
    text = text.casefold()
    return "landes" in text or "sachsenliga" in text


#: Stufen auf Landesebene, hoechste zuerst. Unbekannte zaehlen als niedrigste.
_LAND = (r"regionalliga", r"oberliga", r"sachsenliga|landesliga", r"landesklasse")


def _rang(mannschaft: Daten | None) -> int:
    """Wie hoch eine Mannschaft spielt; groesser ist hoeher, 0 unbekannt."""
    stufe = (mannschaft or {}).get("level") or {}
    name = str(stufe.get("name") or "").casefold()
    if not name:
        return 0
    if str(stufe.get("areaType") or "COUNTRY") != "COUNTRY":
        treffer = [i for i, muster in enumerate(_LAND) if re.search(muster, name)]
        return 100 + len(_LAND) - (treffer[0] if treffer else len(_LAND))
    stadt = _stadtstufe(name)
    namen = [n for _, n in _STADT]
    return 1 + len(namen) - namen.index(stadt) if stadt else 1


def spielklasse(staffel: str, heim: Daten | None, gast: Daten | None = None) -> str:
    """Die Klasse so, dass das Artefakt Spesen und Abrechnungsart findet.

    Das Artefakt sucht "landes" fuer die Abrechnung nach Kilometern und die
    Namen der SVFD-Tabelle fuer die Spesen. DFBnet nennt die Staffel aber
    beim Sponsor ("Sparkassenoberliga"), Pokalrunden ohne Klasse
    ("Qualifikationsrunde (+3)") und Freundschaftsspiele nur mit einem
    Kuerzel ("FS/H/K-FS/DD/1") -- dazu kommt die Stufe einer Mannschaft.

    Welche: im Pokal richtet sich die Entschaedigung nach der hoeher-
    klassigen. Im Punktspiel spielen beide in derselben Klasse, dort aendert
    das nichts. Freundschaftsspiele bleiben bei der Heimmannschaft.
    """
    staffel = staffel.strip()
    if not staffel.upper().startswith("FS/") and _rang(gast) > _rang(heim):
        heim = gast
    stufe = (heim or {}).get("level") or {}
    stufenname = str(stufe.get("name") or "").strip()
    kreis = str(stufe.get("areaType") or "COUNTRY") == "COUNTRY"

    if staffel.upper().startswith("FS/"):
        if "/L-FS/" in staffel.upper():
            return "Landesfreundschaftsspiel"
        stadt = _stadtstufe(stufenname) if kreis else ""
        return f"Freundschaftsspiel ({stadt})" if stadt else "Freundschaftsspiel"

    if not stufenname:
        return staffel
    if not kreis:
        if _ist_landesebene(staffel):
            return staffel
        if _ist_landesebene(stufenname):
            return f"{staffel} ({stufenname})"
        return f"{staffel} ({stufenname}, Landesebene)"

    stadt = _stadtstufe(stufenname)
    if not stadt or stadt.casefold() in staffel.casefold():
        return staffel
    return f"{staffel} ({stadt})"


# ── Spiele ────────────────────────────────────────────────────────────────


def _text(wert: object) -> str:
    return str(wert).strip() if wert else ""


def _anstoss(wert: object) -> dt.datetime:
    """Die Ortszeit, wie DFBnet sie mit Versatz schreibt."""
    return dt.datetime.fromisoformat(str(wert))


def _gespann(termin: Daten) -> list[Daten]:
    personen = []
    for p in termin.get("referees") or []:
        rolle = ROLLEN.get(str(p.get("role")))
        if rolle is None:
            continue
        name = " ".join(t for t in (_text(p.get("firstName")), _text(p.get("lastName"))) if t)
        personen.append(
            {
                "rolle": rolle,
                "name": name,
                "strasse": _text(p.get("street")),
                "plz": _text(p.get("zipCode")),
                "ort": _text(p.get("city")),
            }
        )
    return sorted(personen, key=lambda p: list(ROLLEN.values()).index(p["rolle"]))


def _spielstaette(ort: Daten | None) -> Daten:
    ort = ort or {}
    anschrift = ort.get("address") or {}
    return {
        "name": _text(ort.get("name")),
        "strasse": _text(anschrift.get("street")),
        "plz": _text(anschrift.get("zipCode")),
        "ort": _text(anschrift.get("city")),
    }


def spiele_aus(funde: Funde) -> list[Daten]:
    """Die Spiele des Schiedsrichters, nach Anstoss geordnet."""
    ergebnis = []
    for kennung, termin in funde.termine.items():
        spiel = funde.spiele.get(kennung)
        if spiel is None:
            continue
        anstoss = _anstoss(spiel.get("kickoff") or termin.get("kickoff"))
        heim = funde.mannschaften.get(str(spiel.get("homeTeamId")))
        gast = funde.mannschaften.get(str(spiel.get("guestTeamId")))
        ergebnis.append(
            (
                anstoss,
                {
                    "kennung": kennung,
                    "datum": anstoss.date().isoformat(),
                    "uhrzeit": f"{anstoss.hour}:{anstoss.minute:02d}",
                    "heim": _text((heim or {}).get("name")),
                    "gast": _text((gast or {}).get("name")),
                    "spielklasse": spielklasse(_text(spiel.get("divisionName")), heim, gast),
                    "mannschaftsart": _text(((heim or {}).get("type") or {}).get("name")),
                    "spielstaette": _spielstaette(funde.orte.get(str(spiel.get("venueId")))),
                    "gespann": _gespann(termin),
                },
            )
        )
    ergebnis.sort(key=lambda paar: paar[0])
    return [spiel for _, spiel in ergebnis]


# ── Meldungen ─────────────────────────────────────────────────────────────


def grund(fehler: BaseException) -> str:
    """Der Satz, der beim gescheiterten Abruf in der Oberflaeche steht."""
    if "Timeout" in type(fehler).__name__:
        return "DFBnet hat nicht rechtzeitig geantwortet. Später noch einmal versuchen."
    text = str(fehler).strip() or type(fehler).__name__
    return text[:900]
