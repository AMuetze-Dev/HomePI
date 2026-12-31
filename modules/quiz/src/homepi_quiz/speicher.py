"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen.

Kein einziges if, das eine Fachregel abbildet - solche gehoeren in dienst.py.
Erlaubt sind nur Pruefungen, die die Datenbank selbst beantwortet: ob ein
Datensatz existiert, ob ein Name in der Runde schon belegt ist.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import (
    BigInteger,
    Select,
    String,
    cast,
    delete,
    func,
    literal,
    literal_column,
    or_,
    select,
    true,
    union_all,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .modelle import (
    Antwort,
    Bild,
    Buzzer,
    Buzzerstart,
    Buzzerwertung,
    Frage,
    Freigabe,
    Herkunft,
    Jokereinsatz,
    Jokergabe,
    Katalog,
    Korrektur,
    Medium,
    Moderation,
    OhneLeitung,
    Runde,
    Rundeneinstellung,
    Rundenjoker,
    Spieler,
    Team,
    Teammitglied,
    Verweis,
    Vorrat,
)
from .schemas import FrageEingabe, KatalogEingabe

# ------------------------------------------------------------- Kataloge


async def kataloge(sitzung: AsyncSession) -> list[tuple[Katalog, int]]:
    alle = union_all(
        select(Frage.katalog_id.label("katalog_id")),
        select(Verweis.katalog_id.label("katalog_id")),
    ).subquery()
    anzahl = (
        select(alle.c.katalog_id, func.count().label("n")).group_by(alle.c.katalog_id).subquery()
    )
    ergebnis = await sitzung.execute(
        select(Katalog, func.coalesce(anzahl.c.n, 0))
        .outerjoin(anzahl, anzahl.c.katalog_id == Katalog.id)
        .where(Katalog.id.not_in(_eigene_kataloge()))
        .order_by(Katalog.titel)
    )
    return [(katalog, int(n)) for katalog, n in ergebnis.all()]


def _eigene_kataloge() -> Select[uuid.UUID]:
    # Ein Quiz, das jemand ohne Konto zu seiner Runde hochgeladen hat, gehoert
    # dieser Runde - nicht in die Liste, aus der alle anderen waehlen.
    return (
        select(Runde.katalog_id)
        .join(Moderation, Moderation.runde_id == Runde.id)
        .where(Moderation.eigener_katalog.is_(True))
    )


async def freie_kataloge(sitzung: AsyncSession) -> list[tuple[Katalog, int]]:
    frei = set(await sitzung.scalars(select(Freigabe.katalog_id)))
    return [(k, n) for k, n in await kataloge(sitzung) if k.id in frei]


async def freigaben(sitzung: AsyncSession) -> set[uuid.UUID]:
    return set(await sitzung.scalars(select(Freigabe.katalog_id)))


async def ist_frei(sitzung: AsyncSession, katalog_id: uuid.UUID) -> bool:
    return await sitzung.get(Freigabe, katalog_id) is not None


async def freigeben(sitzung: AsyncSession, katalog_id: uuid.UUID, frei: bool) -> None:
    await sitzung.execute(delete(Freigabe).where(Freigabe.katalog_id == katalog_id))
    if frei:
        sitzung.add(Freigabe(katalog_id=katalog_id))
    await sitzung.flush()


async def katalog(sitzung: AsyncSession, katalog_id: uuid.UUID) -> Katalog:
    eintrag = await sitzung.get(Katalog, katalog_id)
    if eintrag is None:
        raise dienst.KatalogUnbekannt("Diesen Fragenkatalog gibt es nicht.")
    return eintrag


async def katalog_anlegen(sitzung: AsyncSession, eingabe: KatalogEingabe) -> Katalog:
    eintrag = Katalog(**eingabe.model_dump())
    sitzung.add(eintrag)
    await sitzung.flush()
    await sitzung.refresh(eintrag)
    return eintrag


async def katalog_aendern(sitzung: AsyncSession, eintrag: Katalog, eingabe: KatalogEingabe) -> None:
    eintrag.titel = eingabe.titel
    eintrag.beschreibung = eingabe.beschreibung
    await sitzung.flush()
    await sitzung.refresh(eintrag)


async def katalog_loeschen(sitzung: AsyncSession, eintrag: Katalog) -> None:
    await sitzung.delete(eintrag)
    await sitzung.flush()


async def laufende_runden_mit(sitzung: AsyncSession, katalog_id: uuid.UUID) -> int:
    return int(
        await sitzung.scalar(
            select(func.count())
            .select_from(Runde)
            .where(Runde.katalog_id == katalog_id, Runde.status != "beendet")
        )
        or 0
    )


# ------------------------------------------------------------- Fragen


async def fragen(sitzung: AsyncSession, katalog_id: uuid.UUID) -> list[Frage]:
    ergebnis = await sitzung.execute(
        select(Frage).where(Frage.katalog_id == katalog_id).order_by(Frage.position, Frage.angelegt)
    )
    return list(ergebnis.scalars())


async def mit_bild(sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
    if not frage_ids:
        return set()
    ergebnis = await sitzung.execute(select(Bild.frage_id).where(Bild.frage_id.in_(frage_ids)))
    return set(ergebnis.scalars())


async def frage(sitzung: AsyncSession, frage_id: uuid.UUID) -> Frage:
    eintrag = await sitzung.get(Frage, frage_id)
    if eintrag is None:
        raise dienst.FrageUnbekannt("Diese Frage gibt es nicht.")
    return eintrag


def _felder(eingabe: FrageEingabe) -> dict[str, Any]:
    return {
        "text": eingabe.text,
        "kategorie": eingabe.kategorie,
        "punkte": eingabe.punkte,
        "zeitlimit": eingabe.zeitlimit,
        "daten": eingabe.daten.model_dump(mode="json"),
    }


async def naechste_position(sitzung: AsyncSession, katalog_id: uuid.UUID) -> int:
    """Hinter die letzte eigene Frage UND hinter den letzten Verweis."""
    eigene = await sitzung.scalar(
        select(func.max(Frage.position)).where(Frage.katalog_id == katalog_id)
    )
    verlinkte = await sitzung.scalar(
        select(func.max(Verweis.position)).where(Verweis.katalog_id == katalog_id)
    )
    return max(eigene or 0, verlinkte or 0) + 1


async def frage_anlegen(
    sitzung: AsyncSession, katalog_id: uuid.UUID, eingabe: FrageEingabe
) -> Frage:
    position = await naechste_position(sitzung, katalog_id)
    eintrag = Frage(katalog_id=katalog_id, position=position, **_felder(eingabe))
    sitzung.add(eintrag)
    await sitzung.flush()
    await sitzung.refresh(eintrag)
    return eintrag


async def frage_kopieren(sitzung: AsyncSession, quelle: Frage, text: str) -> Frage:
    """Kopie direkt hinter dem Original - samt Bild und Medien."""
    await sitzung.execute(
        update(Frage)
        .where(Frage.katalog_id == quelle.katalog_id, Frage.position > quelle.position)
        .values(position=Frage.position + 1)
    )
    await sitzung.execute(
        update(Verweis)
        .where(Verweis.katalog_id == quelle.katalog_id, Verweis.position > quelle.position)
        .values(position=Verweis.position + 1)
    )
    return await kopie_anlegen(sitzung, quelle, quelle.katalog_id, quelle.position + 1, text)


async def kopie_anlegen(
    sitzung: AsyncSession, quelle: Frage, katalog_id: uuid.UUID, position: int, text: str
) -> Frage:
    """Eine eigenstaendige Kopie an gegebener Stelle - samt Bild und Medien."""
    kopie = Frage(
        katalog_id=katalog_id,
        position=position,
        text=text,
        kategorie=quelle.kategorie,
        punkte=quelle.punkte,
        zeitlimit=quelle.zeitlimit,
        daten=quelle.daten,
    )
    sitzung.add(kopie)
    await sitzung.flush()
    bild = await sitzung.get(Bild, quelle.id)
    if bild is not None:
        sitzung.add(Bild(frage_id=kopie.id, mime=bild.mime, inhalt=bild.inhalt))
    medien = await sitzung.execute(select(Medium).where(Medium.frage_id == quelle.id))
    for medium in medien.scalars():
        sitzung.add(
            Medium(
                frage_id=kopie.id,
                schluessel=medium.schluessel,
                mime=medium.mime,
                inhalt=medium.inhalt,
            )
        )
    await sitzung.flush()
    await sitzung.refresh(kopie)
    return kopie


async def frage_aendern(sitzung: AsyncSession, eintrag: Frage, eingabe: FrageEingabe) -> None:
    for feld, wert in _felder(eingabe).items():
        setattr(eintrag, feld, wert)
    await sitzung.flush()
    await sitzung.refresh(eintrag)


async def frage_loeschen(sitzung: AsyncSession, eintrag: Frage) -> None:
    await sitzung.delete(eintrag)
    await sitzung.flush()


async def reihenfolge_setzen(
    sitzung: AsyncSession, katalog_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> None:
    # Jede Kennung ist entweder eine eigene Frage oder ein Verweis - beide
    # Aktualisierungen laufen, eine davon trifft.
    for position, frage_id in enumerate(ids, start=1):
        await sitzung.execute(
            update(Frage)
            .where(Frage.id == frage_id, Frage.katalog_id == katalog_id)
            .values(position=position)
        )
        await sitzung.execute(
            update(Verweis)
            .where(Verweis.frage_id == frage_id, Verweis.katalog_id == katalog_id)
            .values(position=position)
        )
    await sitzung.flush()


async def bild(sitzung: AsyncSession, frage_id: uuid.UUID) -> Bild | None:
    return await sitzung.get(Bild, frage_id)


async def bild_setzen(sitzung: AsyncSession, frage_id: uuid.UUID, mime: str, inhalt: bytes) -> None:
    await sitzung.execute(
        insert(Bild)
        .values(frage_id=frage_id, mime=mime, inhalt=inhalt)
        .on_conflict_do_update(
            index_elements=[Bild.frage_id], set_={"mime": mime, "inhalt": inhalt}
        )
    )


async def bild_loeschen(sitzung: AsyncSession, frage_id: uuid.UUID) -> None:
    await sitzung.execute(delete(Bild).where(Bild.frage_id == frage_id))


# ------------------------------------------------------------- Runden


async def runden(sitzung: AsyncSession) -> list[tuple[Runde, str, int]]:
    anzahl = select(Spieler.runde_id, func.count().label("n")).group_by(Spieler.runde_id).subquery()
    ergebnis = await sitzung.execute(
        select(Runde, Katalog.titel, func.coalesce(anzahl.c.n, 0))
        .join(Katalog, Katalog.id == Runde.katalog_id)
        .outerjoin(anzahl, anzahl.c.runde_id == Runde.id)
        .order_by(Runde.angelegt.desc())
    )
    return [(runde, titel, int(n)) for runde, titel, n in ergebnis.all()]


async def runde_anlegen(sitzung: AsyncSession, katalog_id: uuid.UUID) -> Runde:
    # Ein Zusammenstoss bei 31^6 Codes ist selten, aber nicht unmoeglich. Die
    # Datenbank entscheidet ueber die Eindeutigkeit; hier wird nur neu
    # gewuerfelt. Ein Savepoint, damit ein Fehlschlag nicht die ganze
    # Anfrage mitreisst.
    for _ in range(5):
        eintrag = Runde(code=dienst.neuer_rundencode(), katalog_id=katalog_id, erledigt=[])
        try:
            async with sitzung.begin_nested():
                sitzung.add(eintrag)
                await sitzung.flush()
        except IntegrityError:
            continue
        await sitzung.refresh(eintrag)
        return eintrag
    raise RuntimeError("Kein freier Rundencode gefunden")  # pragma: no cover


async def runde(sitzung: AsyncSession, runde_id: uuid.UUID) -> Runde:
    eintrag = await sitzung.get(Runde, runde_id)
    if eintrag is None:
        raise dienst.RundeUnbekannt("Diese Runde gibt es nicht.")
    return eintrag


async def runde_mit_code(sitzung: AsyncSession, code: str) -> Runde:
    eintrag = await sitzung.scalar(select(Runde).where(Runde.code == code))
    if eintrag is None:
        raise dienst.RundeUnbekannt("Zu diesem Code gibt es keine Runde.")
    return eintrag


async def runde_loeschen(sitzung: AsyncSession, eintrag: Runde) -> None:
    await sitzung.delete(eintrag)
    await sitzung.flush()


async def anzahl_laufend(sitzung: AsyncSession) -> int:
    return int(
        await sitzung.scalar(
            select(func.count()).select_from(Runde).where(Runde.status == "laeuft")
        )
        or 0
    )


async def speichern(sitzung: AsyncSession, eintrag: object) -> None:
    sitzung.add(eintrag)
    await sitzung.flush()


# ------------------------------------------------------------- Spieler


async def spieler_der_runde(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Spieler]:
    ergebnis = await sitzung.execute(
        select(Spieler).where(Spieler.runde_id == runde_id).order_by(Spieler.beigetreten)
    )
    return list(ergebnis.scalars())


async def anzahl_spieler(sitzung: AsyncSession, runde_id: uuid.UUID) -> int:
    return int(
        await sitzung.scalar(
            select(func.count()).select_from(Spieler).where(Spieler.runde_id == runde_id)
        )
        or 0
    )


async def spieler_anlegen(
    sitzung: AsyncSession, runde_id: uuid.UUID, name: str, schluessel: str, token_hash: str
) -> Spieler:
    eintrag = Spieler(runde_id=runde_id, name=name, schluessel=schluessel, token_hash=token_hash)
    try:
        async with sitzung.begin_nested():
            sitzung.add(eintrag)
            await sitzung.flush()
    except IntegrityError as fehler:
        # Die Datenbank ist die einzige Stelle, die das zuverlaessig weiss -
        # eine Vorabpruefung waere ein Rennen zwischen zwei Beitritten.
        raise dienst.NameVergeben(
            f"„{name}“ spielt in dieser Runde schon mit. Wähle einen anderen Namen."
        ) from fehler
    await sitzung.refresh(eintrag)
    return eintrag


async def spieler_mit_token(
    sitzung: AsyncSession, runde_id: uuid.UUID, token_hash: str
) -> Spieler | None:
    return await sitzung.scalar(
        select(Spieler).where(Spieler.runde_id == runde_id, Spieler.token_hash == token_hash)
    )


async def spieler_mit_name(
    sitzung: AsyncSession, runde_id: uuid.UUID, schluessel: str
) -> Spieler | None:
    return await sitzung.scalar(
        select(Spieler).where(Spieler.runde_id == runde_id, Spieler.schluessel == schluessel)
    )


async def spieler(sitzung: AsyncSession, runde_id: uuid.UUID, spieler_id: uuid.UUID) -> Spieler:
    eintrag = await sitzung.get(Spieler, spieler_id)
    if eintrag is None or eintrag.runde_id != runde_id:
        raise dienst.SpielerUnbekannt("Diesen Spieler gibt es in der Runde nicht.")
    return eintrag


async def spieler_loeschen(sitzung: AsyncSession, eintrag: Spieler) -> None:
    await sitzung.delete(eintrag)
    await sitzung.flush()


# ------------------------------------------------------------- Antworten


async def antworten(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID
) -> list[Antwort]:
    ergebnis = await sitzung.execute(
        select(Antwort).where(Antwort.runde_id == runde_id, Antwort.frage_id == frage_id)
    )
    return list(ergebnis.scalars())


async def antwort_von(
    sitzung: AsyncSession, spieler_id: uuid.UUID, frage_id: uuid.UUID
) -> Antwort | None:
    return await sitzung.scalar(
        select(Antwort).where(Antwort.spieler_id == spieler_id, Antwort.frage_id == frage_id)
    )


async def antwort_speichern(
    sitzung: AsyncSession,
    runde_id: uuid.UUID,
    frage_id: uuid.UUID,
    spieler_id: uuid.UUID,
    wert: dict[str, object],
    eingeloggt: bool,
) -> None:
    await sitzung.execute(
        insert(Antwort)
        .values(
            id=uuid.uuid4(),
            runde_id=runde_id,
            frage_id=frage_id,
            spieler_id=spieler_id,
            wert=wert,
            eingeloggt=eingeloggt,
        )
        .on_conflict_do_update(
            constraint="uq_quiz_antwort", set_={"wert": wert, "eingeloggt": eingeloggt}
        )
    )


async def antwort(sitzung: AsyncSession, runde_id: uuid.UUID, antwort_id: uuid.UUID) -> Antwort:
    eintrag = await sitzung.get(Antwort, antwort_id)
    if eintrag is None or eintrag.runde_id != runde_id:
        raise dienst.AntwortUnbekannt("Diese Antwort gibt es in der Runde nicht.")
    return eintrag


async def abgegeben(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID
) -> set[uuid.UUID]:
    """Wer fertig ist. Ein Entwurf zaehlt nicht."""
    return set(
        await sitzung.scalars(
            select(Antwort.spieler_id).where(
                Antwort.runde_id == runde_id, Antwort.frage_id == frage_id, Antwort.eingeloggt
            )
        )
    )


async def anzahl_antworten(sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID) -> int:
    return int(
        await sitzung.scalar(
            select(func.count())
            .select_from(Antwort)
            .where(
                Antwort.runde_id == runde_id,
                Antwort.frage_id == frage_id,
                # Ein Entwurf zaehlt beim Aufloesen, aber noch nicht als Antwort.
                Antwort.eingeloggt,
            )
        )
        or 0
    )


# ------------------------------------------------------------- Buzzer


async def druecke(sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID) -> list[Buzzer]:
    ergebnis = await sitzung.execute(
        select(Buzzer)
        .where(Buzzer.runde_id == runde_id, Buzzer.frage_id == frage_id)
        .order_by(Buzzer.reihe)
    )
    return list(ergebnis.scalars())


async def druecken(
    sitzung: AsyncSession,
    runde_id: uuid.UUID,
    frage_id: uuid.UUID,
    spieler_id: uuid.UUID,
    *,
    wertung_ms: int,
    verstrichen_ms: int,
) -> None:
    try:
        async with sitzung.begin_nested():
            druck = Buzzer(runde_id=runde_id, frage_id=frage_id, spieler_id=spieler_id)
            sitzung.add(druck)
            await sitzung.flush()
            sitzung.add(
                Buzzerwertung(
                    buzzer_id=druck.id, wertung_ms=wertung_ms, verstrichen_ms=verstrichen_ms
                )
            )
            await sitzung.flush()
    except IntegrityError as fehler:
        raise dienst.AntwortNichtMoeglich("Du hast schon gebuzzert.") from fehler


async def wertungen(
    sitzung: AsyncSession, buzzer_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Buzzerwertung]:
    if not buzzer_ids:
        return {}
    ergebnis = await sitzung.scalars(
        select(Buzzerwertung).where(Buzzerwertung.buzzer_id.in_(buzzer_ids))
    )
    return {w.buzzer_id: w for w in ergebnis}


async def buzzerstart(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID
) -> dt.datetime | None:
    eintrag = await sitzung.get(Buzzerstart, (runde_id, frage_id))
    return eintrag.offen_seit if eintrag else None


async def buzzerstart_setzen(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID, offen_seit: dt.datetime
) -> None:
    await sitzung.execute(
        insert(Buzzerstart)
        .values(runde_id=runde_id, frage_id=frage_id, offen_seit=offen_seit)
        .on_conflict_do_update(
            index_elements=[Buzzerstart.runde_id, Buzzerstart.frage_id],
            set_={"offen_seit": offen_seit},
        )
    )


async def buzzerstart_loeschen(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID
) -> None:
    await sitzung.execute(
        delete(Buzzerstart).where(
            Buzzerstart.runde_id == runde_id, Buzzerstart.frage_id == frage_id
        )
    )


async def buzzer_loeschen(sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID) -> None:
    await sitzung.execute(
        delete(Buzzer).where(Buzzer.runde_id == runde_id, Buzzer.frage_id == frage_id)
    )


# ------------------------------------------------------------- Punkte


async def punktestaende(sitzung: AsyncSession, runde_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """Summe aus bewerteten Antworten, Buzzer-Urteilen und Korrekturen."""
    staende: dict[uuid.UUID, int] = {}
    for tabelle in (Antwort, Buzzer, Korrektur):
        ergebnis = await sitzung.execute(
            select(tabelle.spieler_id, func.coalesce(func.sum(tabelle.punkte), 0))
            .where(tabelle.runde_id == runde_id)
            .group_by(tabelle.spieler_id)
        )
        for spieler_id, summe in ergebnis.all():
            staende[spieler_id] = staende.get(spieler_id, 0) + int(summe or 0)
    return staende


async def korrektur_anlegen(
    sitzung: AsyncSession, runde_id: uuid.UUID, spieler_id: uuid.UUID, punkte: int, grund: str
) -> None:
    sitzung.add(Korrektur(runde_id=runde_id, spieler_id=spieler_id, punkte=punkte, grund=grund))
    await sitzung.flush()


# ------------------------------------------------------------- Medien


async def medien_von(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    if not frage_ids:
        return {}
    ergebnis = await sitzung.execute(
        select(Medium.frage_id, Medium.schluessel)
        .where(Medium.frage_id.in_(frage_ids))
        .order_by(Medium.schluessel)
    )
    medien: dict[uuid.UUID, list[str]] = {}
    for frage_id, schluessel in ergebnis.all():
        medien.setdefault(frage_id, []).append(schluessel)
    return medien


async def medium(sitzung: AsyncSession, frage_id: uuid.UUID, schluessel: str) -> Medium | None:
    return await sitzung.get(Medium, (frage_id, schluessel))


async def medium_setzen(
    sitzung: AsyncSession, frage_id: uuid.UUID, schluessel: str, mime: str, inhalt: bytes
) -> None:
    await sitzung.execute(
        insert(Medium)
        .values(frage_id=frage_id, schluessel=schluessel, mime=mime, inhalt=inhalt)
        .on_conflict_do_update(
            index_elements=[Medium.frage_id, Medium.schluessel],
            set_={"mime": mime, "inhalt": inhalt},
        )
    )


async def medium_loeschen(sitzung: AsyncSession, frage_id: uuid.UUID, schluessel: str) -> None:
    await sitzung.execute(
        delete(Medium).where(Medium.frage_id == frage_id, Medium.schluessel == schluessel)
    )


async def alle_medien(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, dict[str, tuple[str, bytes]]]:
    """Fuer den Export: Bild und weitere Medien mit Inhalt."""
    ergebnis: dict[uuid.UUID, dict[str, tuple[str, bytes]]] = {i: {} for i in frage_ids}
    if not frage_ids:
        return ergebnis
    for bild_ in await sitzung.scalars(select(Bild).where(Bild.frage_id.in_(frage_ids))):
        ergebnis[bild_.frage_id]["bild"] = (bild_.mime, bild_.inhalt)
    for eintrag in await sitzung.scalars(select(Medium).where(Medium.frage_id.in_(frage_ids))):
        ergebnis[eintrag.frage_id][eintrag.schluessel] = (eintrag.mime, eintrag.inhalt)
    return ergebnis


# ------------------------------------------------------------- Teams


async def teams(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Team]:
    ergebnis = await sitzung.execute(
        select(Team).where(Team.runde_id == runde_id).order_by(Team.angelegt, Team.name)
    )
    return list(ergebnis.scalars())


async def team_anlegen(
    sitzung: AsyncSession, runde_id: uuid.UUID, name: str, schluessel: str
) -> Team:
    eintrag = Team(runde_id=runde_id, name=name, schluessel=schluessel)
    try:
        async with sitzung.begin_nested():
            sitzung.add(eintrag)
            await sitzung.flush()
    except IntegrityError as fehler:
        raise dienst.TeamVergeben(f"Ein Team „{name}“ gibt es in dieser Runde schon.") from fehler
    return eintrag


async def team(sitzung: AsyncSession, runde_id: uuid.UUID, team_id: uuid.UUID) -> Team:
    eintrag = await sitzung.get(Team, team_id)
    if eintrag is None or eintrag.runde_id != runde_id:
        raise dienst.TeamUnbekannt("Dieses Team gibt es in der Runde nicht.")
    return eintrag


async def team_loeschen(sitzung: AsyncSession, eintrag: Team) -> None:
    await sitzung.delete(eintrag)
    await sitzung.flush()


async def mitgliedschaften(
    sitzung: AsyncSession, runde_id: uuid.UUID
) -> dict[uuid.UUID, uuid.UUID]:
    ergebnis = await sitzung.execute(
        select(Teammitglied.spieler_id, Teammitglied.team_id)
        .join(Team, Team.id == Teammitglied.team_id)
        .where(Team.runde_id == runde_id)
    )
    return {spieler_id: team_id for spieler_id, team_id in ergebnis.all()}


async def team_setzen(
    sitzung: AsyncSession, spieler_id: uuid.UUID, team_id: uuid.UUID | None
) -> None:
    await sitzung.execute(delete(Teammitglied).where(Teammitglied.spieler_id == spieler_id))
    if team_id is not None:
        sitzung.add(Teammitglied(spieler_id=spieler_id, team_id=team_id))
    await sitzung.flush()


# ------------------------------------------------------------- Auswertung


async def alle_antworten(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Antwort]:
    return list(await sitzung.scalars(select(Antwort).where(Antwort.runde_id == runde_id)))


async def alle_druecke(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Buzzer]:
    return list(
        await sitzung.scalars(
            select(Buzzer).where(Buzzer.runde_id == runde_id).order_by(Buzzer.reihe)
        )
    )


# ------------------------------------------------------------- Moderation


async def moderation(sitzung: AsyncSession, runde_id: uuid.UUID) -> Moderation | None:
    return await sitzung.get(Moderation, runde_id)


async def moderation_mit_hash(sitzung: AsyncSession, code_hash: str) -> Moderation | None:
    return await sitzung.scalar(select(Moderation).where(Moderation.code_hash == code_hash))


async def moderation_setzen(
    sitzung: AsyncSession,
    runde_id: uuid.UUID,
    code_hash: str,
    *,
    ohne_konto: bool = False,
    eigener_katalog: bool = False,
) -> None:
    await sitzung.execute(
        insert(Moderation)
        .values(
            runde_id=runde_id,
            code_hash=code_hash,
            ohne_konto=ohne_konto,
            eigener_katalog=eigener_katalog,
        )
        .on_conflict_do_update(index_elements=[Moderation.runde_id], set_={"code_hash": code_hash})
    )


async def offene_ohne_konto(sitzung: AsyncSession) -> int:
    """Runden ohne Konto, die noch Platz belegen - auch beendete.

    Bis zum Aufraeumen nach zwei Ruhetagen liegt ihr Katalog in der
    Datenbank. Zaehlten nur laufende, liesse sich mit "starten, beenden,
    starten" beliebig viel ablegen (Sicherheitspruefung am 03.12.2026).
    """
    return int(
        await sitzung.scalar(
            select(func.count())
            .select_from(Moderation)
            .join(Runde, Runde.id == Moderation.runde_id)
            .where(Moderation.ohne_konto.is_(True))
        )
        or 0
    )


async def abgelaufene(
    sitzung: AsyncSession, grenze: dt.datetime
) -> list[tuple[uuid.UUID, uuid.UUID, bool]]:
    """(runde_id, katalog_id, eigener_katalog) jeder Runde ohne Konto, die
    seit ``grenze`` ruht."""
    ergebnis = await sitzung.execute(
        select(Runde.id, Runde.katalog_id, Moderation.eigener_katalog)
        .join(Moderation, Moderation.runde_id == Runde.id)
        .where(Moderation.ohne_konto.is_(True), Moderation.zuletzt_aktiv < grenze)
    )
    return [(r, k, bool(e)) for r, k, e in ergebnis.all()]


async def runde_und_katalog_loeschen(
    sitzung: AsyncSession, runde_id: uuid.UUID, katalog_id: uuid.UUID | None
) -> None:
    await sitzung.execute(delete(Runde).where(Runde.id == runde_id))
    if katalog_id is not None:
        await sitzung.execute(delete(Katalog).where(Katalog.id == katalog_id))
    await sitzung.flush()


# ------------------------------------------------------------- Verweise


async def verweise(
    sitzung: AsyncSession, katalog_id: uuid.UUID
) -> list[tuple[Verweis, Frage, Katalog]]:
    """Die Verweise eines Katalogs - mit der Frage und ihrem Quellkatalog."""
    ergebnis = await sitzung.execute(
        select(Verweis, Frage, Katalog)
        .join(Frage, Frage.id == Verweis.frage_id)
        .join(Katalog, Katalog.id == Frage.katalog_id)
        .where(Verweis.katalog_id == katalog_id)
        .order_by(Verweis.position)
    )
    return [(v, f, k) for v, f, k in ergebnis.all()]


async def verweise_auf(sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]) -> list[Verweis]:
    if not frage_ids:
        return []
    return list(await sitzung.scalars(select(Verweis).where(Verweis.frage_id.in_(frage_ids))))


async def fragen_herkunft(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]
) -> list[tuple[uuid.UUID, uuid.UUID, bool]]:
    """(Frage, ihr Katalog, gehoert einer Runde ohne Konto) - fuer das Verlinken."""
    ergebnis = await sitzung.execute(
        select(Frage.id, Frage.katalog_id, Frage.katalog_id.in_(_eigene_kataloge())).where(
            Frage.id.in_(frage_ids)
        )
    )
    return [(fid, kid, bool(eigener)) for fid, kid, eigener in ergebnis.all()]


async def verweise_anlegen(
    sitzung: AsyncSession, katalog_id: uuid.UUID, frage_ids: Sequence[uuid.UUID]
) -> None:
    start = await naechste_position(sitzung, katalog_id)
    for versatz, frage_id in enumerate(frage_ids):
        sitzung.add(Verweis(katalog_id=katalog_id, frage_id=frage_id, position=start + versatz))
    await sitzung.flush()


async def verweis_loeschen(
    sitzung: AsyncSession, katalog_id: uuid.UUID, frage_id: uuid.UUID
) -> None:
    await sitzung.execute(
        delete(Verweis).where(Verweis.katalog_id == katalog_id, Verweis.frage_id == frage_id)
    )
    await sitzung.flush()


async def herkunft_setzen(sitzung: AsyncSession, frage_id: uuid.UUID, quelle: str) -> None:
    sitzung.add(Herkunft(frage_id=frage_id, quelle=quelle[:120]))
    await sitzung.flush()


async def herkuenfte(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Herkunft]:
    if not frage_ids:
        return {}
    eintraege = await sitzung.scalars(select(Herkunft).where(Herkunft.frage_id.in_(frage_ids)))
    return {h.frage_id: h for h in eintraege}


async def antworten_umhaengen(
    sitzung: AsyncSession, katalog_id: uuid.UUID, alt: uuid.UUID, neu: uuid.UUID
) -> None:
    """Alles, was Runden dieses Katalogs an der alten Frage festhalten, an die neue."""
    runden = select(Runde.id).where(Runde.katalog_id == katalog_id)
    await sitzung.execute(
        update(Antwort)
        .where(Antwort.frage_id == alt, Antwort.runde_id.in_(runden))
        .values(frage_id=neu)
    )
    await sitzung.execute(
        update(Buzzer)
        .where(Buzzer.frage_id == alt, Buzzer.runde_id.in_(runden))
        .values(frage_id=neu)
    )
    await sitzung.execute(
        update(Runde)
        .where(Runde.frage_id == alt, Runde.katalog_id == katalog_id)
        .values(frage_id=neu)
    )
    await sitzung.execute(
        update(Jokereinsatz)
        .where(Jokereinsatz.frage_id == alt, Jokereinsatz.runde_id.in_(runden))
        .values(frage_id=neu)
    )
    await sitzung.flush()


async def runden_von(sitzung: AsyncSession, katalog_id: uuid.UUID) -> list[Runde]:
    return list(await sitzung.scalars(select(Runde).where(Runde.katalog_id == katalog_id)))


# ------------------------------------------------------------- Gespielt


async def zuletzt_gespielt(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID], ausser: uuid.UUID | None
) -> dict[uuid.UUID, dt.datetime]:
    """Wann eine Frage zuletzt in einer Runde aufgeloest wurde - ueber alle
    Runden und Kataloge, auch ueber Verweise. Die Runde ``ausser`` zaehlt
    nicht: in ihr ist "schon gespielt" etwas anderes."""
    if not frage_ids:
        return {}
    eintrag = func.jsonb_array_elements_text(Runde.erledigt).table_valued("value").alias("e")
    abfrage = (
        select(eintrag.c.value, func.max(Runde.angelegt))
        .select_from(Runde)
        .join(eintrag, true())
        .where(eintrag.c.value.in_([str(f) for f in frage_ids]))
        .group_by(eintrag.c.value)
    )
    if ausser is not None:
        abfrage = abfrage.where(Runde.id != ausser)
    ergebnis = await sitzung.execute(abfrage)
    return {uuid.UUID(wert): zeit for wert, zeit in ergebnis.all()}


# ------------------------------------------------------------- Joker


async def rundenjoker(sitzung: AsyncSession, runde_id: uuid.UUID) -> set[str]:
    return set(
        await sitzung.scalars(select(Rundenjoker.joker).where(Rundenjoker.runde_id == runde_id))
    )


async def rundenjoker_arten(sitzung: AsyncSession, runde_id: uuid.UUID) -> dict[str, bool]:
    """Joker der Runde -> ob ihn jeder zu Beginn bekommt."""
    ergebnis = await sitzung.execute(
        select(Rundenjoker.joker, Rundenjoker.start).where(Rundenjoker.runde_id == runde_id)
    )
    return {joker: start for joker, start in ergebnis.all()}


async def rundenjoker_setzen(
    sitzung: AsyncSession,
    runde_id: uuid.UUID,
    kennungen: Sequence[str],
    verdienen: Sequence[str] = (),
) -> None:
    await sitzung.execute(delete(Rundenjoker).where(Rundenjoker.runde_id == runde_id))
    sitzung.add_all(Rundenjoker(runde_id=runde_id, joker=k, start=True) for k in kennungen)
    sitzung.add_all(Rundenjoker(runde_id=runde_id, joker=k, start=False) for k in verdienen)
    await sitzung.flush()


async def jokergaben(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Jokergabe]:
    return list(
        await sitzung.scalars(
            select(Jokergabe)
            .where(Jokergabe.runde_id == runde_id)
            .order_by(Jokergabe.angelegt, Jokergabe.id)
        )
    )


async def joker_schenken(
    sitzung: AsyncSession,
    runde_id: uuid.UUID,
    kennung: str,
    spieler_id: uuid.UUID,
    team_id: uuid.UUID | None,
) -> None:
    sitzung.add(Jokergabe(runde_id=runde_id, joker=kennung, spieler_id=spieler_id, team_id=team_id))
    await sitzung.flush()


async def jokergabe_loeschen(
    sitzung: AsyncSession, runde_id: uuid.UUID, gabe_id: uuid.UUID
) -> bool:
    ergebnis = await sitzung.execute(
        delete(Jokergabe).where(Jokergabe.runde_id == runde_id, Jokergabe.id == gabe_id)
    )
    return bool(getattr(ergebnis, "rowcount", 0))


async def reaktionen_an(sitzung: AsyncSession, runde_id: uuid.UUID) -> bool:
    eintrag = await sitzung.get(Rundeneinstellung, runde_id)
    return True if eintrag is None else eintrag.reaktionen


async def reaktionen_setzen(sitzung: AsyncSession, runde_id: uuid.UUID, an: bool) -> None:
    await sitzung.execute(
        insert(Rundeneinstellung)
        .values(runde_id=runde_id, reaktionen=an)
        .on_conflict_do_update(index_elements=["runde_id"], set_={"reaktionen": an})
    )
    # Der naechste get() soll den neuen Wert sehen, nicht den gemerkten.
    sitzung.expire_all()


async def ohne_leitung(sitzung: AsyncSession, runde_id: uuid.UUID) -> bool:
    return await sitzung.get(OhneLeitung, runde_id) is not None


async def ohne_leitung_setzen(sitzung: AsyncSession, runde_id: uuid.UUID, an: bool) -> None:
    eintrag = await sitzung.get(OhneLeitung, runde_id)
    if an and eintrag is None:
        sitzung.add(OhneLeitung(runde_id=runde_id))
    elif not an and eintrag is not None:
        await sitzung.delete(eintrag)
    await sitzung.flush()


async def runde_sperren(sitzung: AsyncSession, runde: Runde) -> None:
    """Die Runde bis zum Commit festhalten und frisch lesen. Geben zwei
    Handys zugleich ab, sieht das zweite so die Antwort des ersten."""
    await sitzung.refresh(runde, with_for_update={"key_share": True})


async def tafelansicht(sitzung: AsyncSession, runde_id: uuid.UUID) -> str:
    eintrag = await sitzung.get(Rundeneinstellung, runde_id)
    return "live" if eintrag is None else eintrag.tafel


async def tafelansicht_setzen(sitzung: AsyncSession, runde_id: uuid.UUID, ansicht: str) -> None:
    await sitzung.execute(
        insert(Rundeneinstellung)
        .values(runde_id=runde_id, tafel=ansicht)
        .on_conflict_do_update(index_elements=["runde_id"], set_={"tafel": ansicht})
    )
    sitzung.expire_all()


async def tafel_freimachen(sitzung: AsyncSession, runde_id: uuid.UUID) -> None:
    """Den gross eingeblendeten QR-Code wegnehmen - die Frage braucht den Platz."""
    await sitzung.execute(
        update(Rundeneinstellung)
        .where(Rundeneinstellung.runde_id == runde_id, Rundeneinstellung.tafel == "qr")
        .values(tafel="live")
    )


async def frage_korrekturen(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Korrektur]:
    """Korrekturen, die zu einer Frage gehoeren - am Grund erkennbar: Wette
    und Duell ("joker:<frage>:...") und falsche Drucke ("buzzer:<frage>")."""
    return list(
        await sitzung.scalars(
            select(Korrektur).where(
                Korrektur.runde_id == runde_id,
                or_(Korrektur.grund.startswith("joker:"), Korrektur.grund.startswith("buzzer:")),
            )
        )
    )


async def trostpunkte(
    sitzung: AsyncSession, runde_id: uuid.UUID, grund: str
) -> dict[uuid.UUID, int]:
    """Wer bei einer Buzzerfrage durch falsche Antworten anderer bekam."""
    ergebnis = await sitzung.execute(
        select(Korrektur.spieler_id, func.sum(Korrektur.punkte))
        .where(Korrektur.runde_id == runde_id, Korrektur.grund == grund)
        .group_by(Korrektur.spieler_id)
    )
    return {spieler_id: int(summe) for spieler_id, summe in ergebnis.all()}


async def jokereinsaetze(sitzung: AsyncSession, runde_id: uuid.UUID) -> list[Jokereinsatz]:
    return list(
        await sitzung.scalars(
            select(Jokereinsatz)
            .where(Jokereinsatz.runde_id == runde_id)
            .order_by(Jokereinsatz.angelegt, Jokereinsatz.id)
        )
    )


async def joker_einsetzen(
    sitzung: AsyncSession,
    *,
    runde_id: uuid.UUID,
    frage_id: uuid.UUID | None,
    kennung: str,
    spieler_id: uuid.UUID,
    team_id: uuid.UUID | None,
    ziel_id: uuid.UUID | None = None,
    wert: dict[str, Any] | None = None,
) -> Jokereinsatz:
    eintrag = Jokereinsatz(
        runde_id=runde_id,
        frage_id=frage_id,
        joker=kennung,
        spieler_id=spieler_id,
        team_id=team_id,
        ziel_id=ziel_id,
        wert=wert or {},
        angelegt=dt.datetime.now(dt.UTC),
    )
    sitzung.add(eintrag)
    await sitzung.flush()
    return eintrag


async def jokereinsatz_markieren(
    sitzung: AsyncSession, einsatz_id: uuid.UUID, wert: dict[str, Any]
) -> None:
    await sitzung.execute(
        update(Jokereinsatz).where(Jokereinsatz.id == einsatz_id).values(wert=wert)
    )
    await sitzung.flush()


async def korrekturen_loeschen(sitzung: AsyncSession, runde_id: uuid.UUID, grund: str) -> None:
    await sitzung.execute(
        delete(Korrektur).where(Korrektur.runde_id == runde_id, Korrektur.grund.startswith(grund))
    )
    await sitzung.flush()


async def buzzer_von_loeschen(
    sitzung: AsyncSession, runde_id: uuid.UUID, frage_id: uuid.UUID, spieler_id: uuid.UUID
) -> None:
    await sitzung.execute(
        delete(Buzzer).where(
            Buzzer.runde_id == runde_id,
            Buzzer.frage_id == frage_id,
            Buzzer.spieler_id == spieler_id,
        )
    )
    await sitzung.flush()


# ------------------------------------------------------------- Vorrat


async def vorratsgeheimnis(sitzung: AsyncSession, runde_id: uuid.UUID, neu: bytes) -> bytes:
    """Das Geheimnis der Runde; ``neu`` gilt nur, wenn es noch keines gibt."""
    vorhanden = await sitzung.get(Vorrat, runde_id)
    if vorhanden is not None:
        return vorhanden.geheimnis
    await sitzung.execute(
        insert(Vorrat).values(runde_id=runde_id, geheimnis=neu).on_conflict_do_nothing()
    )
    geheimnis = await sitzung.scalar(select(Vorrat.geheimnis).where(Vorrat.runde_id == runde_id))
    assert geheimnis is not None
    return geheimnis


async def vorratsquellen(
    sitzung: AsyncSession, frage_ids: Sequence[uuid.UUID]
) -> list[tuple[uuid.UUID, str, int]]:
    """Bilder und Antwortbilder dieser Fragen: Frage, Teil und Fassung.

    Ohne den Inhalt - der waere bei zwanzig Handys zwanzigmal Megabytes aus
    der Datenbank. Die Fassung ist ``xmin``: Postgres vergibt sie bei jedem
    Schreiben der Zeile neu, ein neues Bild hat also eine neue.
    """
    if not frage_ids:
        return []
    bilder = select(Bild.frage_id, literal("bild", String), _xmin(Bild)).where(
        Bild.frage_id.in_(frage_ids)
    )
    medien = select(Medium.frage_id, Medium.schluessel, _xmin(Medium)).where(
        Medium.frage_id.in_(frage_ids), Medium.schluessel.like("option-%")
    )
    ergebnis = await sitzung.execute(union_all(bilder, medien))
    return [(frage_id, teil, int(fassung)) for frage_id, teil, fassung in ergebnis]


def _xmin(tabelle: type[Bild] | type[Medium]) -> Any:
    # xid hat keinen Weg nach bigint ausser ueber Text.
    return cast(cast(literal_column(f"{tabelle.__tablename__}.xmin"), String), BigInteger)


async def vorratsinhalt(sitzung: AsyncSession, frage_id: uuid.UUID, teil: str) -> bytes | None:
    if teil == "bild":
        bild = await sitzung.get(Bild, frage_id)
        return bild.inhalt if bild else None
    medium = await sitzung.get(Medium, (frage_id, teil))
    return medium.inhalt if medium else None
