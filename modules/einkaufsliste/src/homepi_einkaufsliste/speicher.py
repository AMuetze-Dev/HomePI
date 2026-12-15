"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen."""

from __future__ import annotations

import uuid
import zlib
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .grundstock import GRUNDSTOCK
from .modelle import Abruf, AlexaArtikel, AlexaStand, Angebot, Begriff, Eintrag, Meldung
from .schemas import BegriffEingabe, EintragAnlegen, MeldungAnlegen

# --- Eintraege ---------------------------------------------------------------


async def eintraege(sitzung: AsyncSession) -> list[Eintrag]:
    ergebnis = await sitzung.execute(select(Eintrag).order_by(Eintrag.angelegt, Eintrag.id))
    return list(ergebnis.scalars())


async def eintrag(sitzung: AsyncSession, eintrag_id: uuid.UUID) -> Eintrag:
    gefunden = await sitzung.get(Eintrag, eintrag_id)
    if gefunden is None:
        raise dienst.EintragUnbekannt(
            "Diesen Eintrag gibt es nicht mehr - jemand hat ihn inzwischen entfernt."
        )
    return gefunden


async def eintrag_anlegen(sitzung: AsyncSession, daten: EintragAnlegen, jetzt: datetime) -> Eintrag:
    neu = Eintrag(
        text=daten.text,
        anzahl=daten.anzahl,
        erledigt=False,
        text_stand=jetzt,
        anzahl_stand=jetzt,
        erledigt_stand=jetzt,
    )
    sitzung.add(neu)
    await sitzung.flush()
    await sitzung.refresh(neu)
    return neu


async def setze(sitzung: AsyncSession, eintrag: Eintrag, felder: dict[str, object]) -> Eintrag:
    for feld, wert in felder.items():
        setattr(eintrag, feld, wert)
    await sitzung.flush()
    await sitzung.refresh(eintrag)
    return eintrag


async def eintrag_entfernen(sitzung: AsyncSession, eintrag_id: uuid.UUID) -> None:
    """Ohne Fehler, wenn er schon weg ist: zweimal entfernt ist auch entfernt."""
    await sitzung.execute(delete(Eintrag).where(Eintrag.id == eintrag_id))


async def erledigte_entfernen(sitzung: AsyncSession) -> int:
    ergebnis = await sitzung.execute(
        delete(Eintrag).where(Eintrag.erledigt.is_(True)).returning(Eintrag.id)
    )
    return len(ergebnis.all())


# --- Begriffe ----------------------------------------------------------------


async def _grundstock_sicherstellen(sitzung: AsyncSession) -> None:
    """Eine frische Installation faengt mit dem Grundstock an.

    ON CONFLICT, weil zwei erste Aufrufe gleichzeitig kommen koennen.
    """
    if await sitzung.scalar(select(func.count()).select_from(Begriff)):
        return
    await sitzung.execute(
        insert(Begriff)
        .values(
            [
                {
                    "id": uuid.uuid4(),
                    "name": b.name,
                    "schluessel": dienst.schluessel(b.name),
                    "unterbegriffe": list(b.unterbegriffe),
                    "ausschluesse": list(b.ausschluesse),
                    "entfernt": False,
                }
                for b in GRUNDSTOCK
            ]
        )
        .on_conflict_do_nothing(index_elements=["schluessel"])
    )


async def begriffe(sitzung: AsyncSession) -> list[Begriff]:
    await _grundstock_sicherstellen(sitzung)
    ergebnis = await sitzung.execute(
        select(Begriff).where(Begriff.entfernt.is_(False)).order_by(Begriff.schluessel)
    )
    return list(ergebnis.scalars())


async def begriff(sitzung: AsyncSession, begriff_id: uuid.UUID) -> Begriff:
    gefunden = await sitzung.get(Begriff, begriff_id)
    if gefunden is None or gefunden.entfernt:
        raise dienst.BegriffUnbekannt("Diesen Begriff gibt es nicht.")
    return gefunden


async def begriff_speichern(
    sitzung: AsyncSession, daten: BegriffEingabe, begriff_id: uuid.UUID | None = None
) -> Begriff:
    """Legt an oder aendert. Ein entfernter Begriff gleichen Namens kommt zurueck."""
    await _grundstock_sicherstellen(sitzung)
    schluessel = dienst.schluessel(daten.name)
    gleichnamig = await sitzung.scalar(select(Begriff).where(Begriff.schluessel == schluessel))
    if begriff_id is None:
        ziel = gleichnamig if gleichnamig is not None and gleichnamig.entfernt else None
        if gleichnamig is not None and ziel is None:
            raise dienst.BegriffVergeben(f"Den Begriff „{daten.name}“ gibt es schon.")
        if ziel is None:
            ziel = Begriff(id=uuid.uuid4())
            sitzung.add(ziel)
    else:
        ziel = await begriff(sitzung, begriff_id)
        if gleichnamig is not None and gleichnamig.id != ziel.id:
            raise dienst.BegriffVergeben(f"Den Begriff „{daten.name}“ gibt es schon.")
    ziel.name = daten.name
    ziel.schluessel = schluessel
    ziel.unterbegriffe = list(daten.unterbegriffe)
    ziel.ausschluesse = list(daten.ausschluesse)
    ziel.entfernt = False
    await sitzung.flush()
    await sitzung.refresh(ziel)
    return ziel


async def begriff_entfernen(sitzung: AsyncSession, begriff_id: uuid.UUID) -> None:
    (await begriff(sitzung, begriff_id)).entfernt = True
    await sitzung.flush()


# --- Angebote und Abrufe -----------------------------------------------------


def _als_dienst(zeile: Angebot) -> dienst.Angebot:
    return dienst.Angebot(
        kette=dienst.Kette(zeile.kette),
        kennung=zeile.kennung,
        titel=zeile.titel,
        menge=zeile.menge,
        preis=zeile.preis,
        streichpreis=zeile.streichpreis,
        streichpreis_art=zeile.streichpreis_art,
        grundpreis=zeile.grundpreis,
        grundeinheit=zeile.grundeinheit,
        bedingung=zeile.bedingung,
        gueltig_von=zeile.gueltig_von,
        gueltig_bis=zeile.gueltig_bis,
        bild=zeile.bild,
        link=zeile.link,
        marke=zeile.marke,
    )


async def angebote_am(sitzung: AsyncSession, tag: date) -> list[dienst.Angebot]:
    ergebnis = await sitzung.execute(
        select(Angebot).where(Angebot.gueltig_von <= tag, Angebot.gueltig_bis >= tag)
    )
    return [_als_dienst(z) for z in ergebnis.scalars()]


async def angebote_ersetzen(
    sitzung: AsyncSession,
    kette: dienst.Kette,
    angebote: Sequence[dienst.Angebot],
    jetzt: datetime,
    hinweis: str | None,
) -> None:
    """Der neue Abruf ersetzt den alten der Kette ganz - auch was abgelaufen ist."""
    await sitzung.execute(delete(Angebot).where(Angebot.kette == kette.value))
    sitzung.add_all(
        Angebot(
            kette=kette.value,
            kennung=a.kennung[:300],
            titel=a.titel[:300],
            marke=(a.marke or "")[:100] or None,
            menge=a.menge[:300],
            preis=a.preis,
            streichpreis=a.streichpreis,
            streichpreis_art=a.streichpreis_art,
            grundpreis=a.grundpreis,
            grundeinheit=a.grundeinheit,
            bedingung=a.bedingung,
            gueltig_von=a.gueltig_von,
            gueltig_bis=a.gueltig_bis,
            bild=(a.bild or "")[:1000] or None,
            link=(a.link or "")[:1000] or None,
        )
        for a in angebote
    )
    await _abruf_vermerken(
        sitzung,
        kette,
        letzter_versuch=jetzt,
        letzter_erfolg=jetzt,
        anzahl=len(angebote),
        fehler=hinweis,
    )
    await sitzung.flush()


async def abruf_gescheitert(
    sitzung: AsyncSession, kette: dienst.Kette, jetzt: datetime, fehler: str
) -> None:
    """Die alten Angebote bleiben - besser die von gestern als keine."""
    await _abruf_vermerken(sitzung, kette, letzter_versuch=jetzt, fehler=fehler)
    await sitzung.flush()


async def _abruf_vermerken(sitzung: AsyncSession, kette: dienst.Kette, **werte: object) -> None:
    befehl = insert(Abruf).values(kette=kette.value, **werte)
    await sitzung.execute(befehl.on_conflict_do_update(index_elements=["kette"], set_=werte))


async def abrufe(sitzung: AsyncSession) -> dict[str, Abruf]:
    ergebnis = await sitzung.execute(select(Abruf))
    return {a.kette: a for a in ergebnis.scalars()}


# --- Alexa -------------------------------------------------------------------

#: Nicht "einkaufsliste.alexa": so heisst schon die Sperre des Zeitplaners, und
#: die haelt waehrenddessen eine andere Verbindung.
_ALEXA_SPERRE = zlib.crc32(b"einkaufsliste-alexa-abgleich")


async def alexa_zugang(sitzung: AsyncSession) -> dienst.AlexaZugang | None:
    """Aus der Verwaltung, sonst aus der .env - jedes Mal frisch."""
    return dienst.alexa_zugang_aus(await fremddienste.werte(sitzung, tuple(dienst.HA_WORT)))


async def alexa_eingeschaltet(sitzung: AsyncSession) -> bool:
    return dienst.alexa_eingeschaltet(await fremddienste.werte(sitzung, (dienst.HA_TOKEN,)))


async def alexa_sperren(sitzung: AsyncSession) -> None:
    """Bis zum Ende der Transaktion gleicht nur diese Sitzung ab."""
    await sitzung.execute(select(func.pg_advisory_xact_lock(_ALEXA_SPERRE)))


async def alexa_verknuepfungen(sitzung: AsyncSession) -> list[dienst.Verknuepfung]:
    ergebnis = await sitzung.execute(select(AlexaArtikel).order_by(AlexaArtikel.uid))
    return [
        dienst.Verknuepfung(
            uid=a.uid,
            eintrag_id=None if a.eintrag_id is None else str(a.eintrag_id),
            offen=a.offen,
            gesendet=a.gesendet,
            vermisst_seit=a.vermisst_seit,
        )
        for a in ergebnis.scalars()
    ]


async def alexa_vergessen(sitzung: AsyncSession, uids: Sequence[str]) -> None:
    await sitzung.execute(delete(AlexaArtikel).where(AlexaArtikel.uid.in_(uids)))


async def alexa_verknuepfen(
    sitzung: AsyncSession, verknuepfungen: Sequence[dienst.Verknuepfung]
) -> None:
    for v in verknuepfungen:
        werte = {
            "eintrag_id": None if v.eintrag_id is None else uuid.UUID(v.eintrag_id),
            "offen": v.offen,
            "gesendet": v.gesendet,
            "vermisst_seit": v.vermisst_seit,
        }
        befehl = insert(AlexaArtikel).values(uid=v.uid, **werte)
        await sitzung.execute(befehl.on_conflict_do_update(index_elements=["uid"], set_=werte))


async def alexa_gesendet(sitzung: AsyncSession, gesendet: Mapping[str, bool]) -> None:
    for uid, offen in gesendet.items():
        await sitzung.execute(
            update(AlexaArtikel).where(AlexaArtikel.uid == uid).values(gesendet=offen)
        )


async def alexa_stand(sitzung: AsyncSession) -> AlexaStand | None:
    abfrage = select(AlexaStand).execution_options(populate_existing=True)
    return (await sitzung.execute(abfrage)).scalar_one_or_none()


async def alexa_stand_vermerken(sitzung: AsyncSession, jetzt: datetime, fehler: str | None) -> None:
    """Scheitert er, bleibt der letzte Erfolg stehen."""
    werte: dict[str, object] = {"letzter_versuch": jetzt, "fehler": fehler}
    if fehler is None:
        werte["letzter_erfolg"] = jetzt
    befehl = insert(AlexaStand).values(id=1, **werte)
    await sitzung.execute(befehl.on_conflict_do_update(index_elements=["id"], set_=werte))


# --- Meldungen ---------------------------------------------------------------


async def meldungen(sitzung: AsyncSession, status: str | None) -> list[Meldung]:
    abfrage = select(Meldung).order_by(Meldung.gemeldet_am.desc())
    if status is not None:
        abfrage = abfrage.where(Meldung.status == status)
    return list((await sitzung.execute(abfrage)).scalars())


async def meldung_anlegen(
    sitzung: AsyncSession, daten: MeldungAnlegen, von: str, jetzt: datetime
) -> Meldung:
    """Dieselbe Meldung zweimal - etwa aus der Warteschlange eines Handys, das
    offline war - ergibt eine Meldung, nicht zwei."""
    begriff_schluessel = dienst.schluessel(daten.begriff)
    produkt_schluessel = dienst.schluessel(daten.produkt)
    abfrage = select(Meldung).where(
        Meldung.begriff_schluessel == begriff_schluessel,
        Meldung.produkt_schluessel == produkt_schluessel,
    )
    if (vorhanden := await sitzung.scalar(abfrage)) is not None:
        return vorhanden
    neu = Meldung(
        begriff=daten.begriff,
        begriff_schluessel=begriff_schluessel,
        produkt=daten.produkt,
        produkt_schluessel=produkt_schluessel,
        kette=daten.kette,
        status="offen",
        gemeldet_von=von,
        gemeldet_am=jetzt,
    )
    try:
        async with sitzung.begin_nested():
            sitzung.add(neu)
            await sitzung.flush()
    except IntegrityError:
        gefunden = await sitzung.scalar(abfrage)
        assert gefunden is not None
        return gefunden
    await sitzung.refresh(neu)
    return neu


async def meldung(sitzung: AsyncSession, meldung_id: uuid.UUID) -> Meldung:
    gefunden = await sitzung.get(Meldung, meldung_id)
    if gefunden is None:
        raise dienst.MeldungUnbekannt("Diese Meldung gibt es nicht.")
    return gefunden


async def meldung_entscheiden(
    sitzung: AsyncSession, meldung: Meldung, status: str, von: str, jetzt: datetime
) -> Meldung:
    meldung.status = status
    meldung.entschieden_von = von
    meldung.entschieden_am = jetzt
    await sitzung.flush()
    await sitzung.refresh(meldung)
    return meldung


async def paare(sitzung: AsyncSession, status: str) -> set[tuple[str, str]]:
    """(Begriff, Produkt) aller Meldungen mit diesem Status."""
    ergebnis = await sitzung.execute(
        select(Meldung.begriff_schluessel, Meldung.produkt_schluessel).where(
            Meldung.status == status
        )
    )
    return {(b, p) for b, p in ergebnis.all()}
