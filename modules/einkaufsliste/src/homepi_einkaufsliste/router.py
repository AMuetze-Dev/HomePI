"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Rechte: ansehen braucht ``leser`` (das prueft das Gateway fuer das ganze
Artefakt), eintragen, abhaken, melden und neu abrufen ``nutzer``, Meldungen
entscheiden und Begriffe pflegen ``verwalter``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, status
from homepi_core.auth import AktuellerBenutzer, Rolle, erfordert
from homepi_core.deps import DbSitzung
from sqlalchemy.ext.asyncio import AsyncSession

from . import abruf, alexa, dienst, speicher
from .modelle import Abruf
from .schemas import (
    AbrufAusgabe,
    AlexaAusgabe,
    AngebotAusgabe,
    BegriffAusgabe,
    BegriffEingabe,
    EintragAendern,
    EintragAnlegen,
    EintragAusgabe,
    EmpfehlungAusgabe,
    Entfernt,
    KettenAusgabe,
    MeldungAnlegen,
    MeldungAusgabe,
    Stand,
    TrefferAusgabe,
)

ID = "einkaufsliste"
SCHREIBEN = [erfordert(ID, Rolle.NUTZER)]
VERWALTEN = [erfordert(ID, Rolle.VERWALTER)]
ZONE = ZoneInfo("Europe/Berlin")

router = APIRouter()


def _jetzt() -> datetime:
    return datetime.now(UTC)


def _heute() -> date:
    return datetime.now(ZONE).date()


# --- Stand -------------------------------------------------------------------


def _angebot(a: dienst.Angebot) -> AngebotAusgabe:
    return AngebotAusgabe(
        kette=a.kette.value,
        titel=a.titel,
        menge=a.menge,
        preis=float(a.preis),
        streichpreis=None if a.streichpreis is None else float(a.streichpreis),
        streichpreis_art=a.streichpreis_art,
        grundpreis=None if a.grundpreis is None else float(a.grundpreis),
        grundeinheit=a.grundeinheit,
        bedingung=a.bedingung,
        gueltig_von=a.gueltig_von,
        gueltig_bis=a.gueltig_bis,
        bild=a.bild,
        link=a.link,
    )


def _kette(w: dienst.Kettenwertung, gemeldet: set[tuple[str, str]]) -> KettenAusgabe:
    return KettenAusgabe(
        kette=w.kette.value,
        name=w.kette.anzeige,
        ersparnis=float(w.ersparnis),
        ohne_ersparnis=w.ohne_ersparnis,
        treffer=[
            TrefferAusgabe(
                eintrag_id=t.posten_id,
                eintrag=t.posten_text,
                begriff=t.begriff,
                anzahl=t.anzahl,
                angebot=_angebot(t.angebot),
                ersparnis=None if t.ersparnis is None else float(t.ersparnis),
                gemeldet=(dienst.schluessel(t.begriff), dienst.schluessel(t.angebot.titel))
                in gemeldet,
            )
            for t in w.treffer
        ],
    )


def _abrufe(vorhanden: dict[str, Abruf]) -> list[AbrufAusgabe]:
    ergebnis = []
    for kette in abruf.QUELLEN:
        a = vorhanden.get(kette.value)
        ergebnis.append(
            AbrufAusgabe(
                kette=kette.value,
                name=kette.anzeige,
                letzter_versuch=a.letzter_versuch if a else None,
                letzter_erfolg=a.letzter_erfolg if a else None,
                anzahl=a.anzahl if a else 0,
                fehler=a.fehler if a else None,
            )
        )
    return ergebnis


async def _alexa(sitzung: AsyncSession) -> AlexaAusgabe:
    a = await speicher.alexa_stand(sitzung)
    erfolg, fehler = (a.letzter_erfolg, a.fehler) if a else (None, None)
    return AlexaAusgabe(
        letzter_versuch=a.letzter_versuch if a else None,
        letzter_erfolg=erfolg,
        fehler=fehler,
        gestoert=dienst.alexa_gestoert(erfolg, fehler, _jetzt()),
    )


async def _stand(sitzung: AsyncSession, tag: date) -> Stand:
    eintraege = await speicher.eintraege(sitzung)
    begriffe = [
        dienst.Begriff(b.name, tuple(b.unterbegriffe), tuple(b.ausschluesse))
        for b in await speicher.begriffe(sitzung)
    ]
    gemeldet = await speicher.paare(sitzung, "offen")
    empfehlung = dienst.empfehle(
        [dienst.Posten(str(e.id), e.text, e.anzahl) for e in eintraege if not e.erledigt],
        await speicher.angebote_am(sitzung, tag),
        begriffe,
        await speicher.paare(sitzung, "bestaetigt"),
        tag,
    )
    return Stand(
        tag=tag,
        eintraege=[EintragAusgabe.model_validate(e) for e in eintraege],
        empfehlung=EmpfehlungAusgabe(
            tag=tag,
            empfohlen=None if empfehlung.empfohlen is None else empfehlung.empfohlen.value,
            rangliste=[_kette(w, gemeldet) for w in empfehlung.rangliste],
            ohne_rangliste=[_kette(w, gemeldet) for w in empfehlung.ohne_rangliste],
            ohne_treffer=list(empfehlung.ohne_treffer),
        ),
        abrufe=_abrufe(await speicher.abrufe(sitzung)),
        offene_meldungen=len(gemeldet),
        alexa=await _alexa(sitzung) if await speicher.alexa_eingeschaltet(sitzung) else None,
    )


@router.get("/stand", summary="Liste, Empfehlung und Abrufstatus für einen Einkaufstag")
async def stand(
    sitzung: DbSitzung,
    tag: Annotated[date | None, Query(description="Einkaufstag, sonst heute")] = None,
) -> Stand:
    return await _stand(sitzung, tag or _heute())


@router.post("/abruf", dependencies=SCHREIBEN, summary="Angebote jetzt neu abrufen")
async def neu_abrufen(sitzung: DbSitzung) -> list[AbrufAusgabe]:
    await abruf.aktualisiere(sitzung)
    return _abrufe(await speicher.abrufe(sitzung))


@router.post(
    "/alexa/abgleich", dependencies=SCHREIBEN, summary="Jetzt mit der Alexa-Liste abgleichen"
)
async def alexa_abgleichen(sitzung: DbSitzung) -> AlexaAusgabe:
    """Scheitert er, steht der Grund in ``fehler`` - die Liste bleibt, wie sie ist."""
    await alexa.gleiche_ab(sitzung)
    return await _alexa(sitzung)


# --- Eintraege ---------------------------------------------------------------


@router.get("/eintraege", summary="Alle Einträge")
async def eintraege(sitzung: DbSitzung) -> list[EintragAusgabe]:
    return [EintragAusgabe.model_validate(e) for e in await speicher.eintraege(sitzung)]


@router.post(
    "/eintraege",
    status_code=status.HTTP_201_CREATED,
    dependencies=SCHREIBEN,
    summary="Eintrag anlegen",
)
async def eintrag_anlegen(daten: EintragAnlegen, sitzung: DbSitzung) -> EintragAusgabe:
    return EintragAusgabe.model_validate(await speicher.eintrag_anlegen(sitzung, daten, _jetzt()))


@router.post(
    "/eintraege/erledigte-entfernen", dependencies=SCHREIBEN, summary="Erledigte entfernen"
)
async def erledigte_entfernen(sitzung: DbSitzung) -> Entfernt:
    return Entfernt(entfernt=await speicher.erledigte_entfernen(sitzung))


@router.patch(
    "/eintraege/{eintrag_id}", dependencies=SCHREIBEN, summary="Eintrag ändern oder abhaken"
)
async def eintrag_aendern(
    eintrag_id: uuid.UUID, daten: EintragAendern, sitzung: DbSitzung
) -> EintragAusgabe:
    eintrag = await speicher.eintrag(sitzung, eintrag_id)
    jetzt = _jetzt()
    felder = dienst.zusammenfuehren(
        {
            "text": eintrag.text_stand,
            "anzahl": eintrag.anzahl_stand,
            "erledigt": eintrag.erledigt_stand,
        },
        daten.model_dump(exclude_none=True, exclude={"geaendert_am"}),
        dienst.zeitpunkt(daten.geaendert_am or jetzt, jetzt),
    )
    return EintragAusgabe.model_validate(await speicher.setze(sitzung, eintrag, felder))


@router.delete(
    "/eintraege/{eintrag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=SCHREIBEN,
    summary="Eintrag entfernen",
)
async def eintrag_entfernen(eintrag_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.eintrag_entfernen(sitzung, eintrag_id)


# --- Meldungen ---------------------------------------------------------------


@router.get("/meldungen", summary="Als falsch gemeldete Zuordnungen")
async def meldungen(
    sitzung: DbSitzung,
    status_: Annotated[
        Literal["offen", "bestaetigt", "abgelehnt"] | None, Query(alias="status")
    ] = "offen",
) -> list[MeldungAusgabe]:
    return [MeldungAusgabe.model_validate(m) for m in await speicher.meldungen(sitzung, status_)]


@router.post(
    "/meldungen",
    status_code=status.HTTP_201_CREATED,
    dependencies=SCHREIBEN,
    summary="Zuordnung als falsch melden",
)
async def melden(
    daten: MeldungAnlegen, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> MeldungAusgabe:
    meldung = await speicher.meldung_anlegen(sitzung, daten, benutzer.anzeigename, _jetzt())
    return MeldungAusgabe.model_validate(meldung)


async def _entscheiden(
    sitzung: AsyncSession, meldung_id: uuid.UUID, status_: str, von: str
) -> MeldungAusgabe:
    meldung = await speicher.meldung(sitzung, meldung_id)
    dienst.pruefe_entscheidbar(meldung.status)
    return MeldungAusgabe.model_validate(
        await speicher.meldung_entscheiden(sitzung, meldung, status_, von, _jetzt())
    )


@router.post(
    "/meldungen/{meldung_id}/bestaetigen",
    dependencies=VERWALTEN,
    summary="Meldung bestätigen - die Zuordnung fällt dauerhaft weg",
)
async def bestaetigen(
    meldung_id: uuid.UUID, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> MeldungAusgabe:
    return await _entscheiden(sitzung, meldung_id, "bestaetigt", benutzer.anzeigename)


@router.post(
    "/meldungen/{meldung_id}/ablehnen",
    dependencies=VERWALTEN,
    summary="Meldung ablehnen - die Zuordnung bleibt",
)
async def ablehnen(
    meldung_id: uuid.UUID, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> MeldungAusgabe:
    return await _entscheiden(sitzung, meldung_id, "abgelehnt", benutzer.anzeigename)


# --- Begriffe ----------------------------------------------------------------


@router.get("/begriffe", summary="Allgemeinbegriffe mit Unterbegriffen")
async def begriffe(sitzung: DbSitzung) -> list[BegriffAusgabe]:
    return [BegriffAusgabe.model_validate(b) for b in await speicher.begriffe(sitzung)]


@router.post(
    "/begriffe",
    status_code=status.HTTP_201_CREATED,
    dependencies=VERWALTEN,
    summary="Begriff anlegen",
)
async def begriff_anlegen(daten: BegriffEingabe, sitzung: DbSitzung) -> BegriffAusgabe:
    return BegriffAusgabe.model_validate(await speicher.begriff_speichern(sitzung, daten))


@router.put("/begriffe/{begriff_id}", dependencies=VERWALTEN, summary="Begriff ändern")
async def begriff_aendern(
    begriff_id: uuid.UUID, daten: BegriffEingabe, sitzung: DbSitzung
) -> BegriffAusgabe:
    return BegriffAusgabe.model_validate(
        await speicher.begriff_speichern(sitzung, daten, begriff_id)
    )


@router.delete(
    "/begriffe/{begriff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=VERWALTEN,
    summary="Begriff entfernen",
)
async def begriff_entfernen(begriff_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.begriff_entfernen(sitzung, begriff_id)
