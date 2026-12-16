"""Hoerproben: jede Stimme einmal, immer derselbe Satz.

Eine Probe kostet genau eine Anfrage vom Gratis-Kontingent, danach liegt sie in
der Datenbank. Was fehlt, holt der Server nach und nach selbst - wenige am Tag,
damit fuer die Geschichten genug uebrig bleibt.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from dataclasses import dataclass, field

from homepi_core import ServiceError
from homepi_core.service import ServiceContext

from . import dienst, ki, speicher
from .stimmen import STIMMEN

log = logging.getLogger(__name__)

SATZ = "Der Mond steht schon am Himmel. Alles wird leise. Schlaf gut und träum etwas Schönes."
#: So viele holt der Server hoechstens in 24 Stunden von selbst.
AM_TAG = 5
#: So lange sammelt er nicht weiter, nachdem eine gescheitert ist.
RUHE = dt.timedelta(hours=6)


@dataclass(slots=True)
class _Sammelstand:
    #: Ein Klick und das Sammeln sollen nicht dieselbe Probe zweimal holen.
    schloss: asyncio.Lock = field(default_factory=asyncio.Lock)
    ruhe_bis: dt.datetime | None = None


_stand = _Sammelstand()


def vergiss() -> None:
    """Nur fuer Tests: als waere das Gateway neu gestartet."""
    global _stand
    _stand = _Sammelstand()


async def hole(kontext: ServiceContext, stimme: str) -> bytes:
    """Aus der Datenbank, beim ersten Mal von Google."""
    db = kontext.require_db()
    async with _stand.schloss:
        async with db.session() as sitzung:
            ton = await speicher.probe(sitzung, stimme)
            schluessel = await speicher.schluessel(sitzung)
        if ton is not None:
            return ton
        dienst.pruefe_eingerichtet(schluessel)
        async with ki.Dienste(schluessel) as dienste:
            ton, _ = await dienste.sprich([SATZ], stimme)
        async with db.session() as sitzung:
            await speicher.speichere_probe(sitzung, stimme, ton)
        return ton


async def sammle(kontext: ServiceContext) -> None:
    """Hoechstens eine fehlende Probe holen."""
    jetzt = dt.datetime.now(dt.UTC)
    if _stand.ruhe_bis is not None and jetzt < _stand.ruhe_bis:
        return
    async with kontext.require_db().session() as sitzung:
        vorhanden = await speicher.proben(sitzung)
    stimme = dienst.naechste_probe(STIMMEN, vorhanden, jetzt, AM_TAG)
    if stimme is None:
        return
    try:
        await hole(kontext, stimme)
    except ServiceError as fehler:
        log.warning("Geschichten: Hoerprobe %s: %s", stimme, fehler.detail)
        _stand.ruhe_bis = jetzt + RUHE
