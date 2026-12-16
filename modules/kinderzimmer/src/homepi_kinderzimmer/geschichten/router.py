"""Endpunkte der Geschichten, eingehaengt unter /kinderzimmer/geschichten.

Lesen und Anhoeren darf ``leser``, alles andere braucht ``nutzer``: Jeder
Auftrag verbraucht vom Gratis-Kontingent.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Mapping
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
    Kopierauftrag,
    Stimmangebot,
    Wunsch,
)
from .stimmen import STIMMEN

SCHREIBEN = [erfordert("kinderzimmer", Rolle.NUTZER)]

PROBESATZ = "Der Mond steht schon am Himmel. Alles wird leise. Schlaf gut und träum etwas Schönes."
#: Jede Hoerprobe verbraucht eine Anfrage, deshalb nur einmal je Stimme.
_proben: dict[str, bytes] = {}

router = APIRouter(prefix="/geschichten")


def _kurz(g: Geschichte, plaetze: Mapping[uuid.UUID, int]) -> dict[str, object]:
    return {
        "id": g.id,
        "thema": g.thema,
        "art": g.art,
        "laenge_min": g.laenge_min,
        "stimme": g.stimme,
        "alter": dienst.alter_in_worten(g.alter_monate),
        "titel": g.titel,
        "zustand": g.zustand,
        "platz": plaetze.get(g.id),
        "fehler": g.fehler,
        "bestanden": g.berichte[-1]["bestanden"] if g.berichte else None,
        "dauer_ms": g.dauer_ms,
        "angelegt": g.angelegt,
    }


async def _ganz(sitzung: DbSitzung, g: Geschichte) -> GeschichteAusgabe:
    return GeschichteAusgabe.model_validate(
        _kurz(g, await speicher.plaetze(sitzung))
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


async def _reihe_ein(kontext: Kontext, sitzung: DbSitzung, g: Geschichte) -> GeschichteAusgabe:
    """Hinten anstellen, festschreiben, den Arbeiter wecken - in dieser Reihenfolge."""
    g.zustand, g.fehler = dienst.WARTET, None
    await sitzung.flush()
    await sitzung.refresh(g)
    ausgabe = await _ganz(sitzung, g)
    await sitzung.commit()
    ablauf.wecke(kontext)
    return ausgabe


async def _ruhende(sitzung: DbSitzung, geschichte_id: uuid.UUID) -> Geschichte:
    """Zum Aendern. Gesperrt, damit sie nicht zugleich in die Schlange rutscht."""
    g = await speicher.hole(sitzung, geschichte_id, sperre=True)
    dienst.pruefe_ruhend(g.zustand)
    return g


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
    plaetze = await speicher.plaetze(sitzung)
    return Geschichtenuebersicht(
        einstellungen=werte,
        stufe=stufe,
        arten=[
            ArtAusgabe(id=i, titel=a.titel, beschreibung=a.beschreibung)
            for i, a in dienst.ARTEN.items()
        ],
        stimmenangebot=[Stimmangebot(google=n, geschlecht=g) for n, g in STIMMEN.items()],
        eingerichtet=bool(await speicher.schluessel(sitzung)),
        hindernis=ablauf.hindernis(),
        geschichten=[
            GeschichteKurz.model_validate(_kurz(g, plaetze))
            for g in await speicher.geschichten(sitzung)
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
        schluessel = await speicher.schluessel(sitzung)
        dienst.pruefe_eingerichtet(schluessel)
        async with ki.Dienste(schluessel) as dienste:
            _proben[stimme], _ = await dienste.sprich([PROBESATZ], stimme)
    return _ton(_proben[stimme], range_)


async def _alter(sitzung: DbSitzung) -> int:
    geburt = (await speicher.einstellungen(sitzung)).geburtsdatum
    if geburt is None:
        raise dienst.GeburtsdatumFehlt(
            "Tragt zuerst das Geburtsdatum ein, damit die Geschichte zum Alter passt."
        )
    return dienst.alter_in_monaten(geburt, dt.date.today())


@router.post(
    "/auftrag",
    summary="Den Auftrag zum Einfügen in Copilot oder einen anderen Chat",
    dependencies=SCHREIBEN,
)
async def kopierauftrag(werte: Wunsch, sitzung: DbSitzung) -> Kopierauftrag:
    auftrag = dienst.Auftrag(werte.thema, werte.art, werte.laenge_min, await _alter(sitzung))
    return Kopierauftrag(text=dienst.kopierauftrag(auftrag))


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Geschichte einreihen: schreiben und gegenlesen",
    dependencies=SCHREIBEN,
)
async def anlegen(
    werte: GeschichteAnlegen, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_eingerichtet(await speicher.schluessel(sitzung))
    g = Geschichte(
        id=uuid.uuid4(),
        **werte.model_dump(exclude={"text"}),
        alter_monate=await _alter(sitzung),
        zustand=dienst.WARTET,
    )
    if werte.text is not None:
        titel, g.text = dienst.lies_eingefuegtes(werte.text)
        g.titel = titel or werte.thema
        # Wie von Hand geschrieben: Gemini liest gegen, schreibt aber nichts um.
        g.von_hand = True
    sitzung.add(g)
    return await _reihe_ein(kontext, sitzung, g)


@router.get("/{geschichte_id}", summary="Eine Geschichte mit Text und Prüfberichten")
async def lesen(geschichte_id: uuid.UUID, sitzung: DbSitzung) -> GeschichteAusgabe:
    return await _ganz(sitzung, await speicher.hole(sitzung, geschichte_id))


@router.put("/{geschichte_id}", summary="Text von Hand ändern", dependencies=SCHREIBEN)
async def aendern(
    geschichte_id: uuid.UUID, werte: GeschichteAendern, sitzung: DbSitzung
) -> GeschichteAusgabe:
    g = await _ruhende(sitzung, geschichte_id)
    if g.text is None:
        raise dienst.NichtAenderbar("Es gibt noch keinen Text.")
    g.titel, g.text = werte.titel, werte.text
    g.von_hand, g.geprueft = True, False
    # Der Ton gehoert zum alten Text, die Freigabe auch.
    g.freigegeben_am = g.ton = g.dauer_ms = None
    g.zustand, g.fehler = "entwurf", None
    await sitzung.flush()
    return await _ganz(sitzung, g)


@router.post(
    "/{geschichte_id}/gegenlesen",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Noch einmal gegenlesen lassen",
    dependencies=SCHREIBEN,
)
async def gegenlesen(
    geschichte_id: uuid.UUID, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_eingerichtet(await speicher.schluessel(sitzung))
    g = await _ruhende(sitzung, geschichte_id)
    if g.text is None or g.freigegeben_am is not None:
        raise dienst.NichtAenderbar("Gegenlesen geht nur bei einem Entwurf.")
    g.geprueft = False
    return await _reihe_ein(kontext, sitzung, g)


@router.post(
    "/{geschichte_id}/freigeben",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Freigeben und vertonen",
    dependencies=SCHREIBEN,
)
async def freigeben(
    geschichte_id: uuid.UUID, werte: Freigabe, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_eingerichtet(await speicher.schluessel(sitzung))
    g = await _ruhende(sitzung, geschichte_id)
    dienst.pruefe_freigabe(hat_text=g.text is not None, berichte=len(g.berichte))
    g.stimme = werte.stimme
    g.freigegeben_am = dt.datetime.now(dt.UTC)
    g.ton = g.dauer_ms = None
    return await _reihe_ein(kontext, sitzung, g)


@router.post(
    "/{geschichte_id}/weiter",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Nach einem Fehler dort weitermachen, wo es aufhörte",
    dependencies=SCHREIBEN,
)
async def weiter(
    geschichte_id: uuid.UUID, sitzung: DbSitzung, kontext: Kontext
) -> GeschichteAusgabe:
    dienst.pruefe_eingerichtet(await speicher.schluessel(sitzung))
    return await _reihe_ein(kontext, sitzung, await _ruhende(sitzung, geschichte_id))


@router.delete(
    "/{geschichte_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Geschichte löschen",
    dependencies=SCHREIBEN,
)
async def loeschen(geschichte_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await sitzung.delete(await speicher.hole(sitzung, geschichte_id))
    # Erst weg, dann abbrechen: Sonst finge der Arbeiter noch einmal damit an.
    await sitzung.commit()
    ablauf.brich_ab(geschichte_id)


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
