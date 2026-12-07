"""Der Trainer-Leser, der wirklich nach DFBnet geht - und dort nur liest.

**Noch nicht mit einer echten Vereinskennung nachgesehen** (Stand
07.12.2026, es gab keine). Vorbereitet nach dem, was fuer den StaffelPilot
belegt ist: die Spielbericht-App (`sbo-mobile/v2`) beantwortet mit der
Sitzung der Seite die Schnittstellen `report/{kennung}/teams`,
`team/{id}/line-up` und `.../appearance-statistic`. Genau diese Antworten
laufen hier durch denselben Uebersetzer wie dort.

Offen, bis eine Vereinskennung da ist:

* ob die App fuer eine Vereinskennung direkt unter der Spieladresse aufgeht
  (fuer den Staffelleiter tut sie es, siehe `FREIGABE_ADRESSE`);
* woher die Kopfdaten des Spiels kommen (Datum, Spieltag). Versucht wird
  `report/{kennung}`; kommt dort nichts, gelten die Angaben aus der Spielliste;
* wo die Spielliste einer Mannschaft steht. Bis dahin fuegt der Trainer sein
  Spiel ueber den Link aus der App hinzu.

Eingetragen wird nichts. Es gibt hier keinen einzigen Klick auf einen Knopf.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from . import aufstellung, trainer
from .dfbnet import DfbnetLeser
from .schiri import AnmeldungAbgelehnt
from .trainer_lauf import Melden

logger = logging.getLogger(__name__)

#: Die Spielbericht-App mit einem Spiel - derselbe Weg wie bei der Freigabe.
ADRESSE_SPIEL = "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/{kennung}"
#: Kopfdaten des Spiels. Vermutet, nicht belegt - siehe oben.
ADRESSE_KOPF = "https://www.dfbnet.org/sbo-mobile/v2/oauth/report/{kennung}"

ANMELDUNG_S = 60
ABGELEHNT_NACH_S = 12


class _Vereinssitzung(DfbnetLeser):
    """Der Browser mit einer Vereinskennung angemeldet.

    Ein eigener Name, weil `DfbnetLeser.spiele` etwas anderes meint (die
    Trefferliste einer Staffel) als der Trainer (die Spiele seiner Mannschaft).
    """

    def anmelden(self, benutzer: str, passwort: str) -> None:
        self._einloggen(benutzer, passwort)
        seite = self._seite
        beginn = time.monotonic()
        while time.monotonic() - beginn < ANMELDUNG_S:
            # Welcher Verweis nach der Anmeldung fuer einen Verein dasteht, ist
            # nicht belegt. Belegt ist: bei falschem Passwort bleibt die Maske.
            if not seite.get_by_role("textbox", name="Passwort").first.is_visible():
                seite.wait_for_timeout(1500)
                if not seite.get_by_role("textbox", name="Passwort").first.is_visible():
                    logger.info("Bei DFBnet angemeldet (Verein)")
                    return
            if time.monotonic() - beginn > ABGELEHNT_NACH_S:
                raise AnmeldungAbgelehnt(
                    "DFBnet hat die Anmeldung nicht angenommen. "
                    "Benutzerkennung und Passwort prüfen."
                )
            seite.wait_for_timeout(500)
        raise AnmeldungAbgelehnt("DFBnet hat nach der Anmeldung nicht geantwortet.")

    def json(self, adresse: str, versuche: int = 3) -> Any:
        roh = self._holen(self._seite, adresse, versuche)
        return None if roh is None else aufstellung.json_lesen(roh)

    def oeffnen(self, adresse: str) -> None:
        self._seite.goto(adresse, wait_until="domcontentloaded")
        self._seite.wait_for_timeout(2500)


class TrainerBrowser:
    def __init__(self, sichtbar: bool = False) -> None:
        self._sitzung = _Vereinssitzung(sichtbar=sichtbar)

    def anmelden(self, benutzer: str, passwort: str) -> None:
        self._sitzung.anmelden(benutzer, passwort)

    def schliessen(self) -> None:
        self._sitzung.schliessen()

    def spiele(self, mannschaft: str, melden: Melden) -> list[dict[str, Any]]:
        raise trainer.TrainerFehler(
            "Die Spielliste aus DFBnet ist für Vereinskennungen noch nicht eingerichtet. "
            "Bitte das Spiel über seinen Link aus der Spielbericht-App hinzufügen."
        )

    def aufstellung(
        self, spiel: dict[str, Any], mannschaft: str, melden: Melden
    ) -> trainer.Abholung:
        sitzung = self._sitzung
        kennung = str(spiel.get("kennung") or "")
        sitzung.oeffnen(ADRESSE_SPIEL.format(kennung=kennung))

        melden("Mannschaften lesen", 25)
        mannschaften = sitzung.json(aufstellung.ADRESSE_MANNSCHAFTEN.format(kennung=kennung))
        if not isinstance(mannschaften, list):
            raise trainer.TrainerFehler(
                "DFBnet hat zu diesem Spiel keine Mannschaften geliefert. Stimmt der Link, "
                "und darf diese Kennung den Spielbericht öffnen?"
            )
        eigene = trainer.eigene_mannschaft(mannschaften, mannschaft)
        eigene_id = str(eigene.get("id") or "")

        melden("Aufstellung lesen", 40)
        bogen = sitzung.json(aufstellung.ADRESSE_AUFSTELLUNG.format(mannschaft=eigene_id))
        if not isinstance(bogen, dict):
            raise trainer.TrainerFehler(
                "Die Aufstellung kam nicht. Ist sie in DFBnet schon angelegt?"
            )

        spieler = [*bogen.get("lineUpPlayers", []), *bogen.get("reservePlayers", [])]
        einsaetze: dict[str, dict[str, Any]] = {}
        for i, s in enumerate(spieler):
            melden("Einsätze der Saison lesen", 45 + int(35 * i / max(1, len(spieler))))
            spieler_id = str(s.get("playerId") or "")
            if not spieler_id:
                continue
            roh = sitzung.json(
                aufstellung.ADRESSE_EINSAETZE.format(mannschaft=eigene_id, spieler=spieler_id),
                versuche=2,
            )
            # Fehlt einer, ist seine Historie unbekannt - nicht leer.
            if isinstance(roh, dict):
                einsaetze[spieler_id] = roh

        kopf = sitzung.json(ADRESSE_KOPF.format(kennung=kennung), versuche=1)
        return trainer.Abholung(
            spiel={**spiel, **trainer.spiel_aus_api(kopf), "kennung": kennung},
            mannschaften=mannschaften,
            eigene_id=eigene_id,
            aufstellung=bogen,
            einsaetze=einsaetze,
        )
