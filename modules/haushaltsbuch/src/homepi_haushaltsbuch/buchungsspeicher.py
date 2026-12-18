"""Datenbankzugriff für Bankkonten, Buchungen, Regeln, Budgets und Ansichten.

Eigene Datei neben speicher.py, weil der Plan und das Ist zwei Hälften sind,
die sich nur in ``sichten`` begegnen. Wie dort: I/O, keine Entscheidungen.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .abgleich import (
    BankkontoUnbekannt,
    BuchungSicht,
    BuchungUnbekannt,
    RegelSicht,
    RegelUnbekannt,
    Zuordnung,
)
from .einlesen import RoheBuchung
from .modelle import Ansicht, Bankkonto, Buchung, Budget, IgnorierterVorschlag, Regel
from .schemas import AnsichtSetzen, Art, BankkontoAendern, BankkontoAnlegen
from .speicher import _anlegen, _uebernehmen

# ------------------------------------------------------------ Bankkonten


async def bankkonten(sitzung: AsyncSession) -> list[Bankkonto]:
    ergebnis = await sitzung.execute(select(Bankkonto).order_by(Bankkonto.name))
    return list(ergebnis.scalars())


async def bankkonto(sitzung: AsyncSession, bankkonto_id: uuid.UUID) -> Bankkonto:
    zeile = await sitzung.get(Bankkonto, bankkonto_id)
    if zeile is None:
        raise BankkontoUnbekannt(f"Es gibt kein Bankkonto mit der Kennung {bankkonto_id}")
    return zeile


async def bankkonto_anlegen(sitzung: AsyncSession, daten: BankkontoAnlegen) -> Bankkonto:
    return await _anlegen(
        sitzung, Bankkonto(**daten.model_dump()), "Ein Bankkonto namens", daten.name
    )


async def bankkonto_aendern(
    sitzung: AsyncSession, bankkonto_id: uuid.UUID, daten: BankkontoAendern
) -> Bankkonto:
    zeile = await bankkonto(sitzung, bankkonto_id)
    _uebernehmen(zeile, daten, "name", "bank", "iban", "saldo", "saldo_am")
    # Die Zuordnung zum Plan darf auch wieder auf "keins" zurück - deshalb
    # nicht über _uebernehmen, das None als "nicht angefasst" liest.
    if "konto_id" in daten.model_fields_set:
        zeile.konto_id = daten.konto_id
    await sitzung.flush()
    return zeile


async def saldo_setzen(
    sitzung: AsyncSession, zeile: Bankkonto, saldo: Decimal, am: dt.date
) -> None:
    zeile.saldo = saldo
    zeile.saldo_am = am
    await sitzung.flush()


async def bankkonto_loeschen(sitzung: AsyncSession, bankkonto_id: uuid.UUID) -> None:
    await sitzung.delete(await bankkonto(sitzung, bankkonto_id))
    await sitzung.flush()


async def kennzahlen(sitzung: AsyncSession) -> dict[uuid.UUID, tuple[int, dt.date | None]]:
    """Wie viele Buchungen je Konto, und bis wann sie reichen."""
    ergebnis = await sitzung.execute(
        select(Buchung.bankkonto_id, func.count(), func.max(Buchung.tag)).group_by(
            Buchung.bankkonto_id
        )
    )
    return {kennung: (anzahl, bis) for kennung, anzahl, bis in ergebnis.tuples()}


# ------------------------------------------------------------- Buchungen


def sicht(zeile: Buchung) -> BuchungSicht:
    return BuchungSicht(
        id=zeile.id,
        bankkonto_id=zeile.bankkonto_id,
        tag=zeile.tag,
        betrag=zeile.betrag,
        name=zeile.name,
        zuordnung=Art(zeile.zuordnung),
        kategorie_id=zeile.kategorie_id,
        posten_id=zeile.posten_id,
        iban=zeile.iban,
        zweck=zeile.zweck,
        glaeubiger_id=zeile.glaeubiger_id,
        mandat=zeile.mandat,
    )


async def fingerabdruecke(sitzung: AsyncSession, bankkonto_id: uuid.UUID) -> set[str]:
    ergebnis = await sitzung.execute(
        select(Buchung.fingerabdruck).where(Buchung.bankkonto_id == bankkonto_id)
    )
    return set(ergebnis.scalars())


async def buchungen_einfuegen(
    sitzung: AsyncSession,
    bankkonto_id: uuid.UUID,
    neue: Sequence[tuple[RoheBuchung, Zuordnung]],
    *,
    quelle: str = "datei",
) -> None:
    sitzung.add_all(
        Buchung(
            bankkonto_id=bankkonto_id,
            tag=roh.tag,
            betrag=roh.betrag,
            name=roh.name[:140],
            iban=roh.iban[:34],
            zweck=roh.zweck[:500],
            glaeubiger_id=roh.glaeubiger_id[:35],
            mandat=roh.mandat[:35],
            fingerabdruck=roh.fingerabdruck,
            kategorie_id=zuordnung.kategorie_id,
            posten_id=zuordnung.posten_id,
            zuordnung=zuordnung.art.value,
            quelle=quelle,
        )
        for roh, zuordnung in neue
    )
    await sitzung.flush()


async def letzter_tag(
    sitzung: AsyncSession, bankkonto_id: uuid.UUID, quelle: str
) -> dt.date | None:
    ergebnis = await sitzung.execute(
        select(func.max(Buchung.tag)).where(
            Buchung.bankkonto_id == bankkonto_id, Buchung.quelle == quelle
        )
    )
    return ergebnis.scalar_one_or_none()


async def andere_quelle(
    sitzung: AsyncSession, bankkonto_id: uuid.UUID, quelle: str, von: dt.date, bis: dt.date
) -> list[tuple[dt.date, Decimal]]:
    """Tag und Betrag der Buchungen, die NICHT aus ``quelle`` stammen - gegen Doppelte."""
    ergebnis = await sitzung.execute(
        select(Buchung.tag, Buchung.betrag).where(
            Buchung.bankkonto_id == bankkonto_id,
            Buchung.quelle != quelle,
            Buchung.tag >= von,
            Buchung.tag <= bis,
        )
    )
    return [(tag, betrag) for tag, betrag in ergebnis.all()]


async def buchungen_zwischen(
    sitzung: AsyncSession, von: dt.date, bis: dt.date, *, nur_offen: bool = False
) -> list[Buchung]:
    abfrage = select(Buchung).where(Buchung.tag >= von, Buchung.tag <= bis)
    if nur_offen:
        abfrage = abfrage.where(Buchung.zuordnung == Art.OFFEN.value)
    ergebnis = await sitzung.execute(abfrage.order_by(Buchung.tag.desc(), Buchung.name))
    return list(ergebnis.scalars())


async def buchungen_automatisch(sitzung: AsyncSession) -> list[Buchung]:
    """Alles, was nicht von Hand zugeordnet ist - nur das darf neu sortiert werden."""
    ergebnis = await sitzung.execute(select(Buchung).where(Buchung.zuordnung != Art.HAND.value))
    return list(ergebnis.scalars())


async def buchung(sitzung: AsyncSession, buchung_id: uuid.UUID) -> Buchung:
    zeile = await sitzung.get(Buchung, buchung_id)
    if zeile is None:
        raise BuchungUnbekannt(f"Es gibt keine Buchung mit der Kennung {buchung_id}")
    return zeile


async def zuordnung_setzen(sitzung: AsyncSession, zeile: Buchung, zuordnung: Zuordnung) -> None:
    zeile.zuordnung = zuordnung.art.value
    zeile.kategorie_id = zuordnung.kategorie_id
    zeile.posten_id = zuordnung.posten_id
    await sitzung.flush()


# ---------------------------------------------------------------- Regeln


async def regeln(sitzung: AsyncSession) -> list[Regel]:
    ergebnis = await sitzung.execute(select(Regel).order_by(Regel.feld, Regel.muster))
    return list(ergebnis.scalars())


def regel_sicht(zeile: Regel) -> RegelSicht:
    return RegelSicht(
        id=zeile.id,
        feld=zeile.feld,
        muster=zeile.muster,
        mandat=zeile.mandat,
        kategorie_id=zeile.kategorie_id,
        posten_id=zeile.posten_id,
    )


async def regel_anlegen(sitzung: AsyncSession, regel: RegelSicht) -> Regel:
    zeile = Regel(
        id=regel.id,
        feld=regel.feld,
        muster=regel.muster[:140],
        mandat=regel.mandat[:35],
        kategorie_id=regel.kategorie_id,
        posten_id=regel.posten_id,
    )
    sitzung.add(zeile)
    await sitzung.flush()
    return zeile


async def regel_loeschen(sitzung: AsyncSession, regel_id: uuid.UUID) -> None:
    zeile = await sitzung.get(Regel, regel_id)
    if zeile is None:
        raise RegelUnbekannt(f"Es gibt keine Regel mit der Kennung {regel_id}")
    await sitzung.delete(zeile)
    await sitzung.flush()


# --------------------------------------------------------------- Budgets


async def budgets(sitzung: AsyncSession) -> list[Budget]:
    return list((await sitzung.execute(select(Budget))).scalars())


async def budget_setzen(sitzung: AsyncSession, kategorie_id: uuid.UUID, betrag: Decimal) -> Budget:
    zeile = await sitzung.merge(Budget(kategorie_id=kategorie_id, betrag=betrag))
    await sitzung.flush()
    return zeile


async def budget_loeschen(sitzung: AsyncSession, kategorie_id: uuid.UUID) -> None:
    zeile = await sitzung.get(Budget, kategorie_id)
    if zeile is not None:
        await sitzung.delete(zeile)
        await sitzung.flush()


# -------------------------------------------------------------- Ansicht


async def ansicht(sitzung: AsyncSession, benutzer_id: uuid.UUID) -> Ansicht | None:
    return await sitzung.get(Ansicht, benutzer_id)


async def ansicht_setzen(
    sitzung: AsyncSession, benutzer_id: uuid.UUID, daten: AnsichtSetzen
) -> Ansicht:
    zeile = await sitzung.get(Ansicht, benutzer_id) or Ansicht(
        benutzer_id=benutzer_id, ansicht="einfach", zahlen=True
    )
    _uebernehmen(zeile, daten, "ansicht", "zahlen")
    sitzung.add(zeile)
    await sitzung.flush()
    return zeile


# ------------------------------------------------------------ Vorschläge


async def ignorierte(sitzung: AsyncSession) -> frozenset[str]:
    ergebnis = await sitzung.execute(select(IgnorierterVorschlag.schluessel))
    return frozenset(ergebnis.scalars())


async def ignorieren(sitzung: AsyncSession, schluessel: str) -> None:
    await sitzung.merge(IgnorierterVorschlag(schluessel=schluessel))
    await sitzung.flush()
