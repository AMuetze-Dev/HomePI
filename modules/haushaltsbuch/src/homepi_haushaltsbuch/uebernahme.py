"""Neue Buchungen übernehmen - gleich, ob aus einer Datei oder von der Bank.

Ein Weg für beide Quellen: Doppelte erkennen (am Fingerabdruck, und gegen
die jeweils andere Quelle an Tag und Betrag), zuordnen, speichern. Was
entschieden wird, steht in ``abgleich`` und ``psd2``; hier wird nur
zusammengetragen.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from . import abgleich, psd2, speicher
from . import buchungsspeicher as bs
from .einlesen import RoheBuchung
from .modelle import Bankkonto


@dataclass(frozen=True)
class Uebernommen:
    neu: int
    doppelt: int
    offen: int


async def uebernehmen(
    sitzung: AsyncSession, konto: Bankkonto, rohe: Sequence[RoheBuchung], *, quelle: str
) -> Uebernommen:
    neu = abgleich.neue(rohe, await bs.fingerabdruecke(sitzung, konto.id))
    if neu:
        tage = [b.tag for b in neu]
        andere = await bs.andere_quelle(sitzung, konto.id, quelle, min(tage), max(tage))
        neu = psd2.ohne_doppelte(neu, andere)

    konten = await bs.bankkonten(sitzung)
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    regeln = [bs.regel_sicht(r) for r in await bs.regeln(sitzung)]
    eigene = frozenset(k.iban for k in konten if k.iban and k.id != konto.id)
    zuordnungen = [abgleich.zuordnen(b, regeln, posten, kategorien, eigene) for b in neu]
    await bs.buchungen_einfuegen(
        sitzung, konto.id, list(zip(neu, zuordnungen, strict=True)), quelle=quelle
    )
    offen = sum(1 for z in zuordnungen if z.art is abgleich.Art.OFFEN)
    return Uebernommen(neu=len(neu), doppelt=len(rohe) - len(neu), offen=offen)
