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


# ------------------------------------------------------------------ Reaktionen

KLATSCHEN = "\U0001f44f"
LACHEN = "\U0001f602"
FEUER = "\U0001f525"


async def test_reaktion_weckt_ohne_neue_version() -> None:
    # Eine Reaktion ist kein neuer Stand - die Handys sollen nicht nachladen.
    kanal = Kanal()
    wartet = asyncio.create_task(kanal.naechste(RUNDE, 0, warte=5, reaktion=0))
    await asyncio.sleep(0)
    kanal.reagieren(RUNDE, KLATSCHEN)
    assert await asyncio.wait_for(wartet, 1) == 0
    assert kanal.reaktionsstand(RUNDE) == 1


async def test_ohne_reaktionswunsch_weckt_eine_reaktion_nicht() -> None:
    kanal = Kanal()
    kanal.reagieren(RUNDE, KLATSCHEN)
    # Wer keine Reaktionen will, wartet weiter bis zur Frist.
    assert await kanal.naechste(RUNDE, 0, warte=0.01) == 0


async def test_verpasste_reaktion_kommt_beim_naechsten_warten() -> None:
    kanal = Kanal()
    kanal.reagieren(RUNDE, FEUER)
    assert await asyncio.wait_for(kanal.naechste(RUNDE, 0, warte=5, reaktion=0), 1) == 0


def test_reaktionen_seit() -> None:
    kanal = Kanal()
    kanal.reagieren(RUNDE, KLATSCHEN)
    kanal.reagieren(RUNDE, LACHEN)
    kanal.reagieren(RUNDE, FEUER)
    assert kanal.reaktionen_seit(RUNDE, 1) == [LACHEN, FEUER]
    assert kanal.reaktionen_seit(RUNDE, 3) == []
    assert kanal.reaktionen_seit(ANDERE, 0) == []


def test_reaktionen_bleiben_nicht_ewig_im_speicher() -> None:
    kanal = Kanal()
    for _ in range(500):
        kanal.reagieren(RUNDE, KLATSCHEN)
    # Wer lange weg war, bekommt nicht hunderte auf einmal.
    assert len(kanal.reaktionen_seit(RUNDE, 0)) <= 5


def test_letzte_reaktion_je_spieler() -> None:
    kanal = Kanal()
    spieler = uuid.uuid4()
    assert kanal.letzte_reaktion(spieler) is None
    kanal.reaktion_merken(spieler, 12.5)
    assert kanal.letzte_reaktion(spieler) == 12.5


def test_vergessen_raeumt_reaktionen_auf() -> None:
    kanal = Kanal()
    kanal.reagieren(RUNDE, KLATSCHEN)
    kanal.vergessen(RUNDE)
    assert kanal.reaktionsstand(RUNDE) == 0
    assert kanal.reaktionen_seit(RUNDE, 0) == []


async def test_fremde_reaktion_verlaengert_das_warten_nicht() -> None:
    # Ein Handy will keine Reaktionen; geweckt wird es trotzdem und wartet
    # weiter - aber nur bis zur eigenen Frist.
    kanal = Kanal()
    uhr = asyncio.get_running_loop()
    beginn = uhr.time()
    wartet = asyncio.create_task(kanal.naechste(RUNDE, 0, warte=0.2))
    await asyncio.sleep(0.1)
    kanal.reagieren(RUNDE, KLATSCHEN)
    assert await asyncio.wait_for(wartet, 1) == 0
    assert uhr.time() - beginn < 0.35
