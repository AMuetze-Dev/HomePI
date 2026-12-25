"""Der Weckkanal: Eine Aenderung an einem Raum (Quizrunde, Spieltisch) weckt
alle offenen Streams - ohne Datenbank, ohne Netz."""

from __future__ import annotations

import asyncio
import uuid

from homepi_core.kanal import Weckkanal, ereignisse

RAUM = uuid.UUID("00000000-0000-0000-0000-0000000000aa")
ANDERER = uuid.UUID("00000000-0000-0000-0000-0000000000bb")


async def test_eine_meldung_weckt_den_wartenden() -> None:
    kanal = Weckkanal()
    wartet = asyncio.create_task(kanal.naechste(RAUM, kanal.version(RAUM), warte=5))
    await asyncio.sleep(0)
    kanal.melden(RAUM)
    assert await asyncio.wait_for(wartet, 1) == 1


async def test_ohne_meldung_endet_das_warten_unveraendert() -> None:
    assert await Weckkanal().naechste(RAUM, 0, warte=0.01) == 0


async def test_was_zwischen_zwei_wartezeiten_passiert_geht_nicht_verloren() -> None:
    kanal = Weckkanal()
    kanal.melden(RAUM)
    assert await kanal.naechste(RAUM, 0, warte=0.01) == 1


async def test_alle_wartenden_werden_geweckt() -> None:
    kanal = Weckkanal()
    wartende = [asyncio.create_task(kanal.naechste(RAUM, 0, warte=5)) for _ in range(20)]
    await asyncio.sleep(0)
    kanal.melden(RAUM)
    assert await asyncio.wait_for(asyncio.gather(*wartende), 1) == [1] * 20


async def test_ein_anderer_raum_weckt_niemanden() -> None:
    kanal = Weckkanal()
    wartet = asyncio.create_task(kanal.naechste(RAUM, 0, warte=0.05))
    await asyncio.sleep(0)
    kanal.melden(ANDERER)
    assert await wartet == 0


async def test_meldung_ueber_den_code() -> None:
    kanal = Weckkanal()
    kanal.merke("ABC234", RAUM)
    wartet = asyncio.create_task(kanal.naechste(RAUM, 0, warte=5))
    await asyncio.sleep(0)
    kanal.melden_code("abc234")
    assert await asyncio.wait_for(wartet, 1) == 1


async def test_vergessen_weckt_und_setzt_zurueck() -> None:
    kanal = Weckkanal()
    kanal.merke("ABC234", RAUM)
    kanal.melden(RAUM)
    kanal.vergessen(RAUM)
    assert kanal.version(RAUM) == 0
    kanal.melden_code("ABC234")  # vergessen: kein Fehler, kein Wecken
    assert kanal.version(RAUM) == 0


async def test_eigene_bedingung_weckt_auch_ohne_neue_version() -> None:
    # Unterklassen (die Reaktionen im Quiz) warten auf mehr als die Version.
    kanal = Weckkanal()
    signal = {"da": False}
    wartet = asyncio.create_task(kanal.warten(RAUM, lambda: signal["da"], warte=5))
    await asyncio.sleep(0)
    signal["da"] = True
    kanal.wecken(RAUM)
    await asyncio.wait_for(wartet, 1)


class _Anfrage:
    def __init__(self, nach: int) -> None:
        self.nach = nach

    async def is_disconnected(self) -> bool:
        self.nach -= 1
        return self.nach < 0


async def test_strom_schickt_sofort_den_stand_und_dann_jede_aenderung() -> None:
    kanal = Weckkanal()
    strom = ereignisse(_Anfrage(nach=2), kanal, RAUM, dauer=5, lebenszeichen=0.05)
    assert (await anext(strom)).endswith("event: stand\ndata: 0\n\n")
    kanal.melden(RAUM)
    assert await anext(strom) == "event: stand\ndata: 1\n\n"
    assert await anext(strom) == ": lebenszeichen\n\n"
    # Getrennt: der Strom endet.
    assert [t async for t in strom] == []
