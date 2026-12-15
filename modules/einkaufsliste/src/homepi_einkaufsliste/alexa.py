"""Gleicht die Liste mit der Alexa-Einkaufsliste ab - alle fuenf Minuten und
auf Knopfdruck.

Was dabei folgt, entscheidet ``dienst.gleiche_ab``; hier wird es ausgefuehrt:
lesen, vergleichen, nach Alexa senden, speichern. Was Alexa nicht annimmt, gilt
als nicht gesendet und kommt beim naechsten Mal wieder dran.

Ins Log kommen Anzahlen, keine Artikel.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta

import httpx
from homepi_core import Aufgabe, Einstellwert, Fremddienst, ServiceContext
from homepi_core.fremddienste.dienst import PruefungGescheitert
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst, speicher
from .homeassistant import ZEITLIMIT, HaFehler, HomeAssistant
from .schemas import EintragAnlegen

log = logging.getLogger(__name__)

TAKT = timedelta(minutes=5)


def neuer_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=ZEITLIMIT)


async def gleiche_ab(
    sitzung: AsyncSession, *, uhr: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> None:
    """Ein Abgleich. Wie er ausging, steht danach in der Datenbank."""
    try:
        zugang = await speicher.alexa_zugang(sitzung)
        if zugang is None:
            raise dienst.AlexaNichtEingerichtet("Die Alexa-Anbindung ist nicht eingerichtet.")
        async with neuer_client() as client:
            ha = HomeAssistant(zugang, client)
            artikel = await ha.artikel()
            fehler = await _uebernimm(sitzung, ha, artikel, uhr())
    except (HaFehler, dienst.AlexaUnvollstaendig) as gescheitert:
        fehler = str(gescheitert)
    await _vermerke(sitzung, fehler, uhr())


async def _uebernimm(
    sitzung: AsyncSession, ha: HomeAssistant, artikel: list[dienst.AlexaArtikel], jetzt: datetime
) -> str | None:
    # Knopf und Zeitplaner zugleich: der zweite wartet und sieht dann, was der
    # erste eingetragen hat. Sonst stuende alles doppelt da.
    await speicher.alexa_sperren(sitzung)
    eintraege = {str(e.id): e for e in await speicher.eintraege(sitzung)}
    ergebnis = dienst.gleiche_ab(
        artikel,
        [dienst.Zeile(nr, e.text, e.erledigt) for nr, e in eintraege.items()],
        await speicher.alexa_verknuepfungen(sitzung),
        jetzt,
    )

    gesendet: dict[str, bool] = {}
    for uid, offen in ergebnis.senden.items():
        try:
            await ha.setze(uid, offen=offen)
        except HaFehler as fehler:
            log.warning("Einkaufsliste: ein Artikel liess sich in Alexa nicht ändern: %s", fehler)
        else:
            gesendet[uid] = offen

    await speicher.alexa_vergessen(sitzung, ergebnis.vergessen)
    for nummern, erledigt in ((ergebnis.abhaken, True), (ergebnis.oeffnen, False)):
        for nr in nummern:
            await speicher.setze(
                sitzung, eintraege[nr], {"erledigt": erledigt, "erledigt_stand": jetzt}
            )
    verknuepft = list(ergebnis.verknuepfungen)
    for neu in ergebnis.neu:
        eintrag = await speicher.eintrag_anlegen(
            sitzung, EintragAnlegen(text=neu.text, anzahl=neu.anzahl), jetzt
        )
        verknuepft += [dienst.Verknuepfung(uid, str(eintrag.id), True) for uid in neu.uids]
    await speicher.alexa_verknuepfen(sitzung, verknuepft)
    await speicher.alexa_gesendet(sitzung, gesendet)

    if ergebnis.neu or ergebnis.abhaken or ergebnis.oeffnen or gesendet:
        log.info(
            "Einkaufsliste: Alexa-Abgleich: %d neu, %d abgehakt, %d geöffnet, %d gesendet",
            len(ergebnis.neu),
            len(ergebnis.abhaken),
            len(ergebnis.oeffnen),
            len(gesendet),
        )
    offen_geblieben = len(ergebnis.senden) - len(gesendet)
    if offen_geblieben:
        return f"{offen_geblieben} Artikel ließen sich in Alexa nicht ändern."
    return None


async def _vermerke(sitzung: AsyncSession, fehler: str | None, jetzt: datetime) -> None:
    vorher = await speicher.alexa_stand(sitzung)
    # Nur der Wechsel ist eine Zeile wert, nicht jede Wiederholung.
    if fehler is not None and (vorher is None or vorher.fehler != fehler):
        log.warning("Einkaufsliste: Alexa-Abgleich gescheitert: %s", fehler)
    if fehler is None and vorher is not None and vorher.fehler is not None:
        log.info("Einkaufsliste: Alexa-Abgleich geht wieder")
    await speicher.alexa_stand_vermerken(sitzung, jetzt, fehler)


async def _regelmaessig(kontext: ServiceContext) -> None:
    async with kontext.require_db().session() as sitzung:
        if await speicher.alexa_eingeschaltet(sitzung):
            await gleiche_ab(sitzung)


REGELMAESSIG = Aufgabe(name="alexa", alle=TAKT, ausfuehren=_regelmaessig)


# --- Verwaltung: Schluessel & Dienste ------------------------------------------


async def _pruefe(werte: Mapping[str, str]) -> str:
    """Liest die Liste einmal, wie es auch der Abgleich tut."""
    zugang = dienst.alexa_zugang_aus(werte)
    if zugang is None:
        raise PruefungGescheitert("Das Token fehlt.")
    async with neuer_client() as client:
        try:
            anzahl = len(await HomeAssistant(zugang, client).artikel())
        except HaFehler as fehler:
            raise PruefungGescheitert(str(fehler)) from None
    return f"Home Assistant antwortet, auf der Liste stehen {anzahl} Artikel."


HOME_ASSISTANT = Fremddienst(
    id="home-assistant",
    titel="Home Assistant",
    werte=(
        Einstellwert(
            dienst.HA_URL,
            dienst.HA_WORT[dienst.HA_URL],
            "Vom Pi aus gesehen, zum Beispiel http://172.18.10.1:8123.",
            geheim=False,
            adresse=True,
        ),
        Einstellwert(
            dienst.HA_TOKEN,
            dienst.HA_WORT[dienst.HA_TOKEN],
            "Langlebiges Zugriffstoken eines Kontos ohne Administratorrechte: in Home "
            "Assistant unter Profil, „Sicherheit“.",
        ),
        Einstellwert(
            dienst.HA_LISTE,
            dienst.HA_WORT[dienst.HA_LISTE],
            "Die Kennung der Alexa-Liste, beginnt mit todo.",
            geheim=False,
        ),
    ),
    pruefen=_pruefe,
    beschreibung="Gleicht die Einkaufsliste mit Alexa ab. Ohne Token ist der Abgleich aus.",
)
