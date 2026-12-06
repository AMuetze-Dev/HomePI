"""Ein Abruf fuer die Schiri-Quittung: Auftrag holen, lesen, einspielen.

Kein Entscheiden hier, das steht in `schiri`; kein Browser, der steckt im
Leser. Die Schleife ist so duenn, dass sie mit einem falschen Gateway und
einem falschen Leser vollstaendig pruefbar ist.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol

from . import schiri

logger = logging.getLogger(__name__)


class SchiriLeser(Protocol):
    def anmelden(self, benutzer: str, passwort: str) -> None: ...

    def eigene_spiele(self, melden: Callable[[str, int], None]) -> schiri.Funde: ...

    def schliessen(self) -> None: ...


class SchiriDraht(Protocol):
    def fuer(self, konto: str) -> Any: ...

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None: ...


class SchiriLauf:
    """Eine Runde = hoechstens ein Auftrag."""

    def __init__(self, gateway: SchiriDraht, leser: Callable[[], SchiriLeser]) -> None:
        self._gateway = gateway
        self._leser = leser

    def runde(self, warten: int = 0) -> bool:
        """`True`, wenn ein Auftrag bearbeitet wurde.

        Fehler beim Abholen des Auftrags gehen nach oben -- dann ist das
        Artefakt nicht da, und die Schleife soll warten. Alles danach endet
        als gescheiterter Auftrag mit Grund, damit niemand vor einem Balken
        sitzt, der nicht weitergeht.
        """
        auftrag = self._gateway.offener_auftrag(warten=warten)
        if not auftrag:
            return False
        auftrag_id = str(auftrag["id"])
        gateway = self._gateway.fuer(str(auftrag["konto"]))

        def melden(schritt: str, fortschritt: int) -> None:
            gateway.fortschritt(auftrag_id, schritt=schritt, fortschritt=fortschritt)

        try:
            melden("Bei DFBnet anmelden", 5)
            benutzer, passwort = gateway.zugang()
            leser = self._leser()
            try:
                leser.anmelden(benutzer, passwort)
                melden("Eigene Daten öffnen", 15)
                funde = leser.eigene_spiele(melden)
            finally:
                leser.schliessen()
            spiele = schiri.spiele_aus(funde)
            melden("Spiele übernehmen", 90)
            gateway.spiele_einspielen(auftrag_id, spiele)
        except Exception as fehler:
            logger.warning("Schiri-Abruf %s gescheitert", auftrag_id, exc_info=True)
            gateway.abschluss(auftrag_id, "gescheitert", schiri.grund(fehler))
            return True

        wort = "Spiel" if len(spiele) == 1 else "Spiele"
        gateway.abschluss(auftrag_id, "fertig", f"{len(spiele)} {wort} geholt")
        logger.info("Schiri-Abruf %s: %d %s", auftrag_id, len(spiele), wort)
        return True


# ── Beispieldaten ─────────────────────────────────────────────────────────

_API = "https://api.dfbnet.org/api/referee"


def _person(rolle: str, vor: str, nach: str, strasse: str, plz: str, ort: str) -> dict[str, Any]:
    return {
        "id": f"P-{nach}",
        "firstName": vor,
        "lastName": nach,
        "street": strasse,
        "zipCode": plz,
        "city": ort,
        "role": rolle,
    }


def _mannschaft(kennung: str, name: str, art: str, stufe: str, ebene: str) -> dict[str, Any]:
    return {
        "id": kennung,
        "name": name,
        "type": {"name": art},
        "level": {"name": stufe, "areaType": ebene},
    }


class BeispielSchiriLeser:
    """Erfundene Ansetzungen, in der Form, die DFBnet liefert.

    Fuer die lokale Umgebung: wer ohne DFBnet-Zugang durchklicken will,
    bekommt drei Spiele -- eines in der Stadtoberliga, eines in der
    Landesklasse (Kilometer) und eines ohne Assistenten.
    """

    def anmelden(self, benutzer: str, passwort: str) -> None:
        logger.info("Schiri-Beispieldaten fuer %s -- es wird nichts von DFBnet geholt", benutzer)

    def eigene_spiele(self, melden: Callable[[str, int], None]) -> schiri.Funde:
        melden("Gespann und Spielorte lesen", 35)
        sr = _person("REFEREE", "Max", "Muster", "Musterweg 1", "01067", "Dresden")
        sra1 = _person("ASSISTANT_1", "Paul", "Probe", "Am Hang 3", "01309", "Dresden")
        sra2 = _person("ASSISTANT_2", "Erika", "Beispiel", "Lindenallee 7", "01445", "Radebeul")
        termine = [
            {"id": "BSP-1", "referees": [sr, sra1, sra2]},
            {
                "id": "BSP-2",
                "referees": [{**sr, "role": "ASSISTANT_1"}, {**sra1, "role": "REFEREE"}],
            },
            {"id": "BSP-3", "referees": [sr]},
        ]
        spiele = [
            {
                "id": "BSP-1",
                "kickoff": "2026-12-06T11:00:00+01:00",
                "homeTeamId": "T1",
                "guestTeamId": "T2",
                "venueId": "V1",
                "divisionName": "Sparkassenoberliga",
            },
            {
                "id": "BSP-2",
                "kickoff": "2026-12-13T14:00:00+01:00",
                "homeTeamId": "T3",
                "guestTeamId": "T4",
                "venueId": "V2",
                "divisionName": "Landesklasse Mitte",
            },
            {
                "id": "BSP-3",
                "kickoff": "2026-11-29T10:30:00+01:00",
                "homeTeamId": "T5",
                "guestTeamId": "T6",
                "venueId": "V1",
                "divisionName": "FS/DJ/K-FS/DD/1",
            },
        ]
        orte = [
            {
                "id": "V1",
                "name": "Sportplatz Beispielstraße",
                "address": {"street": "Beispielstraße 2", "zipCode": "01277", "city": "Dresden"},
            },
            {
                "id": "V2",
                "name": "Stadion am See",
                "address": {"street": "Seestraße 10", "zipCode": "01662", "city": "Meißen"},
            },
        ]
        mannschaften = [
            _mannschaft("T1", "SV Beispiel", "Herren", "Kreisoberliga", "COUNTRY"),
            _mannschaft("T2", "FC Muster 2", "Herren", "Kreisoberliga", "COUNTRY"),
            _mannschaft("T3", "TSV Seeblick", "Herren", "Landesklasse", "STATE"),
            _mannschaft("T4", "SG Probe", "Herren", "Landesklasse", "STATE"),
            _mannschaft("T5", "SV Beispiel", "D-Junioren", "Kreisoberliga", "COUNTRY"),
            _mannschaft("T6", "FC Muster", "D-Junioren", "Kreisoberliga", "COUNTRY"),
        ]
        funde = schiri.Funde()
        funde.nehmen(f"{_API}/appointment/with-action-state", termine)
        funde.nehmen(f"{_API}/match", spiele)
        funde.nehmen(f"{_API}/venue/query", orte)
        funde.nehmen(f"{_API}/club-team/query", mannschaften)
        return funde

    def schliessen(self) -> None:
        pass
