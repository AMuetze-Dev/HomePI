"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen."""

from __future__ import annotations

import datetime as dt
from collections.abc import Collection
from typing import Any

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .modelle import Ablage, Platz, Tagesfrage, Tagesteil, Tisch


async def tisch_mit_code(sitzung: AsyncSession, code: str, *, sperren: bool = False) -> Tisch:
    """Mit ``sperren`` haelt die Zeile bis zum Ende der Transaktion: Zwei
    Zuege, die gleichzeitig ankommen, laufen nacheinander - der zweite sieht
    den Stand nach dem ersten, nicht den davor."""
    abfrage = select(Tisch).where(Tisch.code == code)
    if sperren:
        abfrage = abfrage.with_for_update()
    tisch = await sitzung.scalar(abfrage)
    if tisch is None:
        raise dienst.TischUnbekannt("Zu diesem Code gibt es keinen Tisch.")
    return tisch


async def code_vergeben(sitzung: AsyncSession, code: str) -> bool:
    return (await sitzung.scalar(select(Tisch.id).where(Tisch.code == code))) is not None


async def tisch_anlegen(sitzung: AsyncSession, code: str) -> Tisch:
    tisch = Tisch(code=code)
    sitzung.add(tisch)
    await sitzung.flush()
    await sitzung.refresh(tisch)
    return tisch


async def alte_tische_loeschen(sitzung: AsyncSession, vor: dt.datetime) -> None:
    await sitzung.execute(delete(Tisch).where(Tisch.geaendert < vor))


async def anzahl_tische(sitzung: AsyncSession) -> int:
    return int(await sitzung.scalar(select(func.count()).select_from(Tisch)) or 0)


async def ablegen(
    sitzung: AsyncSession, tisch: Tisch, spiel: str, gewinner: int | None, grund: str
) -> None:
    sitzung.add(
        Ablage(
            tisch_id=tisch.id,
            spiel=spiel,
            name1=tisch.name1 or "",
            name2=tisch.name2 or "",
            gewinner=gewinner,
            grund=grund,
        )
    )
    await sitzung.flush()


async def abgelegte_zwischen(sitzung: AsyncSession, a: str, b: str) -> list[dienst.Abgelegt]:
    """Alle Partien, in denen genau diese beiden Namen sassen - in beliebiger
    Reihenfolge. Die Gross- und Kleinschreibung entscheidet ``dienst.bilanz``."""
    namen = [a.lower(), b.lower()]
    zeilen = await sitzung.scalars(
        select(Ablage).where(
            or_(func.lower(Ablage.name1).in_(namen), func.lower(Ablage.name2).in_(namen))
        )
    )
    return [
        dienst.Abgelegt(spiel=z.spiel, namen=(z.name1, z.name2), gewinner=z.gewinner)
        for z in zeilen
    ]


async def weitere_plaetze(sitzung: AsyncSession, tisch: Tisch) -> dict[int, Platz]:
    """Platz 3 und 4, soweit besetzt."""
    zeilen = await sitzung.scalars(select(Platz).where(Platz.tisch_id == tisch.id))
    return {z.nummer: z for z in zeilen}


def platz_anlegen(sitzung: AsyncSession, tisch: Tisch, nummer: int, name: str, token: str) -> Platz:
    platz = Platz(tisch_id=tisch.id, nummer=nummer, name=name, token=token)
    sitzung.add(platz)
    return platz


async def platz_raeumen(sitzung: AsyncSession, platz: Platz) -> None:
    await sitzung.delete(platz)
    await sitzung.flush()


async def abend(sitzung: AsyncSession, tisch: Tisch) -> list[dienst.Abgelegt]:
    """Die Partien dieses Tisches - der Stand des Abends."""
    zeilen = await sitzung.scalars(select(Ablage).where(Ablage.tisch_id == tisch.id))
    return [
        dienst.Abgelegt(spiel=z.spiel, namen=(z.name1, z.name2), gewinner=z.gewinner)
        for z in zeilen
    ]


# ------------------------------------------------------ Quiz des Tages

#: Eigener Eintrag in "Schlüssel & Dienste"; leer gilt der der Geschichten.
SCHLUESSEL = "SPIELE_GEMINI_SCHLUESSEL"
ERSATZ = "KINDERZIMMER_GEMINI_SCHLUESSEL"


async def schluessel(sitzung: AsyncSession) -> str:
    werte = await fremddienste.werte(sitzung, (SCHLUESSEL, ERSATZ))
    return (werte.get(SCHLUESSEL, "").strip() or werte.get(ERSATZ, "")).strip()


async def tagesfragen(sitzung: AsyncSession, datum: dt.date) -> dict[str, object] | None:
    """Die Vorgabe fuer das Spiel - oder ``None``, dann nimmt es den Vorrat."""
    zeile = await sitzung.get(Tagesfrage, datum)
    return {"fragen": zeile.fragen, "quelle": "ki"} if zeile is not None else None


async def tage_mit_fragen(sitzung: AsyncSession, ab: dt.date, bis: dt.date) -> set[dt.date]:
    ergebnis = await sitzung.scalars(
        select(Tagesfrage.datum).where(Tagesfrage.datum >= ab, Tagesfrage.datum <= bis)
    )
    return set(ergebnis.all())


async def letzte_fragen(sitzung: AsyncSession, anzahl: int) -> list[str]:
    """Die Texte der juengsten Fragen - damit Gemini sich nicht wiederholt."""
    zeilen = await sitzung.scalars(
        select(Tagesfrage).order_by(Tagesfrage.datum.desc()).limit(max(1, anzahl // 3))
    )
    return [str(f.get("frage", "")) for z in zeilen for f in z.fragen][:anzahl]


async def speichere_tagesfragen(
    sitzung: AsyncSession, fragen: dict[dt.date, list[dict[str, object]]]
) -> None:
    for datum, liste in fragen.items():
        await sitzung.execute(
            insert(Tagesfrage)
            .values(datum=datum, fragen=liste)
            .on_conflict_do_nothing(index_elements=[Tagesfrage.datum])
        )


async def tagesteile(
    sitzung: AsyncSession, datum: dt.date, spiel: str, namen: Collection[str]
) -> dict[str, dict[str, Any]]:
    """Die aufgehobenen Teile dieser Namen - je kleingeschriebenem Namen."""
    if not namen:
        return {}
    zeilen = await sitzung.scalars(
        select(Tagesteil).where(
            Tagesteil.datum == datum, Tagesteil.spiel == spiel, Tagesteil.name.in_(namen)
        )
    )
    return {z.name: z.teil for z in zeilen}


async def alle_tagesteile(
    sitzung: AsyncSession, datum: dt.date
) -> dict[str, dict[str, dict[str, Any]]]:
    """Alles, was an diesem Tag gespielt wurde - je Spiel und Name."""
    zeilen = await sitzung.scalars(select(Tagesteil).where(Tagesteil.datum == datum))
    teile: dict[str, dict[str, dict[str, Any]]] = {}
    for z in zeilen:
        teile.setdefault(z.spiel, {})[z.name] = z.teil
    return teile


async def speichere_tagesteil(
    sitzung: AsyncSession, datum: dt.date, spiel: str, name: str, teil: dict[str, Any]
) -> None:
    befehl = insert(Tagesteil).values(datum=datum, spiel=spiel, name=name, teil=teil)
    await sitzung.execute(
        befehl.on_conflict_do_update(
            index_elements=[Tagesteil.datum, Tagesteil.spiel, Tagesteil.name],
            set_={"teil": befehl.excluded.teil, "geaendert": func.now()},
        )
    )


async def heute_schon_abgelegt(
    sitzung: AsyncSession, spiel: str, a: str, b: str, seit: dt.datetime
) -> bool:
    """Steht der Vergleich dieses Spiels des Tages zwischen den beiden schon in
    der Bilanz? Dann zählt eine Revanche nicht noch einmal."""
    paar = {a.casefold(), b.casefold()}
    zeilen = await sitzung.execute(
        select(Ablage.name1, Ablage.name2).where(Ablage.spiel == spiel, Ablage.beendet >= seit)
    )
    return any({x.casefold(), y.casefold()} == paar for x, y in zeilen.all())


async def alte_tagesteile_loeschen(sitzung: AsyncSession, vor: dt.date) -> None:
    await sitzung.execute(delete(Tagesteil).where(Tagesteil.datum < vor))


async def alte_tagesfragen_loeschen(sitzung: AsyncSession, vor: dt.date) -> None:
    await sitzung.execute(delete(Tagesfrage).where(Tagesfrage.datum < vor))
