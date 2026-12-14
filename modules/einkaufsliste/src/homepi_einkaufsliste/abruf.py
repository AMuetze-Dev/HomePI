"""Holt die Angebotsseiten ab - taeglich frueh und auf Knopfdruck.

Gelesen wird, was jeder Browser bekommt: die oeffentlichen Angebotsseiten,
eine Anfrage nach der anderen, mit einer Kennung, die sagt, wer fragt. Kein
Login, keine Sperre, die umgangen wird.

Scheitert eine Kette, bleiben ihre alten Angebote stehen und der Abrufstatus
nennt den Grund - die anderen Ketten laufen trotzdem.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, time

import httpx
from homepi_core import Aufgabe, ServiceContext
from sqlalchemy.ext.asyncio import AsyncSession

from . import quellen, speicher
from .dienst import AbrufLaeuft, Angebot, Kette

log = logging.getLogger(__name__)

KENNUNG = "Mozilla/5.0 (compatible; HomePI-Einkaufsliste/0.1; privater Einkaufszettel)"

#: Kaufland Dresden-Nickern (Kaufpark Nickern, Dohnaer Str. 246). Kaufland
#: zeigt je Filiale andere Angebote; welche, merkt sich die Seite in diesem
#: Cookie - genau wie im Browser nach "Filiale wählen".
KAUFLAND_FILIALE = "DE3413"

ZEITLIMIT = httpx.Timeout(30.0)


@dataclass(frozen=True, slots=True)
class Seite:
    adresse: str
    #: Ohne diese Seite gilt der Abruf der Kette als gescheitert. Die anderen
    #: (naechste Woche, Unterseiten) fehlen auch mal regulaer.
    pflicht: bool = True


@dataclass(frozen=True, slots=True)
class Quelle:
    leser: Callable[[str], list[Angebot]]
    seiten: tuple[Seite, ...]
    #: Zusaetzliche Kopfzeilen, etwa das Filial-Cookie von Kaufland.
    kopfzeilen: dict[str, str] = field(default_factory=dict)
    #: Findet auf der ersten Seite weitere Seiten (Netto).
    weitere: Callable[[str], list[str]] | None = None


_KAUFLAND = "https://filiale.kaufland.de/angebote/uebersicht.html"

QUELLEN: dict[Kette, Quelle] = {
    Kette.PENNY: Quelle(quellen.penny, (Seite("https://www.penny.de/angebote"),)),
    Kette.ALDI_NORD: Quelle(
        quellen.aldi_nord,
        (
            Seite("https://www.aldi-nord.de/angebote.html"),
            Seite("https://www.aldi-nord.de/angebote-vorschau.html", pflicht=False),
        ),
    ),
    Kette.KAUFLAND: Quelle(
        quellen.kaufland,
        (
            Seite(f"{_KAUFLAND}?kloffer-week=current"),
            Seite(f"{_KAUFLAND}?kloffer-week=next", pflicht=False),
        ),
        kopfzeilen={"Cookie": f"x-aem-variant={KAUFLAND_FILIALE}"},
    ),
    Kette.NETTO: Quelle(
        quellen.netto,
        (Seite("https://netto.de/angebote/"),),
        weitere=quellen.netto_unterseiten,
    ),
}


class KetteGescheitert(Exception):
    pass


async def hole(client: httpx.AsyncClient, quelle: Quelle) -> list[Angebot]:
    """Alle Seiten einer Kette, doppelte Angebote einmal."""
    gefunden: dict[str, Angebot] = {}
    seiten = list(quelle.seiten)
    erste = True
    while seiten:
        seite = seiten.pop(0)
        try:
            antwort = await client.get(seite.adresse, headers=quelle.kopfzeilen)
            antwort.raise_for_status()
            text = antwort.text
            angebote = quelle.leser(text)
        except (httpx.HTTPError, quellen.SeiteUnlesbar, ValueError, KeyError, TypeError) as fehler:
            if seite.pflicht:
                raise KetteGescheitert(f"{seite.adresse}: {_beschreibe(fehler)}") from fehler
            log.info("Einkaufsliste: %s ausgelassen (%s)", seite.adresse, _beschreibe(fehler))
            continue
        for angebot in angebote:
            gefunden.setdefault(angebot.kennung, angebot)
        if erste and quelle.weitere is not None:
            seiten += [Seite(a, pflicht=False) for a in quelle.weitere(text)]
        erste = False
    return list(gefunden.values())


def _beschreibe(fehler: Exception) -> str:
    if isinstance(fehler, httpx.HTTPStatusError):
        return f"Antwort {fehler.response.status_code}"
    if isinstance(fehler, httpx.HTTPError):
        return f"nicht erreichbar ({type(fehler).__name__})"
    return str(fehler) or type(fehler).__name__


_SPERRE = asyncio.Lock()


async def aktualisiere(
    sitzung: AsyncSession,
    *,
    client: httpx.AsyncClient | None = None,
    quellen_: dict[Kette, Quelle] | None = None,
    uhr: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> None:
    """Ruft alle Ketten ab. Laeuft schon ein Abruf, wird nicht doppelt geholt."""
    if _SPERRE.locked():
        raise AbrufLaeuft("Die Angebote werden gerade schon abgerufen. Gleich noch einmal laden.")
    async with _SPERRE:
        eigener = client is None
        client = client or httpx.AsyncClient(
            headers={"User-Agent": KENNUNG}, timeout=ZEITLIMIT, follow_redirects=True
        )
        try:
            for kette, quelle in (quellen_ or QUELLEN).items():
                try:
                    angebote = await hole(client, quelle)
                except KetteGescheitert as fehler:
                    log.warning("Einkaufsliste: Abruf %s gescheitert: %s", kette.anzeige, fehler)
                    await speicher.abruf_gescheitert(sitzung, kette, uhr(), str(fehler))
                    continue
                await speicher.angebote_ersetzen(sitzung, kette, angebote, uhr(), None)
        finally:
            if eigener:
                await client.aclose()


async def _taeglich(kontext: ServiceContext) -> None:
    assert kontext.db is not None
    async with kontext.db.session() as sitzung:
        await aktualisiere(sitzung)


#: Frueh am Morgen: dann stehen die Angebote des Tages schon auf den Seiten.
TAEGLICH = Aufgabe(name="angebote", uhrzeit=time(5, 0), ausfuehren=_taeglich)
