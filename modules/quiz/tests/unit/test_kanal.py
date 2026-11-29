"""Der Kanal, ueber den eine Aenderung an einer Runde alle offenen Streams
weckt - ohne Datenbank, ohne Netz."""

from __future__ import annotations

import asyncio
import uuid

from homepi_quiz.kanal import Kanal

RUNDE = uuid.UUID("00000000-0000-0000-0000-0000000000aa")
ANDERE = uuid.UUID("00000000-0000-0000-0000-0000000000bb")


async def test_eine_meldung_weckt_den_wartenden() -> None:
    kanal = Kanal()
    wartet = asyncio.create_task(kanal.naechste(RUNDE, kanal.version(RUNDE), warte=5))
    await asyncio.sleep(0)
    kanal.melden(RUNDE)
    assert await asyncio.wait_for(wartet, 1) == 1


async def test_ohne_meldung_endet_das_warten_unveraendert() -> None:
    kanal = Kanal()
    assert await kanal.naechste(RUNDE, 0, warte=0.01) == 0


async def test_was_zwischen_zwei_wartezeiten_passiert_geht_nicht_verloren() -> None:
    # Der Stream hat Version 0 geschickt und noch nicht wieder gewartet -
    # genau dann kommt eine Aenderung. Sie muss beim naechsten Warten da sein.
    kanal = Kanal()
    kanal.melden(RUNDE)
    assert await kanal.naechste(RUNDE, 0, warte=0.01) == 1


async def test_alle_wartenden_werden_geweckt() -> None:
    kanal = Kanal()
    wartende = [asyncio.create_task(kanal.naechste(RUNDE, 0, warte=5)) for _ in range(20)]
    await asyncio.sleep(0)
    kanal.melden(RUNDE)
    assert await asyncio.wait_for(asyncio.gather(*wartende), 1) == [1] * 20


async def test_eine_andere_runde_weckt_niemanden() -> None:
    kanal = Kanal()
    wartet = asyncio.create_task(kanal.naechste(RUNDE, 0, warte=0.05))
    await asyncio.sleep(0)
    kanal.melden(ANDERE)
    assert await wartet == 0


async def test_meldung_ueber_den_rundencode() -> None:
    kanal = Kanal()
    kanal.merke("ABC234", RUNDE)
    wartet = asyncio.create_task(kanal.naechste(RUNDE, 0, warte=5))
    await asyncio.sleep(0)
    kanal.melden_code("abc234")
    assert await asyncio.wait_for(wartet, 1) == 1


def test_unbekannter_code_ist_kein_fehler() -> None:
    Kanal().melden_code("ZZZ999")


def test_vergessen_raeumt_eine_geloeschte_runde_ab() -> None:
    kanal = Kanal()
    kanal.merke("ABC234", RUNDE)
    kanal.melden(RUNDE)
    kanal.vergessen(RUNDE)
    assert kanal.version(RUNDE) == 0
    kanal.melden_code("ABC234")
    assert kanal.version(RUNDE) == 0
