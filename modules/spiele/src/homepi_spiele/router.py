"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Alles hier ist offen (``Zugang.OEFFENTLICH``): Wer den Code kennt, sieht die
Tafel; wer sich setzt, bekommt ein Token im Cookie und damit seine Sicht.
Verdecktes gibt der Server nur an das Geraet mit dem passenden Token heraus.
"""

from __future__ import annotations

import datetime as dt
import random
import secrets
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Body, Request, Response, status
from fastapi.responses import StreamingResponse
from homepi_core import ServiceError
from homepi_core.auth.passwoerter import hashe_token
from homepi_core.deps import DbSitzung, Einstellungen
from homepi_core.kanal import Weckkanal, ereignisse

from . import dienst, speicher
from .modelle import Tisch
from .regeln import Regelverstoss
from .schemas import (
    Beitreten,
    BilanzAusgabe,
    ErgebnisAusgabe,
    SitzAusgabe,
    SpielInfo,
    SpielWaehlen,
    TischAnlegen,
    Tischstand,
    Uebersicht,
)

router = APIRouter()

#: Der eine Weckkanal dieses Artefakts - eine Aenderung an einem Tisch weckt
#: die Streams von Handys und Tafel.
kanal = Weckkanal()

COOKIE_PRAEFIX = "homepi_spiele_"
#: Ein Abend, kein Konto: zwei Tage reichen fuer alles, was ueber
#: Mitternacht geht.
COOKIE_DAUER = dt.timedelta(days=2)
#: Ein Tisch, an dem drei Tage nichts geschah, wird beim naechsten Anlegen
#: abgeraeumt. Die Bilanz bleibt.
TISCH_RUHE = dt.timedelta(days=3)
#: Mehr offene Tische braucht ein Haushalt nicht. Das Artefakt ist offen -
#: ohne Grenze koennte jeder mit der Adresse die Tabelle fuellen.
TISCHE_HOECHSTENS = 50
#: Wie oft "zuletzt gesehen" geschrieben wird - nicht bei jedem Abruf.
GESEHEN_TAKT = dt.timedelta(seconds=15)

STROM_DAUER = 300.0
LEBENSZEICHEN = 15.0


class ZuVieleTische(ServiceError):
    status = 429
    title = "Zu viele Tische"


def _jetzt() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _zufall() -> random.Random:
    return random.Random(secrets.randbits(64))


def _cookie(code: str) -> str:
    return f"{COOKIE_PRAEFIX}{code}"


def _setze_cookie(antwort: Response, code: str, token: str, einstellungen: Einstellungen) -> None:
    antwort.set_cookie(
        _cookie(code),
        token,
        max_age=int(COOKIE_DAUER.total_seconds()),
        httponly=True,
        secure=einstellungen.ist_produktion,
        samesite="lax",
        path="/",
    )


def _mein_sitz(tisch: Tisch, request: Request) -> int | None:
    token = request.cookies.get(_cookie(tisch.code))
    if not token:
        return None
    gehasht = hashe_token(token)
    if tisch.token1 is not None and secrets.compare_digest(gehasht, tisch.token1):
        return 1
    if tisch.token2 is not None and secrets.compare_digest(gehasht, tisch.token2):
        return 2
    return None


def _brauche_sitz(tisch: Tisch, request: Request) -> int:
    sitz = _mein_sitz(tisch, request)
    if sitz is None:
        raise dienst.NichtAmTisch("Du sitzt nicht an diesem Tisch.")
    return sitz


def _partie(tisch: Tisch) -> dienst.Partie | None:
    return dienst.Partie.model_validate(tisch.partie) if tisch.partie is not None else None


def _melden(hintergrund: BackgroundTasks, tisch: Tisch) -> None:
    # Nach der Antwort, also nach dem Commit: Wer geweckt wird, liest
    # sonst den Stand von vorher.
    hintergrund.add_task(_wecken, tisch.id)


async def _wecken(tisch_id: uuid.UUID) -> None:
    kanal.melden(tisch_id)


def _setze(tisch: Tisch, sitz: int, name: str, token: str, jetzt: dt.datetime) -> None:
    if sitz == 1:
        tisch.name1, tisch.token1, tisch.gesehen1 = name, hashe_token(token), jetzt
    else:
        tisch.name2, tisch.token2, tisch.gesehen2 = name, hashe_token(token), jetzt


async def _stand(sitzung: DbSitzung, tisch: Tisch, sitz: int | None) -> Tischstand:
    jetzt = _jetzt()
    partie = _partie(tisch)
    ergebnis = dienst.ergebnis(partie) if partie is not None else None
    abgelegt = (
        await speicher.abgelegte_zwischen(sitzung, tisch.name1, tisch.name2)
        if tisch.name1 and tisch.name2
        else []
    )
    bilanz = dienst.bilanz(abgelegt, (tisch.name1, tisch.name2))
    return Tischstand(
        code=tisch.code,
        sitze=[
            SitzAusgabe(
                nummer=1, name=tisch.name1, verbunden=dienst.verbunden(tisch.gesehen1, jetzt)
            ),
            SitzAusgabe(
                nummer=2, name=tisch.name2, verbunden=dienst.verbunden(tisch.gesehen2, jetzt)
            ),
        ],
        mein_sitz=sitz,
        spiel=partie.spiel if partie is not None else None,
        gemeinsam=dienst.gemeinsam(partie.spiel) if partie is not None else False,
        partie_nummer=partie.nummer if partie is not None else 0,
        partie=dienst.sicht(partie, sitz) if partie is not None else None,  # type: ignore[arg-type]
        am_zug=sorted(dienst.am_zug(partie)) if partie is not None else [],
        ergebnis=(
            ErgebnisAusgabe(
                gewinner=ergebnis.gewinner,
                grund=ergebnis.grund,
                gemeinsam=ergebnis.gemeinsam,
                geschafft=ergebnis.geschafft,
            )
            if ergebnis is not None
            else None
        ),
        bilanz=BilanzAusgabe(siege=bilanz.siege, remis=bilanz.remis, partien=bilanz.partien),
    )


async def _abrechnen(sitzung: DbSitzung, tisch: Tisch, partie: dienst.Partie) -> dienst.Partie:
    if not dienst.abzurechnen(partie):
        return partie
    ergebnis = dienst.ergebnis(partie)
    assert ergebnis is not None
    await speicher.ablegen(sitzung, tisch, partie.spiel, ergebnis.gewinner, ergebnis.grund)
    return dienst.abgerechnet(partie)


# ================================================================== Routen


@router.get("/", summary="Die Spiele zur Auswahl")
async def uebersicht() -> Uebersicht:
    return Uebersicht(
        spiele=[
            SpielInfo(
                kennung=s.kennung,
                titel=s.titel,
                beschreibung=s.beschreibung,
                ziel=s.ziel,
                ablauf=list(s.ablauf),
                gemeinsam=s.gemeinsam,
                modus=s.modus,
                familie=s.familie,
            )
            for s in dienst.SPIELE.values()
        ]
    )


@router.post(
    "/tische", status_code=status.HTTP_201_CREATED, summary="Einen Tisch für den Abend anlegen"
)
async def tisch_anlegen(
    daten: TischAnlegen,
    sitzung: DbSitzung,
    antwort: Response,
    einstellungen: Einstellungen,
) -> Tischstand:
    name = dienst.pruefe_name(daten.name) if daten.name is not None else None
    await speicher.alte_tische_loeschen(sitzung, _jetzt() - TISCH_RUHE)
    if await speicher.anzahl_tische(sitzung) >= TISCHE_HOECHSTENS:
        raise ZuVieleTische("Es sind schon zu viele Tische offen. Morgen wieder.")
    code = dienst.neuer_code()
    while await speicher.code_vergeben(sitzung, code):
        code = dienst.neuer_code()
    tisch = await speicher.tisch_anlegen(sitzung, code)
    sitz = None
    if name is not None:
        token = secrets.token_urlsafe(32)
        _setze(tisch, 1, name, token, _jetzt())
        _setze_cookie(antwort, code, token, einstellungen)
        sitz = 1
    kanal.merke(code, tisch.id)
    return await _stand(sitzung, tisch, sitz)


@router.get(
    "/tische/{code}/ereignisse",
    summary="Änderungen am Tisch als Stream - für Handys und Tafel",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Ereignisse (SSE)"}},
)
async def tisch_ereignisse(code: str, request: Request, sitzung: DbSitzung) -> StreamingResponse:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code))
    return StreamingResponse(
        ereignisse(request, kanal, tisch.id, dauer=STROM_DAUER, lebenszeichen=LEBENSZEICHEN),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/tische/{code}", summary="Stand am Tisch - für den eigenen Platz oder die Tafel")
async def tischstand(
    code: str, request: Request, sitzung: DbSitzung, tafel: bool = False
) -> Tischstand:
    """Mit ``tafel`` die Sicht des Fernsehers - auch von einem Geraet, das am
    Tisch sitzt. Wer die Tafel vom eigenen Handy auf den Fernseher wirft,
    zeigt sonst seine Schiffe."""
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code))
    if tafel:
        return await _stand(sitzung, tisch, None)
    sitz = _mein_sitz(tisch, request)
    jetzt = _jetzt()
    if sitz == 1 and (tisch.gesehen1 is None or jetzt - tisch.gesehen1 > GESEHEN_TAKT):
        tisch.gesehen1 = jetzt
    if sitz == 2 and (tisch.gesehen2 is None or jetzt - tisch.gesehen2 > GESEHEN_TAKT):
        tisch.gesehen2 = jetzt
    return await _stand(sitzung, tisch, sitz)


@router.post("/tische/{code}/beitreten", summary="Sich an den Tisch setzen")
async def beitreten(
    code: str,
    daten: Beitreten,
    request: Request,
    sitzung: DbSitzung,
    antwort: Response,
    einstellungen: Einstellungen,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    if (schon := _mein_sitz(tisch, request)) is not None:
        return await _stand(sitzung, tisch, schon)
    jetzt = _jetzt()
    token = secrets.token_urlsafe(32)
    if daten.uebernehmen is not None:
        sitz = daten.uebernehmen
        name = tisch.name1 if sitz == 1 else tisch.name2
        if name is None:
            raise dienst.PlatzBesetzt("Dieser Platz ist frei - setz dich einfach.")
        dienst.pruefe_uebernahme(tisch.gesehen1 if sitz == 1 else tisch.gesehen2, jetzt)
    else:
        name = dienst.pruefe_neuer_name(daten.name, [tisch.name1, tisch.name2])
        sitz = dienst.freier_sitz([tisch.name1, tisch.name2])
    _setze(tisch, sitz, name, token, jetzt)
    _setze_cookie(antwort, tisch.code, token, einstellungen)
    _melden(hintergrund, tisch)
    return await _stand(sitzung, tisch, sitz)


@router.post("/tische/{code}/verlassen", summary="Den eigenen Platz freigeben")
async def verlassen(
    code: str,
    request: Request,
    sitzung: DbSitzung,
    antwort: Response,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    sitz = _brauche_sitz(tisch, request)
    partie = _partie(tisch)
    if partie is not None and dienst.ergebnis(partie) is None:
        tisch.partie = (await _abrechnen(sitzung, tisch, dienst.aufgeben(partie, sitz))).model_dump(
            mode="json"
        )
    if sitz == 1:
        tisch.name1 = tisch.token1 = tisch.gesehen1 = None
    else:
        tisch.name2 = tisch.token2 = tisch.gesehen2 = None
    antwort.delete_cookie(_cookie(tisch.code), path="/")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, tisch, None)


@router.post("/tische/{code}/spiel", summary="Ein Spiel wählen und die Partie beginnen")
async def spiel_waehlen(
    code: str,
    daten: SpielWaehlen,
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    sitz = _brauche_sitz(tisch, request)
    partie = dienst.neue_partie(
        daten.spiel,
        _partie(tisch),
        beide_da=tisch.name1 is not None and tisch.name2 is not None,
        zufall=_zufall(),
    )
    tisch.partie = partie.model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, tisch, sitz)


@router.post("/tische/{code}/zug", summary="Einen Zug machen")
async def zug(
    code: str,
    daten: Annotated[dict[str, Any], Body()],
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    sitz = _brauche_sitz(tisch, request)
    partie = _partie(tisch)
    if partie is None:
        raise Regelverstoss("Es läuft keine Partie - erst ein Spiel wählen.")
    partie = await _abrechnen(
        sitzung, tisch, dienst.ziehen(partie, sitz, daten, _zufall(), _jetzt())
    )
    tisch.partie = partie.model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, tisch, sitz)


@router.post("/tische/{code}/aufgeben", summary="Die laufende Partie aufgeben")
async def aufgeben(
    code: str,
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    sitz = _brauche_sitz(tisch, request)
    partie = _partie(tisch)
    if partie is None:
        raise Regelverstoss("Es läuft keine Partie.")
    partie = await _abrechnen(sitzung, tisch, dienst.aufgeben(partie, sitz))
    tisch.partie = partie.model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, tisch, sitz)
