"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Zwei Arten von Aufrufern, zwei Router:

- ``eltern``: alles ausser /geraet. Lesen braucht ``leser``, Aendern
  ``nutzer``, Geraete verwalten ``verwalter``.
- ``geraet_router``: /geraet/... fuer den ESP32, angemeldet per Token.

Das Modul steht auf ``Zugang.SELBST``, weil das Geraet kein Konto hat. Die
Pruefung haengt deshalb an den beiden Routern statt am Modul -
``tests/unit/test_anmeldung.py`` verlangt sie an jeder Route.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import random
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from homepi_core.auth import Rolle, erfordert
from homepi_core.deps import DbSitzung
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst, speicher
from .geraet import AktuellesGeraet, aktuelles_geraet
from .geschichten import speicher as geschichten_speicher
from .geschichten import ton as tonwerk
from .geschichten.router import router as geschichten_router
from .modelle import Geraet
from .schemas import (
    AbendAngebot,
    AbendAusgabe,
    AbendWahl,
    AufnahmeAendern,
    AufnahmeArt,
    AufnahmeAusgabe,
    Einstellungen,
    EreignisAusgabe,
    EreignisseAntwort,
    EreignisseEingang,
    FigurAusgabe,
    FigurEingabe,
    GeraetAnlegen,
    GeraetAusgabe,
    GeraetMitToken,
    Manifest,
    PhaseAusgabe,
    SpielAusgabe,
    SymbolAusgabe,
    SymbolEingabe,
    TagebuchAusgabe,
    TagebuchEingabe,
    Uebersicht,
    UnbekannteFigur,
)
from .spiele import PHASEN, SPIELE

ID = "kinderzimmer"
SCHREIBEN = [erfordert(ID, Rolle.NUTZER)]
VERWALTEN = [erfordert(ID, Rolle.VERWALTER)]

#: So weit zurueck sucht "Figur anlernen" nach aufgelegten, unbekannten Tags.
ANLERNFENSTER = dt.timedelta(days=7)

#: Groesser wird keine erlaubte Aufnahme: 30 s * 22050 Hz * 2 Byte + Kopf.
HOECHSTE_UPLOADGROESSE = 1_400_000
#: Ein Lied kommt laenger herein: 10 min * 24000 Hz * 2 Byte + Kopf.
HOECHSTE_LIEDGROESSE = dienst.HOECHSTDAUER_LIED_MIN * 60 * dienst.LIEDRATE * 2 + 1_000

MEDIENTYP = {"wav": "audio/wav", "mp3": "audio/mpeg"}

router = APIRouter()
eltern = APIRouter(dependencies=[erfordert(ID, Rolle.LESER)])
geraet_router = APIRouter(prefix="/geraet", dependencies=[Depends(aktuelles_geraet)])


async def _manifest(sitzung: AsyncSession) -> Manifest:
    abend = await geschichten_speicher.abend(sitzung)
    return dienst.baue_manifest(
        await speicher.einstellungen(sitzung),
        await speicher.figuren(sitzung),
        await speicher.aufnahmen(sitzung),
        await speicher.symbole(sitzung),
        abend=None if abend is None else abend.datei,
    )


def _ton(daten: bytes, sha: str, art: str) -> Response:
    return Response(
        content=daten,
        media_type=MEDIENTYP[dienst.dateityp(art)],
        headers={"ETag": f'"{sha}"'},
    )


def _geraet_ausgabe(geraet: Geraet, stand: str) -> GeraetAusgabe:
    return GeraetAusgabe(
        id=geraet.id,
        name=geraet.name,
        zuletzt_gesehen=geraet.zuletzt_gesehen,
        firmware=geraet.firmware,
        stand_aktuell=dienst.stand_aktuell(geraet.stand, stand),
        angelegt=geraet.angelegt,
    )


# --- Uebersicht und Spiele -----------------------------------------------------


@eltern.get("/", summary="Spiele, Phasen und Stand")
async def uebersicht(sitzung: DbSitzung) -> Uebersicht:
    einstellungen = await speicher.einstellungen(sitzung)
    aktiv = set(einstellungen.spiele_aktiv)
    return Uebersicht(
        phasen=[PhaseAusgabe(nummer=p.nummer, titel=p.titel, alter=p.alter) for p in PHASEN],
        spiele=[
            SpielAusgabe(
                id=s.id,
                nummer=s.nummer,
                phase=s.phase,
                titel=s.titel,
                alter=s.alter,
                ablauf=s.ablauf,
                foerdert=s.foerdert,
                warum=s.warum,
                bereit=s.bereit,
                aktiv=s.id in aktiv,
            )
            for s in SPIELE
        ],
        stand=(await _manifest(sitzung)).stand,
        zahlen=await speicher.zahlen(sitzung),
    )


@eltern.get("/einstellungen", summary="Einstellungen des Geräts")
async def einstellungen_lesen(sitzung: DbSitzung) -> Einstellungen:
    return await speicher.einstellungen(sitzung)


@eltern.put("/einstellungen", summary="Einstellungen ändern", dependencies=SCHREIBEN)
async def einstellungen_aendern(werte: Einstellungen, sitzung: DbSitzung) -> Einstellungen:
    dienst.pruefe_spielauswahl(werte)
    vorhanden = {a.id for a in await speicher.aufnahmen(sitzung)}
    gewaehlt = [a for k in werte.knoepfe for a in (k.klang, k.stimme)] + [werte.lob]
    dienst.pruefe_aufnahmen_vorhanden(gewaehlt, vorhanden)
    symbole = {s.id for s in await speicher.symbole(sitzung)}
    dienst.pruefe_symbole_vorhanden((k.symbol for k in werte.knoepfe), symbole)
    await speicher.speichere_einstellungen(sitzung, werte)
    return werte


@eltern.post(
    "/einstellungen/mischen",
    summary="Symbole zufällig neu auf die Knöpfe verteilen",
    dependencies=SCHREIBEN,
)
async def einstellungen_mischen(sitzung: DbSitzung) -> Einstellungen:
    werte = await speicher.einstellungen(sitzung)
    gemischt = werte.model_copy(
        update={"knoepfe": dienst.mische_symbole(werte.knoepfe, random.Random())}
    )
    await speicher.speichere_einstellungen(sitzung, gemischt)
    return gemischt


# --- Aufnahmen -----------------------------------------------------------------


@eltern.get("/aufnahmen", summary="Alle Aufnahmen")
async def aufnahmen(sitzung: DbSitzung) -> list[AufnahmeAusgabe]:
    return await speicher.aufnahmen(sitzung)


@eltern.post(
    "/aufnahmen",
    status_code=status.HTTP_201_CREATED,
    summary="Aufnahme hochladen (WAV, mono, 16 Bit, 22050 Hz)",
    dependencies=SCHREIBEN,
)
async def aufnahme_hochladen(
    request: Request,
    sitzung: DbSitzung,
    titel: Annotated[str, Query(min_length=1, max_length=80)],
    art: AufnahmeArt = "stimme",
) -> AufnahmeAusgabe:
    daten = await request.body()
    sauber = AufnahmeAendern(titel=titel, art=art)
    if art == "lied":
        if len(daten) > HOECHSTE_LIEDGROESSE:
            raise dienst.AufnahmeUngueltig(
                f"Höchstens {dienst.HOECHSTDAUER_LIED_MIN} Minuten passen für ein Lied."
            )
        pcm = tonwerk.aufnahme(daten)
        # Umrechnen dauert bei zehn Minuten einige Sekunden - nicht im Ereignisfluss.
        mp3 = await asyncio.to_thread(tonwerk.als_mp3, pcm)
        info = dienst.vermesse_lied(mp3, pcm_bytes=len(pcm))
        return await speicher.lege_aufnahme_an(sitzung, sauber.titel, art, mp3, info)
    if len(daten) > HOECHSTE_UPLOADGROESSE:
        raise dienst.AufnahmeUngueltig("Die Datei ist zu groß für eine Aufnahme.")
    info = dienst.pruefe_wav(daten)
    return await speicher.lege_aufnahme_an(sitzung, sauber.titel, sauber.art, daten, info)


@eltern.get(
    "/aufnahmen/{aufnahme_id}/datei",
    summary="Aufnahme anhören",
    response_class=Response,
)
async def aufnahme_datei(aufnahme_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    gefunden = await speicher.aufnahme_daten(sitzung, aufnahme_id)
    if gefunden is None:
        raise dienst.Unbekannt("Diese Aufnahme gibt es nicht (mehr).")
    return _ton(*gefunden)


@eltern.put("/aufnahmen/{aufnahme_id}", summary="Aufnahme umbenennen", dependencies=SCHREIBEN)
async def aufnahme_aendern(
    aufnahme_id: uuid.UUID, werte: AufnahmeAendern, sitzung: DbSitzung
) -> AufnahmeAusgabe:
    dienst.pruefe_artwechsel((await speicher.aufnahme(sitzung, aufnahme_id)).art, werte.art)
    return await speicher.aendere_aufnahme(sitzung, aufnahme_id, werte)


@eltern.delete(
    "/aufnahmen/{aufnahme_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Aufnahme löschen",
    dependencies=SCHREIBEN,
)
async def aufnahme_loeschen(aufnahme_id: uuid.UUID, sitzung: DbSitzung) -> None:
    einstellungen = await speicher.einstellungen(sitzung)
    dienst.pruefe_loeschbar(
        aufnahme_id,
        await speicher.figuren(sitzung),
        einstellungen.knoepfe,
        await speicher.symbole(sitzung),
        lob=einstellungen.lob,
    )
    await speicher.loesche_aufnahme(sitzung, aufnahme_id)


# --- Figuren -------------------------------------------------------------------


@eltern.get("/figuren", summary="Alle Figuren")
async def figuren(sitzung: DbSitzung) -> list[FigurAusgabe]:
    return await speicher.figuren(sitzung)


@eltern.get("/figuren/unbekannt", summary="Aufgelegte Tags, die noch keine Figur sind")
async def figuren_unbekannt(sitzung: DbSitzung) -> list[UnbekannteFigur]:
    seit = dt.datetime.now(dt.UTC) - ANLERNFENSTER
    bekannte = {f.uid for f in await speicher.figuren(sitzung)}
    gesehen = await speicher.gesehene_uids(sitzung, seit)
    return [
        UnbekannteFigur(uid=uid, zuletzt=wann)
        for uid, wann in dienst.unbekannte_figuren(gesehen, bekannte)
    ]


async def _pruefe_figur(werte: FigurEingabe, sitzung: AsyncSession) -> None:
    vorhanden = {a.id for a in await speicher.aufnahmen(sitzung)}
    dienst.pruefe_aufnahmen_vorhanden((werte.stimme, werte.klang), vorhanden)


@eltern.post(
    "/figuren",
    status_code=status.HTTP_201_CREATED,
    summary="Figur anlegen",
    dependencies=SCHREIBEN,
)
async def figur_anlegen(werte: FigurEingabe, sitzung: DbSitzung) -> FigurAusgabe:
    await _pruefe_figur(werte, sitzung)
    return await speicher.lege_figur_an(sitzung, werte)


@eltern.put("/figuren/{figur_id}", summary="Figur ändern", dependencies=SCHREIBEN)
async def figur_aendern(
    figur_id: uuid.UUID, werte: FigurEingabe, sitzung: DbSitzung
) -> FigurAusgabe:
    await _pruefe_figur(werte, sitzung)
    return await speicher.aendere_figur(sitzung, figur_id, werte)


@eltern.delete(
    "/figuren/{figur_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Figur löschen",
    dependencies=SCHREIBEN,
)
async def figur_loeschen(figur_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.loesche_figur(sitzung, figur_id)


# --- Symbole -------------------------------------------------------------------


@eltern.get("/symbole", summary="Alle Symbole für die Knöpfe")
async def symbole(sitzung: DbSitzung) -> list[SymbolAusgabe]:
    return await speicher.symbole(sitzung)


async def _pruefe_symbol(werte: SymbolEingabe, sitzung: AsyncSession) -> None:
    vorhanden = {a.id for a in await speicher.aufnahmen(sitzung)}
    dienst.pruefe_aufnahmen_vorhanden((werte.klang,), vorhanden)


@eltern.post(
    "/symbole",
    status_code=status.HTTP_201_CREATED,
    summary="Symbol anlegen",
    dependencies=SCHREIBEN,
)
async def symbol_anlegen(werte: SymbolEingabe, sitzung: DbSitzung) -> SymbolAusgabe:
    await _pruefe_symbol(werte, sitzung)
    return await speicher.lege_symbol_an(sitzung, werte)


@eltern.put("/symbole/{symbol_id}", summary="Symbol ändern", dependencies=SCHREIBEN)
async def symbol_aendern(
    symbol_id: uuid.UUID, werte: SymbolEingabe, sitzung: DbSitzung
) -> SymbolAusgabe:
    await _pruefe_symbol(werte, sitzung)
    return await speicher.aendere_symbol(sitzung, symbol_id, werte)


@eltern.delete(
    "/symbole/{symbol_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Symbol löschen",
    dependencies=SCHREIBEN,
)
async def symbol_loeschen(symbol_id: uuid.UUID, sitzung: DbSitzung) -> None:
    gefunden = await speicher.symbol(sitzung, symbol_id)
    dienst.pruefe_symbol_loeschbar(gefunden, (await speicher.einstellungen(sitzung)).knoepfe)
    await speicher.loesche_symbol(sitzung, symbol_id)


# --- Heute Abend ---------------------------------------------------------------


def _abend_ausgabe(stand: geschichten_speicher.Abendstand | None) -> AbendAusgabe | None:
    if stand is None:
        return None
    return AbendAusgabe(
        geschichte=stand.geschichte_id,
        lesung=stand.lesung_id,
        titel=stand.titel,
        vorleser=stand.vorleser,
        dauer_ms=stand.datei.dauer_ms,
        gewaehlt=stand.gewaehlt,
    )


@eltern.get("/abend", summary="Die Geschichte, die die Figur „Gute Nacht“ heute spielt")
async def abend(sitzung: DbSitzung) -> AbendAusgabe | None:
    return _abend_ausgabe(await geschichten_speicher.abend(sitzung))


@eltern.get("/abend/angebot", summary="Was sich heute Abend spielen lässt")
async def abend_angebot(sitzung: DbSitzung) -> list[AbendAngebot]:
    return [
        AbendAngebot(geschichte=g, lesung=lesung, titel=t, vorleser=v, dauer_ms=d)
        for g, lesung, t, v, d in await geschichten_speicher.abendangebot(sitzung)
    ]


@eltern.put("/abend", summary="Geschichte für heute Abend aussuchen", dependencies=SCHREIBEN)
async def abend_waehlen(werte: AbendWahl, sitzung: DbSitzung) -> AbendAusgabe | None:
    hat_ton, lesung_passt = await geschichten_speicher.abendquelle(
        sitzung, werte.geschichte, werte.lesung
    )
    dienst.pruefe_abendwahl(hat_ton=hat_ton, lesung_passt=lesung_passt)
    await geschichten_speicher.waehle_abend(sitzung, werte.geschichte, werte.lesung)
    return _abend_ausgabe(await geschichten_speicher.abend(sitzung))


@eltern.delete(
    "/abend",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Keine Geschichte für heute Abend",
    dependencies=SCHREIBEN,
)
async def abend_vergessen(sitzung: DbSitzung) -> None:
    await geschichten_speicher.vergiss_abend(sitzung)


# --- Geraete -------------------------------------------------------------------


@eltern.get("/geraete", summary="Angemeldete Geräte")
async def geraete(sitzung: DbSitzung) -> list[GeraetAusgabe]:
    stand = (await _manifest(sitzung)).stand
    return [_geraet_ausgabe(g, stand) for g in await speicher.geraete(sitzung)]


def _mit_token(geraet: Geraet, stand: str, token: str) -> GeraetMitToken:
    return GeraetMitToken(**_geraet_ausgabe(geraet, stand).model_dump(), token=token)


@eltern.post(
    "/geraete",
    status_code=status.HTTP_201_CREATED,
    summary="Gerät anlegen (das Token steht nur in dieser Antwort)",
    dependencies=VERWALTEN,
)
async def geraet_anlegen(werte: GeraetAnlegen, sitzung: DbSitzung) -> GeraetMitToken:
    token, hashwert = dienst.neues_token()
    geraet = await speicher.lege_geraet_an(sitzung, werte.name, hashwert)
    return _mit_token(geraet, (await _manifest(sitzung)).stand, token)


@eltern.post(
    "/geraete/{geraet_id}/token",
    summary="Neues Token ausstellen (das alte gilt danach nicht mehr)",
    dependencies=VERWALTEN,
)
async def geraet_neues_token(geraet_id: uuid.UUID, sitzung: DbSitzung) -> GeraetMitToken:
    token, hashwert = dienst.neues_token()
    geraet = await speicher.setze_token(sitzung, geraet_id, hashwert)
    return _mit_token(geraet, (await _manifest(sitzung)).stand, token)


@eltern.delete(
    "/geraete/{geraet_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Gerät entfernen",
    dependencies=VERWALTEN,
)
async def geraet_loeschen(geraet_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.loesche_geraet(sitzung, geraet_id)


# --- Protokoll und Tagebuch ----------------------------------------------------


@eltern.get("/protokoll", summary="Was am Gerät passiert ist, neueste zuerst")
async def protokoll(
    sitzung: DbSitzung, anzahl: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[EreignisAusgabe]:
    namen = {f.uid: f.name for f in await speicher.figuren(sitzung)}
    titel = {str(a.id): a.titel for a in await speicher.aufnahmen(sitzung)}
    symbolnamen = {str(s.id): s.name for s in await speicher.symbole(sitzung)}
    return [
        EreignisAusgabe(
            id=e.id,
            geraet=geraet_name,
            art=e.art,  # type: ignore[arg-type]
            text=dienst.beschreibe(
                e.art,
                knopf=e.knopf,
                uid=e.uid,
                spiel=e.spiel,
                aufnahme=None if e.aufnahme is None else str(e.aufnahme),
                symbol=None if e.symbol is None else str(e.symbol),
                figurennamen=namen,
                aufnahmetitel=titel,
                symbolnamen=symbolnamen,
            ),
            zeitpunkt=e.zeitpunkt,
            empfangen=e.empfangen,
        )
        for e, geraet_name in await speicher.ereignisse(sitzung, anzahl)
    ]


@eltern.get("/tagebuch", summary="Tagebuch, neueste zuerst")
async def tagebuch(sitzung: DbSitzung) -> list[TagebuchAusgabe]:
    return [TagebuchAusgabe.model_validate(e) for e in await speicher.tagebuch(sitzung)]


@eltern.post(
    "/tagebuch",
    status_code=status.HTTP_201_CREATED,
    summary="Tagebucheintrag schreiben",
    dependencies=SCHREIBEN,
)
async def tagebuch_schreiben(werte: TagebuchEingabe, sitzung: DbSitzung) -> TagebuchAusgabe:
    return TagebuchAusgabe.model_validate(await speicher.lege_tagebuch_an(sitzung, werte))


@eltern.delete(
    "/tagebuch/{eintrag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Tagebucheintrag löschen",
    dependencies=SCHREIBEN,
)
async def tagebuch_loeschen(eintrag_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.loesche_tagebuch(sitzung, eintrag_id)


# --- Geraeteschnittstelle ------------------------------------------------------


@geraet_router.get(
    "/stand",
    summary="Gerät: Manifest mit Einstellungen, Figuren, Dateien (304, wenn unverändert)",
    response_model=Manifest,
)
async def geraet_stand(
    geraet: AktuellesGeraet,
    sitzung: DbSitzung,
    antwort: Response,
    hat: Annotated[str | None, Header(alias="If-None-Match")] = None,
) -> Manifest | Response:
    # Den Stand traegt das Geraet erst nach dem Abgleich ein, mit dem
    # Ereignis "abgleich" - hier hat es ihn nur abgeholt.
    speicher.melde(geraet, dt.datetime.now(dt.UTC), firmware=None, stand=None)
    manifest = await _manifest(sitzung)
    etag = f'"{manifest.stand}"'
    if dienst.stand_unveraendert(hat, manifest.stand):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={"ETag": etag})
    antwort.headers["ETag"] = etag
    return manifest


@geraet_router.get(
    "/dateien/{aufnahme_id}",
    summary="Gerät: eine Aufnahme (WAV oder MP3) oder die Abendgeschichte",
    response_class=Response,
)
async def geraet_datei(
    aufnahme_id: uuid.UUID, geraet: AktuellesGeraet, sitzung: DbSitzung
) -> Response:
    gefunden = await speicher.aufnahme_daten(sitzung, aufnahme_id)
    if gefunden is not None:
        return _ton(*gefunden)
    # Sonst nur die Abendgeschichte, die gerade ausgesucht ist - keine andere.
    abendton = await geschichten_speicher.abendton(sitzung, str(aufnahme_id))
    if abendton is None:
        raise dienst.Unbekannt("Diese Datei gibt es nicht (mehr).")
    return Response(content=abendton, media_type=MEDIENTYP["mp3"])


@geraet_router.post("/ereignisse", summary="Gerät: Ereignisse melden, live oder nachgereicht")
async def geraet_ereignisse(
    sendung: EreignisseEingang, geraet: AktuellesGeraet, sitzung: DbSitzung
) -> EreignisseAntwort:
    empfangen = dt.datetime.now(dt.UTC)
    zeilen = [
        {
            "geraet_id": geraet.id,
            "start": sendung.start if e.start is None else e.start,
            "nr": e.nr,
            "art": e.art,
            "knopf": e.knopf,
            "uid": e.uid,
            "spiel": e.spiel,
            "aufnahme": e.aufnahme,
            "symbol": e.symbol,
            "zeitpunkt": dienst.zeitpunkt(
                e, start=sendung.start, jetzt_ms=sendung.jetzt_ms, empfangen=empfangen
            ),
            "empfangen": empfangen,
        }
        for e in sendung.ereignisse
    ]
    neu = await speicher.speichere_ereignisse(sitzung, zeilen)
    # Nur, was zum ersten Mal ankommt: eine doppelt gesendete Belegung darf
    # nicht zuruecksetzen, was inzwischen auf der Website umgestellt wurde.
    # In der Reihenfolge vom Pult: erst Plaettchen ab, dann Klang drauf.
    aenderungen = [
        e
        for e in sendung.ereignisse
        if e.art in ("belegung", "plaettchen")
        and (sendung.start if e.start is None else e.start, e.nr) in neu
    ]
    if aenderungen:
        vorher = await speicher.einstellungen(sitzung)
        aufnahmen_da = {a.id for a in await speicher.aufnahmen(sitzung)}
        symbole_da = {s.id for s in await speicher.symbole(sitzung)}
        nachher = vorher
        for e in aenderungen:
            if e.art == "belegung":
                b = dienst.Belegung(spiel=e.spiel or "", knopf=e.knopf or 0, aufnahme=e.aufnahme)
                nachher = dienst.belege(nachher, [b], vorhanden=aufnahmen_da)
            else:
                u = dienst.Umstecken(knopf=e.knopf or 0, symbol=e.symbol)
                nachher = dienst.stecke(nachher, [u], vorhanden=symbole_da)
        if nachher != vorher:
            await speicher.speichere_einstellungen(sitzung, nachher)
    speicher.melde(geraet, empfangen, firmware=sendung.firmware, stand=sendung.stand)
    return EreignisseAntwort(
        neu=len(neu),
        doppelt=len(zeilen) - len(neu),
        stand=(await _manifest(sitzung)).stand,
    )


# Feste Pfade zuerst: /geraet/... steht vor allem, was die Elternseite
# parametrisiert.
eltern.include_router(geschichten_router)
router.include_router(geraet_router)
router.include_router(eltern)
