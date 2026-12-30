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
from dataclasses import dataclass
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Body, Request, Response, status
from fastapi.responses import StreamingResponse
from homepi_core import ServiceError
from homepi_core.auth.passwoerter import hashe_token
from homepi_core.deps import DbSitzung, Einstellungen
from homepi_core.kanal import Weckkanal, ereignisse

from . import dienst, speicher
from .modelle import Platz, Tisch
from .rangliste import Tagesrangliste
from .rangliste import tagesrangliste as rangliste_des_tages
from .regeln import Regelverstoss
from .schemas import (
    Beitreten,
    BilanzAusgabe,
    ErgebnisAusgabe,
    SitzAusgabe,
    SpielInfo,
    SpielWaehlen,
    StufeInfo,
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

#: Das Tagesrätsel wechselt um Mitternacht - der hiesigen.
ZEITZONE = ZoneInfo("Europe/Berlin")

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


@dataclass
class _Plaetze:
    """Alle vier Plätze eines Tisches - 1 und 2 stehen beim Tisch, 3 und 4
    in ``spiele_plaetze``."""

    tisch: Tisch
    weitere: dict[int, Platz]

    def name(self, sitz: int) -> str | None:
        if sitz == 1:
            return self.tisch.name1
        if sitz == 2:
            return self.tisch.name2
        platz = self.weitere.get(sitz)
        return platz.name if platz else None

    def token(self, sitz: int) -> str | None:
        if sitz == 1:
            return self.tisch.token1
        if sitz == 2:
            return self.tisch.token2
        platz = self.weitere.get(sitz)
        return platz.token if platz else None

    def gesehen(self, sitz: int) -> dt.datetime | None:
        if sitz == 1:
            return self.tisch.gesehen1
        if sitz == 2:
            return self.tisch.gesehen2
        platz = self.weitere.get(sitz)
        return platz.gesehen if platz else None

    def sehe(self, sitz: int, jetzt: dt.datetime) -> None:
        if sitz == 1:
            self.tisch.gesehen1 = jetzt
        elif sitz == 2:
            self.tisch.gesehen2 = jetzt
        elif (platz := self.weitere.get(sitz)) is not None:
            platz.gesehen = jetzt

    def namen(self) -> list[str | None]:
        return [self.name(s) for s in range(1, dienst.PLAETZE + 1)]

    def besetzt(self) -> set[int]:
        return {s for s, n in enumerate(self.namen(), start=1) if n is not None}


async def _plaetze(sitzung: DbSitzung, tisch: Tisch) -> _Plaetze:
    return _Plaetze(tisch, await speicher.weitere_plaetze(sitzung, tisch))


def _mein_sitz(plaetze: _Plaetze, request: Request) -> int | None:
    token = request.cookies.get(_cookie(plaetze.tisch.code))
    if not token:
        return None
    gehasht = hashe_token(token)
    for sitz in range(1, dienst.PLAETZE + 1):
        gespeichert = plaetze.token(sitz)
        if gespeichert is not None and secrets.compare_digest(gehasht, gespeichert):
            return sitz
    return None


def _brauche_sitz(plaetze: _Plaetze, request: Request) -> int:
    sitz = _mein_sitz(plaetze, request)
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


def _setze(
    sitzung: DbSitzung, plaetze: _Plaetze, sitz: int, name: str, token: str, jetzt: dt.datetime
) -> None:
    tisch = plaetze.tisch
    if sitz == 1:
        tisch.name1, tisch.token1, tisch.gesehen1 = name, hashe_token(token), jetzt
    elif sitz == 2:
        tisch.name2, tisch.token2, tisch.gesehen2 = name, hashe_token(token), jetzt
    elif (platz := plaetze.weitere.get(sitz)) is not None:
        platz.name, platz.token, platz.gesehen = name, hashe_token(token), jetzt
    else:
        neu = speicher.platz_anlegen(sitzung, tisch, sitz, name, hashe_token(token))
        neu.gesehen = jetzt
        plaetze.weitere[sitz] = neu
    # Ein neuer Platz ist eine Änderung am Tisch - auch für das Aufräumen.
    tisch.geaendert = jetzt


async def _raeume(sitzung: DbSitzung, plaetze: _Plaetze, sitz: int) -> None:
    tisch = plaetze.tisch
    if sitz == 1:
        tisch.name1 = tisch.token1 = tisch.gesehen1 = None
    elif sitz == 2:
        tisch.name2 = tisch.token2 = tisch.gesehen2 = None
    elif (platz := plaetze.weitere.pop(sitz, None)) is not None:
        await speicher.platz_raeumen(sitzung, platz)


async def _stand(sitzung: DbSitzung, plaetze: _Plaetze, sitz: int | None) -> Tischstand:
    tisch = plaetze.tisch
    jetzt = _jetzt()
    partie = _partie(tisch)
    ergebnis = dienst.ergebnis(partie) if partie is not None else None
    abgelegt = (
        await speicher.abgelegte_zwischen(sitzung, tisch.name1, tisch.name2)
        if tisch.name1 and tisch.name2
        else []
    )
    bilanz = dienst.bilanz(abgelegt, (tisch.name1, tisch.name2))
    heute = dienst.bilanz(await speicher.abend(sitzung, tisch), (tisch.name1, tisch.name2))
    return Tischstand(
        code=tisch.code,
        sitze=[
            SitzAusgabe(
                nummer=s,
                name=plaetze.name(s),
                verbunden=dienst.verbunden(plaetze.gesehen(s), jetzt),
            )
            for s in range(1, dienst.PLAETZE + 1)
        ],
        mein_sitz=sitz,
        spiel=partie.spiel if partie is not None else None,
        gemeinsam=dienst.gemeinsam(partie.spiel) if partie is not None else False,
        modus=dienst.SPIELE[partie.spiel].modus if partie is not None else None,
        stufe=partie.stufe if partie is not None else None,
        spieler=sorted(dienst.spieler(partie)) if partie is not None else [],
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
        abend=BilanzAusgabe(siege=heute.siege, remis=heute.remis, partien=heute.partien),
    )


async def _abrechnen(sitzung: DbSitzung, tisch: Tisch, partie: dienst.Partie) -> dienst.Partie:
    if not dienst.abzurechnen(partie):
        return partie
    ergebnis = dienst.ergebnis(partie)
    assert ergebnis is not None
    if dienst.ist_tagesspiel(partie.spiel) and tisch.name1 and tisch.name2:
        # Den Vergleich des Tages gibt es einmal - eine Revanche wählt ihn
        # nur noch einmal aus, sie zählt nicht doppelt.
        mitternacht = dt.datetime.combine(_heute(), dt.time(), tzinfo=ZEITZONE)
        if await speicher.heute_schon_abgelegt(
            sitzung, partie.spiel, tisch.name1, tisch.name2, mitternacht
        ):
            return dienst.abgerechnet(partie)
    await speicher.ablegen(sitzung, tisch, partie.spiel, ergebnis.gewinner, ergebnis.grund)
    return dienst.abgerechnet(partie)


def _heute() -> dt.date:
    return _jetzt().astimezone(ZEITZONE).date()


async def _tagesteile_holen(
    sitzung: DbSitzung, plaetze: _Plaetze, partie: dienst.Partie
) -> dienst.Partie:
    """Ein Spiel des Tages: Was die beiden am Tisch heute schon gespielt
    haben, auch anderswo, kommt auf ihre Plätze."""
    if not dienst.tagesteil_gilt(partie, _heute()):
        return partie
    namen = {s: n.casefold() for s in (1, 2) if (n := plaetze.name(s))}
    gespeichert = await speicher.tagesteile(sitzung, _heute(), partie.spiel, namen.values())
    teile = {s: gespeichert[n] for s, n in namen.items() if n in gespeichert}
    return dienst.tagesteile_einsetzen(partie, teile) if teile else partie


async def _tagesteile_sichern(sitzung: DbSitzung, plaetze: _Plaetze, partie: dienst.Partie) -> None:
    if not dienst.tagesteil_gilt(partie, _heute()):
        return
    for sitz in (1, 2):
        name = plaetze.name(sitz)
        teil = dienst.tagesteil(partie, sitz)
        if name and teil is not None:
            await speicher.speichere_tagesteil(
                sitzung, _heute(), partie.spiel, name.casefold(), teil
            )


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
                tagesgebunden=s.tagesgebunden,
                stufen=[StufeInfo(wert=w, text=t) for w, t in s.stufen.items()],
            )
            for s in dienst.SPIELE.values()
        ]
    )


@router.get("/tagesrangliste", summary="Wer heute die Spiele des Tages wie gespielt hat")
async def tagesrangliste(sitzung: DbSitzung, datum: dt.date | None = None) -> Tagesrangliste:
    """Über alle Tische, ohne Platz und ohne Cookie: Wer allein spielt,
    sieht hier den Vergleich mit allen anderen. Aufgehoben sind die
    letzten sieben Tage."""
    tag = datum or _heute()
    teile = await speicher.alle_tagesteile(sitzung, tag)
    vorgaben: dict[str, Any] = {}
    for kennung in teile:
        spiel = dienst.SPIELE.get(kennung)
        if spiel is not None and spiel.vorgabe == "tagesfragen":
            vorgaben[kennung] = await speicher.tagesfragen(sitzung, tag)
    return rangliste_des_tages(tag, teile, vorgaben)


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
    plaetze = _Plaetze(tisch, {})
    sitz = None
    if name is not None:
        token = secrets.token_urlsafe(32)
        _setze(sitzung, plaetze, 1, name, token, _jetzt())
        _setze_cookie(antwort, code, token, einstellungen)
        sitz = 1
    kanal.merke(code, tisch.id)
    return await _stand(sitzung, plaetze, sitz)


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
    plaetze = await _plaetze(sitzung, tisch)
    if tafel:
        return await _stand(sitzung, plaetze, None)
    sitz = _mein_sitz(plaetze, request)
    jetzt = _jetzt()
    if sitz is not None:
        zuletzt = plaetze.gesehen(sitz)
        if zuletzt is None or jetzt - zuletzt > GESEHEN_TAKT:
            plaetze.sehe(sitz, jetzt)
    return await _stand(sitzung, plaetze, sitz)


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
    plaetze = await _plaetze(sitzung, tisch)
    if (schon := _mein_sitz(plaetze, request)) is not None:
        return await _stand(sitzung, plaetze, schon)
    jetzt = _jetzt()
    token = secrets.token_urlsafe(32)
    if daten.uebernehmen is not None:
        sitz = daten.uebernehmen
        name = plaetze.name(sitz)
        if name is None:
            raise dienst.PlatzBesetzt("Dieser Platz ist frei - setz dich einfach.")
        dienst.pruefe_uebernahme(plaetze.gesehen(sitz), jetzt)
    else:
        name = dienst.pruefe_neuer_name(daten.name, plaetze.namen())
        sitz = dienst.freier_sitz(plaetze.namen())
    _setze(sitzung, plaetze, sitz, name, token, jetzt)
    if (partie := _partie(tisch)) is not None:
        partie = await _tagesteile_holen(sitzung, plaetze, partie)
        tisch.partie = (await _abrechnen(sitzung, tisch, partie)).model_dump(mode="json")
    await sitzung.flush()
    _setze_cookie(antwort, tisch.code, token, einstellungen)
    _melden(hintergrund, tisch)
    return await _stand(sitzung, plaetze, sitz)


@router.post("/tische/{code}/verlassen", summary="Den eigenen Platz freigeben")
async def verlassen(
    code: str,
    request: Request,
    sitzung: DbSitzung,
    antwort: Response,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    plaetze = await _plaetze(sitzung, tisch)
    sitz = _brauche_sitz(plaetze, request)
    partie = _partie(tisch)
    # Wer mitspielt und geht, gibt auf. Wer nur zuschaut, geht einfach.
    if (
        partie is not None
        and dienst.ergebnis(partie) is None
        and dienst.spielt_mit(partie, sitz)
        and not dienst.ist_tagesspiel(partie.spiel)
    ):
        tisch.partie = (await _abrechnen(sitzung, tisch, dienst.aufgeben(partie, sitz))).model_dump(
            mode="json"
        )
    await _raeume(sitzung, plaetze, sitz)
    antwort.delete_cookie(_cookie(tisch.code), path="/")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, plaetze, None)


@router.post("/tische/{code}/spiel", summary="Ein Spiel wählen und die Partie beginnen")
async def spiel_waehlen(
    code: str,
    daten: SpielWaehlen,
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    plaetze = await _plaetze(sitzung, tisch)
    sitz = _brauche_sitz(plaetze, request)
    heute = _heute()
    vorgabe = None
    gewaehlt = dienst.SPIELE.get(daten.spiel)
    if gewaehlt is not None and gewaehlt.vorgabe == "tagesfragen":
        vorgabe = await speicher.tagesfragen(sitzung, heute)
    partie = dienst.neue_partie(
        daten.spiel,
        _partie(tisch),
        besetzt=plaetze.besetzt(),
        waehler=sitz,
        zufall=_zufall(),
        heute=heute,
        vorgabe=vorgabe,
        stufe=daten.stufe,
    )
    partie = await _tagesteile_holen(sitzung, plaetze, partie)
    tisch.partie = (await _abrechnen(sitzung, tisch, partie)).model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, plaetze, sitz)


@router.post("/tische/{code}/zug", summary="Einen Zug machen")
async def zug(
    code: str,
    daten: Annotated[dict[str, Any], Body()],
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    plaetze = await _plaetze(sitzung, tisch)
    sitz = _brauche_sitz(plaetze, request)
    partie = _partie(tisch)
    if partie is None:
        raise Regelverstoss("Es läuft keine Partie - erst ein Spiel wählen.")
    partie = await _tagesteile_holen(sitzung, plaetze, partie)
    partie = dienst.ziehen(partie, sitz, daten, _zufall(), _jetzt())
    await _tagesteile_sichern(sitzung, plaetze, partie)
    partie = await _abrechnen(sitzung, tisch, partie)
    tisch.partie = partie.model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, plaetze, sitz)


@router.post("/tische/{code}/aufgeben", summary="Die laufende Partie aufgeben")
async def aufgeben(
    code: str,
    request: Request,
    sitzung: DbSitzung,
    hintergrund: BackgroundTasks,
) -> Tischstand:
    tisch = await speicher.tisch_mit_code(sitzung, dienst.normalisiere_code(code), sperren=True)
    plaetze = await _plaetze(sitzung, tisch)
    sitz = _brauche_sitz(plaetze, request)
    partie = _partie(tisch)
    if partie is None:
        raise Regelverstoss("Es läuft keine Partie.")
    partie = await _abrechnen(sitzung, tisch, dienst.aufgeben(partie, sitz))
    tisch.partie = partie.model_dump(mode="json")
    _melden(hintergrund, tisch)
    return await _stand(sitzung, plaetze, sitz)
