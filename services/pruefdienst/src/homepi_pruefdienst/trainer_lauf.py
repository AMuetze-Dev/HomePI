"""Ein Auftrag fuer die Spielrechtspruefung: holen, pruefen, einspielen.

Kein Entscheiden hier - das steht in `trainer` (und in den Regeldateien);
kein Browser - der steckt im Leser. Die Schleife ist so duenn, dass sie mit
einem falschen Gateway und einem falschen Leser vollstaendig pruefbar ist.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any, Protocol

from . import planer, schiri, trainer
from .gateway import GatewayFehler
from .regelwerk.mannschaftsnamen import club_name_and_suffix

logger = logging.getLogger(__name__)

Melden = Callable[[str, int], None]


class TrainerLeser(Protocol):
    def anmelden(self, benutzer: str, passwort: str) -> None: ...

    def spiele(
        self, mannschaft: str, melden: Melden, altersklasse: str = ""
    ) -> list[dict[str, Any]]: ...

    def aufstellung(
        self, spiel: dict[str, Any], mannschaft: str, melden: Melden, gegner: bool = False
    ) -> trainer.Abholung: ...

    def kader(self, spiel: dict[str, Any], mannschaft: str, melden: Melden) -> dict[str, Any]: ...

    def schliessen(self) -> None: ...


class TrainerDraht(Protocol):
    def fuer(self, konto: str) -> Any: ...

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None: ...


def _zusammenfassung(ergebnis: dict[str, Any]) -> str:
    spieler = len(ergebnis["spieler"])
    befunde = sum(1 for b in ergebnis["befunde"] if b["schwere"] != "hinweis")
    if not spieler:
        return "Keine Aufstellung gefunden"
    wort = "Befund" if befunde == 1 else "Befunde"
    return f"{spieler} Spieler geprüft, {befunde} {wort}"


def _zusammenfassung_gegner(ergebnis: dict[str, Any]) -> str:
    befunde = sum(1 for b in ergebnis["befunde"] if b["schwere"] != "hinweis")
    wort = "Befund" if befunde == 1 else "Befunde"
    return f"Gegner: {ergebnis['anzahl']} Spieler geprüft, {befunde} {wort}"


class TrainerLauf:
    """Eine Runde = hoechstens ein Auftrag."""

    def __init__(self, gateway: TrainerDraht, leser: Callable[[], TrainerLeser]) -> None:
        self._gateway = gateway
        self._leser = leser

    def runde(self, warten: int = 0) -> bool:
        """`True`, wenn ein Auftrag bearbeitet wurde.

        Fehler beim Abholen des Auftrags gehen nach oben - dann ist das
        Artefakt nicht da, und die Schleife soll warten. Alles danach endet
        als gescheiterter Auftrag mit Grund: niemand soll vor einem Balken
        sitzen, der nicht weitergeht.
        """
        auftrag = self._gateway.offener_auftrag(warten=warten)
        if not auftrag:
            return False
        auftrag_id = str(auftrag["id"])
        gateway = self._gateway.fuer(str(auftrag["konto"]))
        angaben = auftrag.get("angaben") or {}
        mannschaft = angaben.get("mannschaft") or {}
        name = str(mannschaft.get("name") or "")

        def melden(schritt: str, fortschritt: int) -> None:
            gateway.fortschritt(auftrag_id, schritt=schritt, fortschritt=fortschritt)

        try:
            if auftrag.get("art") == "simulation":
                # Ohne DFBnet: alles Noetige hat die Spielerliste schon gebracht.
                ergebnis = planer.simulieren(gateway.simulation_holen(auftrag_id))
                gateway.simulation_einspielen(auftrag_id, ergebnis)
                gateway.abschluss(auftrag_id, "fertig", "")
                return True
            melden("Bei DFBnet anmelden", 5)
            benutzer, passwort = gateway.zugang()
            leser = self._leser()
            try:
                leser.anmelden(benutzer, passwort)
                if auftrag.get("art") == "spiele":
                    melden("Spiele suchen", 20)
                    spiele = leser.spiele(
                        name, melden, altersklasse=str(mannschaft.get("altersklasse") or "")
                    )
                    melden("Spiele übernehmen", 90)
                    gateway.spiele_einspielen(auftrag_id, spiele)
                    wort = "Spiel" if len(spiele) == 1 else "Spiele"
                    meldung = f"{len(spiele)} {wort} geholt"
                elif auftrag.get("art") == "kader":
                    melden("Spielbericht öffnen", 15)
                    kader = leser.kader(angaben.get("spiel") or {}, name, melden)
                    melden("Spielerliste übernehmen", 95)
                    gateway.kader_einspielen(auftrag_id, kader)
                    meldung = f"{len(kader['spieler'])} Spieler geholt"
                elif auftrag.get("art") == "gegner":
                    melden("Spielbericht öffnen", 15)
                    abholung = leser.aufstellung(
                        angaben.get("spiel") or {}, name, melden, gegner=True
                    )
                    melden("Regeln anwenden", 85)
                    ergebnis = trainer.pruefen_gegner(abholung, mannschaft)
                    melden("Ergebnis übernehmen", 95)
                    gateway.gegner_einspielen(auftrag_id, ergebnis)
                    meldung = _zusammenfassung_gegner(ergebnis)
                else:
                    melden("Spielbericht öffnen", 15)
                    abholung = leser.aufstellung(angaben.get("spiel") or {}, name, melden)
                    melden("Regeln anwenden", 85)
                    ergebnis = trainer.pruefen(abholung, mannschaft)
                    melden("Ergebnis übernehmen", 95)
                    gateway.ergebnis_einspielen(auftrag_id, ergebnis)
                    meldung = _zusammenfassung(ergebnis)
            finally:
                leser.schliessen()
        except Exception as fehler:
            logger.warning("Spielrechtsauftrag %s gescheitert", auftrag_id, exc_info=True)
            try:
                gateway.abschluss(auftrag_id, "gescheitert", schiri.grund(fehler))
            except GatewayFehler:
                # Eine Simulation, die der Trainer schon verworfen hat, gibt es
                # nicht mehr. Alles andere soll auffallen.
                if auftrag.get("art") != "simulation":
                    raise
            return True

        gateway.abschluss(auftrag_id, "fertig", meldung)
        logger.info("Spielrechtsauftrag %s: %s", auftrag_id, meldung)
        return True


# ── Beispieldaten ─────────────────────────────────────────────────────────
#
# In der Form, die DFBnet liefert (`line-up`, `appearance-statistic`), damit
# der ganze Weg durch Aufstellung, Uebersetzer und Regeldateien laeuft. So
# laesst sich die Pruefung ohne Vereinskennung zeigen - und die Beispiele
# treffen genau die Faelle, fuer die sie gebaut ist.

BEISPIEL = "BEISPIEL"
_GEGNER = "FC Beispielstadt"
_SPIELTAG = 14
_SPIELTAGE = 26
_SPIELTAG_DER_ERSTEN = 8


def _hoehere_beispiel(eigene: str) -> str:
    """Die naechsthoehere Mannschaft desselben Vereins, aus dem Namen."""
    verein, nummer = club_name_and_suffix(eigene)
    if not nummer or nummer <= 2:
        return verein
    return f"{verein} {nummer - 1}"


def _person(
    nummer: int,
    vor: str,
    nach: str,
    geboren: dt.date,
    **mehr: Any,
) -> dict[str, Any]:
    return {
        "playerId": f"P{nummer:02d}",
        "firstName": vor,
        "lastName": nach,
        "playerIdCardNumber": f"0{nummer:02d}123456",
        "dateOfBirth": geboren.isoformat(),
        "jerseyNumber": str(nummer),
        "goalkeeper": nummer == 1,
        "captain": nummer == 4,
        "playerPhoto": {"timestamp": "2024-08-01T10:00:00Z"},
        "eligibleForTeam": True,
        "eligibleForClub": True,
        "noChampionshipEligibility": False,
        "championshipEligibilityFrom": None,
        "beginDateForCompetitiveMatches": "2020-07-01",
        "guestEligibility": False,
        "secondEligibility": False,
        "suspensionLineUpError": "",
        **mehr,
    }


def _einsatz(tag: dt.date, fuer: str, gegen: str, spieltag: int) -> dict[str, Any]:
    return {
        "matchId": f"E-{fuer}-{tag.isoformat()}",
        "kickoff": f"{tag.isoformat()}T15:00:00+01:00",
        "homeTeamName": fuer,
        "awayTeamName": gegen,
        "homeTeamId": f"ID-{fuer}",
        "awayTeamId": f"ID-{gegen}",
        "teamId": f"ID-{fuer}",
        "divisionName": "Beispielliga",
        "competitionTypeName": "Meisterschaft",
        "playedMinutesNormalized": 90,
        "matchDay": spieltag,
    }


def beispiel_spiele(heute: dt.date, eigene: str) -> list[dict[str, Any]]:
    """Drei Spiele: das naechste uebermorgen, eins eine Woche spaeter, eins vorbei.

    Uebermorgen, damit das Spiel der Ersten von gestern in die Wartefrist
    faellt - so pruefen Trainer wirklich, kurz vor dem Spiel.
    """
    # Die Erste spielt einen Tag frueher und ist noch nicht so weit in der
    # Saison - sonst gaebe es im Kaderplaner nichts zu sehen.
    erste = club_name_and_suffix(eigene)[1] is None
    naechstes = heute + dt.timedelta(days=1 if erste else 2)
    runde = _SPIELTAG_DER_ERSTEN if erste else _SPIELTAG
    return [
        {
            "kennung": f"{BEISPIEL}{i:010d}",
            "heim": heim,
            "gast": gast,
            "datum": tag.isoformat(),
            "uhrzeit": "14:00",
            "spieltag": spieltag,
            "spielklasse": "Kreisoberliga",
            "wettbewerb": "Meisterschaft",
        }
        for i, (tag, heim, gast, spieltag) in enumerate(
            [
                (naechstes, eigene, _GEGNER, runde),
                (naechstes + dt.timedelta(days=7), "SG Musterdorf", eigene, runde + 1),
                (naechstes - dt.timedelta(days=7), "TSV Probe", eigene, runde - 1),
            ],
            start=1,
        )
    ]


def beispiel_abholung(spiel: dict[str, Any], eigene: str, heute: dt.date) -> trainer.Abholung:
    """Eine Aufstellung mit je einem Fall jeder Art.

    Neumann: Pflichtspielrecht erst nach dem Spieltag (Vereinswechsel).
    Krueger: drei Tage vorher oben gespielt - Wartefrist.
    Schulz: ebenso, aber U23 - die Ausnahme greift.
    Becker, Hoffmann, Richter: Stammspieler oben - einer zu viel.
    Wolf (Bank): kein Spielrecht fuer diese Mannschaft.
    Lang (Bank): kein Spielerfoto.
    """
    datum = dt.date.fromisoformat(str(spiel.get("datum") or "")) if spiel.get("datum") else None
    tag = datum or heute + dt.timedelta(days=5)
    oben = _hoehere_beispiel(eigene)
    saison = dt.date(tag.year if tag.month >= 7 else tag.year - 1, 7, 1)

    def jahre(alter: int) -> dt.date:
        return dt.date(saison.year - alter, 3, 15)

    stamm = [_einsatz(tag - dt.timedelta(days=7 * k), oben, "Gegner", 8 - k) for k in range(2, 8)]
    einsaetze = {
        "P05": {"appearances": [_einsatz(tag - dt.timedelta(days=3), oben, "Gegner", 7)]},
        "P06": {"appearances": [_einsatz(tag - dt.timedelta(days=3), oben, "Gegner", 7)]},
        "P07": {"appearances": stamm},
        "P08": {"appearances": stamm},
        "P15": {"appearances": stamm},
    }
    elf = [
        _person(1, "Tom", "Keller", jahre(29)),
        _person(
            2,
            "Lukas",
            "Neumann",
            jahre(24),
            beginDateForCompetitiveMatches=(tag + dt.timedelta(days=10)).isoformat(),
        ),
        _person(3, "Max", "Brandt", jahre(31)),
        _person(4, "Jan", "Vogel", jahre(27)),
        _person(5, "Jonas", "Krüger", jahre(27)),
        _person(6, "Ben", "Schulz", jahre(20)),
        _person(7, "Felix", "Becker", jahre(25)),
        _person(8, "Paul", "Hoffmann", jahre(26)),
        _person(9, "Leon", "Zimmermann", jahre(22)),
        _person(10, "Noah", "Schröder", jahre(30)),
        _person(11, "Tim", "Hartmann", jahre(28)),
    ]
    bank = [
        _person(12, "Erik", "Wolf", jahre(23), eligibleForTeam=False),
        _person(13, "Moritz", "Lang", jahre(33), playerPhoto=None),
        _person(14, "David", "Koch", jahre(21)),
        _person(15, "Simon", "Richter", jahre(26)),
    ]
    heim, gast = str(spiel.get("heim") or eigene), str(spiel.get("gast") or _GEGNER)
    return trainer.Abholung(
        spiel={
            "kennung": str(spiel.get("kennung") or f"{BEISPIEL}0000000099"),
            "heim": heim,
            "gast": gast,
            "datum": tag.isoformat(),
            "uhrzeit": str(spiel.get("uhrzeit") or "14:00"),
            "spieltag": int(spiel.get("spieltag") or _SPIELTAG),
            "spielklasse": str(spiel.get("spielklasse") or "Kreisoberliga"),
            "wettbewerb": str(spiel.get("wettbewerb") or "Meisterschaft"),
        },
        mannschaften=[
            {"id": "T-EIGEN", "teamName": eigene},
            {"id": "T-GEGNER", "teamName": gast if heim == eigene else heim},
        ],
        eigene_id="T-EIGEN",
        aufstellung={
            # Vor der Freigabe, wie meistens beim Pruefen.
            "confirmed": False,
            "lineUpPlayers": elf,
            "reservePlayers": bank,
            "teamOfficials": [{"firstName": "Erika", "lastName": "Trainer", "types": []}],
            "authorizedToViewPlayerPhotos": True,
        },
        einsaetze=einsaetze,
    )


def beispiel_gegner(spiel: dict[str, Any], eigene: str, heute: dt.date) -> trainer.Abholung:
    """Dieselben Faelle beim Gegner, nach dem Spiel: freigegeben, mit Minuten.
    Von der Bank kam nur Richter."""
    gegner = str(spiel.get("gast") if spiel.get("heim") == eigene else spiel.get("heim"))
    abholung = beispiel_abholung(spiel, gegner, heute)
    abholung.aufstellung["confirmed"] = True
    for wo in ("lineUpPlayers", "reservePlayers"):
        for s in abholung.aufstellung[wo]:
            spieler = s["playerId"]
            minuten = 90 if wo == "lineUpPlayers" else 20 if spieler == "P15" else 0
            alt = abholung.einsaetze.get(spieler, {}).get("appearances", [])
            hier = {
                "kickoff": f"{abholung.spiel['datum']}T14:00:00+01:00",
                "homeTeamName": abholung.spiel["heim"],
                "awayTeamName": abholung.spiel["gast"],
                "competitionTypeName": "Meisterschaft",
                "playedMinutesNormalized": minuten,
            }
            abholung.einsaetze[spieler] = {"appearances": [*alt, hier]}
    return abholung


def beispiel_kader(spiel: dict[str, Any], eigene: str, heute: dt.date) -> dict[str, Any]:
    """Derselbe Kader fuer jede Mannschaft des Vereins - wie in DFBnet, wo die
    Spielberechtigungsliste die der ganzen Altersklasse ist."""
    verein, _ = club_name_and_suffix(eigene)
    # Die Einsaetze liegen vor dem Spieltag - hier also vor heute.
    abholung = beispiel_abholung({"datum": heute.isoformat()}, f"{verein} II", heute)
    liste = [
        *abholung.aufstellung["lineUpPlayers"],
        *abholung.aufstellung["reservePlayers"],
    ]
    einsaetze = {
        s["playerId"]: abholung.einsaetze.get(s["playerId"], {"appearances": []}) for s in liste
    }
    return {
        "kennung": str(spiel.get("kennung") or ""),
        "datum": str(spiel.get("datum") or heute.isoformat()),
        "wappen": "",
        **planer.kader_aus(liste, einsaetze),
    }


class BeispielTrainerLeser:
    """Erfundene Spiele und eine Aufstellung - es wird nichts von DFBnet geholt."""

    def __init__(self, heute: Callable[[], dt.date] = dt.date.today) -> None:
        self._heute = heute

    def anmelden(self, benutzer: str, passwort: str) -> None:
        logger.info("Spielrecht-Beispieldaten fuer %s - es wird nichts von DFBnet geholt", benutzer)

    def spiele(
        self, mannschaft: str, melden: Melden, altersklasse: str = ""
    ) -> list[dict[str, Any]]:
        melden("Spielplan lesen", 50)
        return beispiel_spiele(self._heute(), mannschaft)

    def aufstellung(
        self, spiel: dict[str, Any], mannschaft: str, melden: Melden, gegner: bool = False
    ) -> trainer.Abholung:
        melden("Aufstellung lesen", 40)
        melden("Einsätze der Saison lesen", 60)
        if not spiel.get("datum"):
            # Von Hand hinzugefuegt: ein Spiel aus dem Beispielplan nehmen,
            # damit die Fristen ein Datum haben.
            vorlage = beispiel_spiele(self._heute(), mannschaft)[0]
            spiel = {**vorlage, "kennung": spiel.get("kennung") or vorlage["kennung"]}
        holen = beispiel_gegner if gegner else beispiel_abholung
        return holen(spiel, mannschaft, self._heute())

    def kader(self, spiel: dict[str, Any], mannschaft: str, melden: Melden) -> dict[str, Any]:
        melden("Spielerliste lesen", 40)
        return beispiel_kader(spiel, mannschaft, self._heute())

    def schliessen(self) -> None:
        pass
