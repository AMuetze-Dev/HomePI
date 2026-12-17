"""Datenbank und Umgebung der Geschichten. Keine Entscheidungen."""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..dienst import AbendDatei, Unbekannt
from . import dienst
from .modelle import Abend, Geschichte, GeschichteneinstellungenZeile, Lesung, Stimmprobe
from .schemas import Geschichteneinstellungen


async def schluessel(sitzung: AsyncSession) -> str:
    """Aus der Verwaltung, sonst aus der .env. Jedes Mal frisch: Ein neuer
    Schluessel gilt damit ohne Neustart."""
    werte = await fremddienste.werte(sitzung, (dienst.SCHLUESSEL,))
    return werte.get(dienst.SCHLUESSEL, "").strip()


async def einstellungen(sitzung: AsyncSession) -> Geschichteneinstellungen:
    zeile = await sitzung.get(GeschichteneinstellungenZeile, 1)
    if zeile is None:
        return Geschichteneinstellungen()
    return Geschichteneinstellungen.model_validate(zeile.werte)


async def speichere_einstellungen(sitzung: AsyncSession, werte: Geschichteneinstellungen) -> None:
    daten = werte.model_dump(mode="json")
    await sitzung.execute(
        insert(GeschichteneinstellungenZeile)
        .values(id=1, werte=daten)
        .on_conflict_do_update(index_elements=["id"], set_={"werte": daten})
    )


async def geschichten(sitzung: AsyncSession) -> list[Geschichte]:
    ergebnis = await sitzung.execute(select(Geschichte).order_by(Geschichte.angelegt.desc()))
    return list(ergebnis.scalars())


async def schlange(sitzung: AsyncSession) -> list[tuple[uuid.UUID, bool]]:
    """Alles Offene in der Reihenfolge, in der es drankommt, und ob es schon
    freigegeben ist: zuerst, was schon begonnen war, dann Freigegebenes - darauf
    wartet jemand -, dann Neues."""
    return await _in_reihenfolge(sitzung, dienst.OFFEN)


async def plaetze(sitzung: AsyncSession) -> dict[uuid.UUID, int]:
    """Wer wartet, und als Wievielter."""
    wartende = await _in_reihenfolge(sitzung, (dienst.WARTET,))
    return {i: platz for platz, (i, _) in enumerate(wartende, 1)}


async def _in_reihenfolge(
    sitzung: AsyncSession, zustaende: Sequence[str]
) -> list[tuple[uuid.UUID, bool]]:
    ergebnis = await sitzung.execute(
        select(Geschichte.id, Geschichte.freigegeben_am)
        .where(Geschichte.zustand.in_(zustaende))
        .order_by(
            Geschichte.zustand == dienst.WARTET,
            Geschichte.freigegeben_am.asc().nulls_last(),
            Geschichte.angelegt,
        )
    )
    return [(zeile.id, zeile.freigegeben_am is not None) for zeile in ergebnis]


async def finde(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, *, sperre: bool = False
) -> Geschichte | None:
    return await sitzung.get(Geschichte, geschichte_id, with_for_update=sperre or None)


async def hole(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, *, sperre: bool = False
) -> Geschichte:
    geschichte = await finde(sitzung, geschichte_id, sperre=sperre)
    if geschichte is None:
        raise Unbekannt("Diese Geschichte gibt es nicht (mehr).")
    return geschichte


async def ton(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> bytes:
    ergebnis = await sitzung.execute(select(Geschichte.ton).where(Geschichte.id == geschichte_id))
    daten = ergebnis.scalar_one_or_none()
    if daten is None:
        raise Unbekannt("Diese Geschichte ist noch nicht vertont.")
    return daten


async def vorleser(sitzung: AsyncSession) -> dict[uuid.UUID, list[str]]:
    """Je Geschichte, wer sie vorgelesen hat. Ohne den Ton."""
    ergebnis = await sitzung.execute(
        select(Lesung.geschichte_id, Lesung.vorleser).order_by(Lesung.angelegt)
    )
    namen: dict[uuid.UUID, list[str]] = {}
    for zeile in ergebnis:
        namen.setdefault(zeile.geschichte_id, []).append(zeile.vorleser)
    return {i: list(dict.fromkeys(n)) for i, n in namen.items()}


async def lesungen(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> list[Lesung]:
    ergebnis = await sitzung.execute(
        select(Lesung).where(Lesung.geschichte_id == geschichte_id).order_by(Lesung.angelegt)
    )
    return list(ergebnis.scalars())


async def lesungston(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID
) -> bytes:
    daten = await sitzung.scalar(
        select(Lesung.ton).where(Lesung.id == lesung_id, Lesung.geschichte_id == geschichte_id)
    )
    if daten is None:
        raise Unbekannt("Diese Aufnahme gibt es nicht (mehr).")
    return daten


async def loesche_lesung(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID
) -> None:
    geloescht = await sitzung.scalar(
        delete(Lesung)
        .where(Lesung.id == lesung_id, Lesung.geschichte_id == geschichte_id)
        .returning(Lesung.id)
    )
    if geloescht is None:
        raise Unbekannt("Diese Aufnahme gibt es nicht (mehr).")


async def probe(sitzung: AsyncSession, stimme: str) -> bytes | None:
    return await sitzung.scalar(select(Stimmprobe.ton).where(Stimmprobe.google == stimme))


async def proben(sitzung: AsyncSession) -> dict[str, dt.datetime]:
    """Welche Stimmen schon eine Probe haben, und seit wann. Ohne den Ton."""
    ergebnis = await sitzung.execute(select(Stimmprobe.google, Stimmprobe.angelegt))
    return {zeile.google: zeile.angelegt for zeile in ergebnis}


async def speichere_probe(sitzung: AsyncSession, stimme: str, ton: bytes) -> None:
    await sitzung.execute(
        insert(Stimmprobe).values(google=stimme, ton=ton).on_conflict_do_nothing()
    )


# --- Heute Abend -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Abendstand:
    geschichte_id: uuid.UUID
    lesung_id: uuid.UUID | None
    titel: str
    vorleser: str | None
    gewaehlt: dt.datetime
    datei: AbendDatei


def _abendquelle(zeile: Abend) -> tuple[Any, Any]:
    """Die Tonspalte der Auswahl und die Bedingung, die genau ihre Zeile trifft."""
    if zeile.lesung_id is None:
        return Geschichte.ton, Geschichte.id == zeile.geschichte_id
    return Lesung.ton, Lesung.id == zeile.lesung_id


async def abend(sitzung: AsyncSession) -> Abendstand | None:
    """Die Auswahl fuer heute Abend - None, solange sie nichts zum Anhoeren hat.

    Ohne Ton (neuer Text, noch nicht wieder vertont) gibt es abends nichts.
    Die Zeile bleibt trotzdem: Ist der Ton zurueck, ist es auch die Auswahl.
    """
    zeile = await sitzung.get(Abend, 1)
    if zeile is None:
        return None
    spalte, bedingung = _abendquelle(zeile)
    vorleser: str | None = None
    if zeile.lesung_id is None:
        frage = select(func.octet_length(spalte), Geschichte.dauer_ms).where(bedingung)
    else:
        frage = select(func.octet_length(spalte), Lesung.dauer_ms).where(bedingung)
        vorleser = await sitzung.scalar(select(Lesung.vorleser).where(bedingung))
    gefunden = (await sitzung.execute(frage)).one_or_none()
    g = await sitzung.get(Geschichte, zeile.geschichte_id)
    if gefunden is None or gefunden[0] is None or g is None:
        return None
    groesse, dauer_ms = gefunden
    if zeile.sha256 is None or zeile.groesse != groesse:
        # Postgres rechnet selbst: Der Ton muss dafuer nicht herueber.
        zeile.sha256 = await sitzung.scalar(
            select(func.encode(func.sha256(spalte), "hex")).where(bedingung)
        )
        zeile.groesse = groesse
        await sitzung.flush()
    titel = g.titel or g.thema
    return Abendstand(
        geschichte_id=zeile.geschichte_id,
        lesung_id=zeile.lesung_id,
        titel=titel,
        vorleser=vorleser,
        gewaehlt=zeile.geaendert,
        datei=AbendDatei(
            id=str(zeile.lesung_id or zeile.geschichte_id),
            sha256=zeile.sha256 or "",
            bytes=groesse,
            dauer_ms=dauer_ms or 0,
            titel=titel,
        ),
    )


async def abendquelle(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID | None
) -> tuple[bool, bool | None]:
    """Fuer dienst.pruefe_abendwahl: Hat die Geschichte Ton, gehoert die Lesung dazu?"""
    ton = await sitzung.scalar(
        select(func.octet_length(Geschichte.ton)).where(Geschichte.id == geschichte_id)
    )
    await hole(sitzung, geschichte_id)
    if lesung_id is None:
        return ton is not None, None
    zu = await sitzung.scalar(select(Lesung.geschichte_id).where(Lesung.id == lesung_id))
    return ton is not None, zu == geschichte_id


async def waehle_abend(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID | None
) -> None:
    werte = {
        "geschichte_id": geschichte_id,
        "lesung_id": lesung_id,
        "sha256": None,
        "groesse": None,
    }
    zeile = await sitzung.get(Abend, 1)
    if zeile is None:
        sitzung.add(Abend(id=1, **werte))
    else:
        for feld, wert in werte.items():
            setattr(zeile, feld, wert)
        zeile.geaendert = dt.datetime.now(dt.UTC)
    await sitzung.flush()


async def vergiss_abend(sitzung: AsyncSession) -> None:
    await sitzung.execute(delete(Abend))


async def abendton(sitzung: AsyncSession, datei_id: str) -> bytes | None:
    """Der Ton der Abendgeschichte, wenn ``datei_id`` gerade die Auswahl ist."""
    stand = await abend(sitzung)
    if stand is None or stand.datei.id != datei_id:
        return None
    zeile = await sitzung.get(Abend, 1)
    assert zeile is not None
    spalte, bedingung = _abendquelle(zeile)
    daten: bytes | None = await sitzung.scalar(select(spalte).where(bedingung))
    return daten


async def abendangebot(
    sitzung: AsyncSession,
) -> list[tuple[uuid.UUID, uuid.UUID | None, str, str | None, int]]:
    """Alles, was Ton hat: je Geschichte die KI-Stimme, dann jede Lesung.

    Neueste Geschichte zuerst - die von heute will man meist auch heute hoeren.
    """
    vertont = await sitzung.execute(
        select(Geschichte.id, Geschichte.titel, Geschichte.thema, Geschichte.dauer_ms)
        .where(Geschichte.ton.is_not(None))
        .order_by(Geschichte.angelegt.desc())
    )
    gelesen = await sitzung.execute(
        select(Lesung.geschichte_id, Lesung.id, Lesung.vorleser, Lesung.dauer_ms).order_by(
            Lesung.angelegt
        )
    )
    titel = {
        g.id: g.titel or g.thema
        for g in (await sitzung.execute(select(Geschichte.id, Geschichte.titel, Geschichte.thema)))
    }
    reihenfolge = {
        g.id: i
        for i, g in enumerate(
            await sitzung.execute(select(Geschichte.id).order_by(Geschichte.angelegt.desc()))
        )
    }
    angebot: list[tuple[int, int, tuple[uuid.UUID, uuid.UUID | None, str, str | None, int]]] = []
    for g in vertont:
        angebot.append(
            (reihenfolge[g.id], 0, (g.id, None, g.titel or g.thema, None, g.dauer_ms or 0))
        )
    for n, x in enumerate(gelesen):
        angebot.append(
            (
                reihenfolge[x.geschichte_id],
                n + 1,
                (x.geschichte_id, x.id, titel[x.geschichte_id], x.vorleser, x.dauer_ms),
            )
        )
    return [eintrag for _, _, eintrag in sorted(angebot, key=lambda e: (e[0], e[1]))]
