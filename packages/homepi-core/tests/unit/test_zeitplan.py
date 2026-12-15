"""Der Zeitplaner: Aufgaben, die ein Artefakt täglich zur selben Uhrzeit braucht.

Er läuft im Gateway-Prozess. Getestet wird mit einer gestellten Uhr und einem
gestellten Schlaf - auf echte fünf Uhr morgens wartet hier niemand.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi import APIRouter

from homepi_core import (
    Aufgabe,
    HealthRegistry,
    Modul,
    ServiceContext,
    ServiceSettings,
    Zugang,
    create_service,
)
from homepi_core.modules import register_aus
from homepi_core.zeitplan import Zeitplaner, naechster_lauf

BERLIN = ZoneInfo("Europe/Berlin")


async def _nichts(_: ServiceContext) -> None:
    return None


# --- naechster_lauf -----------------------------------------------------------


def test_vor_der_uhrzeit_laeuft_es_heute() -> None:
    jetzt = datetime(2026, 12, 14, 4, 30, tzinfo=BERLIN)

    assert naechster_lauf(jetzt, time(5, 0), BERLIN) == datetime(2026, 12, 14, 5, 0, tzinfo=BERLIN)


def test_genau_zur_uhrzeit_ist_der_lauf_von_heute_vorbei() -> None:
    """Sonst liefe die Aufgabe nach dem Lauf sofort ein zweites Mal."""
    jetzt = datetime(2026, 12, 14, 5, 0, tzinfo=BERLIN)

    assert naechster_lauf(jetzt, time(5, 0), BERLIN) == datetime(2026, 12, 15, 5, 0, tzinfo=BERLIN)


def test_nach_der_uhrzeit_laeuft_es_morgen() -> None:
    jetzt = datetime(2026, 12, 14, 18, 0, tzinfo=BERLIN)

    assert naechster_lauf(jetzt, time(5, 0), BERLIN) == datetime(2026, 12, 15, 5, 0, tzinfo=BERLIN)


def test_ueber_die_zeitumstellung_bleibt_es_bei_fuenf_uhr_ortszeit() -> None:
    """Am 29.03.2026 hat der Tag 23 Stunden. Wer 24 Stunden addiert, läuft um sechs."""
    jetzt = datetime(2026, 3, 28, 6, 0, tzinfo=BERLIN)

    lauf = naechster_lauf(jetzt, time(5, 0), BERLIN)

    assert lauf.astimezone(BERLIN).hour == 5
    # Mit gleicher tzinfo rechnet Python in Wanduhrzeit; die wahre Dauer steht in UTC.
    assert lauf.astimezone(UTC) - jetzt.astimezone(UTC) == timedelta(hours=22)


def test_die_uhr_des_aufrufers_darf_in_utc_gehen() -> None:
    jetzt = datetime(2026, 12, 14, 3, 30, tzinfo=UTC)  # 04:30 in Berlin

    assert naechster_lauf(jetzt, time(5, 0), BERLIN) == datetime(2026, 12, 14, 5, 0, tzinfo=BERLIN)


# --- Aufgabe und Modul --------------------------------------------------------


def test_eine_aufgabe_braucht_einen_namen() -> None:
    with pytest.raises(ValueError, match="Namen"):
        Aufgabe(name=" ", uhrzeit=time(5, 0), ausfuehren=_nichts)


def test_eine_aufgabe_hat_uhrzeit_oder_abstand_aber_nicht_beides() -> None:
    with pytest.raises(ValueError, match="uhrzeit oder alle"):
        Aufgabe(name="holen", ausfuehren=_nichts)
    with pytest.raises(ValueError, match="uhrzeit oder alle"):
        Aufgabe(name="holen", uhrzeit=time(5, 0), alle=timedelta(minutes=5), ausfuehren=_nichts)


def test_ein_abstand_unter_einer_minute_ist_ein_tippfehler() -> None:
    with pytest.raises(ValueError, match="Minute"):
        Aufgabe(name="holen", alle=timedelta(seconds=5), ausfuehren=_nichts)


def test_ein_modul_hat_ohne_angabe_keine_aufgaben() -> None:
    assert Modul(id="x", titel="X", router=APIRouter()).aufgaben == ()


def test_das_register_nennt_jede_aufgabe_mit_ihrem_modul() -> None:
    aufgabe = Aufgabe(name="holen", uhrzeit=time(5, 0), ausfuehren=_nichts)
    register = register_aus(
        [
            Modul(id="a", titel="A", router=APIRouter(), aufgaben=(aufgabe,)),
            Modul(id="b", titel="B", router=APIRouter()),
        ]
    )

    assert register.aufgaben == [("a", aufgabe)]


# --- Zeitplaner ---------------------------------------------------------------


class GestellteUhr:
    """Eine Uhr, die nur weitergeht, wenn jemand schläft."""

    def __init__(self, start: datetime) -> None:
        self.jetzt = start
        self.geschlafen: list[float] = []

    def __call__(self) -> datetime:
        return self.jetzt

    async def schlafen(self, sekunden: float) -> None:
        self.geschlafen.append(sekunden)
        self.jetzt += timedelta(seconds=sekunden)
        await asyncio.sleep(0)


def _kontext() -> ServiceContext:
    # Ohne create_service: das richtet das Logging ein und nimmt caplog damit
    # die Zeilen weg, um die es hier geht.
    return ServiceContext(settings=ServiceSettings(service_name="x"), health=HealthRegistry())


async def test_der_zeitplaner_wartet_bis_zur_uhrzeit_und_fuehrt_dann_aus() -> None:
    uhr = GestellteUhr(datetime(2026, 12, 14, 4, 0, tzinfo=BERLIN))
    laeufe: list[datetime] = []

    async def holen(_: ServiceContext) -> None:
        laeufe.append(uhr())
        if len(laeufe) == 2:
            raise asyncio.CancelledError

    plan = Zeitplaner(
        [("einkauf", Aufgabe(name="holen", uhrzeit=time(5, 0), ausfuehren=holen))],
        _kontext(),
        zone=BERLIN,
        uhr=uhr,
        schlafen=uhr.schlafen,
    )

    with pytest.raises(asyncio.CancelledError):
        await plan.laufen()

    assert laeufe == [
        datetime(2026, 12, 14, 5, 0, tzinfo=BERLIN),
        datetime(2026, 12, 15, 5, 0, tzinfo=BERLIN),
    ]
    # Geschlafen wird in Happen: springt die Uhr (NTP nach dem Booten eines Pi
    # ohne Pufferbatterie), merkt der Zeitplaner das spätestens nach einem davon.
    assert uhr.geschlafen[:4] == [900, 900, 900, 900]
    assert max(uhr.geschlafen) <= 900


async def test_mehrere_aufgaben_laufen_in_der_reihenfolge_ihrer_uhrzeit() -> None:
    uhr = GestellteUhr(datetime(2026, 12, 14, 4, 0, tzinfo=BERLIN))
    verlauf: list[str] = []

    def aufgabe(name: str, stunde: int) -> Aufgabe:
        async def ausfuehren(_: ServiceContext) -> None:
            verlauf.append(name)
            if len(verlauf) == 3:
                raise asyncio.CancelledError

        return Aufgabe(name=name, uhrzeit=time(stunde, 0), ausfuehren=ausfuehren)

    plan = Zeitplaner(
        [("m", aufgabe("spaet", 6)), ("m", aufgabe("frueh", 5))],
        _kontext(),
        zone=BERLIN,
        uhr=uhr,
        schlafen=uhr.schlafen,
    )

    with pytest.raises(asyncio.CancelledError):
        await plan.laufen()

    assert verlauf == ["frueh", "spaet", "frueh"]


async def test_eine_scheiternde_aufgabe_haelt_den_zeitplaner_nicht_an(
    caplog: pytest.LogCaptureFixture,
) -> None:
    uhr = GestellteUhr(datetime(2026, 12, 14, 4, 0, tzinfo=BERLIN))
    versuche: list[int] = []

    async def kaputt(_: ServiceContext) -> None:
        versuche.append(1)
        if len(versuche) == 2:
            raise asyncio.CancelledError
        raise RuntimeError("Quelle antwortet nicht")

    plan = Zeitplaner(
        [("einkauf", Aufgabe(name="holen", uhrzeit=time(5, 0), ausfuehren=kaputt))],
        _kontext(),
        zone=BERLIN,
        uhr=uhr,
        schlafen=uhr.schlafen,
    )

    with caplog.at_level(logging.ERROR), pytest.raises(asyncio.CancelledError):
        await plan.laufen()

    assert len(versuche) == 2
    assert "einkauf.holen" in caplog.text
    assert "Quelle antwortet nicht" in caplog.text


async def test_eine_wiederkehrende_aufgabe_laeuft_gleich_und_dann_im_abstand() -> None:
    uhr = GestellteUhr(datetime(2026, 12, 14, 4, 0, tzinfo=BERLIN))
    laeufe: list[datetime] = []

    async def abgleichen(_: ServiceContext) -> None:
        laeufe.append(uhr())
        if len(laeufe) == 3:
            raise asyncio.CancelledError

    plan = Zeitplaner(
        [("einkauf", Aufgabe(name="abgleich", alle=timedelta(minutes=5), ausfuehren=abgleichen))],
        _kontext(),
        zone=BERLIN,
        uhr=uhr,
        schlafen=uhr.schlafen,
    )

    with pytest.raises(asyncio.CancelledError):
        await plan.laufen()

    assert [lauf.strftime("%H:%M") for lauf in laeufe] == ["04:00", "04:05", "04:10"]


async def test_eine_lange_taegliche_aufgabe_haelt_die_wiederkehrende_nicht_auf() -> None:
    """Der Prospektabruf dauert Minuten - der Abgleich laeuft trotzdem weiter."""
    uhr = GestellteUhr(datetime(2026, 12, 14, 4, 59, tzinfo=BERLIN))
    taegliche_laeuft = asyncio.Event()
    waehrenddessen: list[int] = []

    async def ewig(_: ServiceContext) -> None:
        taegliche_laeuft.set()
        await asyncio.Event().wait()

    async def abgleichen(_: ServiceContext) -> None:
        if taegliche_laeuft.is_set():
            waehrenddessen.append(1)

    plan = Zeitplaner(
        [
            ("einkauf", Aufgabe(name="holen", uhrzeit=time(5, 0), ausfuehren=ewig)),
            ("einkauf", Aufgabe(name="abgleich", alle=timedelta(minutes=5), ausfuehren=abgleichen)),
        ],
        _kontext(),
        zone=BERLIN,
        uhr=uhr,
        schlafen=uhr.schlafen,
    )
    laufend = asyncio.create_task(plan.laufen())
    for _ in range(200):
        await asyncio.sleep(0)
        if len(waehrenddessen) >= 2:
            break
    laufend.cancel()
    with pytest.raises(asyncio.CancelledError):
        await laufend

    assert len(waehrenddessen) >= 2


async def test_ohne_aufgaben_endet_der_zeitplaner_sofort() -> None:
    await Zeitplaner([], _kontext(), zone=BERLIN).laufen()


# --- im Service ---------------------------------------------------------------


def _app(**einstellungen: object) -> object:
    aufgabe = Aufgabe(name="holen", uhrzeit=time(5, 0), ausfuehren=_nichts)
    modul = Modul(
        id="einkauf",
        titel="Einkauf",
        router=APIRouter(),
        aufgaben=(aufgabe,),
        zugang=Zugang.OEFFENTLICH,
    )
    return create_service(
        ServiceSettings(service_name="x", **einstellungen),  # type: ignore[arg-type]
        module=register_aus([modul]),
    )


async def test_der_service_startet_den_zeitplaner_und_stoppt_ihn_beim_beenden() -> None:
    app = _app()

    async with app.router.lifespan_context(app):  # type: ignore[attr-defined]
        aufgabe = app.state.homepi.zeitplaner_aufgabe  # type: ignore[attr-defined]
        assert aufgabe is not None
        assert not aufgabe.done()

    assert aufgabe.cancelled()


async def test_der_zeitplaner_laesst_sich_abschalten() -> None:
    app = _app(zeitplaner=False)

    async with app.router.lifespan_context(app):  # type: ignore[attr-defined]
        assert app.state.homepi.zeitplaner_aufgabe is None  # type: ignore[attr-defined]


async def test_ohne_aufgaben_startet_kein_zeitplaner() -> None:
    app = create_service(ServiceSettings(service_name="x"))

    async with app.router.lifespan_context(app):
        assert app.state.homepi.zeitplaner_aufgabe is None


def test_die_zeitzone_kommt_aus_tz() -> None:
    assert ServiceSettings(tz="Europe/Berlin").zone == BERLIN


def test_eine_unbekannte_zeitzone_meldet_sich_mit_dem_namen_der_variable() -> None:
    with pytest.raises(ValueError, match="TZ"):
        _ = ServiceSettings(tz="Mond/Mare_Tranquillitatis").zone
