"""Endpunkte der Geschichten, eingehaengt unter /kinderzimmer/geschichten.

Lesen und Anhoeren darf ``leser``, alles andere braucht ``nutzer``: Jeder
Auftrag kostet Geld bei den KI-Diensten.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Header, Response, status
from homepi_core.auth import Rolle, erfordert
from homepi_core.deps import DbSitzung, Kontext

from ..dienst import Unbekannt
from . import ablauf, dienst, ki, speicher
from .modelle import Geschichte
from .schemas import (
    Altersstufe,
    ArtAusgabe,
    Freigabe,
    GeschichteAendern,
    GeschichteAnlegen,
    GeschichteAusgabe,
    GeschichteKurz,
    Geschichteneinstellungen,
    Geschichtenuebersicht,
    Stimmangebot,
)
from .stimmen import STIMMEN

SCHREIBEN = [erfordert("kinderzimmer", Rolle.NUTZER)]
PROBESATZ = "Der Mond steht schon am Himmel. Alles wird leise. Schlaf gut und träum etwas Schönes."

router = APIRouter(prefix="/geschichten")

#: Hoerproben kosten je Stimme genau einmal Geld. Dreissig mal rund 25 KB.
_proben: dict[str, bytes] = {}


def _kurz(g: Geschichte) -> dict[str, object]:
    return {
        "id": g.id,
        "thema": g.thema,
        "art": g.art,
        "laenge_min": g.laenge_min,
        "stimme": g.stimme,
        "alter": dienst.alter_in_worten(g.alter_monate),
        "titel": g.titel,
        "zustand": dienst.sichtbarer_zustand(g.zustand, laeuft=ablauf.laeuft(g.id)),
        "fehler": g.fehler,
        "bestanden": g.berichte[-1]["bestanden"] if g.berichte else None,
        "dauer_ms": g.dauer_ms,
        "angelegt": g.angelegt,
    }


def _ganz(g: Geschichte) -> GeschichteAusgabe:
    return GeschichteAusgabe.model_validate(
        _kurz(g)
        | {
            "text": g.text,
            "botschaft": g.botschaft,
            "tatsachen": g.tatsachen,
            "berichte": g.berichte,
            "ueberarbeitungen": g.ueberarbeitungen,
            "von_hand": g.von_hand,
            "geprueft": g.geprueft,
        }
    )


@asynccontextmanager
async def _lauf(
    kontext: Kontext, sitzung: DbSitzung, geschichte_id: uuid.UUID
) -> AsyncIterator[None]:
    """Belegen, aendern, festschreiben, loslaufen - in dieser Reihenfolge."""
    ablauf.reserviere(geschichte_id)
    try:
        yield
        await sitzung.commit()
    except BaseException:
        ablauf.gib_frei(geschichte_id)
        raise
    ablauf.starte(kontext, geschichte_id)


@router.get("", summary="Geschichten, Altersstufe, Stimmen")
async def uebersicht(sitzung: DbSitzung) -> Geschichtenuebersicht:
    werte = await speicher.einstellungen(sitzung)
    stufe = None
    if werte.geburtsdatum is not None:
        monate = dienst.alter_in_monaten(werte.geburtsdatum, dt.date.today())
        s = dienst.stufe_fuer(monate)
        stufe = Altersstufe(
            alter=dienst.alter_in_worten(monate),
            empfehlung=s.empfehlung,
            laenge_min=s.laenge_min,
        )
    return Geschichtenuebersicht(
        einstellungen=werte,
        stufe=stufe,
        arten=[
            ArtAusgabe(id=i, titel=a.titel, beschreibung=a.beschreibung)
            for i, a in dienst.ARTEN.items()
        ],
        stimmenangebot=[Stimmangebot(google=n, geschlecht=g) for n, g in STIMMEN.items()],
        fehlende_zugaenge=(await speicher.zugaenge(sitzung)).fehlende(),
        geschichten=[
            GeschichteKurz.model_validate(_kurz(g)) for g in await speicher.geschichten(sitzung)
        ],
    )


@router.put("/einstellungen", summary="Geburtsdatum und Stimmen ändern", dependencies=SCHREIBEN)
async def einstellungen_aendern(
    werte: Geschichteneinstellungen, sitzung: DbSitzung
) -> Geschichteneinstellungen:
    dienst.pruefe_geburtsdatum(werte.geburtsdatum, dt.date.today())
    await speicher.speichere_einstellungen(sitzung, werte)
    return werte


@router.get(
    "/stimmen/{stimme}/probe",
    summary="Eine Google-Stimme probehören",
    response_class=Response,
    dependencies=SCHREIBEN,
)
async def stimmprobe(
    stimme: str, sitzung: DbSitzung, range_: Annotated[str | None, Header(alias="Range")] = None
) -> Response:
    if stimme not in STIMMEN:
        raise Unbekannt("Diese Stimme gibt es nicht.")
    if stimme not in _proben:
        zugaenge = await speicher.zugaenge(sitzung)
        dienst.pruefe_stimmzugang(zugaenge)
        async with ki.Dienste(zugaenge) as dienste:
            _proben[stimme] = await dienste.sprich([PROBESATZ], stimme)
    return _ton(_proben[stimme], range_)


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Geschichte schreiben und gegenlesen lassen",
    dependencies=SCHREIBEN,
)
async def anlegen(
    werte: GeschichteAnlegen, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_schreibzugang(await speicher.zugaenge(sitzung))
    geburt = (await speicher.einstellungen(sitzung)).geburtsdatum
    if geburt is None:
        raise dienst.GeburtsdatumFehlt(
            "Tragt zuerst das Geburtsdatum ein, damit die Geschichte zum Alter passt."
        )
    g = Geschichte(
        id=uuid.uuid4(),
        **werte.model_dump(),
        alter_monate=dienst.alter_in_monaten(geburt, dt.date.today()),
        zustand=dienst.Schritt.SCHREIBEN,
    )
    async with _lauf(kontext, sitzung, g.id):
        sitzung.add(g)
        await sitzung.flush()
        await sitzung.refresh(g)
    return _ganz(g)


@router.get("/{geschichte_id}", summary="Eine Geschichte mit Text und Prüfberichten")
async def lesen(geschichte_id: uuid.UUID, sitzung: DbSitzung) -> GeschichteAusgabe:
    return _ganz(await speicher.hole(sitzung, geschichte_id))


@router.put("/{geschichte_id}", summary="Text von Hand ändern", dependencies=SCHREIBEN)
async def aendern(
    geschichte_id: uuid.UUID, werte: GeschichteAendern, sitzung: DbSitzung
) -> GeschichteAusgabe:
    g = await speicher.hole(sitzung, geschichte_id)
    ablauf.pruefe_frei(geschichte_id)
    if g.text is None:
        raise dienst.NichtAenderbar("Es gibt noch keinen Text.")
    g.titel, g.text = werte.titel, werte.text
    g.von_hand, g.geprueft = True, False
    # Der Ton gehoert zum alten Text, die Freigabe auch.
    g.freigegeben_am = g.ton = g.dauer_ms = None
    g.zustand, g.fehler = "entwurf", None
    await sitzung.flush()
    return _ganz(g)


@router.post(
    "/{geschichte_id}/gegenlesen",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Noch einmal gegenlesen lassen",
    dependencies=SCHREIBEN,
)
async def gegenlesen(
    geschichte_id: uuid.UUID, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_schreibzugang(await speicher.zugaenge(sitzung))
    async with _lauf(kontext, sitzung, geschichte_id):
        g = await speicher.hole(sitzung, geschichte_id)
        if g.text is None or g.freigegeben_am is not None:
            raise dienst.NichtAenderbar("Gegenlesen geht nur bei einem Entwurf.")
        g.geprueft = False
        g.zustand = dienst.Schritt.PRUEFEN
    return _ganz(g)


@router.post(
    "/{geschichte_id}/freigeben",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Freigeben und vertonen",
    dependencies=SCHREIBEN,
)
async def freigeben(
    geschichte_id: uuid.UUID, werte: Freigabe, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_stimmzugang(await speicher.zugaenge(sitzung))
    async with _lauf(kontext, sitzung, geschichte_id):
        g = await speicher.hole(sitzung, geschichte_id)
        dienst.pruefe_freigabe(hat_text=g.text is not None, berichte=len(g.berichte))
        g.stimme = werte.stimme
        g.freigegeben_am = dt.datetime.now(dt.UTC)
        g.ton = g.dauer_ms = None
        g.zustand = dienst.Schritt.VERTONEN
    return _ganz(g)


@router.post(
    "/{geschichte_id}/weiter",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Nach Fehler oder Neustart dort weitermachen, wo es aufhörte",
    dependencies=SCHREIBEN,
)
async def weiter(
    geschichte_id: uuid.UUID, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    async with _lauf(kontext, sitzung, geschichte_id):
        g = await speicher.hole(sitzung, geschichte_id)
        g.fehler = None
    return _ganz(g)


@router.delete(
    "/{geschichte_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Geschichte löschen",
    dependencies=SCHREIBEN,
)
async def loeschen(geschichte_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await sitzung.delete(await speicher.hole(sitzung, geschichte_id))


@router.get("/{geschichte_id}/datei", summary="Geschichte anhören", response_class=Response)
async def datei(
    geschichte_id: uuid.UUID,
    sitzung: DbSitzung,
    range_: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return _ton(await speicher.ton(sitzung, geschichte_id), range_)


def _ton(daten: bytes, bereich: str | None) -> Response:
    teil = dienst.teilbereich(bereich, len(daten))
    # no-cache: Nach dem Neuvertonen liegt unter derselben Adresse ein anderer Ton.
    kopf = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-cache"}
    if teil is None:
        return Response(content=daten, media_type="audio/mpeg", headers=kopf)
    von, bis = teil
    kopf["Content-Range"] = f"bytes {von}-{bis}/{len(daten)}"
    return Response(
        content=daten[von : bis + 1], status_code=206, media_type="audio/mpeg", headers=kopf
    )
