"""Der Trainer-Leser, der wirklich nach DFBnet geht - und dort nur liest.

**Mit einer Vereinskennung nachgesehen am 09.12.2026**, im Browser von Hand:

1. Nach der Anmeldung fuehrt das Menue "Spielberichte" zu einer Suche nach
   Zeitraum (`spielplus/mod_sbo`). Der Verein ist vorbelegt.
2. Die Trefferliste gruppiert nach Staffel ("Herren, 2.Kreisliga (B), ...")
   und verweist je Spiel auf die Spielbericht-App:
   `/sbo-mobile/v2/#/match-report/report/<kennung>?dmg_company=DFBNET`.
3. Die App tauscht beim Oeffnen diese Kennung gegen die des Berichts und
   landet auf `#/match-report/report-details/<bericht>/info`. Danach
   antworten mit dem Cookie der Sitzung `report/<bericht>/teams`,
   `report/<bericht>/info`, `team/<id>/line-up` und die Einsaetze.

**Direkt in die App gesprungen, ohne diesen Weg, antwortete DFBnet auf dem
Pi mit 401** - deshalb geht jeder Lauf ueber die Suche, wie ein Mensch.

Eingetragen wird nichts: gesucht, geoeffnet, gelesen. Kein Klick auf einen
Knopf ausser "Suchen".
"""

from __future__ import annotations

import datetime as dt
import logging
import re
import time
from collections.abc import Callable
from typing import Any

from . import aufstellung, auswahl, dienst, planer, trainer
from .dfbnet import ZEIT_MS, DfbnetLeser, _warten_auf
from .schiri import AnmeldungAbgelehnt
from .trainer_lauf import Melden

logger = logging.getLogger(__name__)

DFBNET = "https://www.dfbnet.org"
#: Das Menue "Spielberichte" eines Vereins - ohne Sitzungszeichen im Link.
ADRESSE_SUCHE = f"{DFBNET}/spielplus/mod_sbo/webflow.do?event=START&dmg_menu=102"
#: Ein Bericht unter seiner eigenen Kennung, so wie die App ihn zeigt.
ADRESSE_BERICHT = f"{DFBNET}/sbo-mobile/v2/#/match-report/report-details/{{kennung}}/info"

#: Wie weit "Spiele holen" sucht.
ZURUECK = dt.timedelta(days=7)
VORAUS = dt.timedelta(days=35)

ANMELDUNG_S = 60
ABGELEHNT_NACH_S = 12
BERICHT_MS = 30_000

_INFO = re.compile(r"/oauth/report/([^/?#]+)/info(?:\?|$)")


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
            # Nach der Anmeldung steht "Bitte waehlen Sie die Applikation" da,
            # das Menue ist zu. Belegt ist: bei falschem Passwort bleibt die Maske.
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

    def trefferliste(self, von: dt.date, bis: dt.date) -> list[dict[str, Any]]:
        """Die Suche unter "Spielberichte" im Zeitraum - jede Zeile roh.

        Auch die Gruppenzeilen ohne Verweis: an ihnen steht, ob ein Spiel der
        Herren oder der Ue35 ist.
        """
        seite = self._seite
        seite.goto(ADRESSE_SUCHE, wait_until="domcontentloaded")
        seite.get_by_role("button", name="Suchen").first.wait_for(state="visible")
        felder = seite.locator("input[id*='datepicker']").all()
        if len(felder) >= 2:
            felder[0].fill(dienst.als_dfbnet_datum(von))
            felder[1].fill(dienst.als_dfbnet_datum(bis))
            felder[1].press("Escape")
        seite.get_by_role("button", name="Suchen").first.click(timeout=ZEIT_MS)
        _warten_auf(
            seite,
            [
                "a[href*='/match-report/report/']",
                "text=Es sind keine Eintraege vorhanden",
                "text=Keine Ergebnisse",
            ],
            grenze_ms=30_000,
        )
        roh = seite.evaluate(
            """
            () => {
                const tabelle = document.querySelector("table.listtable");
                if (!tabelle) return [];
                return Array.from(tabelle.querySelectorAll("tr")).map((r) => ({
                    zellen: Array.from(r.querySelectorAll("td")).map(
                        (td) => (td.innerText || "").trim()),
                    href: (r.querySelector("a[href*='/match-report/report/']")
                        || {getAttribute: () => ""}).getAttribute("href") || "",
                    titel: Array.from(r.querySelectorAll("[title]")).map(
                        (e) => (e.getAttribute("title") || "").trim()),
                }));
            }
            """
        )
        zeilen = list(roh or [])
        logger.info(
            "Trefferliste %s bis %s: %d Spiele",
            von,
            bis,
            sum(1 for z in zeilen if z.get("href")),
        )
        return zeilen

    def bericht_oeffnen(self, adresse: str) -> tuple[str, Any]:
        """Den Bericht in der App oeffnen und warten, bis sie ihn kennt.

        Zurueck kommt die Kennung des Berichts und seine Kopfdaten - aus der
        Antwort, die die App selbst holt (`report/<bericht>/info`). Kam sie
        nicht mit 200, ("", None): der Aufrufer sagt, was das heisst.
        """
        seite = self._seite
        try:
            with seite.expect_response(
                lambda a: bool(_INFO.search(a.url)), timeout=BERICHT_MS
            ) as antwort:
                seite.goto(adresse, wait_until="domcontentloaded")
            info = antwort.value
        except Exception:
            logger.warning("Bericht %s: die App holte keine Kopfdaten", adresse[-60:])
            return "", None
        if info.status != 200:
            logger.warning("Bericht %s: Kopfdaten mit %s", adresse[-60:], info.status)
            return "", None
        treffer = _INFO.search(info.url)
        try:
            kopf = info.json()
        except Exception:
            kopf = None
        return (treffer.group(1) if treffer else ""), kopf

    def json(self, adresse: str, versuche: int = 3) -> Any:
        roh = self._holen(self._seite, adresse, versuche)
        return None if roh is None else aufstellung.json_lesen(roh)


class TrainerBrowser:
    def __init__(
        self, sichtbar: bool = False, heute: Callable[[], dt.date] = dt.date.today
    ) -> None:
        self._sitzung = _Vereinssitzung(sichtbar=sichtbar)
        self._heute = heute

    def anmelden(self, benutzer: str, passwort: str) -> None:
        self._sitzung.anmelden(benutzer, passwort)

    def schliessen(self) -> None:
        self._sitzung.schliessen()

    def _zeitraum(self) -> tuple[dt.date, dt.date]:
        heute = self._heute()
        return heute - ZURUECK, heute + VORAUS

    def spiele(
        self, mannschaft: str, melden: Melden, altersklasse: str = ""
    ) -> list[dict[str, Any]]:
        melden("Spielberichte durchsuchen", 40)
        zeilen = self._sitzung.trefferliste(*self._zeitraum())
        return trainer.spiele_aus_trefferliste(
            zeilen, mannschaft, auswahl.mannschaftsart_kandidaten(altersklasse)
        )

    def aufstellung(
        self, spiel: dict[str, Any], mannschaft: str, melden: Melden, gegner: bool = False
    ) -> trainer.Abholung:
        """Die eigene Aufstellung - oder, mit `gegner`, die der anderen."""
        sitzung = self._sitzung
        mannschaften, kopf = self._bericht(spiel, melden)
        gesucht = trainer.eigene_mannschaft(mannschaften, mannschaft)
        if gegner:
            gesucht = trainer.gegner_mannschaft(mannschaften, gesucht)
        eigene_id = str(gesucht.get("id") or "")

        melden("Aufstellung lesen", 40)
        bogen = sitzung.json(aufstellung.ADRESSE_AUFSTELLUNG.format(mannschaft=eigene_id))
        if not isinstance(bogen, dict):
            raise trainer.TrainerFehler(
                "DFBnet hat die Aufstellung des Gegners nicht geliefert."
                if gegner
                else "Die Aufstellung kam nicht. Ist sie in DFBnet schon angelegt?"
            )

        spieler = [*bogen.get("lineUpPlayers", []), *bogen.get("reservePlayers", [])]
        return trainer.Abholung(
            spiel={**spiel, **trainer.spiel_aus_api(kopf), "kennung": str(spiel["kennung"])},
            mannschaften=mannschaften,
            eigene_id=eigene_id,
            aufstellung=bogen,
            einsaetze=self._einsaetze(eigene_id, spieler, melden),
        )

    def kader(self, spiel: dict[str, Any], mannschaft: str, melden: Melden) -> dict[str, Any]:
        """Die Spielerliste der eigenen Mannschaft samt Einsaetzen, fuer den
        Kaderplaner. DFBnet zeigt sie an einem Spiel - welches, ist gleich."""
        mannschaften, kopf = self._bericht(spiel, melden)
        eigene = trainer.eigene_mannschaft(mannschaften, mannschaft)
        eigene_id = str(eigene.get("id") or "")

        melden("Spielerliste lesen", 40)
        liste = self._sitzung.json(aufstellung.ADRESSE_SPIELERLISTE.format(mannschaft=eigene_id))
        if not isinstance(liste, list) or not liste:
            raise trainer.TrainerFehler(
                f"DFBnet hat für „{mannschaft}“ keine Spielerliste geliefert. Darf diese "
                "Kennung die Aufstellung bearbeiten?"
            )
        wappen = aufstellung.vereinswappen_aus_url(str(eigene.get("clubLogoUrl") or ""))
        tag = trainer.spiel_aus_api(kopf).get("datum") or spiel.get("datum")
        return {
            "kennung": str(spiel["kennung"]),
            "datum": str(tag or ""),
            "wappen": f"id={wappen}" if wappen else "",
            **planer.kader_aus(liste, self._einsaetze(eigene_id, liste, melden)),
        }

    def _bericht(self, spiel: dict[str, Any], melden: Melden) -> tuple[list[dict[str, Any]], Any]:
        """Den Spielbericht oeffnen: seine Mannschaften und seine Kopfdaten."""
        sitzung = self._sitzung
        kennung = str(spiel.get("kennung") or "")

        # Erst die Suche, wie ein Mensch: ohne sie gab es 401. Mit Datum eng,
        # sonst der Zeitraum von "Spiele holen".
        melden("Spiel suchen", 20)
        try:
            tag = dt.date.fromisoformat(str(spiel.get("datum") or ""))
            von, bis = tag - dt.timedelta(days=1), tag + dt.timedelta(days=1)
        except ValueError:
            von, bis = self._zeitraum()
        verweis = trainer.verweis_zu(sitzung.trefferliste(von, bis), kennung)
        adresse = f"{DFBNET}{verweis}" if verweis else ADRESSE_BERICHT.format(kennung=kennung)

        melden("Spielbericht öffnen", 25)
        bericht, kopf = sitzung.bericht_oeffnen(adresse)
        if not bericht:
            raise trainer.TrainerFehler(
                "Der Spielbericht ging in DFBnet nicht auf. Stimmt der Link, und darf "
                "diese Kennung den Spielbericht öffnen?"
            )

        melden("Mannschaften lesen", 30)
        mannschaften = sitzung.json(aufstellung.ADRESSE_MANNSCHAFTEN.format(kennung=bericht))
        if not isinstance(mannschaften, list):
            raise trainer.TrainerFehler(
                "DFBnet hat zu diesem Spiel keine Mannschaften geliefert. Stimmt der Link, "
                "und darf diese Kennung den Spielbericht öffnen?"
            )
        return mannschaften, kopf

    def _einsaetze(
        self, eigene_id: str, spieler: list[dict[str, Any]], melden: Melden
    ) -> dict[str, dict[str, Any]]:
        einsaetze: dict[str, dict[str, Any]] = {}
        for i, s in enumerate(spieler):
            melden("Einsätze der Saison lesen", 45 + int(35 * i / max(1, len(spieler))))
            spieler_id = str(s.get("playerId") or "")
            if not spieler_id:
                continue
            roh = self._sitzung.json(
                aufstellung.ADRESSE_EINSAETZE.format(mannschaft=eigene_id, spieler=spieler_id),
                versuche=2,
            )
            # Fehlt einer, ist seine Historie unbekannt - nicht leer.
            if isinstance(roh, dict):
                einsaetze[spieler_id] = roh
        return einsaetze
