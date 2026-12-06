"""Der Schiri-Leser, der wirklich nach DFBnet geht -- und dort nur liest.

Weg wie von Hand: anmelden, "Schiriansetzung", "Eigene Daten". Die Seite
"Meine Spiele" (sria.dfbnet.org) laedt Ansetzungen, Spiele, Spielorte und
Mannschaften als JSON von api.dfbnet.org; der Leser hoert nur mit und klickt
keinen der Dialoge auf. "Spiele bestätigen" und "Spesen erfassen" fasst er
nicht an.

Einmal geklickt wird doch: der Filter von "Zukünftige Spiele" auf "Aktuelle
Saison". Die Quittung wird am Spieltag oder danach geschrieben, und dann
steht das Spiel nicht mehr unter den kuenftigen. Geht das schief, bleibt es
bei den kuenftigen Spielen -- mit einer Zeile im Protokoll.

Form der Antworten am 06.12.2026 mit einem echten Konto nachgesehen (nur
gelesen, nichts eingetragen). Der erste Lauf im Container ist der Beweis.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from .dfbnet import DfbnetLeser
from .schiri import AnmeldungAbgelehnt, Funde

logger = logging.getLogger(__name__)

#: Wie lange auf die Startseite nach der Anmeldung gewartet wird.
ANMELDUNG_S = 60
#: Steht nach so vielen Sekunden noch die Passwortmaske da, war es falsch.
ABGELEHNT_NACH_S = 12
#: Wie lange auf die Daten von "Meine Spiele" gewartet wird.
DATEN_S = 45


class SchiriBrowser(DfbnetLeser):
    def __init__(self, sichtbar: bool = False) -> None:
        super().__init__(sichtbar=sichtbar)
        self._antworten: list[Any] = []

    def anmelden(self, benutzer: str, passwort: str) -> None:
        self._einloggen(benutzer, passwort)
        seite = self._seite
        beginn = time.monotonic()
        while time.monotonic() - beginn < ANMELDUNG_S:
            if seite.get_by_role("link", name="Schiriansetzung").first.is_visible():
                logger.info("Bei DFBnet angemeldet (Schiri)")
                return
            if (
                time.monotonic() - beginn > ABGELEHNT_NACH_S
                and seite.get_by_role("textbox", name="Passwort").first.is_visible()
            ):
                raise AnmeldungAbgelehnt(
                    "DFBnet hat die Anmeldung nicht angenommen. "
                    "Benutzerkennung und Passwort prüfen."
                )
            seite.wait_for_timeout(500)
        raise AnmeldungAbgelehnt(
            "Nach der Anmeldung fehlt „Schiriansetzung“. Hat dieses Konto die Schiri-Ansetzung?"
        )

    def _mithoeren(self, antwort: Any) -> None:
        # Nur merken: im Ereignis selbst darf nichts Blockierendes passieren.
        if "api.dfbnet.org/api/referee/" in antwort.url and antwort.request.method != "OPTIONS":
            self._antworten.append(antwort)

    def _einsammeln(self, funde: Funde) -> None:
        while self._antworten:
            antwort = self._antworten.pop(0)
            try:
                if antwort.ok:
                    funde.nehmen(antwort.url, antwort.json())
            except Exception:
                logger.debug("Antwort ohne JSON: %s", antwort.url.split("?")[0])

    def _warten_auf_daten(self, seite: Any, funde: Funde, sekunden: float, termine_ab: int) -> bool:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self._einsammeln(funde)
            if funde.termin_antworten > termine_ab and not funde.fehlt():
                return True
            seite.wait_for_timeout(250)
        self._einsammeln(funde)
        return funde.termin_antworten > termine_ab and not funde.fehlt()

    def eigene_spiele(self, melden: Callable[[str, int], None]) -> Funde:
        seite = self._seite
        kontext = seite.context
        kontext.on("response", self._mithoeren)
        funde = Funde()

        seite.get_by_role("link", name="Schiriansetzung").first.click()
        eigene = seite.get_by_role("link", name="Eigene Daten").first
        eigene.wait_for(state="visible")
        try:
            with kontext.expect_page(timeout=20_000) as neu:
                eigene.click()
            sria = neu.value
        except Exception:
            # Kein neues Fenster: dann oeffnet es im selben.
            sria = seite
        sria.set_default_timeout(30_000)

        melden("Gespann und Spielorte lesen", 35)
        if not self._warten_auf_daten(sria, funde, DATEN_S, 0):
            if not funde.termine_gesehen:
                raise RuntimeError(
                    "„Meine Spiele“ kam nicht. DFBnet ist vielleicht gerade zäh -"
                    " später noch einmal holen."
                )
            logger.warning("Nicht zu jedem Spiel kamen Ort und Mannschaften")

        melden("Gespann und Spielorte lesen", 60)
        vorher = funde.termin_antworten
        try:
            sria.get_by_text("Zukünftige Spiele", exact=True).first.click(timeout=8000)
            sria.get_by_text("Aktuelle Saison", exact=True).first.click(timeout=8000)
            if not self._warten_auf_daten(sria, funde, DATEN_S, vorher):
                logger.warning("Nach dem Wechsel auf die ganze Saison kam nicht alles")
        except Exception:
            logger.warning(
                "Filter „Aktuelle Saison“ nicht gesetzt - es bleibt bei den künftigen Spielen",
                exc_info=True,
            )
        return funde
