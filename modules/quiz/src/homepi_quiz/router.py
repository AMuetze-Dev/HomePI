"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Dieses Artefakt ist ``Zugang.OEFFENTLICH``: Mitspieler brauchen kein Konto,
genau wie die Besucher der Tischtennis-Tafel. Damit haengt die Pruefung NICHT
am Router, und jeder Endpunkt der Leitung traegt sein eigenes ``erfordert``.
``tests/unit/test_anmeldung.py`` geht alle Routen durch und kennt die offenen
namentlich - ein neuer Endpunkt ohne Pruefung macht die CI rot.

Spieler weisen sich mit einem Token im Cookie aus, eines je Runde:

* beim Beitritt erzeugt, 256 Bit aus ``secrets`` wie ein Sitzungstoken,
* ``httponly`` - ein XSS-Fund liefert es nicht,
* in der Datenbank nur als SHA-256.

Wer das Cookie verliert, bekommt von der Leitung einen Wiederkehrcode und
damit seinen Namen zurueck. Ueber den Namen allein kommt niemand hinein.

Weitere Regeln, die hier gelten:
  - summary= bei jedem Endpunkt: die generische Ansicht im Frontend zeigt ihn
  - feste Pfade VOR parametrisierten, sonst liest FastAPI das Wort als UUID
  - Fehler ueber eigene ServiceError-Klassen, nie HTTPException
  - Rueckgabetypen annotieren, sonst fehlt das OpenAPI-Schema
"""

from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import functools
import random
import secrets
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator, Callable, Coroutine, Hashable, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal, cast

import anyio
from fastapi import APIRouter, Body, Depends, Request, Response, status
from fastapi.params import Depends as Abhaengigkeit
from fastapi.responses import StreamingResponse
from fastapi.routing import APIRoute
from homepi_core.auth import Benutzer, MoeglicherBenutzer, Rolle, darf, erfordert
from homepi_core.auth import speicher as auth_speicher
from homepi_core.auth.dienst import neues_token
from homepi_core.auth.passwoerter import hashe_token
from homepi_core.deps import DbSitzung, Einstellungen
from pydantic import TypeAdapter
from starlette.background import BackgroundTask, BackgroundTasks

from . import abschluss, austausch, dienst, joker, speicher, statistik, urkunde, vorrat
from .kanal import kanal
from .modelle import (
    Antwort,
    Buzzer,
    Buzzerwertung,
    Frage,
    Katalog,
    Moderation,
    Runde,
    Spieler,
)
from .schemas import (
    AntwortEingabe,
    AntwortSicht,
    AuswahlDaten,
    AuswertungAntwort,
    Beitritt,
    BeitrittOffen,
    BildauswahlDaten,
    BildDaten,
    BildSichtbar,
    BlockPlatz,
    BlockSicht,
    BuzzerDruck,
    BuzzerSicht,
    BuzzerUrteil,
    EigeneAntwort,
    Element,
    FrageAusgabe,
    FrageAuswertung,
    FrageDaten,
    FrageEingabe,
    FrageQuoteSicht,
    FrageWaehlen,
    FreierKatalog,
    Freigabe,
    FreitextDaten,
    Handwertung,
    Herkunftsangabe,
    HotspotDaten,
    Ich,
    ImportErgebnis,
    JokerEinsetzen,
    JokerEintrag,
    JokerGabeSicht,
    JokerHilfe,
    JokerMeins,
    JokerPaar,
    JokerSchenken,
    JokerSicht,
    JokerWahl,
    KatalogAusgabe,
    KatalogDetail,
    KatalogEingabe,
    Korrektur,
    OhneLeitungSchalter,
    Phase,
    Platz,
    Reaktion,
    ReaktionenSchalter,
    Reihenfolge,
    RundeAnlegen,
    RundeAusgabe,
    RundeGestartet,
    Rundenstand,
    Rundenstatus,
    RundeStarten,
    SchaetzDaten,
    SortierDaten,
    SpielerSicht,
    StatistikSicht,
    Steuerung,
    Strittig,
    TafelSchalter,
    TeamAnlegen,
    TeamPlatz,
    TeamZuweisen,
    Uebersicht,
    VerweiseEingabe,
    VerweisQuelle,
    Vorratsteil,
    Weiter,
    Wiederkehrcode,
    ZahlDaten,
    Zeigen,
    Zugang,
    ZuordnenDaten,
    Zusammenfassung,
)

ARTEFAKT = "quiz"

#: Kataloge und laufende Runden ansehen.
LESEN = erfordert(ARTEFAKT, Rolle.LESER)
#: Fragen schreiben, Runden leiten - die eigentliche Arbeit am Quizabend.
LEITEN = erfordert(ARTEFAKT, Rolle.NUTZER)
#: Einen ganzen Katalog wegwerfen.
VERWALTEN = erfordert(ARTEFAKT, Rolle.VERWALTER)

#: Fuehren: Leitung einer Runde - mit Recht auf das Artefakt oder mit dem
#: Moderatorcode genau dieser Runde. Wer ohne Konto startet, ist so Leitung.
LEITUNG_COOKIE = "homepi_quiz_leitung_"
LEITUNG_DAUER = dt.timedelta(days=7)

COOKIE_PRAEFIX = "homepi_quiz_"
#: Ein Quizabend, nicht ein Konto: zwei Tage reichen fuer jede Runde, die
#: ueber Mitternacht geht.
COOKIE_DAUER = dt.timedelta(days=2)

_FRAGEDATEN: TypeAdapter[FrageDaten] = TypeAdapter(FrageDaten)

#: Wie gross ein Bild zum Handy kommt.
Groesse = Literal["voll", "klein"]


async def _melden(runde_id: uuid.UUID) -> None:
    # async, nicht sync: Synchrone Hintergrundaufgaben laufen in einem
    # Thread, und dort waere das Wecken der Streams nicht sicher.
    kanal.melden(runde_id)


async def _melden_code(code: str) -> None:
    kanal.melden_code(code)


def _aufgabe(request: Request) -> BackgroundTask | None:
    """Welche Runde eine Aenderung betrifft - aus dem Pfad."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    # Eine Reaktion ist kein neuer Stand - sie geht eigens an die Tafel.
    if request.url.path.endswith("/reaktion"):
        return None
    params = request.path_params
    if "runde_id" in params:
        try:
            return BackgroundTask(_melden, uuid.UUID(str(params["runde_id"])))
        except ValueError:
            return None
    if "code" in params:
        return BackgroundTask(_melden_code, str(params["code"]))
    return None


class _MeldendeRoute(APIRoute):
    """Nach jeder erfolgreichen Aenderung an einer Runde: alle Streams wecken.

    Als Hintergrundaufgabe der Antwort, also nach dem Senden - und damit
    nach dem Commit (``DbSitzung`` committet vor der Antwort). Wer geweckt
    wird und nachfragt, liest schon den neuen Stand. Eine abgelehnte Anfrage
    endet in einer Ausnahme und meldet nichts.

    Eine Routenklasse statt einer Abhaengigkeit am Router: So bleibt die
    Liste der Abhaengigkeiten je Endpunkt das, was sie ist - die Pruefung,
    wer ihn aufrufen darf. ``test_ohne_konto_geht_genau_die_liste`` liest
    genau diese Liste.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        weiter = super().get_route_handler()

        async def behandeln(request: Request) -> Response:
            antwort = await weiter(request)
            aufgabe = _aufgabe(request)
            if aufgabe is not None and antwort.status_code < 400:
                alle = BackgroundTasks()
                if antwort.background is not None:
                    alle.add_task(antwort.background)
                alle.add_task(aufgabe)
                antwort.background = alle
            return antwort

        return behandeln


router = APIRouter(route_class=_MeldendeRoute)

#: So lange lebt ein Stream, dann verbindet der Browser von selbst neu. Lange
#: offene Verbindungen ueberleben Proxys und Handy-Funkzellen schlecht.
STROM_DAUER = 300.0
#: So oft schickt ein ruhiger Stream ein Lebenszeichen - sonst schliesst ein
#: Proxy die Verbindung, weil nichts kommt.
LEBENSZEICHEN = 15.0
#: Nach einem Abbruch: so lange wartet der Browser, bevor er neu verbindet.
WIEDERVERBINDEN_MS = 2000


def _leitungs_cookie(runde_id: uuid.UUID) -> str:
    return f"{LEITUNG_COOKIE}{runde_id.hex}"


def _darf(benutzer: Benutzer | None, rolle: Rolle) -> bool:
    return benutzer is not None and darf(auth_speicher.rechte_von(benutzer), ARTEFAKT, rolle)


def _fuehrt(
    eintrag: Moderation | None,
    runde_id: uuid.UUID,
    request: Request,
    benutzer: Benutzer | None,
    rolle: Rolle,
) -> bool:
    return dienst.leitung_erlaubt(
        mit_recht=_darf(benutzer, rolle),
        gespeicherter_hash=eintrag.code_hash if eintrag else None,
        token=request.cookies.get(_leitungs_cookie(runde_id)),
    )


def _leitung(rolle: Rolle) -> Abhaengigkeit:
    async def pruefen(
        runde_id: uuid.UUID, request: Request, sitzung: DbSitzung, benutzer: MoeglicherBenutzer
    ) -> None:
        eintrag = await speicher.moderation(sitzung, runde_id)
        if not _fuehrt(eintrag, runde_id, request, benutzer, rolle):
            raise dienst.LeitungVerweigert(
                "Diese Runde leitest du nicht. Gib den Moderatorcode ein, um sie zu übernehmen."
            )
        if eintrag is not None and dienst.aktivitaet_merken(eintrag.zuletzt_aktiv, _jetzt()):
            eintrag.zuletzt_aktiv = _jetzt()

    return cast(Abhaengigkeit, Depends(pruefen))


#: Ansehen: Steuerung, Auswertung, Ergebnis.
ZUSEHEN = _leitung(Rolle.LESER)
#: Steuern: alles, was die Runde veraendert.
FUEHREN = _leitung(Rolle.NUTZER)


def _setze_leitungs_cookie(
    antwort: Response, runde_id: uuid.UUID, code: str, einstellungen: Einstellungen
) -> None:
    antwort.set_cookie(
        _leitungs_cookie(runde_id),
        code,
        max_age=int(LEITUNG_DAUER.total_seconds()),
        httponly=True,
        secure=einstellungen.ist_produktion,
        samesite="lax",
        path="/",
    )


async def _moderation_anlegen(
    sitzung: DbSitzung, runde: Runde, *, ohne_konto: bool, eigener_katalog: bool = False
) -> str:
    code = dienst.neuer_moderatorcode()
    await speicher.moderation_setzen(
        sitzung,
        runde.id,
        hashe_token(code),
        ohne_konto=ohne_konto,
        eigener_katalog=eigener_katalog,
    )
    return code


async def _aufraeumen(sitzung: DbSitzung) -> None:
    """Runden ohne Konto, die zwei Tage ruhen, samt eigenem Katalog.

    Kein Zeitplan-Dienst dafuer: aufgeraeumt wird, wenn ohnehin jemand
    vorbeikommt - beim Blick auf die Kachel und beim Starten.
    """
    for runde_id, katalog_id, eigener in await speicher.abgelaufene(
        sitzung, dienst.aufraeumgrenze(_jetzt())
    ):
        await speicher.runde_und_katalog_loeschen(
            sitzung, runde_id, katalog_id if eigener else None
        )
        kanal.vergessen(runde_id)


def _jetzt() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


# ------------------------------------------------------- Buzzer, fair


def _ms(dauer: dt.timedelta) -> int:
    return int(dauer.total_seconds() * 1000)


@dataclass(slots=True)
class Buzzerlage:
    """Die Druecke einer Frage, in der Reihenfolge, in der sie zaehlen."""

    druecke: list[Buzzer]
    wertung: dict[uuid.UUID, Buzzerwertung]
    #: So lange kann der Erste noch ueberholt werden. 0: Er ist sicher dran.
    wartezeit_ms: int
    #: Wann die Leitung freigegeben hat. None: Der Buzzer ist noch zu.
    frei_seit: dt.datetime | None

    @property
    def wertet(self) -> bool:
        return self.wartezeit_ms > 0

    @property
    def dran(self) -> Buzzer | None:
        if self.wertet:
            return None
        return dienst.buzzer_dran([(d, d.urteil) for d in self.druecke])


async def _buzzerlage(sitzung: DbSitzung, runde_id: uuid.UUID, frage_id: uuid.UUID) -> Buzzerlage:
    druecke = await speicher.druecke(sitzung, runde_id, frage_id)
    wertung = await speicher.wertungen(sitzung, [d.id for d in druecke])
    reihe = dienst.buzzer_reihe(
        [(d, wertung[d.id].wertung_ms if d.id in wertung else None, d.reihe) for d in druecke]
    )
    kopf = dienst.buzzer_dran([(d, d.urteil) for d in reihe])
    start = await speicher.buzzerstart(sitzung, runde_id, frage_id)
    warten = 0
    if kopf is not None and kopf.id in wertung and start is not None:
        warten = dienst.buzzer_wartezeit(
            wertung[kopf.id].wertung_ms, verstrichen_ms=_ms(_jetzt() - start)
        )
    return Buzzerlage(reihe, wertung, warten, start)


def _trostgrund(frage_id: uuid.UUID) -> str:
    return f"buzzer:{frage_id}"


async def _buzzer_zumachen(sitzung: DbSitzung, runde: Runde, frage_id: uuid.UUID) -> None:
    """Alles auf Anfang: keine Druecke, keine Freigabe, keine laufende Uhr -
    und keine Punkte aus Urteilen, die damit nicht mehr gelten."""
    await speicher.buzzer_loeschen(sitzung, runde.id, frage_id)
    await speicher.korrekturen_loeschen(sitzung, runde.id, _trostgrund(frage_id))
    await speicher.buzzerstart_loeschen(sitzung, runde.id, frage_id)
    runde.frist = None


def _wecken_nach(runde_id: uuid.UUID, ms: int) -> None:
    """Steht fest, wer dran ist, sollen es alle sofort sehen - nicht erst,
    wenn ihr Handy im Ruhetakt wieder nachfragt."""
    if ms > 0:
        asyncio.get_running_loop().call_later(ms / 1000 + 0.05, kanal.melden, runde_id)


# ------------------------------------------------------- Vorrat

#: Kleine Fassungen, einmal gerechnet fuer alle Handys. Knapp 50 MB reichen
#: fuer mehrere Kataloge voller Fotos.
_KLEIN = vorrat.Zwischenspeicher(grenze=48 * 1024 * 1024)
_RECHNET: dict[Hashable, asyncio.Lock] = {}


async def _kleinbild(
    sitzung: DbSitzung, frage_id: uuid.UUID, teil: str, fassung: int
) -> tuple[bytes, str] | None:
    """Die kleine Fassung, gerechnet ausserhalb der Ereignisschleife.

    Zwanzig Handys, die gleichzeitig fragen, warten auf eine Rechnung.
    """
    kennung = (frage_id, teil, fassung)
    if not _KLEIN.kennt(kennung):
        sperre = _RECHNET.setdefault(kennung, asyncio.Lock())
        async with sperre:
            if not _KLEIN.kennt(kennung):
                inhalt = await speicher.vorratsinhalt(sitzung, frage_id, teil)
                klein = await anyio.to_thread.run_sync(vorrat.kleinbild, inhalt) if inhalt else None
                _KLEIN.ablegen(kennung, klein)
                if not _KLEIN.kennt(kennung) and klein is not None:
                    # Zu gross fuer den Speicher - dann eben ohne ihn.
                    _RECHNET.pop(kennung, None)
                    return klein
        _RECHNET.pop(kennung, None)
    return _KLEIN.holen(kennung)


#: Breite und Hoehe je Fassung eines Bildes - die Leitung fragt bei jeder
#: Antwort nach, und das Bild selbst hat Megabytes.
_BILDMASS: dict[tuple[uuid.UUID, int], dienst.Bildmass | None] = {}
_BILDMASS_GRENZE = 500


async def _bildmass(sitzung: DbSitzung, frage: FrageAusgabe) -> dienst.Bildmass | None:
    """Nur fuer "Bild antippen" - alles andere hat keine Abweichung."""
    if not isinstance(frage.daten, HotspotDaten):
        return None
    fassung = next(
        (f for _, t, f in await speicher.vorratsquellen(sitzung, [frage.id]) if t == "bild"), None
    )
    if fassung is None:
        return None
    kennung = (frage.id, fassung)
    if kennung not in _BILDMASS:
        if len(_BILDMASS) >= _BILDMASS_GRENZE:
            _BILDMASS.clear()
        inhalt = await speicher.vorratsinhalt(sitzung, frage.id, "bild")
        _BILDMASS[kennung] = vorrat.bildmass(inhalt) if inhalt else None
    return _BILDMASS[kennung]


async def _geheimnis(sitzung: DbSitzung, runde_id: uuid.UUID) -> bytes:
    return await speicher.vorratsgeheimnis(sitzung, runde_id, secrets.token_bytes(32))


async def _schluessel(
    sitzung: DbSitzung, runde: Runde, frage: FrageAusgabe, phase: Phase
) -> dict[str, str]:
    """Die Schluessel zu dem, was von dieser Frage gerade oeffentlich ist."""
    teile = []
    if frage.hat_bild and dienst.bild_oeffentlich(phase, runde.bild_sichtbar):
        teile.append("bild")
    teile += [
        m for m in frage.medien if m.startswith("option-") and dienst.medium_oeffentlich(m, phase)
    ]
    if not teile:
        return {}
    geheimnis = await _geheimnis(sitzung, runde.id)
    return {t: vorrat.als_text(vorrat.schluessel(geheimnis, frage.id, t)) for t in teile}


def _angegebene_laenge(request: Request) -> int:
    """Content-Length - und 0, wenn sie fehlt oder Unsinn ist (sonst 500)."""
    try:
        return max(0, int(request.headers.get("content-length") or 0))
    except ValueError:
        return 0


async def _gedeckelt_lesen(request: Request, pruefe: Callable[[int], None]) -> bytes:
    """Den Rumpf lesen, aber nie mehr als `pruefe` zulaesst.

    Ohne Laengenangabe (chunked) sah die Pruefung davor 0, und
    `request.body()` las unbegrenzt in den Speicher.
    """
    roh = bytearray()
    async for teil in request.stream():
        roh += teil
        pruefe(len(roh))
    return bytes(roh)


# ------------------------------------------------------------- Spielertoken


@dataclass(slots=True)
class Zugriff:
    runde: Runde
    spieler: Spieler | None
    #: Die Runde laeuft ohne Moderator, und dieses Geraet fuehrt sie.
    leitet: bool = False


def _cookie(code: str) -> str:
    return f"{COOKIE_PRAEFIX}{code}"


async def hole_zugriff(
    code: str, request: Request, sitzung: DbSitzung, benutzer: MoeglicherBenutzer
) -> Zugriff:
    """Die Runde zum Code und, falls das Cookie passt, der Spieler dazu."""
    runde = await speicher.runde_mit_code(sitzung, dienst.normalisiere_code(code))
    kanal.merke(runde.code, runde.id)
    token = request.cookies.get(_cookie(runde.code))
    spieler = (
        await speicher.spieler_mit_token(sitzung, runde.id, hashe_token(token)) if token else None
    )
    leitet = await speicher.ohne_leitung(sitzung, runde.id) and _fuehrt(
        await speicher.moderation(sitzung, runde.id), runde.id, request, benutzer, Rolle.NUTZER
    )
    return Zugriff(runde, spieler, leitet)


async def hole_spieler(zugriff: Annotated[Zugriff, Depends(hole_zugriff)]) -> Zugriff:
    if zugriff.spieler is None:
        raise dienst.NichtBeigetreten("Du bist dieser Runde noch nicht beigetreten.")
    return zugriff


RundenZugriff = Annotated[Zugriff, Depends(hole_zugriff)]
SpielerZugriff = Annotated[Zugriff, Depends(hole_spieler)]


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


# ------------------------------------------------------------- Uebersetzung


def _frage_ausgabe(
    frage: Frage,
    bilder: set[uuid.UUID],
    medien: dict[uuid.UUID, list[str]] | None = None,
    *,
    position: int | None = None,
    verlinkt_aus: VerweisQuelle | None = None,
    herkunft: Herkunftsangabe | None = None,
    gespielt: dt.datetime | None = None,
) -> FrageAusgabe:
    return FrageAusgabe(
        id=frage.id,
        position=frage.position if position is None else position,
        verlinkt_aus=verlinkt_aus,
        herkunft=herkunft,
        gespielt=gespielt,
        text=frage.text,
        kategorie=frage.kategorie,
        punkte=frage.punkte,
        zeitlimit=frage.zeitlimit,
        hat_bild=frage.id in bilder,
        medien=(medien or {}).get(frage.id, []),
        daten=_FRAGEDATEN.validate_python(frage.daten),
    )


@dataclass(slots=True)
class Eintrag:
    """Eine Frage im Katalog - eigene oder verlinkte."""

    frage: Frage
    position: int
    quelle: Katalog | None = None


async def _eintraege(sitzung: DbSitzung, katalog_id: uuid.UUID) -> list[Eintrag]:
    """Eigene Fragen und Verweise eines Katalogs, in seiner Reihenfolge."""
    eigene = {f.id: Eintrag(f, f.position) for f in await speicher.fragen(sitzung, katalog_id)}
    verlinkte = {
        f.id: Eintrag(f, v.position, k) for v, f, k in await speicher.verweise(sitzung, katalog_id)
    }
    reihe = dienst.ordne_eintraege(
        [(i, e.position) for i, e in eigene.items()],
        [(i, e.position) for i, e in verlinkte.items()],
    )
    return [eigene.get(i) or verlinkte[i] for i in reihe]


async def _fragen(
    sitzung: DbSitzung,
    katalog_id: uuid.UUID,
    *,
    gespielt: bool = False,
    ausser_runde: uuid.UUID | None = None,
) -> list[FrageAusgabe]:
    eintraege = await _eintraege(sitzung, katalog_id)
    ids = [e.frage.id for e in eintraege]
    bilder = await speicher.mit_bild(sitzung, ids)
    medien = await speicher.medien_von(sitzung, ids)
    herkuenfte = await speicher.herkuenfte(sitzung, ids)
    zuletzt = await speicher.zuletzt_gespielt(sitzung, ids, ausser_runde) if gespielt else {}
    return [
        _frage_ausgabe(
            e.frage,
            bilder,
            medien,
            position=e.position,
            verlinkt_aus=(
                VerweisQuelle(katalog_id=e.quelle.id, titel=e.quelle.titel) if e.quelle else None
            ),
            herkunft=(
                Herkunftsangabe(quelle=h.quelle, seit=h.seit)
                if (h := herkuenfte.get(e.frage.id))
                else None
            ),
            gespielt=zuletzt.get(e.frage.id),
        )
        for e in eintraege
    ]


async def _gespielte(sitzung: DbSitzung, runde: Runde) -> list[FrageAusgabe]:
    """Die Fragen, die in dieser Runde drankommen."""
    fragen = await _fragen(sitzung, runde.katalog_id)
    if await speicher.ohne_leitung(sitzung, runde.id):
        return [f for f in fragen if dienst.ohne_leitung_spielbar(f)]
    return fragen


async def _katalog_detail(sitzung: DbSitzung, katalog_id: uuid.UUID) -> KatalogDetail:
    eintrag = await speicher.katalog(sitzung, katalog_id)
    fragen = await _fragen(sitzung, katalog_id, gespielt=True)
    return KatalogDetail(
        id=eintrag.id,
        titel=eintrag.titel,
        beschreibung=eintrag.beschreibung,
        anzahl_fragen=len(fragen),
        geaendert=eintrag.geaendert,
        freigegeben=await speicher.ist_frei(sitzung, katalog_id),
        fragen=fragen,
    )


async def _runde_ausgabe(sitzung: DbSitzung, runde: Runde) -> RundeAusgabe:
    katalog = await speicher.katalog(sitzung, runde.katalog_id)
    return RundeAusgabe(
        id=runde.id,
        code=runde.code,
        katalog_id=runde.katalog_id,
        katalog_titel=katalog.titel,
        status=_status(runde),
        anzahl_spieler=await speicher.anzahl_spieler(sitzung, runde.id),
        angelegt=runde.angelegt,
        beitritt_offen=runde.beitritt_offen,
    )


def _status(runde: Runde) -> Rundenstatus:
    return runde.status  # type: ignore[return-value]


def _phase(runde: Runde) -> Phase:
    return runde.phase  # type: ignore[return-value]


def _aktuelle(fragen: list[FrageAusgabe], runde: Runde) -> tuple[int, FrageAusgabe] | None:
    return next(((i, f) for i, f in enumerate(fragen) if f.id == runde.frage_id), None)


@dataclass(slots=True)
class Lage:
    """Wer mitspielt, mit welchen Punkten, in welchem Team."""

    leute: list[Spieler]
    plaetze: list[dienst.Rang]
    teams: list[dienst.Teamrang]
    team_von: dict[uuid.UUID, uuid.UUID]
    teamname: dict[uuid.UUID, str]


async def _lage(sitzung: DbSitzung, runde: Runde) -> Lage:
    leute = await speicher.spieler_der_runde(sitzung, runde.id)
    punkte = await speicher.punktestaende(sitzung, runde.id)
    plaetze = dienst.rangliste((s.id, s.name, punkte.get(s.id, 0)) for s in leute)
    teams = await speicher.teams(sitzung, runde.id)
    team_von = await speicher.mitgliedschaften(sitzung, runde.id)
    teamplaetze = dienst.teamrangliste(
        [(t.id, t.name) for t in teams],
        [(team_von.get(s.id), punkte.get(s.id, 0)) for s in leute],
    )
    return Lage(leute, plaetze, teamplaetze, team_von, {t.id: t.name for t in teams})


@dataclass
class Wertung:
    """Fragen, Ergebnisse und Teilnehmer - Stoff fuer Bloecke und Statistik.
    Mit Teams sind die Teilnehmer die Teams."""

    fragen: list[statistik.Fragebild]
    reihe: list[statistik.Fragebild]
    ergebnisse: list[statistik.Ergebnis]
    teilnehmer: dict[Hashable, str]
    #: Teilnehmer -> ein Spieler, dem die Leitung einen Joker schenken kann.
    vertreter: dict[Hashable, uuid.UUID]


async def _wertung(
    sitzung: DbSitzung,
    runde: Runde,
    lage: Lage,
    fragen: list[FrageAusgabe],
    *,
    je_spieler: bool = False,
) -> Wertung:
    bilder = [
        statistik.Fragebild(id=str(f.id), nummer=i, text=f.text, kategorie=f.kategorie)
        for i, f in enumerate(fragen, start=1)
    ]
    nach_id = {b.id: b for b in bilder}
    punkte: dict[tuple[str, uuid.UUID], int] = defaultdict(int)
    antwort: dict[tuple[str, uuid.UUID], tuple[bool | None, int | None]] = {}
    buzzer: dict[tuple[str, uuid.UUID], str] = {}
    for a in await speicher.alle_antworten(sitzung, runde.id):
        schluessel = (str(a.frage_id), a.spieler_id)
        punkte[schluessel] += a.punkte or 0
        antwort[schluessel] = (a.richtig, a.punkte)
    for d in await speicher.alle_druecke(sitzung, runde.id):
        schluessel = (str(d.frage_id), d.spieler_id)
        punkte[schluessel] += d.punkte or 0
        buzzer[schluessel] = d.urteil
    for k in await speicher.frage_korrekturen(sitzung, runde.id):
        teile = k.grund.split(":")
        if len(teile) > 1:
            punkte[(teile[1], k.spieler_id)] += k.punkte

    mit_teams = bool(lage.teams) and not je_spieler
    if mit_teams:
        teilnehmer: dict[Hashable, str] = {t.id: t.name for t in lage.teams}
        vertreter: dict[Hashable, uuid.UUID] = {}
        for s in lage.leute:
            team = lage.team_von.get(s.id)
            if team is not None:
                vertreter.setdefault(team, s.id)
    else:
        teilnehmer = {s.id: s.name for s in lage.leute}
        vertreter = {s.id: s.id for s in lage.leute}

    ergebnisse: list[statistik.Ergebnis] = []
    for schluessel in set(punkte) | set(antwort) | set(buzzer):
        frage_id, spieler_id = schluessel
        wer: Hashable | None = lage.team_von.get(spieler_id) if mit_teams else spieler_id
        if wer is None or wer not in teilnehmer:
            continue
        ergebnisse.append(
            statistik.Ergebnis(
                frage_id=frage_id,
                wer=wer,
                punkte=punkte.get(schluessel, 0),
                richtig=abschluss.urteil(
                    antwort=antwort.get(schluessel), buzzer=buzzer.get(schluessel)
                ),
            )
        )
    return Wertung(
        fragen=bilder,
        reihe=[nach_id[k] for k in runde.erledigt if k in nach_id],
        ergebnisse=ergebnisse,
        teilnehmer=teilnehmer,
        vertreter=vertreter,
    )


def _blocksicht(stand: statistik.Blockstand, wertung: Wertung) -> BlockSicht:
    return BlockSicht(
        titel=stand.titel,
        anzahl=stand.anzahl,
        gespielt=stand.gespielt,
        fertig=stand.fertig,
        rangliste=[
            BlockPlatz(
                name=r.name,
                punkte=r.punkte,
                rang=r.rang,
                spieler_id=wertung.vertreter.get(r.schluessel),
            )
            for r in stand.rangliste
        ],
    )


def _bloecke(wertung: Wertung, erledigt: set[str]) -> list[BlockSicht]:
    return [
        _blocksicht(
            statistik.blockstand(
                b, erledigt=erledigt, ergebnisse=wertung.ergebnisse, teilnehmer=wertung.teilnehmer
            ),
            wertung,
        )
        for b in statistik.bloecke(wertung.fragen)
    ]


async def _block_ende(
    sitzung: DbSitzung, runde: Runde, lage: Lage, fragen: list[FrageAusgabe]
) -> BlockSicht | None:
    """Der Block, den die gerade aufgeloeste Frage abschliesst."""
    if _phase(runde) != "aufgeloest" or runde.frage_id is None:
        return None
    wertung = await _wertung(sitzung, runde, lage, fragen)
    erledigt = set(runde.erledigt)
    block = statistik.block_ende(
        statistik.bloecke(wertung.fragen), str(runde.frage_id), erledigt=erledigt
    )
    if block is None:
        return None
    return _blocksicht(
        statistik.blockstand(
            block, erledigt=erledigt, ergebnisse=wertung.ergebnisse, teilnehmer=wertung.teilnehmer
        ),
        wertung,
    )


async def _statistik(sitzung: DbSitzung, runde: Runde, wertung: Wertung) -> StatistikSicht:
    s = statistik.statistik(
        wertung.reihe, ergebnisse=wertung.ergebnisse, teilnehmer=wertung.teilnehmer
    )

    def sicht(q: statistik.FrageQuote | None) -> FrageQuoteSicht | None:
        return FrageQuoteSicht(**dataclasses.asdict(q)) if q else None

    return StatistikSicht(
        je_frage=[FrageQuoteSicht(**dataclasses.asdict(q)) for q in s.je_frage],
        quote=s.quote,
        schwerste=sicht(s.schwerste),
        leichteste=sicht(s.leichteste),
        verlauf=s.verlauf,
        joker=sum(1 for e in await _einsaetze(sitzung, runde.id) if not e.wert.get("gluecksrad")),
    )


def _teamplaetze(lage: Lage) -> list[TeamPlatz]:
    return [
        TeamPlatz(id=t.id, name=t.name, punkte=t.punkte, rang=t.rang, mitglieder=t.mitglieder)
        for t in lage.teams
    ]


def _team_des(lage: Lage, spieler_id: object) -> str | None:
    team_id = lage.team_von.get(spieler_id)  # type: ignore[call-overload]
    return lage.teamname.get(team_id) if team_id else None


async def _steuerung(sitzung: DbSitzung, runde: Runde) -> Steuerung:
    jetzt = _jetzt()
    fragen = await _fragen(sitzung, runde.katalog_id, gespielt=True, ausser_runde=runde.id)
    ohne = await speicher.ohne_leitung(sitzung, runde.id)
    spielbar = sum(1 for f in fragen if dienst.ohne_leitung_spielbar(f))
    if ohne and runde.status != "beendet":
        # Wer leitet, spielt mit: keine Frage, keine Loesung, keine Antworten.
        fragen = []
    aktuell = _aktuelle(fragen, runde)
    lage = await _lage(sitzung, runde)
    leute, plaetze = lage.leute, lage.plaetze
    namen = {s.id: s.name for s in leute}
    gesehen = {s.id: s.zuletzt_gesehen for s in leute}
    arten = await speicher.rundenjoker_arten(sitzung, runde.id)

    antworten: list[AntwortSicht] = []
    buzzer: list[BuzzerSicht] = []
    buzzer_wertet = False
    frei_seit = None
    if aktuell is not None:
        _, frage = aktuell
        mass = await _bildmass(sitzung, frage)
        for eintrag in await speicher.antworten(sitzung, runde.id, frage.id):
            antworten.append(
                AntwortSicht(
                    id=eintrag.id,
                    spieler_id=eintrag.spieler_id,
                    spieler=namen.get(eintrag.spieler_id, "?"),
                    anzeige=dienst.anzeige(frage.daten, eintrag.wert, frage.id, mass),
                    eingeloggt=eintrag.eingeloggt,
                    punkte=eintrag.punkte,
                    richtig=eintrag.richtig,
                    wert=eintrag.wert,
                    abweichung=dienst.abweichung(frage.daten, eintrag.wert, mass),
                )
            )
        antworten.sort(key=lambda a: a.spieler.casefold())
        buzzerlage = await _buzzerlage(sitzung, runde.id, frage.id)
        buzzer_wertet = buzzerlage.wertet
        frei_seit = buzzerlage.frei_seit
        for position, druck in enumerate(buzzerlage.druecke, start=1):
            wertung = buzzerlage.wertung.get(druck.id)
            buzzer.append(
                BuzzerSicht(
                    spieler_id=druck.spieler_id,
                    spieler=namen.get(druck.spieler_id, "?"),
                    position=position,
                    urteil=druck.urteil,  # type: ignore[arg-type]
                    reaktion_ms=wertung.wertung_ms if wertung else None,
                    ausgleich_ms=wertung.verstrichen_ms - wertung.wertung_ms if wertung else None,
                )
            )

    return Steuerung(
        runde=await _runde_ausgabe(sitzung, runde),
        phase=_phase(runde),
        frage=aktuell[1] if aktuell else None,
        # Als "offen": Wer vorliest, braucht die gemischte Reihenfolge der Handys,
        # bevor die Frage dort steht - danach laeuft schon die Uhr.
        vorlesen=dienst.oeffentliche_frage(aktuell[1], aktuell[0], len(fragen), "offen")
        if aktuell
        else None,
        fragen=fragen,
        beantwortet=[uuid.UUID(f) for f in runde.erledigt],
        bild_sichtbar=runde.bild_sichtbar,
        frist=runde.frist,
        jetzt=jetzt,
        spieler=[
            SpielerSicht(
                id=platz.schluessel,  # type: ignore[arg-type]
                name=platz.name,
                punkte=platz.punkte,
                rang=platz.rang,
                zuletzt_gesehen=gesehen[platz.schluessel],  # type: ignore[index]
                verbunden=dienst.verbunden(gesehen[platz.schluessel], jetzt),  # type: ignore[index]
                team_id=lage.team_von.get(platz.schluessel),  # type: ignore[call-overload]
            )
            for platz in plaetze
        ],
        antworten=antworten,
        buzzer=buzzer,
        buzzer_frei_seit=frei_seit,
        buzzer_wertet=buzzer_wertet,
        teams=_teamplaetze(lage),
        joker=_in_reihe({k for k, start in arten.items() if start}),
        joker_verdienen=_in_reihe({k for k, start in arten.items() if not start}),
        joker_gaben=[
            JokerGabeSicht(
                id=g.id,
                joker=g.joker,
                an=lage.teamname.get(g.team_id, namen.get(g.spieler_id, "?"))
                if g.team_id
                else namen.get(g.spieler_id, "?"),
                angelegt=g.angelegt,
            )
            for g in await speicher.jokergaben(sitzung, runde.id)
        ],
        joker_einsaetze=_joker_sichten(
            joker.bei_frage(await _einsaetze(sitzung, runde.id), runde.frage_id), namen
        ),
        reaktionen_an=await speicher.reaktionen_an(sitzung, runde.id),
        tafel=cast(Any, await speicher.tafelansicht(sitzung, runde.id)),
        block_ende=await _block_ende(sitzung, runde, lage, fragen),
        ohne_leitung=ohne,
        ohne_leitung_fragen=spielbar,
    )


# ------------------------------------------------------------- Joker


def _in_reihe(kennungen: set[str]) -> list[str]:
    return [k for k in joker.KATALOG if k in kennungen]


async def _einsaetze(sitzung: DbSitzung, runde_id: uuid.UUID) -> list[joker.Einsatz]:
    return [
        joker.Einsatz(
            id=e.id,
            kennung=e.joker,
            spieler_id=e.spieler_id,
            team_id=e.team_id,
            frage_id=e.frage_id,
            ziel_id=e.ziel_id,
            wert=e.wert,
        )
        for e in await speicher.jokereinsaetze(sitzung, runde_id)
    ]


async def _gaben(sitzung: DbSitzung, runde_id: uuid.UUID) -> list[joker.Gabe]:
    return [
        joker.Gabe(kennung=g.joker, spieler_id=g.spieler_id, team_id=g.team_id)
        for g in await speicher.jokergaben(sitzung, runde_id)
    ]


async def _vorrat(
    sitzung: DbSitzung,
    runde_id: uuid.UUID,
    spieler_id: uuid.UUID,
    team_id: uuid.UUID | None,
    einsaetze: list[joker.Einsatz],
) -> dict[str, int]:
    arten = await speicher.rundenjoker_arten(sitzung, runde_id)
    return joker.vorrat(
        start={k for k, start in arten.items() if start},
        gaben=await _gaben(sitzung, runde_id),
        einsaetze=einsaetze,
        spieler_id=spieler_id,
        team_id=team_id,
    )


def _joker_sichten(einsaetze: list[joker.Einsatz], namen: dict[uuid.UUID, str]) -> list[JokerSicht]:
    return [
        JokerSicht(
            name=namen.get(e.spieler_id, "?"),
            joker=e.kennung,
            ziel=namen.get(e.ziel_id) if e.ziel_id else None,
            geblockt=bool(e.wert.get("geblockt")),
        )
        for e in einsaetze
    ]


def _nachspielzeit(hier: list[joker.Einsatz], spieler_id: uuid.UUID) -> dt.datetime | None:
    bis = next(
        (
            e.wert.get("bis")
            for e in hier
            if e.kennung == "nachspielzeit" and e.spieler_id == spieler_id
        ),
        None,
    )
    return dt.datetime.fromisoformat(str(bis)) if bis else None


async def _joker_meins(
    sitzung: DbSitzung,
    runde: Runde,
    spieler: Spieler,
    frage: FrageAusgabe | None,
    team_id: uuid.UUID | None,
    *,
    urteil: str | None,
    bin_fuehrender: bool,
) -> JokerMeins:
    aktiv = await speicher.rundenjoker(sitzung, runde.id)
    einsaetze = await _einsaetze(sitzung, runde.id)
    hier = joker.bei_frage(einsaetze, frage.id if frage else None)
    meine = joker.eigene(hier, spieler.id)
    hilfe = JokerHilfe(freilos="freilos" in meine, abschreiben="abschreiben" in meine)
    if frage is not None:
        d = frage.daten
        if "fuenfzig" in meine and isinstance(d, AuswahlDaten | BildauswahlDaten):
            hilfe.weg = joker.fuenfzig_weg(d, frage.id)
        if "spion" in meine:
            andere = await speicher.antworten(sitzung, runde.id, frage.id)
            hilfe.spion = dienst.verteilung(
                d, [a.wert for a in andere if a.spieler_id != spieler.id]
            )
        if "buchstabe" in meine and isinstance(d, FreitextDaten | BildDaten) and d.loesungen:
            hilfe.buchstabe, hilfe.laenge = joker.buchstabe(d)
        if "eingrenzen" in meine and isinstance(d, SchaetzDaten):
            hilfe.bereich = list(joker.eingrenzen(d, frage.id))
        if "richtung" in meine and isinstance(d, ZahlDaten):
            hilfe.richtung = joker.richtung(d, frage.id)
        if "sortierhilfe" in meine and isinstance(d, SortierDaten):
            kennung, text = joker.sortierhilfe(d, frage.id)
            hilfe.fest = Element(kennung=kennung, text=text)
        if "zuordnenhilfe" in meine and isinstance(d, ZuordnenDaten):
            links, rechts = joker.zuordnenhilfe(d, frage.id)
            hilfe.paar = JokerPaar(links=links, rechts=rechts)
    druck = joker.zeitdruck_gegen(hier, spieler.id)
    vorrat = await _vorrat(sitzung, runde.id, spieler.id, team_id, einsaetze)
    verfuegbar = [k for k in vorrat if k in aktiv]
    lage = joker.JokerLage(
        status=_status(runde),
        phase=_phase(runde),
        daten=frage.daten if frage else None,
        hat_frist=runde.frist is not None,
        frist_vorbei=runde.frist is not None and _jetzt() > runde.frist,
        mein_urteil=urteil,
        bin_fuehrender=bin_fuehrender,
    )
    return JokerMeins(
        verfuegbar=verfuegbar,
        anzahl={k: vorrat[k] for k in verfuegbar},
        passend=[k for k in verfuegbar if joker.anwendbar(k, lage)],
        eingesetzt=[e.kennung for e in hier if e.spieler_id == spieler.id],
        hilfe=hilfe,
        frist=(
            joker.persoenliche_frist(runde.frist, eigene=meine, zeitdruck=druck)
            if "mehrzeit" in meine or druck
            else None
        ),
        nachspielzeit_bis=_nachspielzeit(hier, spieler.id),
        schild=joker.aktiver_schild(einsaetze, spieler.id, team_id) is not None,
    )


async def _rundenstand(sitzung: DbSitzung, zugriff: Zugriff, *, tafel: bool = False) -> Rundenstand:
    runde, spieler = zugriff.runde, zugriff.spieler
    alle = await _fragen(sitzung, runde.katalog_id)
    ohne = await speicher.ohne_leitung(sitzung, runde.id)
    fragen = [f for f in alle if dienst.ohne_leitung_spielbar(f)] if ohne else alle
    aktuell = _aktuelle(alle, runde)
    lage = await _lage(sitzung, runde)
    plaetze = lage.plaetze
    phase = _phase(runde)

    sicht = None
    anzahl_antworten = 0
    dran: str | None = None
    wertet = False
    frei_seit = None
    schluessel: dict[str, str] = {}
    druecke: list[tuple[uuid.UUID, str]] = []
    if aktuell is not None:
        index, frage = aktuell
        sicht = dienst.oeffentliche_frage(frage, index, len(fragen), phase)
        if ohne:
            sicht.laufend = next((i for i, f in enumerate(fragen, 1) if f.id == frage.id), None)
        if phase == "aufgeloest":
            sicht.verteilung = dienst.verteilung(
                frage.daten, [e.wert for e in await speicher.antworten(sitzung, runde.id, frage.id)]
            )
        anzahl_antworten = await speicher.anzahl_antworten(sitzung, runde.id, frage.id)
        buzzerlage = await _buzzerlage(sitzung, runde.id, frage.id)
        druecke = [(d.spieler_id, d.urteil) for d in buzzerlage.druecke]
        wer = buzzerlage.dran.spieler_id if buzzerlage.dran else None
        dran = next((p.name for p in plaetze if p.schluessel == wer), None)
        wertet = buzzerlage.wertet
        frei_seit = buzzerlage.frei_seit
        schluessel = await _schluessel(sitzung, runde, frage, phase)

    ich = None
    if spieler is not None:
        mein = next(p for p in plaetze if p.schluessel == spieler.id)
        antwort = None
        if aktuell is not None:
            eintrag = await speicher.antwort_von(sitzung, spieler.id, aktuell[1].id)
            if eintrag is not None:
                antwort = EigeneAntwort(
                    wert=eintrag.wert,
                    anzeige=dienst.anzeige(aktuell[1].daten, eintrag.wert, aktuell[1].id),
                    eingeloggt=eintrag.eingeloggt,
                    punkte=eintrag.punkte,
                    richtig=eintrag.richtig,
                )
        position = next(
            (i for i, (sid, _) in enumerate(druecke, start=1) if sid == spieler.id), None
        )
        mein_team = lage.team_von.get(spieler.id)
        trost = 0
        if aktuell is not None and aktuell[1].daten.typ == "buzzer":
            # Mit Teams steht der Punkt bei einem Mitglied, gehoert aber allen.
            bekommen = await speicher.trostpunkte(sitzung, runde.id, _trostgrund(aktuell[1].id))
            trost = sum(
                punkte
                for wer_bekam, punkte in bekommen.items()
                if wer_bekam == spieler.id
                or (mein_team is not None and lage.team_von.get(wer_bekam) == mein_team)
            )
        ich = Ich(
            name=spieler.name,
            punkte=mein.punkte,
            rang=mein.rang,
            antwort=antwort,
            buzzer_position=position,
            buzzer_urteil=druecke[position - 1][1] if position else None,  # type: ignore[arg-type]
            buzzer_trost=trost,
            team=_team_des(lage, spieler.id),
            joker=await _joker_meins(
                sitzung,
                runde,
                spieler,
                aktuell[1] if aktuell else None,
                lage.team_von.get(spieler.id),
                urteil=druecke[position - 1][1] if position else None,
                bin_fuehrender=mein.rang == 1,
            ),
            zusammenfassung=(
                await _zusammenfassung(sitzung, runde, spieler, fragen, lage)
                if runde.status == "beendet"
                else None
            ),
        )

    return Rundenstand(
        code=runde.code,
        titel=(await speicher.katalog(sitzung, runde.katalog_id)).titel,
        status=_status(runde),
        phase=phase,
        frage=sicht,
        bild_sichtbar=dienst.bild_oeffentlich(phase, runde.bild_sichtbar),
        frist=runde.frist,
        jetzt=_jetzt(),
        rangliste=[
            Platz(name=p.name, punkte=p.punkte, rang=p.rang, team=_team_des(lage, p.schluessel))
            for p in plaetze
        ],
        anzahl_antworten=anzahl_antworten,
        buzzer=dran,
        buzzer_frei_seit=frei_seit,
        buzzer_wertet=wertet,
        schluessel=schluessel,
        ich=ich,
        teams=_teamplaetze(lage),
        beitritt_offen=runde.beitritt_offen,
        joker=_in_reihe(await speicher.rundenjoker(sitzung, runde.id)),
        joker_einsaetze=_joker_sichten(
            joker.bei_frage(await _einsaetze(sitzung, runde.id), runde.frage_id),
            {s.id: s.name for s in lage.leute},
        ),
        reaktionen=list(abschluss.REAKTIONEN),
        reaktionen_an=await speicher.reaktionen_an(sitzung, runde.id),
        tafel=cast(Any, await speicher.tafelansicht(sitzung, runde.id)),
        block_ende=await _block_ende(sitzung, runde, lage, fragen),
        **(await _tafeldaten(sitzung, runde, lage, fragen) if tafel else {}),
        **(await _ohne_leitung_daten(sitzung, zugriff, lage, fragen) if ohne else {}),
    )


async def _ohne_leitung_daten(
    sitzung: DbSitzung, zugriff: Zugriff, lage: Lage, fragen: list[FrageAusgabe]
) -> dict[str, Any]:
    """Was eine Runde ohne Moderator zusaetzlich braucht."""
    runde = zugriff.runde
    warten: list[uuid.UUID] = []
    strittig: list[Strittig] = []
    if runde.frage_id is not None and runde.phase == "offen":
        warten = await _wartende(sitzung, runde, runde.frage_id, lage.leute)
    frage = next((f for f in fragen if f.id == runde.frage_id), None)
    if (
        zugriff.leitet
        and frage is not None
        and runde.phase == "aufgeloest"
        and isinstance(frage.daten, FreitextDaten | BildDaten)
    ):
        namen = {s.id: s.name for s in lage.leute}
        strittig = [
            Strittig(
                id=a.id,
                name=namen.get(a.spieler_id, "?"),
                anzeige=dienst.anzeige(frage.daten, a.wert, frage.id),
            )
            for a in await speicher.antworten(sitzung, runde.id, frage.id)
            if a.richtig is False
        ]
    return {
        "ohne_leitung": True,
        "leitung": runde.id if zugriff.leitet else None,
        "wartet_auf": sorted((s.name for s in lage.leute if s.id in warten), key=str.casefold),
        "letzte_frage": frage is not None
        and all(str(f.id) in runde.erledigt or f.id == frage.id for f in fragen),
        "strittig": sorted(strittig, key=lambda s: s.name.casefold()),
    }


async def _wartende(
    sitzung: DbSitzung, runde: Runde, frage_id: uuid.UUID, leute: Sequence[Spieler]
) -> list[uuid.UUID]:
    return dienst.wartet_auf(
        [(s.id, s.zuletzt_gesehen) for s in leute],
        await speicher.abgegeben(sitzung, runde.id, frage_id),
        _jetzt(),
    )


async def _faellig(sitzung: DbSitzung, runde: Runde) -> bool:
    if runde.frage_id is None or runde.phase != "offen" or runde.status != "laeuft":
        return False
    leute = await speicher.spieler_der_runde(sitzung, runde.id)
    return dienst.loest_sich_auf(
        wartende=len(await _wartende(sitzung, runde, runde.frage_id, leute)),
        abgegeben=await speicher.anzahl_antworten(sitzung, runde.id, runde.frage_id),
        frist=runde.frist,
        jetzt=_jetzt(),
    )


async def _selbst_aufloesen(sitzung: DbSitzung, runde: Runde) -> None:
    """Ohne Moderator: aufloesen, sobald niemand mehr fehlt oder die Zeit um ist.

    Kein Zeitplan-Dienst dafuer - gefragt wird bei jeder Abgabe und bei jedem
    Blick auf den Stand, und den holt jedes Handy ohnehin alle paar Sekunden.
    """
    if not await speicher.ohne_leitung(sitzung, runde.id) or not await _faellig(sitzung, runde):
        return
    # Erst jetzt sperren: Die meisten Blicke aendern nichts.
    await speicher.runde_sperren(sitzung, runde)
    if not await _faellig(sitzung, runde):
        return
    await _aufloesen(sitzung, runde)
    # Ein Blick auf den Stand meldet von selbst nichts - die anderen sollen
    # die Loesung trotzdem sofort sehen.
    _wecken_nach(runde.id, 250)


async def _aufloesen(sitzung: DbSitzung, runde: Runde) -> None:
    frage = await _aktuelle_frage(sitzung, runde)
    runde.phase = dienst.naechste_phase(_status(runde), _phase(runde), "aufloesen")
    runde.frist = None
    await _auswerten(sitzung, runde, frage)
    await speicher.speichern(sitzung, runde)


async def _tafeldaten(
    sitzung: DbSitzung, runde: Runde, lage: Lage, fragen: list[FrageAusgabe]
) -> dict[str, Any]:
    wertung = await _wertung(sitzung, runde, lage, fragen)
    return {
        "bloecke": _bloecke(wertung, set(runde.erledigt)),
        "statistik": await _statistik(sitzung, runde, wertung),
    }


async def _zusammenfassung(
    sitzung: DbSitzung,
    runde: Runde,
    spieler: Spieler,
    fragen: list[FrageAusgabe],
    lage: Lage,
) -> Zusammenfassung:
    """Die eigene Bilanz - in der Reihenfolge, in der gespielt wurde."""
    nach_id = {str(f.id): f for f in fragen}
    antworten = {
        a.frage_id: a
        for a in await speicher.alle_antworten(sitzung, runde.id)
        if a.spieler_id == spieler.id
    }
    druecke = {
        d.frage_id: d
        for d in await speicher.alle_druecke(sitzung, runde.id)
        if d.spieler_id == spieler.id
    }
    gespielt: list[abschluss.Gespielt] = []
    for kennung in runde.erledigt:
        frage = nach_id.get(kennung)
        if frage is None:
            continue
        antwort = antworten.get(frage.id)
        druck = druecke.get(frage.id)
        gespielt.append(
            abschluss.Gespielt(
                kategorie=frage.kategorie,
                punkte=((antwort.punkte or 0) if antwort else 0)
                + ((druck.punkte or 0) if druck else 0),
                richtig=abschluss.urteil(
                    antwort=(antwort.richtig, antwort.punkte) if antwort else None,
                    buzzer=druck.urteil if druck else None,
                ),
            )
        )
    bilanz = abschluss.zusammenfassung(gespielt)
    mein = next(p for p in lage.plaetze if p.schluessel == spieler.id)
    team_id = lage.team_von.get(spieler.id)
    team = next((t for t in lage.teams if t.id == team_id), None) if team_id else None
    eingesetzt = sum(
        1
        for e in await _einsaetze(sitzung, runde.id)
        if joker.gehoert(e, spieler.id, team_id) and not e.wert.get("gluecksrad")
    )
    return Zusammenfassung(
        platz=team.rang if team else mein.rang,
        von=len(lage.teams) if team else len(lage.plaetze),
        punkte=team.punkte if team else mein.punkte,
        richtig=bilanz.richtig,
        gespielt=bilanz.gespielt,
        serie=bilanz.serie,
        beste_kategorie=bilanz.beste_kategorie,
        verlauf=bilanz.verlauf,
        joker=eingesetzt,
        team=team.name if team else None,
    )


class UrkundeNichtMoeglich(dienst.AktionNichtMoeglich):
    pass


async def _urkunden(
    sitzung: DbSitzung, runde: Runde, nur: Spieler | None = None
) -> list[urkunde.UrkundenDaten]:
    """Die Daten fuer die Urkunden - eine je Spieler, nach Platz."""
    if runde.status != "beendet":
        raise UrkundeNichtMoeglich("Die Urkunde gibt es am Ende der Runde.")
    fragen = await _gespielte(sitzung, runde)
    lage = await _lage(sitzung, runde)
    wertung = await _wertung(sitzung, runde, lage, fragen, je_spieler=True)
    erledigt = set(runde.erledigt)
    bloecke = [
        statistik.blockstand(
            b, erledigt=erledigt, ergebnisse=wertung.ergebnisse, teilnehmer=wertung.teilnehmer
        )
        for b in statistik.bloecke(wertung.fragen)
    ]
    titel = (await speicher.katalog(sitzung, runde.katalog_id)).titel
    leute = {s.id: s for s in lage.leute}
    seiten: list[urkunde.UrkundenDaten] = []
    for platz in lage.plaetze:
        wer = leute[cast(uuid.UUID, platz.schluessel)]
        if nur is not None and wer.id != nur.id:
            continue
        z = await _zusammenfassung(sitzung, runde, wer, fragen, lage)
        eigene = [
            urkunde.Blockzeile(
                titel=b.titel,
                punkte=r.punkte,
                rang=r.rang,
                von=len(b.rangliste),
            )
            for b in bloecke
            if b.gespielt > 0
            for r in b.rangliste
            if r.schluessel == wer.id
        ]
        seiten.append(
            urkunde.UrkundenDaten(
                quiz=titel,
                datum=runde.angelegt.date(),
                code=runde.code,
                name=wer.name,
                team=z.team,
                platz=z.platz,
                von=z.von,
                punkte=z.punkte,
                richtig=z.richtig,
                gespielt=z.gespielt,
                serie=z.serie,
                beste_kategorie=z.beste_kategorie,
                joker=z.joker,
                verlauf=z.verlauf,
                bloecke=eigene,
            )
        )
    return seiten


def _pdf(inhalt: bytes, dateiname: str) -> Response:
    sicher = "".join(z if z.isalnum() or z in "-_" else "-" for z in dateiname)
    return Response(
        inhalt,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{sicher}.pdf"'},
    )


async def _aktuelle_frage(sitzung: DbSitzung, runde: Runde) -> FrageAusgabe:
    if runde.frage_id is None:
        raise dienst.AktionNichtMoeglich("Es ist noch keine Frage gewählt.")
    frage = await speicher.frage(sitzung, runde.frage_id)
    return await _eine_frage(sitzung, frage)


async def _eine_frage(sitzung: DbSitzung, frage: Frage) -> FrageAusgabe:
    return _frage_ausgabe(
        frage,
        await speicher.mit_bild(sitzung, [frage.id]),
        await speicher.medien_von(sitzung, [frage.id]),
    )


async def _auswerten(sitzung: DbSitzung, runde: Runde, frage: FrageAusgabe) -> None:
    einsaetze = await _wirksame_einsaetze(sitzung, runde.id, frage.id)
    # Abschreiben: Wer den Joker gezogen hat, antwortet mit der Antwort der Spitze.
    for e in einsaetze:
        if e.kennung == "abschreiben" and e.ziel_id is not None:
            vorlage = await speicher.antwort_von(sitzung, e.ziel_id, frage.id)
            await speicher.antwort_speichern(
                sitzung,
                runde.id,
                frage.id,
                e.spieler_id,
                vorlage.wert if vorlage else {"abgeschrieben": True},
                True,
            )
    eintraege = await speicher.antworten(sitzung, runde.id, frage.id)
    bewertungen = await _bewerten(sitzung, frage, eintraege, einsaetze)
    richtige = sum(1 for b in bewertungen.values() if b.richtig)
    richtig_von: dict[uuid.UUID, bool | None] = {}
    for eintrag in eintraege:
        basis = bewertungen.get(eintrag.id)
        if basis is None:
            continue
        richtig_von[eintrag.spieler_id] = basis.richtig
        bewertung = joker.wertung(
            basis,
            frage.punkte,
            joker.eigene(einsaetze, eintrag.spieler_id),
            einzig=basis.richtig is True and richtige == 1,
        )
        eintrag.punkte, eintrag.richtig = bewertung.punkte, bewertung.richtig
    await _wette_und_duell(sitzung, runde.id, frage, einsaetze, richtig_von)
    _erledigen(runde, frage.id)


async def _wirksame_einsaetze(
    sitzung: DbSitzung, runde_id: uuid.UUID, frage_id: uuid.UUID
) -> list[joker.Einsatz]:
    return [
        e
        for e in joker.bei_frage(await _einsaetze(sitzung, runde_id), frage_id)
        if not e.wert.get("geblockt")
    ]


async def _bewerten(
    sitzung: DbSitzung,
    frage: FrageAusgabe,
    eintraege: Sequence[Antwort],
    einsaetze: Sequence[joker.Einsatz],
) -> dict[uuid.UUID, dienst.Bewertung]:
    """Die automatische Wertung je Antwort, noch ohne die Punkte-Joker."""
    mass = await _bildmass(sitzung, frage)
    bewertungen = dienst.bewerte(
        frage.daten, frage.punkte, {e.id: e.wert for e in eintraege}, frage.id, mass
    )
    mit_lupe = {e.spieler_id for e in einsaetze if e.kennung == "lupe"}
    if mit_lupe and isinstance(frage.daten, HotspotDaten):
        bewertungen.update(
            dienst.bewerte(
                joker.lupen_daten(frage.daten),
                frage.punkte,
                {e.id: e.wert for e in eintraege if e.spieler_id in mit_lupe},
                frage.id,
                mass,
            )
        )
    return bewertungen


async def _wette_und_duell(
    sitzung: DbSitzung,
    runde_id: uuid.UUID,
    frage: FrageAusgabe,
    einsaetze: Sequence[joker.Einsatz],
    richtig_von: Mapping[uuid.UUID, bool | None],
) -> None:
    """Wette und Duell als Korrekturen - je Frage genau einmal."""
    grund = f"joker:{frage.id}"
    await speicher.korrekturen_loeschen(sitzung, runde_id, grund)
    for e in einsaetze:
        aenderungen: list[tuple[uuid.UUID, int]] = []
        if e.kennung == "wette":
            aenderungen = joker.wette(e.spieler_id, int(str(e.wert.get("einsatz", 0))), richtig_von)
        elif e.kennung == "duell" and e.ziel_id is not None:
            aenderungen = joker.duell(e.spieler_id, e.ziel_id, frage.punkte, richtig_von)
        for spieler_id, punkte in aenderungen:
            await speicher.korrektur_anlegen(
                sitzung, runde_id, spieler_id, punkte, f"{grund}:{e.kennung}"
            )


async def _von_hand_werten(
    sitzung: DbSitzung, runde: Runde, eintrag: Antwort, wertung: Handwertung
) -> None:
    """Das Urteil der Leitung sticht die automatische Wertung. "Richtig" gibt,
    was eine richtige Antwort gebracht haette, samt Jokern; Wette und Duell
    richten sich nach dem neuen Urteil. Alle anderen Antworten bleiben."""
    if str(eintrag.frage_id) not in runde.erledigt:
        raise dienst.AktionNichtMoeglich("Löse die Frage erst auf - dann kannst du sie werten.")
    frage = await _eine_frage(sitzung, await speicher.frage(sitzung, eintrag.frage_id))
    einsaetze = await _wirksame_einsaetze(sitzung, runde.id, frage.id)
    eintraege = await speicher.antworten(sitzung, runde.id, frage.id)
    if wertung.punkte is not None:
        eintrag.punkte, eintrag.richtig = wertung.punkte, wertung.punkte > 0
    else:
        richtig = bool(wertung.richtig)
        ergebnis = joker.wertung(
            dienst.Bewertung(frage.punkte if richtig else 0, richtig),
            frage.punkte,
            joker.eigene(einsaetze, eintrag.spieler_id),
            einzig=not any(e.richtig for e in eintraege if e.id != eintrag.id),
        )
        eintrag.punkte, eintrag.richtig = ergebnis.punkte, richtig
    automatisch = await _bewerten(sitzung, frage, eintraege, einsaetze)
    richtig_von = {
        e.spieler_id: e.richtig
        if e.richtig is not None
        else (automatisch[e.id].richtig if e.id in automatisch else None)
        for e in eintraege
    }
    await _wette_und_duell(sitzung, runde.id, frage, einsaetze, richtig_von)


def _erledigen(runde: Runde, frage_id: uuid.UUID) -> None:
    if str(frage_id) not in runde.erledigt:
        # Neue Liste statt append: SQLAlchemy bemerkt Aenderungen in einer
        # JSONB-Liste sonst nicht und schriebe nichts.
        runde.erledigt = [*runde.erledigt, str(frage_id)]


# ===================================================== offen: Spieler und Tafel


@router.get("/", summary="Überblick für die Kachel")
async def uebersicht(sitzung: DbSitzung) -> Uebersicht:
    await _aufraeumen(sitzung)
    return Uebersicht(laufende_runden=await speicher.anzahl_laufend(sitzung))


def _strom(request: Request, runde_id: uuid.UUID, *, reaktionen: bool = False) -> StreamingResponse:
    """Server-Sent Events: nur "es hat sich etwas geaendert" mit Version.

    Den Stand holt sich das Geraet danach ueber die gewohnten Endpunkte - mit
    deren Pruefungen. Das erste Ereignis kommt sofort: Nach einem
    Wiederverbinden holt das Geraet so nach, was es verpasst hat.

    Mit ``reaktionen`` kommen zusaetzlich die Reaktionen der Spieler als
    eigenes Ereignis - das Zeichen selbst, kein Name. Nur die Tafel fragt
    danach; Handys und Leitung bleiben davon unbehelligt.
    """

    async def ereignisse() -> AsyncIterator[str]:
        uhr = asyncio.get_running_loop()
        ende = uhr.time() + STROM_DAUER
        gesehen = kanal.version(runde_id)
        # Was vor dem Verbinden war, ist vorbei - eine Reaktion lebt Sekunden.
        reaktion = kanal.reaktionsstand(runde_id) if reaktionen else None
        yield f"retry: {WIEDERVERBINDEN_MS}\nevent: stand\ndata: {gesehen}\n\n"
        while (rest := ende - uhr.time()) > 0:
            if await request.is_disconnected():
                return
            neu = await kanal.naechste(
                runde_id, gesehen, warte=min(LEBENSZEICHEN, rest), reaktion=reaktion
            )
            geschickt = False
            if reaktion is not None and kanal.reaktionsstand(runde_id) != reaktion:
                for zeichen in kanal.reaktionen_seit(runde_id, reaktion):
                    yield f"event: reaktion\ndata: {zeichen}\n\n"
                reaktion = kanal.reaktionsstand(runde_id)
                geschickt = True
            if neu != gesehen:
                gesehen = neu
                yield f"event: stand\ndata: {gesehen}\n\n"
            elif not geschickt:
                yield ": lebenszeichen\n\n"

    return StreamingResponse(
        ereignisse(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


_STROM_ANTWORT: dict[int | str, dict[str, object]] = {
    200: {"content": {"text/event-stream": {}}, "description": "Ereignisse (SSE)"}
}


@router.get("/joker", summary="Alle Joker mit Namen und Erklärung")
async def joker_katalog() -> list[JokerEintrag]:
    return [
        JokerEintrag(
            kennung=j.kennung,
            name=j.name,
            beschreibung=j.beschreibung,
            gruppe=j.gruppe,
            ziel=j.ziel,
            einsatz=j.einsatz,
        )
        for j in joker.KATALOG.values()
    ]


@router.post(
    "/runden/{code}/reaktion",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eine Reaktion an die Tafel schicken",
)
async def reagieren(daten: Reaktion, zugriff: SpielerZugriff, sitzung: DbSitzung) -> None:
    runde, spieler = zugriff.runde, zugriff.spieler
    assert spieler is not None
    jetzt = asyncio.get_running_loop().time()
    abschluss.pruefe_reaktion(
        daten.zeichen,
        an=await speicher.reaktionen_an(sitzung, runde.id),
        phase=_phase(runde),
        letzte=kanal.letzte_reaktion(spieler.id),
        jetzt=jetzt,
    )
    kanal.reaktion_merken(spieler.id, jetzt)
    kanal.reagieren(runde.id, daten.zeichen)


@router.get(
    "/runden/{code}/urkunde.pdf",
    summary="Die eigene Urkunde als PDF - am Ende der Runde",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def meine_urkunde(zugriff: SpielerZugriff, sitzung: DbSitzung) -> Response:
    spieler = zugriff.spieler
    assert spieler is not None
    seiten = await _urkunden(sitzung, zugriff.runde, nur=spieler)
    return _pdf(urkunde.urkunden(seiten), f"Urkunde-{spieler.name}")


@router.post("/runden/{code}/joker", summary="Einen Joker einsetzen")
async def joker_einsetzen(
    daten: JokerEinsetzen, zugriff: SpielerZugriff, sitzung: DbSitzung
) -> Rundenstand:
    runde, spieler = zugriff.runde, zugriff.spieler
    assert spieler is not None
    jetzt = _jetzt()
    aktiv = await speicher.rundenjoker(sitzung, runde.id)
    einsaetze = await _einsaetze(sitzung, runde.id)
    lage = await _lage(sitzung, runde)
    team_id = lage.team_von.get(spieler.id)
    frage = (
        await _eine_frage(sitzung, await speicher.frage(sitzung, runde.frage_id))
        if (runde.frage_id)
        else None
    )
    ziel = None
    if daten.ziel:
        ziel = await speicher.spieler_mit_name(
            sitzung, runde.id, dienst.pruefe_spielername(daten.ziel)[1]
        )
        if ziel is None:
            raise dienst.SpielerUnbekannt(f"„{daten.ziel}“ spielt in dieser Runde nicht mit.")
    urteil = None
    if frage is not None and frage.daten.typ == "buzzer":
        urteil = next(
            (
                d.urteil
                for d in await speicher.druecke(sitzung, runde.id, frage.id)
                if d.spieler_id == spieler.id
            ),
            None,
        )
    vorn = [cast(uuid.UUID, p.schluessel) for p in lage.plaetze if p.rang == 1]
    jokerlage = joker.JokerLage(
        status=_status(runde),
        phase=_phase(runde),
        daten=frage.daten if frage else None,
        hat_frist=runde.frist is not None,
        frist_vorbei=runde.frist is not None and jetzt > runde.frist,
        mein_urteil=urteil,
        bin_fuehrender=spieler.id in vorn,
    )
    verbraucht = joker.benutzt(einsaetze, spieler.id, team_id)
    joker.pruefe_einsatz(
        daten.joker,
        aktiv=aktiv,
        vorrat=await _vorrat(sitzung, runde.id, spieler.id, team_id, einsaetze),
        benutzt=verbraucht,
        lage=jokerlage,
        ziel_ist_ich=(ziel.id == spieler.id) if ziel else None,
        einsatz=daten.einsatz,
    )
    kennung = daten.joker
    extra: dict[str, object] = {}
    if kennung == "gluecksrad":
        await speicher.joker_einsetzen(
            sitzung,
            runde_id=runde.id,
            frage_id=frage.id if frage else None,
            kennung="gluecksrad",
            spieler_id=spieler.id,
            team_id=team_id,
        )
        kennung = joker.gluecksrad(aktiv, verbraucht, jokerlage, random.Random())
        extra = {"gluecksrad": True}
    await _joker_wirken(
        sitzung,
        runde,
        spieler,
        team_id,
        frage,
        kennung,
        ziel=ziel,
        einsatz=daten.einsatz,
        vorn=next((s for s in vorn if s != spieler.id), None),
        einsaetze=einsaetze,
        team_von=lage.team_von,
        extra=extra,
    )
    return await _rundenstand(sitzung, zugriff)


async def _joker_wirken(
    sitzung: DbSitzung,
    runde: Runde,
    spieler: Spieler,
    team_id: uuid.UUID | None,
    frage: FrageAusgabe | None,
    kennung: str,
    *,
    ziel: Spieler | None,
    einsatz: int | None,
    vorn: uuid.UUID | None,
    einsaetze: list[joker.Einsatz],
    team_von: dict[uuid.UUID, uuid.UUID],
    extra: dict[str, object],
) -> None:
    """Was ein Joker sofort tut. Alles andere wirkt beim Aufloesen."""
    wert: dict[str, object] = dict(extra)
    ziel_id = ziel.id if ziel else None
    if kennung in joker.ANGRIFFE and ziel is not None:
        schild = joker.aktiver_schild(einsaetze, ziel.id, team_von.get(ziel.id))
        if schild is not None:
            await speicher.jokereinsatz_markieren(
                sitzung, schild.id, {**schild.wert, "verbraucht": True}
            )
            wert["geblockt"] = True
    if kennung == "klau" and ziel is not None and not wert.get("geblockt"):
        await speicher.korrektur_anlegen(
            sitzung, runde.id, ziel.id, -joker.KLAU_PUNKTE, "Joker: Punkteklau"
        )
        await speicher.korrektur_anlegen(
            sitzung, runde.id, spieler.id, joker.KLAU_PUNKTE, "Joker: Punkteklau"
        )
    if kennung == "zweite_chance" and frage is not None:
        await speicher.buzzer_von_loeschen(sitzung, runde.id, frage.id, spieler.id)
    if kennung == "nachspielzeit":
        wert["bis"] = joker.nachspielzeit_bis(_jetzt()).isoformat()
    if kennung == "wette":
        wert["einsatz"] = einsatz
    if kennung == "freilos" and frage is not None:
        await speicher.antwort_speichern(
            sitzung, runde.id, frage.id, spieler.id, {"freilos": True}, True
        )
    if kennung == "abschreiben":
        ziel_id = vorn
    await speicher.joker_einsetzen(
        sitzung,
        runde_id=runde.id,
        frage_id=frage.id if frage else None,
        kennung=kennung,
        spieler_id=spieler.id,
        team_id=team_id,
        ziel_id=ziel_id,
        wert=wert,
    )


@router.get(
    "/runden/{code}/ereignisse",
    summary="Änderungen der Runde als Stream - für Spieler und Anzeigetafel",
    response_class=StreamingResponse,
    responses=_STROM_ANTWORT,
)
async def runden_ereignisse(
    code: str, request: Request, sitzung: DbSitzung, reaktionen: bool = False
) -> StreamingResponse:
    runde = await speicher.runde_mit_code(sitzung, dienst.normalisiere_code(code))
    kanal.merke(runde.code, runde.id)
    return _strom(request, runde.id, reaktionen=reaktionen)


@router.get("/runden/{code}", summary="Stand der Runde für Spieler und Anzeigetafel")
async def rundenstand(
    zugriff: RundenZugriff, sitzung: DbSitzung, tafel: bool = False
) -> Rundenstand:
    """Mit ``tafel`` dazu Bloecke und Statistik - die braucht nur die Anzeigetafel."""
    if zugriff.spieler is not None and dienst.gesehen_aktualisieren(
        zugriff.spieler.zuletzt_gesehen, _jetzt()
    ):
        zugriff.spieler.zuletzt_gesehen = _jetzt()
    await _selbst_aufloesen(sitzung, zugriff.runde)
    return await _rundenstand(sitzung, zugriff, tafel=tafel)


@router.get(
    "/runden/{code}/bild",
    summary="Bild der gezeigten Frage",
    response_class=Response,
    responses={200: {"content": {"image/*": {}}}},
)
async def oeffentliches_bild(
    zugriff: RundenZugriff, sitzung: DbSitzung, groesse: Groesse = "voll"
) -> Response:
    """``groesse=klein``: fuer Handys, die keinen Vorrat haben (ohne https
    kein WebCrypto) - dann wenigstens wenige Kilobyte statt Megabytes."""
    runde = zugriff.runde
    if runde.frage_id is None or not dienst.bild_oeffentlich(_phase(runde), runde.bild_sichtbar):
        raise dienst.BildFehlt("Gerade wird kein Bild gezeigt.")
    if groesse == "klein" and (klein := await _klein_von(sitzung, runde.frage_id, "bild")):
        return Response(content=klein[0], media_type=klein[1])
    bild = await speicher.bild(sitzung, runde.frage_id)
    if bild is None:
        raise dienst.BildFehlt("Gerade wird kein Bild gezeigt.")
    return Response(content=bild.inhalt, media_type=bild.mime)


async def _klein_von(
    sitzung: DbSitzung, frage_id: uuid.UUID, teil: str
) -> tuple[bytes, str] | None:
    fassung = next(
        (f for _, t, f in await speicher.vorratsquellen(sitzung, [frage_id]) if t == teil), None
    )
    return None if fassung is None else await _kleinbild(sitzung, frage_id, teil, fassung)


@router.get(
    "/runden/{code}/vorrat",
    summary="Bilder der Runde, die sich vorab laden lassen (verschlüsselt)",
)
async def vorratsliste(zugriff: RundenZugriff, sitzung: DbSitzung) -> list[Vorratsteil]:
    """Ohne den Schluessel sind die Dateien Rauschen - deshalb darf sie jeder
    mit dem Code der Runde laden, lange bevor die Frage gezeigt wird."""
    eintraege = await _eintraege(sitzung, zugriff.runde.katalog_id)
    nummer = {e.frage.id: i for i, e in enumerate(eintraege, start=1)}
    teile: list[Vorratsteil] = []
    for frage_id, teil, fassung in await speicher.vorratsquellen(sitzung, list(nummer)):
        klein = await _kleinbild(sitzung, frage_id, teil, fassung)
        if klein is not None:
            teile.append(
                Vorratsteil(
                    frage=nummer[frage_id],
                    teil=teil,
                    mime=klein[1],
                    version=vorrat.version(klein[0]),
                )
            )
    return sorted(teile, key=lambda t: (t.frage, t.teil))


@router.get(
    "/runden/{code}/vorrat/{frage}/{teil}",
    summary="Ein Bild aus dem Vorrat, verschlüsselt",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
async def vorratsdatei(
    frage: int, teil: str, zugriff: RundenZugriff, sitzung: DbSitzung
) -> Response:
    eintraege = await _eintraege(sitzung, zugriff.runde.katalog_id)
    if not 1 <= frage <= len(eintraege):
        raise dienst.BildFehlt("Dieses Bild gibt es nicht.")
    frage_id = eintraege[frage - 1].frage.id
    klein = await _klein_von(sitzung, frage_id, teil)
    if klein is None:
        raise dienst.BildFehlt("Dieses Bild gibt es nicht.")
    geheim = vorrat.verschluesseln(
        vorrat.schluessel(await _geheimnis(sitzung, zugriff.runde.id), frage_id, teil), klein[0]
    )
    # Die Adresse traegt die Version: Bleibt sie gleich, bleibt der Inhalt.
    return Response(
        content=geheim,
        media_type="application/octet-stream",
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/runden/{code}/beitreten", summary="Mit eigenem Namen beitreten")
async def beitreten(
    daten: Beitritt,
    zugriff: RundenZugriff,
    antwort: Response,
    sitzung: DbSitzung,
    einstellungen: Einstellungen,
) -> Rundenstand:
    runde = zugriff.runde
    if zugriff.spieler is not None:
        # Schon dabei - ein zweiter Druck auf "Mitspielen" legt niemanden an.
        return await _rundenstand(sitzung, zugriff)

    dienst.pruefe_beitritt(
        _status(runde), offen=runde.beitritt_offen, wiederkehr=bool(daten.wiederkehrcode)
    )
    name, schluessel = dienst.pruefe_spielername(daten.name)
    token = neues_token()

    if daten.wiederkehrcode:
        spieler = await speicher.spieler_mit_name(sitzung, runde.id, schluessel)
        if spieler is None or not dienst.wiederkehr_erlaubt(
            spieler.wiederkehr_hash, spieler.wiederkehr_bis, daten.wiederkehrcode, _jetzt()
        ):
            raise dienst.WiederkehrUngueltig(
                "Der Code passt nicht zu diesem Namen oder ist abgelaufen."
            )
        # Das alte Token ist damit wertlos - wer das verlorene Handy findet,
        # spielt nicht weiter.
        spieler.token_hash = hashe_token(token)
        spieler.wiederkehr_hash = None
        spieler.wiederkehr_bis = None
    else:
        dienst.pruefe_spielerzahl(await speicher.anzahl_spieler(sitzung, runde.id))
        teams = {t.id for t in await speicher.teams(sitzung, runde.id)}
        dienst.pruefe_teamwahl(teams, daten.team_id)
        spieler = await speicher.spieler_anlegen(
            sitzung, runde.id, name, schluessel, hashe_token(token)
        )
        if daten.team_id is not None:
            await speicher.team_setzen(sitzung, spieler.id, daten.team_id)

    _setze_cookie(antwort, runde.code, token, einstellungen)
    return await _rundenstand(sitzung, dataclasses.replace(zugriff, spieler=spieler))


@router.put("/runden/{code}/antwort", summary="Eigene Antwort abgeben oder ändern")
async def antworten(
    daten: AntwortEingabe, zugriff: SpielerZugriff, sitzung: DbSitzung
) -> Rundenstand:
    runde, spieler = zugriff.runde, zugriff.spieler
    assert spieler is not None
    if await speicher.ohne_leitung(sitzung, runde.id):
        await speicher.runde_sperren(sitzung, runde)
    frage = await _aktuelle_frage(sitzung, runde)
    hier = joker.bei_frage(await _einsaetze(sitzung, runde.id), frage.id)
    meine = joker.eigene(hier, spieler.id)
    if "freilos" in meine:
        raise dienst.AntwortNichtMoeglich("Für diese Frage hast du ein Freilos gezogen.")
    dienst.pruefe_antwort_erlaubt(
        _status(runde),
        _phase(runde),
        frage.daten.typ,
        joker.persoenliche_frist(
            runde.frist, eigene=meine, zeitdruck=joker.zeitdruck_gegen(hier, spieler.id)
        ),
        _jetzt(),
        nachspielzeit_bis=_nachspielzeit(hier, spieler.id),
    )
    wert = dienst.pruefe_antwort(frage.daten, daten, frage.id)
    await speicher.antwort_speichern(
        sitzung, runde.id, frage.id, spieler.id, wert, daten.eingeloggt
    )
    await _selbst_aufloesen(sitzung, runde)
    return await _rundenstand(sitzung, zugriff)


@router.post("/runden/{code}/buzzer", summary="Buzzer drücken")
async def buzzern(
    zugriff: SpielerZugriff,
    sitzung: DbSitzung,
    daten: Annotated[BuzzerDruck | None, Body()] = None,
) -> Rundenstand:
    """Ohne Koerper zaehlt der Eingang beim Server - so drueckt ein Handy,
    das noch die alte Seite geladen hat."""
    runde, spieler = zugriff.runde, zugriff.spieler
    assert spieler is not None
    frage = await _aktuelle_frage(sitzung, runde)
    druecke = await speicher.druecke(sitzung, runde.id, frage.id)
    team_von = await speicher.mitgliedschaften(sitzung, runde.id)
    mein_team = team_von.get(spieler.id)
    start = await speicher.buzzerstart(sitzung, runde.id, frage.id)
    dienst.pruefe_buzzer_erlaubt(
        _status(runde),
        _phase(runde),
        frage.daten.typ,
        frei=start is not None,
        schon_gedrueckt=any(d.spieler_id == spieler.id for d in druecke),
        team_schon_gedrueckt=mein_team is not None
        and any(team_von.get(d.spieler_id) == mein_team for d in druecke),
    )
    assert start is not None
    verstrichen = max(0, _ms(_jetzt() - start))
    await speicher.druecken(
        sitzung,
        runde.id,
        frage.id,
        spieler.id,
        wertung_ms=dienst.buzzer_wertung(
            daten.reaktion_ms if daten else None, verstrichen_ms=verstrichen
        ),
        verstrichen_ms=verstrichen,
    )
    _wecken_nach(runde.id, (await _buzzerlage(sitzung, runde.id, frage.id)).wartezeit_ms)
    return await _rundenstand(sitzung, zugriff)


@router.get(
    "/runden/{code}/medien/{schluessel}",
    summary="Ton oder Antwortbild der gezeigten Frage",
    response_class=Response,
    responses={200: {"content": {"image/*": {}, "audio/*": {}}}},
)
async def oeffentliches_medium(
    schluessel: str, zugriff: RundenZugriff, sitzung: DbSitzung, groesse: Groesse = "voll"
) -> Response:
    runde = zugriff.runde
    if runde.frage_id is None or not dienst.medium_oeffentlich(schluessel, _phase(runde)):
        raise dienst.BildFehlt("Gerade wird nichts gezeigt.")
    if (
        groesse == "klein"
        and schluessel.startswith("option-")
        and (klein := await _klein_von(sitzung, runde.frage_id, schluessel))
    ):
        return Response(content=klein[0], media_type=klein[1])
    eintrag = await speicher.medium(sitzung, runde.frage_id, schluessel)
    if eintrag is None:
        raise dienst.BildFehlt("Gerade wird nichts gezeigt.")
    return Response(content=eintrag.inhalt, media_type=eintrag.mime)


@router.put("/runden/{code}/team", summary="Eigenes Team wechseln (vor dem Start)")
async def team_wechseln(
    daten: TeamZuweisen, zugriff: SpielerZugriff, sitzung: DbSitzung
) -> Rundenstand:
    runde, spieler = zugriff.runde, zugriff.spieler
    assert spieler is not None
    dienst.pruefe_teamwechsel(_status(runde))
    teams = {t.id for t in await speicher.teams(sitzung, runde.id)}
    dienst.pruefe_teamwahl(teams, daten.team_id)
    await speicher.team_setzen(sitzung, spieler.id, daten.team_id)
    return await _rundenstand(sitzung, zugriff)


# ===================================================== mit Konto: Kataloge


@router.get("/kataloge", summary="Alle Fragenkataloge", dependencies=[LESEN])
async def kataloge(sitzung: DbSitzung) -> list[KatalogAusgabe]:
    frei = await speicher.freigaben(sitzung)
    return [
        KatalogAusgabe(
            id=k.id,
            titel=k.titel,
            beschreibung=k.beschreibung,
            anzahl_fragen=n,
            geaendert=k.geaendert,
            freigegeben=k.id in frei,
        )
        for k, n in await speicher.kataloge(sitzung)
    ]


@router.get("/kataloge/frei", summary="Kataloge, aus denen jeder eine Runde starten darf")
async def freie_kataloge(sitzung: DbSitzung) -> list[FreierKatalog]:
    return [
        FreierKatalog(id=k.id, titel=k.titel, beschreibung=k.beschreibung, anzahl_fragen=n)
        for k, n in await speicher.freie_kataloge(sitzung)
        if n > 0
    ]


@router.post(
    "/kataloge",
    status_code=status.HTTP_201_CREATED,
    summary="Katalog anlegen",
    dependencies=[LEITEN],
)
async def katalog_anlegen(daten: KatalogEingabe, sitzung: DbSitzung) -> KatalogDetail:
    eintrag = await speicher.katalog_anlegen(sitzung, daten)
    return await _katalog_detail(sitzung, eintrag.id)


@router.post(
    "/kataloge/import",
    status_code=status.HTTP_201_CREATED,
    summary="Katalog aus Battle.Net oder einem Export übernehmen (ZIP/JSON roh)",
    dependencies=[LEITEN],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def katalog_importieren(request: Request, sitzung: DbSitzung) -> ImportErgebnis:
    angegeben = int(request.headers.get("content-length") or 0)
    if angegeben > austausch.MAX_PAKET_BYTES:
        raise austausch.ImportUngueltig(
            f"Die Datei ist größer als {austausch.MAX_PAKET_BYTES // (1024 * 1024)} MB."
        )
    paket = austausch.lies_paket(await request.body(), request.query_params.get("titel"))
    katalog = await speicher.katalog_anlegen(
        sitzung, KatalogEingabe(titel=paket.titel, beschreibung=paket.beschreibung)
    )
    await _fragen_uebernehmen(sitzung, katalog.id, paket)
    return ImportErgebnis(
        katalog=await _katalog_detail(sitzung, katalog.id), hinweise=paket.hinweise
    )


@router.get(
    "/kataloge/vorlage.csv",
    summary="Vorlage für den CSV-Import",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
    dependencies=[LESEN],
)
async def csv_vorlage() -> Response:
    # Mit BOM: so oeffnet ein deutsches Excel die Umlaute richtig.
    return Response(
        content="﻿" + austausch.CSV_VORLAGE,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="quiz-vorlage.csv"'},
    )


@router.get(
    "/kataloge/{katalog_id}", summary="Katalog mit Fragen und Lösungen", dependencies=[LESEN]
)
async def katalog(katalog_id: uuid.UUID, sitzung: DbSitzung) -> KatalogDetail:
    return await _katalog_detail(sitzung, katalog_id)


@router.get(
    "/kataloge/{katalog_id}/export",
    summary="Katalog als ZIP sichern",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}}},
    dependencies=[LESEN],
)
async def katalog_exportieren(katalog_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    eintrag = await speicher.katalog(sitzung, katalog_id)
    # Verlinkte Fragen kommen als eigene ins Paket - ein Paket steht allein.
    fragen = [e.frage for e in await _eintraege(sitzung, katalog_id)]
    medien = await speicher.alle_medien(sitzung, [f.id for f in fragen])
    paket = austausch.schreibe_paket(
        eintrag.titel,
        eintrag.beschreibung,
        [
            austausch.ImportFrage(
                eingabe=FrageEingabe(
                    text=f.text,
                    kategorie=f.kategorie,
                    punkte=f.punkte,
                    zeitlimit=f.zeitlimit,
                    daten=_FRAGEDATEN.validate_python(f.daten),
                ),
                medien=medien[f.id],
            )
            for f in fragen
        ],
    )
    name = _dateiname(eintrag.titel)
    return Response(
        content=paket,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}.zip"'},
    )


def _dateiname(titel: str) -> str:
    return "".join(z if z.isalnum() else "-" for z in titel).strip("-")[:60] or "quiz"


@router.put(
    "/kataloge/{katalog_id}/freigabe",
    summary="Für alle freigeben oder zurückziehen",
    dependencies=[LEITEN],
)
async def katalog_freigeben(
    katalog_id: uuid.UUID, daten: Freigabe, sitzung: DbSitzung
) -> KatalogDetail:
    await speicher.katalog(sitzung, katalog_id)
    await speicher.freigeben(sitzung, katalog_id, daten.frei)
    return await _katalog_detail(sitzung, katalog_id)


@router.put("/kataloge/{katalog_id}", summary="Katalog umbenennen", dependencies=[LEITEN])
async def katalog_aendern(
    katalog_id: uuid.UUID, daten: KatalogEingabe, sitzung: DbSitzung
) -> KatalogDetail:
    await speicher.katalog_aendern(sitzung, await speicher.katalog(sitzung, katalog_id), daten)
    return await _katalog_detail(sitzung, katalog_id)


@router.delete(
    "/kataloge/{katalog_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Katalog samt beendeter Runden löschen",
    dependencies=[VERWALTEN],
)
async def katalog_loeschen(katalog_id: uuid.UUID, sitzung: DbSitzung) -> None:
    eintrag = await speicher.katalog(sitzung, katalog_id)
    dienst.pruefe_katalog_loeschbar(await speicher.laufende_runden_mit(sitzung, katalog_id))
    await _verweise_aufloesen(sitzung, await speicher.fragen(sitzung, katalog_id), eintrag.titel)
    await speicher.katalog_loeschen(sitzung, eintrag)


async def _verweise_aufloesen(sitzung: DbSitzung, fragen: list[Frage], quelle: str) -> None:
    """Die Quelle verschwindet: Wo eine dieser Fragen verlinkt ist, wird der
    Verweis zur eigenen Kopie - an derselben Stelle, samt Bild und Medien.
    Runden dieses Katalogs behalten ihre Antworten; sie haengen danach an
    der Kopie."""
    nach_id = {f.id: f for f in fragen}
    for verweis in await speicher.verweise_auf(sitzung, list(nach_id)):
        alt = nach_id[verweis.frage_id]
        kopie = await speicher.kopie_anlegen(
            sitzung, alt, verweis.katalog_id, verweis.position, alt.text
        )
        await speicher.herkunft_setzen(sitzung, kopie.id, quelle)
        await speicher.antworten_umhaengen(sitzung, verweis.katalog_id, alt.id, kopie.id)
        for runde in await speicher.runden_von(sitzung, verweis.katalog_id):
            runde.erledigt = dienst.ersetze_erledigt(runde.erledigt, alt.id, kopie.id)
        await speicher.verweis_loeschen(sitzung, verweis.katalog_id, alt.id)


@router.post(
    "/kataloge/{katalog_id}/fragen",
    status_code=status.HTTP_201_CREATED,
    summary="Frage anhängen",
    dependencies=[LEITEN],
)
async def frage_anlegen(
    katalog_id: uuid.UUID, daten: FrageEingabe, sitzung: DbSitzung
) -> FrageAusgabe:
    await speicher.katalog(sitzung, katalog_id)
    return _frage_ausgabe(await speicher.frage_anlegen(sitzung, katalog_id, daten), set())


@router.post(
    "/kataloge/{katalog_id}/verweise",
    summary="Fragen anderer Kataloge verlinken - bearbeitet werden sie an der Quelle",
    dependencies=[LEITEN],
)
async def verweise_anlegen(
    katalog_id: uuid.UUID, daten: VerweiseEingabe, sitzung: DbSitzung
) -> KatalogDetail:
    await speicher.katalog(sitzung, katalog_id)
    kandidaten = await speicher.fragen_herkunft(sitzung, daten.fragen)
    if len(kandidaten) != len(set(daten.fragen)):
        raise dienst.FrageUnbekannt("Mindestens eine dieser Fragen gibt es nicht.")
    eintraege = await _eintraege(sitzung, katalog_id)
    neu = dienst.neue_verweise(
        katalog_id,
        sorted(kandidaten, key=lambda k: daten.fragen.index(k[0])),
        vorhanden={e.frage.id for e in eintraege},
        anzahl=len(eintraege),
    )
    await speicher.verweise_anlegen(sitzung, katalog_id, neu)
    return await _katalog_detail(sitzung, katalog_id)


@router.delete(
    "/kataloge/{katalog_id}/verweise/{frage_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Verweis entfernen - die Frage bleibt in ihrem Katalog",
    dependencies=[LEITEN],
)
async def verweis_entfernen(katalog_id: uuid.UUID, frage_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.verweis_loeschen(sitzung, katalog_id, frage_id)


@router.put(
    "/kataloge/{katalog_id}/reihenfolge", summary="Fragen umsortieren", dependencies=[LEITEN]
)
async def reihenfolge(
    katalog_id: uuid.UUID, daten: Reihenfolge, sitzung: DbSitzung
) -> KatalogDetail:
    vorhanden = [e.frage.id for e in await _eintraege(sitzung, katalog_id)]
    dienst.pruefe_reihenfolge(vorhanden, daten.fragen)
    await speicher.reihenfolge_setzen(sitzung, katalog_id, daten.fragen)
    return await _katalog_detail(sitzung, katalog_id)


@router.post(
    "/fragen/{frage_id}/kopie",
    status_code=status.HTTP_201_CREATED,
    summary="Frage duplizieren - direkt dahinter, samt Bild und Medien",
    dependencies=[LEITEN],
)
async def frage_duplizieren(frage_id: uuid.UUID, sitzung: DbSitzung) -> FrageAusgabe:
    quelle = await speicher.frage(sitzung, frage_id)
    kopie = await speicher.frage_kopieren(sitzung, quelle, dienst.kopietext(quelle.text))
    return await _eine_frage(sitzung, kopie)


@router.put("/fragen/{frage_id}", summary="Frage ändern", dependencies=[LEITEN])
async def frage_aendern(
    frage_id: uuid.UUID, daten: FrageEingabe, sitzung: DbSitzung
) -> FrageAusgabe:
    eintrag = await speicher.frage(sitzung, frage_id)
    await speicher.frage_aendern(sitzung, eintrag, daten)
    return await _eine_frage(sitzung, eintrag)


@router.delete(
    "/fragen/{frage_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Frage löschen",
    dependencies=[LEITEN],
)
async def frage_loeschen(frage_id: uuid.UUID, sitzung: DbSitzung) -> None:
    frage = await speicher.frage(sitzung, frage_id)
    katalog = await speicher.katalog(sitzung, frage.katalog_id)
    await _verweise_aufloesen(sitzung, [frage], katalog.titel)
    await speicher.frage_loeschen(sitzung, frage)


@router.get(
    "/fragen/{frage_id}/bild",
    summary="Bild einer Frage",
    response_class=Response,
    responses={200: {"content": {"image/*": {}}}},
    dependencies=[LESEN],
)
async def bild(frage_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    eintrag = await speicher.bild(sitzung, frage_id)
    if eintrag is None:
        raise dienst.BildFehlt("Diese Frage hat kein Bild.")
    return Response(content=eintrag.inhalt, media_type=eintrag.mime)


@router.put(
    "/fragen/{frage_id}/bild",
    summary="Bild hochladen (Rohdaten mit Content-Type)",
    dependencies=[LEITEN],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def bild_hochladen(frage_id: uuid.UUID, request: Request, sitzung: DbSitzung) -> FrageAusgabe:
    eintrag = await speicher.frage(sitzung, frage_id)
    angegeben = int(request.headers.get("content-length") or 0)
    # Vor dem Lesen: ein Bild mit angekuendigten 300 MB wird nicht erst in
    # den Speicher des Pi geladen, um dann abgelehnt zu werden.
    dienst.pruefe_bild(request.headers.get("content-type", ""), angegeben or 1)
    inhalt = await request.body()
    mime = dienst.pruefe_bild(request.headers.get("content-type", ""), len(inhalt))
    await speicher.bild_setzen(sitzung, frage_id, mime, inhalt)
    return await _eine_frage(sitzung, eintrag)


@router.delete(
    "/fragen/{frage_id}/bild",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Bild entfernen",
    dependencies=[LEITEN],
)
async def bild_entfernen(frage_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.frage(sitzung, frage_id)
    await speicher.bild_loeschen(sitzung, frage_id)


@router.get(
    "/fragen/{frage_id}/medien/{schluessel}",
    summary="Ton oder Antwortbild einer Frage",
    response_class=Response,
    responses={200: {"content": {"image/*": {}, "audio/*": {}}}},
    dependencies=[LESEN],
)
async def medium_holen(frage_id: uuid.UUID, schluessel: str, sitzung: DbSitzung) -> Response:
    eintrag = await speicher.medium(sitzung, frage_id, schluessel)
    if eintrag is None:
        raise dienst.BildFehlt("Dieses Medium gibt es an der Frage nicht.")
    return Response(content=eintrag.inhalt, media_type=eintrag.mime)


@router.put(
    "/fragen/{frage_id}/medien/{schluessel}",
    summary="Ton (ton) oder Antwortbild (option-<n>) hochladen",
    dependencies=[LEITEN],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"*/*": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def medium_hochladen(
    frage_id: uuid.UUID, schluessel: str, request: Request, sitzung: DbSitzung
) -> FrageAusgabe:
    eintrag = await speicher.frage(sitzung, frage_id)
    daten = _FRAGEDATEN.validate_python(eintrag.daten)
    typ = request.headers.get("content-type", "")
    dienst.pruefe_medium(schluessel, daten, typ, int(request.headers.get("content-length") or 1))
    inhalt = await request.body()
    mime = dienst.pruefe_medium(schluessel, daten, typ, len(inhalt))
    await speicher.medium_setzen(sitzung, frage_id, schluessel, mime, inhalt)
    return await _eine_frage(sitzung, eintrag)


@router.delete(
    "/fragen/{frage_id}/medien/{schluessel}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ton oder Antwortbild entfernen",
    dependencies=[LEITEN],
)
async def medium_entfernen(frage_id: uuid.UUID, schluessel: str, sitzung: DbSitzung) -> None:
    await speicher.frage(sitzung, frage_id)
    await speicher.medium_loeschen(sitzung, frage_id, schluessel)


# ===================================================== mit Konto: Runden leiten


@router.get("/leitung", summary="Alle Runden", dependencies=[LESEN])
async def runden(sitzung: DbSitzung) -> list[RundeAusgabe]:
    return [
        RundeAusgabe(
            id=r.id,
            code=r.code,
            katalog_id=r.katalog_id,
            katalog_titel=titel,
            status=_status(r),
            anzahl_spieler=n,
            angelegt=r.angelegt,
            beitritt_offen=r.beitritt_offen,
        )
        for r, titel, n in await speicher.runden(sitzung)
    ]


@router.post(
    "/leitung",
    status_code=status.HTTP_201_CREATED,
    summary="Runde mit einem Katalog eröffnen",
    dependencies=[LEITEN],
)
async def runde_anlegen(daten: RundeAnlegen, sitzung: DbSitzung) -> RundeAusgabe:
    await speicher.katalog(sitzung, daten.katalog_id)
    dienst.pruefe_katalog_spielbar(len(await _eintraege(sitzung, daten.katalog_id)))
    runde = await speicher.runde_anlegen(sitzung, daten.katalog_id)
    await _moderation_anlegen(sitzung, runde, ohne_konto=False)
    return await _runde_ausgabe(sitzung, runde)


@router.post(
    "/starten",
    status_code=status.HTTP_201_CREATED,
    summary="Runde starten und selbst leiten (auch ohne Konto)",
)
async def starten(
    daten: RundeStarten,
    antwort: Response,
    sitzung: DbSitzung,
    einstellungen: Einstellungen,
    benutzer: MoeglicherBenutzer,
) -> RundeGestartet:
    await _aufraeumen(sitzung)
    mit_recht = _darf(benutzer, Rolle.NUTZER)
    await speicher.katalog(sitzung, daten.katalog_id)
    dienst.pruefe_startkatalog(
        freigegeben=await speicher.ist_frei(sitzung, daten.katalog_id), mit_recht=mit_recht
    )
    dienst.pruefe_katalog_spielbar(len(await _eintraege(sitzung, daten.katalog_id)))
    if not mit_recht:
        dienst.pruefe_neue_runde(await speicher.offene_ohne_konto(sitzung))
    runde = await speicher.runde_anlegen(sitzung, daten.katalog_id)
    code = await _moderation_anlegen(sitzung, runde, ohne_konto=not mit_recht)
    _setze_leitungs_cookie(antwort, runde.id, code, einstellungen)
    return RundeGestartet(runde=await _runde_ausgabe(sitzung, runde), moderatorcode=code)


@router.post(
    "/starten/eigenes",
    status_code=status.HTTP_201_CREATED,
    summary="Mit eigenem Quiz (Battle.Net-ZIP oder Export) starten - ohne Konto",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def starten_eigenes(
    request: Request,
    antwort: Response,
    sitzung: DbSitzung,
    einstellungen: Einstellungen,
    benutzer: MoeglicherBenutzer,
) -> RundeGestartet:
    await _aufraeumen(sitzung)
    mit_recht = _darf(benutzer, Rolle.NUTZER)
    if not mit_recht:
        dienst.pruefe_neue_runde(await speicher.offene_ohne_konto(sitzung))
    dienst.pruefe_eigenes_paket(_angegebene_laenge(request))
    roh = await _gedeckelt_lesen(request, dienst.pruefe_eigenes_paket)
    # Entpacken ist Rechenarbeit; im einzigen Worker stuende solange alles,
    # auch jeder Live-Abgleich der anderen Runden.
    paket = await anyio.to_thread.run_sync(
        functools.partial(
            austausch.lies_paket,
            roh,
            request.query_params.get("titel"),
            max_entpackt=dienst.MAX_EIGENES_ENTPACKT,
        )
    )
    dienst.pruefe_katalog_spielbar(len(paket.fragen))
    katalog = await speicher.katalog_anlegen(
        sitzung, KatalogEingabe(titel=paket.titel, beschreibung=paket.beschreibung)
    )
    await _fragen_uebernehmen(sitzung, katalog.id, paket)
    runde = await speicher.runde_anlegen(sitzung, katalog.id)
    code = await _moderation_anlegen(sitzung, runde, ohne_konto=not mit_recht, eigener_katalog=True)
    _setze_leitungs_cookie(antwort, runde.id, code, einstellungen)
    return RundeGestartet(
        runde=await _runde_ausgabe(sitzung, runde), moderatorcode=code, hinweise=paket.hinweise
    )


@router.post("/leitung/zugang", summary="Mit dem Moderatorcode eine Runde übernehmen")
async def leitung_uebernehmen(
    daten: Zugang, antwort: Response, sitzung: DbSitzung, einstellungen: Einstellungen
) -> RundeAusgabe:
    code = dienst.normalisiere_moderatorcode(daten.code)
    eintrag = await speicher.moderation_mit_hash(sitzung, hashe_token(code))
    if eintrag is None:
        raise dienst.LeitungVerweigert("Zu diesem Moderatorcode gibt es keine Runde.")
    eintrag.zuletzt_aktiv = _jetzt()
    _setze_leitungs_cookie(antwort, eintrag.runde_id, code, einstellungen)
    return await _runde_ausgabe(sitzung, await speicher.runde(sitzung, eintrag.runde_id))


@router.get("/leitung/meine", summary="Runden, die dieses Gerät leitet")
async def meine_runden(request: Request, sitzung: DbSitzung) -> list[RundeAusgabe]:
    """Fuer den Wiedereinstieg ohne Konto: was dieses Geraet mit einem noch
    gueltigen Moderatorcode im Cookie leitet. Ein geratenes Cookie bringt
    nichts - der Code wird gegen den gespeicherten Hash geprueft."""
    runden: list[RundeAusgabe] = []
    for runde_id, token in dienst.geleitete_runden(request.cookies, LEITUNG_COOKIE):
        eintrag = await speicher.moderation(sitzung, runde_id)
        if eintrag is None or not dienst.leitung_erlaubt(
            mit_recht=False, gespeicherter_hash=eintrag.code_hash, token=token
        ):
            continue
        runden.append(await _runde_ausgabe(sitzung, await speicher.runde(sitzung, runde_id)))
    return runden


@router.put("/leitung/{runde_id}/joker", summary="Joker der Runde wählen", dependencies=[FUEHREN])
async def joker_waehlen(runde_id: uuid.UUID, daten: JokerWahl, sitzung: DbSitzung) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    start, verdienen = joker.pruefe_pool(daten.joker, daten.verdienen)
    await speicher.rundenjoker_setzen(sitzung, runde.id, start, verdienen)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/joker/gaben",
    summary="Einen Joker verschenken - verdient im Lauf der Runde",
    dependencies=[FUEHREN],
)
async def joker_schenken(
    runde_id: uuid.UUID, daten: JokerSchenken, sitzung: DbSitzung
) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    empfaenger = await speicher.spieler(sitzung, runde.id, daten.spieler_id)
    joker.pruefe_gabe(
        daten.joker, pool=await speicher.rundenjoker(sitzung, runde.id), status=_status(runde)
    )
    lage = await _lage(sitzung, runde)
    await speicher.joker_schenken(
        sitzung, runde.id, daten.joker, empfaenger.id, lage.team_von.get(empfaenger.id)
    )
    return await _steuerung(sitzung, runde)


@router.delete(
    "/leitung/{runde_id}/joker/gaben/{gabe_id}",
    summary="Ein Joker-Geschenk zurücknehmen",
    dependencies=[FUEHREN],
)
async def joker_zuruecknehmen(
    runde_id: uuid.UUID, gabe_id: uuid.UUID, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    if not await speicher.jokergabe_loeschen(sitzung, runde.id, gabe_id):
        raise joker.JokerUngueltig("Dieses Geschenk gibt es nicht (mehr).")
    return await _steuerung(sitzung, runde)


@router.put(
    "/leitung/{runde_id}/reaktionen",
    summary="Reaktionen der Spieler zulassen oder abschalten",
    dependencies=[FUEHREN],
)
async def reaktionen_schalten(
    runde_id: uuid.UUID, daten: ReaktionenSchalter, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.reaktionen_setzen(sitzung, runde.id, daten.an)
    return await _steuerung(sitzung, await speicher.runde(sitzung, runde_id))


@router.put(
    "/leitung/{runde_id}/tafel",
    summary="Umschalten, was die Anzeigetafel zeigt",
    dependencies=[FUEHREN],
)
async def tafel_schalten(
    runde_id: uuid.UUID, daten: TafelSchalter, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.tafelansicht_setzen(sitzung, runde.id, daten.ansicht)
    return await _steuerung(sitzung, await speicher.runde(sitzung, runde_id))


@router.get(
    "/leitung/{runde_id}/ereignisse",
    summary="Änderungen der Runde als Stream - für die Leitung",
    dependencies=[ZUSEHEN],
    response_class=StreamingResponse,
    responses=_STROM_ANTWORT,
)
async def leitung_ereignisse(
    runde_id: uuid.UUID, request: Request, sitzung: DbSitzung
) -> StreamingResponse:
    runde = await speicher.runde(sitzung, runde_id)
    kanal.merke(runde.code, runde.id)
    return _strom(request, runde.id)


@router.get("/leitung/{runde_id}", summary="Steuerung einer Runde", dependencies=[ZUSEHEN])
async def steuerung(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    return await _steuerung(sitzung, await speicher.runde(sitzung, runde_id))


@router.delete(
    "/leitung/{runde_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Runde löschen",
    dependencies=[FUEHREN],
)
async def runde_loeschen(runde_id: uuid.UUID, sitzung: DbSitzung) -> None:
    """Die Runde - und ein eigener Katalog, der nur fuer sie hochgeladen wurde.

    Vorher blieb er liegen: zaehlte gegen keine Grenze und wurde nie
    aufgeraeumt. Ohne Konto, aus dem Internet, liess sich so in einer
    Schleife die SSD des Pi fuellen (Sicherheitspruefung am 03.12.2026).
    """
    runde = await speicher.runde(sitzung, runde_id)
    eintrag = await speicher.moderation(sitzung, runde.id)
    eigener = runde.katalog_id if eintrag is not None and eintrag.eigener_katalog else None
    await speicher.runde_und_katalog_loeschen(sitzung, runde.id, eigener)
    kanal.vergessen(runde.id)


async def _moderierte(sitzung: DbSitzung, runde_id: uuid.UUID) -> Runde:
    runde = await speicher.runde(sitzung, runde_id)
    dienst.pruefe_moderiert(await speicher.ohne_leitung(sitzung, runde.id))
    return runde


@router.put(
    "/leitung/{runde_id}/ohne-leitung",
    summary="Ohne Moderator spielen: löst sich auf, wenn alle abgegeben haben",
    dependencies=[FUEHREN],
)
async def ohne_leitung_schalten(
    runde_id: uuid.UUID, daten: OhneLeitungSchalter, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    fragen = await _fragen(sitzung, runde.katalog_id)
    dienst.pruefe_ohne_leitung_wahl(
        _status(runde),
        an=daten.an,
        spielbar=sum(1 for f in fragen if dienst.ohne_leitung_spielbar(f)),
    )
    if daten.an:
        await speicher.rundenjoker_setzen(sitzung, runde.id, [])
    await speicher.ohne_leitung_setzen(sitzung, runde.id, daten.an)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/weiter",
    summary="Ohne Moderator: die nächste Frage zeigen, nach der letzten den Endstand",
    dependencies=[FUEHREN],
)
async def weiter(runde_id: uuid.UUID, daten: Weiter, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.runde_sperren(sitzung, runde)
    alle = await _fragen(sitzung, runde.katalog_id)
    aktuell = _aktuelle(alle, runde)
    ohne = await speicher.ohne_leitung(sitzung, runde.id)
    if ohne and (daten.nach != (aktuell[0] + 1 if aktuell else None) or runde.status == "beendet"):
        return await _steuerung(sitzung, runde)
    dienst.pruefe_weiter(
        _phase(runde), ohne_leitung=ohne, spieler=await speicher.anzahl_spieler(sitzung, runde.id)
    )
    naechste = next(
        (f for f in alle if str(f.id) not in runde.erledigt and dienst.ohne_leitung_spielbar(f)),
        None,
    )
    if naechste is None:
        runde.status = "beendet"
        runde.frist = None
    else:
        runde.status = "laeuft"
        runde.phase = "offen"
        runde.frage_id = naechste.id
        runde.bild_sichtbar = naechste.hat_bild
        runde.frist = dienst.frist_fuer(naechste.zeitlimit, True, _jetzt())
        if runde.frist is not None:
            # Ist die Zeit um, sollen alle nachfragen - das loest auf.
            _wecken_nach(runde.id, _ms(runde.frist - _jetzt() + dienst.KULANZ))
    await speicher.speichern(sitzung, runde)
    await speicher.tafel_freimachen(sitzung, runde.id)
    return await _steuerung(sitzung, runde)


@router.post("/leitung/{runde_id}/frage", summary="Frage auswählen", dependencies=[FUEHREN])
async def frage_waehlen(runde_id: uuid.UUID, daten: FrageWaehlen, sitzung: DbSitzung) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    frage = await speicher.frage(sitzung, daten.frage_id)
    if frage.id not in {e.frage.id for e in await _eintraege(sitzung, runde.katalog_id)}:
        raise dienst.FrageUnbekannt("Diese Frage gehört nicht zum Katalog der Runde.")
    dienst.naechste_phase(_status(runde), _phase(runde), "waehlen")
    runde.phase = dienst.phase_nach_wahl(erledigt=str(frage.id) in runde.erledigt)
    runde.status = "laeuft"
    runde.frage_id = frage.id
    runde.frist = None
    runde.bild_sichtbar = runde.phase == "aufgeloest" and bool(
        await speicher.mit_bild(sitzung, [frage.id])
    )
    await speicher.speichern(sitzung, runde)
    await speicher.tafel_freimachen(sitzung, runde.id)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/zeigen", summary="Frage den Spielern zeigen", dependencies=[FUEHREN]
)
async def zeigen(runde_id: uuid.UUID, daten: Zeigen, sitzung: DbSitzung) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    frage = await _aktuelle_frage(sitzung, runde)
    runde.phase = dienst.naechste_phase(_status(runde), _phase(runde), "zeigen")
    dienst.pruefe_zeigbar(frage)
    runde.frist = dienst.frist_fuer(frage.zeitlimit, daten.timer, _jetzt(), sekunden=daten.sekunden)
    runde.bild_sichtbar = frage.hat_bild
    if frage.daten.typ == "buzzer":
        # Die Frage ist da, der Buzzer noch nicht - und die Uhr laeuft erst
        # mit ihm. Freigegeben wird von Hand, wenn alle die Frage haben.
        await _buzzer_zumachen(sitzung, runde, frage.id)
    await speicher.speichern(sitzung, runde)
    await speicher.tafel_freimachen(sitzung, runde.id)
    return await _steuerung(sitzung, runde)


@router.post("/leitung/{runde_id}/sperren", summary="Eingabe sperren", dependencies=[FUEHREN])
async def sperren(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    runde.phase = dienst.naechste_phase(_status(runde), _phase(runde), "sperren")
    runde.frist = None
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post("/leitung/{runde_id}/oeffnen", summary="Eingabe wieder öffnen", dependencies=[FUEHREN])
async def oeffnen(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await _moderierte(sitzung, runde_id)
    runde.phase = dienst.naechste_phase(_status(runde), _phase(runde), "oeffnen")
    runde.frist = None
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/aufloesen",
    summary="Auflösen und Punkte vergeben",
    dependencies=[FUEHREN],
)
async def aufloesen(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    if await speicher.ohne_leitung(sitzung, runde.id):
        await speicher.runde_sperren(sitzung, runde)
        if runde.phase == "aufgeloest":
            # Die letzte Antwort war einen Moment schneller als der Knopf.
            return await _steuerung(sitzung, runde)
    await _aufloesen(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/bild", summary="Bild zeigen oder verbergen", dependencies=[FUEHREN]
)
async def bild_umschalten(
    runde_id: uuid.UUID, daten: BildSichtbar, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    frage = await _aktuelle_frage(sitzung, runde)
    dienst.pruefe_bild_vorhanden(frage.hat_bild)
    runde.bild_sichtbar = daten.sichtbar
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/buzzer", summary="Urteil über den, der dran ist", dependencies=[FUEHREN]
)
async def buzzer_urteil(runde_id: uuid.UUID, daten: BuzzerUrteil, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    frage = await _aktuelle_frage(sitzung, runde)
    buzzerlage = await _buzzerlage(sitzung, runde.id, frage.id)
    dran = buzzerlage.dran
    dienst.pruefe_buzzer_urteil(frage.daten.typ, _phase(runde), dran, wertet=buzzerlage.wertet)
    assert dran is not None
    if daten.richtig:
        dran.urteil, dran.punkte = "richtig", frage.punkte
        runde.phase = dienst.naechste_phase(_status(runde), _phase(runde), "aufloesen")
        runde.frist = None
        _erledigen(runde, frage.id)
    else:
        # Der Naechste in der Reihe ist dran; wer noch nicht gedrueckt hat,
        # darf es jetzt noch. Alle anderen bekommen einen Punkt.
        dran.urteil, dran.punkte = "falsch", 0
        leute = [s.id for s in await speicher.spieler_der_runde(sitzung, runde.id)]
        team_von = await speicher.mitgliedschaften(sitzung, runde.id)
        for spieler_id in dienst.buzzer_trost(dran.spieler_id, leute, team_von):
            await speicher.korrektur_anlegen(
                sitzung, runde.id, spieler_id, dienst.TROSTPUNKTE, _trostgrund(frage.id)
            )
        await sitzung.flush()
        _wecken_nach(runde.id, (await _buzzerlage(sitzung, runde.id, frage.id)).wartezeit_ms)
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/buzzer/freigeben",
    summary="Buzzer freigeben - erst ab jetzt zählt ein Druck",
    dependencies=[FUEHREN],
)
async def buzzer_freigeben(runde_id: uuid.UUID, daten: Zeigen, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    frage = await _aktuelle_frage(sitzung, runde)
    start = await speicher.buzzerstart(sitzung, runde.id, frage.id)
    dienst.pruefe_buzzer_freigabe(frage.daten.typ, _phase(runde), frei=start is not None)
    jetzt = _jetzt()
    await speicher.buzzerstart_setzen(sitzung, runde.id, frage.id, jetzt)
    runde.frist = dienst.frist_fuer(frage.zeitlimit, daten.timer, jetzt, sekunden=daten.sekunden)
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/buzzer/zuruecksetzen",
    summary="Buzzer sperren und alle Drücke verwerfen",
    dependencies=[FUEHREN],
)
async def buzzer_zuruecksetzen(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    frage = await _aktuelle_frage(sitzung, runde)
    await _buzzer_zumachen(sitzung, runde, frage.id)
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post("/leitung/{runde_id}/beenden", summary="Runde beenden", dependencies=[FUEHREN])
async def beenden(runde_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    vorher = _phase(runde)
    runde.phase = dienst.naechste_phase(_status(runde), vorher, "beenden")
    if runde.phase != vorher:
        # Eine offene Frage wird beim Beenden noch gewertet - sonst waeren
        # die Antworten der letzten Frage verloren.
        await _auswerten(sitzung, runde, await _aktuelle_frage(sitzung, runde))
    runde.status = "beendet"
    runde.frist = None
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.put(
    "/leitung/{runde_id}/antworten/{antwort_id}",
    summary="Eine Antwort von Hand werten: richtig, falsch oder eigene Punkte",
    dependencies=[FUEHREN],
)
async def antwort_bewerten(
    runde_id: uuid.UUID, antwort_id: uuid.UUID, daten: Handwertung, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    eintrag = await speicher.antwort(sitzung, runde.id, antwort_id)
    await _von_hand_werten(sitzung, runde, eintrag, daten)
    await speicher.speichern(sitzung, eintrag)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/spieler/{spieler_id}/korrektur",
    summary="Punkte gutschreiben oder abziehen",
    dependencies=[FUEHREN],
)
async def korrektur(
    runde_id: uuid.UUID, spieler_id: uuid.UUID, daten: Korrektur, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.spieler(sitzung, runde.id, spieler_id)
    await speicher.korrektur_anlegen(sitzung, runde.id, spieler_id, daten.punkte, daten.grund)
    return await _steuerung(sitzung, runde)


@router.post(
    "/leitung/{runde_id}/spieler/{spieler_id}/wiederkehr",
    summary="Wiederkehrcode für ein verlorenes Gerät",
    dependencies=[FUEHREN],
)
async def wiederkehr(
    runde_id: uuid.UUID, spieler_id: uuid.UUID, sitzung: DbSitzung
) -> Wiederkehrcode:
    eintrag = await speicher.spieler(sitzung, runde_id, spieler_id)
    code = dienst.neuer_wiederkehrcode()
    eintrag.wiederkehr_hash = hashe_token(code)
    eintrag.wiederkehr_bis = dienst.wiederkehr_gueltig_bis(_jetzt())
    await speicher.speichern(sitzung, eintrag)
    return Wiederkehrcode(code=code, gueltig_bis=eintrag.wiederkehr_bis)


@router.delete(
    "/leitung/{runde_id}/spieler/{spieler_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Spieler aus der Runde entfernen",
    dependencies=[FUEHREN],
)
async def spieler_entfernen(runde_id: uuid.UUID, spieler_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.spieler_loeschen(sitzung, await speicher.spieler(sitzung, runde_id, spieler_id))
    await _selbst_aufloesen(sitzung, await speicher.runde(sitzung, runde_id))


@router.post(
    "/leitung/{runde_id}/beitritt",
    summary="Beitritt neuer Spieler öffnen oder schließen",
    dependencies=[FUEHREN],
)
async def beitritt_schalten(
    runde_id: uuid.UUID, daten: BeitrittOffen, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    runde.beitritt_offen = daten.offen
    await speicher.speichern(sitzung, runde)
    return await _steuerung(sitzung, runde)


@router.post("/leitung/{runde_id}/teams", summary="Team anlegen", dependencies=[FUEHREN])
async def team_anlegen(runde_id: uuid.UUID, daten: TeamAnlegen, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    name, schluessel = dienst.pruefe_spielername(daten.name)
    await speicher.team_anlegen(sitzung, runde.id, name, schluessel)
    return await _steuerung(sitzung, runde)


@router.delete(
    "/leitung/{runde_id}/teams/{team_id}",
    summary="Team auflösen (Mitglieder spielen ohne Team weiter)",
    dependencies=[FUEHREN],
)
async def team_loeschen(runde_id: uuid.UUID, team_id: uuid.UUID, sitzung: DbSitzung) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.team_loeschen(sitzung, await speicher.team(sitzung, runde.id, team_id))
    return await _steuerung(sitzung, runde)


@router.put(
    "/leitung/{runde_id}/spieler/{spieler_id}/team",
    summary="Spieler einem Team zuordnen",
    dependencies=[FUEHREN],
)
async def team_zuweisen(
    runde_id: uuid.UUID, spieler_id: uuid.UUID, daten: TeamZuweisen, sitzung: DbSitzung
) -> Steuerung:
    runde = await speicher.runde(sitzung, runde_id)
    await speicher.spieler(sitzung, runde.id, spieler_id)
    if daten.team_id is not None:
        await speicher.team(sitzung, runde.id, daten.team_id)
    await speicher.team_setzen(sitzung, spieler_id, daten.team_id)
    return await _steuerung(sitzung, runde)


async def _auswertung(sitzung: DbSitzung, runde: Runde) -> list[FrageAuswertung]:
    fragen = await _gespielte(sitzung, runde)
    namen = {s.id: s.name for s in await speicher.spieler_der_runde(sitzung, runde.id)}
    antworten = await speicher.alle_antworten(sitzung, runde.id)
    druecke = await speicher.alle_druecke(sitzung, runde.id)
    ergebnis: list[FrageAuswertung] = []
    for nummer, frage in enumerate(fragen, start=1):
        if str(frage.id) not in runde.erledigt:
            continue
        mass = await _bildmass(sitzung, frage)
        zeilen = [
            AuswertungAntwort(
                spieler=namen.get(a.spieler_id, "?"),
                anzeige=dienst.anzeige(frage.daten, a.wert, frage.id, mass),
                punkte=a.punkte,
                richtig=a.richtig,
            )
            for a in antworten
            if a.frage_id == frage.id
        ] + [
            AuswertungAntwort(
                spieler=namen.get(d.spieler_id, "?"),
                anzeige=f"Buzzer ({d.urteil})",
                punkte=d.punkte,
                richtig={"richtig": True, "falsch": False}.get(d.urteil),
            )
            for d in druecke
            if d.frage_id == frage.id
        ]
        zeilen.sort(key=lambda z: z.spieler.casefold())
        ergebnis.append(
            FrageAuswertung(
                frage_id=frage.id,
                nummer=nummer,
                text=frage.text,
                typ=frage.daten.typ,
                loesung=dienst.loesung(frage.daten, frage.id).anzeige,
                antworten=zeilen,
                richtig=sum(1 for z in zeilen if z.richtig),
                gesamt=len(zeilen),
            )
        )
    return ergebnis


@router.get(
    "/leitung/{runde_id}/auswertung",
    summary="Gespielte Fragen im Rückblick",
    dependencies=[ZUSEHEN],
)
async def auswertung(runde_id: uuid.UUID, sitzung: DbSitzung) -> list[FrageAuswertung]:
    return await _auswertung(sitzung, await speicher.runde(sitzung, runde_id))


@router.get(
    "/leitung/{runde_id}/urkunden.pdf",
    summary="Alle Urkunden als ein PDF - eine Seite je Spieler",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    dependencies=[ZUSEHEN],
)
async def alle_urkunden(runde_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    runde = await speicher.runde(sitzung, runde_id)
    seiten = await _urkunden(sitzung, runde)
    if not seiten:
        raise UrkundeNichtMoeglich("Ohne Mitspieler gibt es keine Urkunden.")
    return _pdf(urkunde.urkunden(seiten), f"Urkunden-{runde.code}")


@router.get(
    "/leitung/{runde_id}/ergebnis.csv",
    summary="Ergebnis als CSV für Excel",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
    dependencies=[ZUSEHEN],
)
async def ergebnis_csv(runde_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    runde = await speicher.runde(sitzung, runde_id)
    lage = await _lage(sitzung, runde)
    fragen = await _auswertung(sitzung, runde)
    je_spieler: dict[str, list[int | None]] = {}
    for spalte, frage in enumerate(fragen):
        for zeile in frage.antworten:
            punkte = je_spieler.setdefault(zeile.spieler, [None] * len(fragen))
            if zeile.punkte is not None:
                punkte[spalte] = (punkte[spalte] or 0) + zeile.punkte
    tabelle = dienst.ergebnistabelle(
        [f.text for f in fragen],
        [
            (
                platz.name,
                _team_des(lage, platz.schluessel),
                platz.punkte,
                je_spieler.get(platz.name, [None] * len(fragen)),
            )
            for platz in lage.plaetze
        ],
    )
    return Response(
        content=dienst.als_csv(tabelle).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="quiz-{runde.code}.csv"'},
    )


async def _fragen_uebernehmen(
    sitzung: DbSitzung, katalog_id: uuid.UUID, paket: austausch.Paket
) -> None:
    for frage in paket.fragen:
        eintrag = await speicher.frage_anlegen(sitzung, katalog_id, frage.eingabe)
        for schluessel, (mime, inhalt) in frage.medien.items():
            if schluessel == "bild":
                await speicher.bild_setzen(sitzung, eintrag.id, mime, inhalt)
            else:
                await speicher.medium_setzen(sitzung, eintrag.id, schluessel, mime, inhalt)


@router.post(
    "/leitung/{runde_id}/moderatorcode",
    summary="Neuen Moderatorcode ausstellen (der alte gilt nicht mehr)",
    dependencies=[FUEHREN],
)
async def moderatorcode_neu(
    runde_id: uuid.UUID, antwort: Response, sitzung: DbSitzung, einstellungen: Einstellungen
) -> RundeGestartet:
    runde = await speicher.runde(sitzung, runde_id)
    vorher = await speicher.moderation(sitzung, runde.id)
    code = dienst.neuer_moderatorcode()
    await speicher.moderation_setzen(
        sitzung,
        runde.id,
        hashe_token(code),
        ohne_konto=vorher.ohne_konto if vorher else False,
        eigener_katalog=vorher.eigener_katalog if vorher else False,
    )
    _setze_leitungs_cookie(antwort, runde.id, code, einstellungen)
    return RundeGestartet(runde=await _runde_ausgabe(sitzung, runde), moderatorcode=code)


@router.get(
    "/leitung/{runde_id}/medien/{schluessel}",
    summary="Bild, Ton oder Antwortbild der aktuellen Frage für die Leitung",
    response_class=Response,
    responses={200: {"content": {"image/*": {}, "audio/*": {}}}},
    dependencies=[ZUSEHEN],
)
async def leitung_medium(runde_id: uuid.UUID, schluessel: str, sitzung: DbSitzung) -> Response:
    runde = await speicher.runde(sitzung, runde_id)
    if runde.frage_id is None:
        raise dienst.BildFehlt("Es ist noch keine Frage gewählt.")
    if schluessel == "bild":
        bild_ = await speicher.bild(sitzung, runde.frage_id)
        inhalt = (bild_.mime, bild_.inhalt) if bild_ else None
    else:
        medium_ = await speicher.medium(sitzung, runde.frage_id, schluessel)
        inhalt = (medium_.mime, medium_.inhalt) if medium_ else None
    if inhalt is None:
        raise dienst.BildFehlt("Dieses Medium hat die aktuelle Frage nicht.")
    return Response(content=inhalt[1], media_type=inhalt[0])
