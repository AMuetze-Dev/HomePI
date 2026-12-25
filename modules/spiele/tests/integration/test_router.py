"""Ein Abend am Tisch gegen eine echte Datenbank: zwei Handys, ein Fernseher.

    HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
        uv run pytest -m 'not smoke'
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

import pytest
from httpx import AsyncClient

from homepi_spiele.regeln.schiffe import FLOTTE
from homepi_spiele.router import kanal

Geraete = Callable[[], AbstractAsyncContextManager[AsyncClient]]

pytestmark = pytest.mark.integration

AUFSTELLUNG = [
    {"art": "setzen", "schiff": i, "x": 0, "y": 2 * i, "waagrecht": True}
    for i in range(len(FLOTTE))
]


async def stand(c: AsyncClient, code: str) -> dict[str, Any]:
    antwort = await c.get(f"/spiele/tische/{code}")
    assert antwort.status_code == 200, antwort.text
    return antwort.json()  # type: ignore[no-any-return]


async def zug(c: AsyncClient, tisch: str, /, **daten: object) -> dict[str, Any]:
    antwort = await c.post(f"/spiele/tische/{tisch}/zug", json=daten)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()  # type: ignore[no-any-return]


async def test_der_katalog_nennt_die_spiele(geraet: Geraete) -> None:
    async with geraet() as c:
        spiele = (await c.get("/spiele/")).json()["spiele"]
    assert "schiffe" in [s["kennung"] for s in spiele]


async def test_ein_abend_schiffe_versenken(geraet: Geraete) -> None:
    async with geraet() as tafel, geraet() as aaron, geraet() as lisa:
        # Der Fernseher legt den Tisch an und zeigt den Code.
        angelegt = await tafel.post("/spiele/tische", json={})
        assert angelegt.status_code == 201
        code = angelegt.json()["code"]
        assert angelegt.json()["mein_sitz"] is None

        a = await aaron.post(f"/spiele/tische/{code.lower()}/beitreten", json={"name": "Aaron"})
        assert a.json()["mein_sitz"] == 1
        li = await lisa.post(f"/spiele/tische/{code}/beitreten", json={"name": " Lisa "})
        assert li.json()["mein_sitz"] == 2
        assert [s["name"] for s in (await stand(tafel, code))["sitze"]] == ["Aaron", "Lisa"]

        # Die Tafel sitzt nicht - sie waehlt nichts.
        assert (
            await tafel.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        ).status_code == 403
        gewaehlt = await lisa.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        assert gewaehlt.status_code == 200, gewaehlt.text
        assert gewaehlt.json()["partie"]["phase"] == "aufstellen"

        for handy in (aaron, lisa):
            for z in AUFSTELLUNG:
                await zug(handy, code, **z)
            await zug(handy, code, art="bereit")

        # Verdeckt bleibt verdeckt: Lisa sieht ihre Schiffe, nicht Aarons;
        # die Tafel sieht keine.
        bei_lisa = (await stand(lisa, code))["partie"]
        assert len(bei_lisa["felder"][1]["schiffe"]) == len(FLOTTE)
        assert bei_lisa["felder"][0]["schiffe"] == []
        auf_tafel = (await stand(tafel, code))["partie"]
        assert auf_tafel["felder"][0]["schiffe"] == auf_tafel["felder"][1]["schiffe"] == []

        beginner = (await stand(tafel, code))["am_zug"][0]
        schuetze, ziel = (aaron, lisa) if beginner == 1 else (lisa, aaron)
        # Der andere darf nicht schiessen.
        verboten = await ziel.post(
            f"/spiele/tische/{code}/zug", json={"art": "schuss", "x": 0, "y": 0}
        )
        assert verboten.status_code == 409
        assert verboten.json()["detail"] == "Du bist nicht dran."

        for i, (_, laenge) in enumerate(FLOTTE):
            for x in range(laenge):
                letzter = await zug(schuetze, code, art="schuss", x=x, y=2 * i)
        assert letzter["ergebnis"]["gewinner"] == beginner
        assert letzter["bilanz"]["partien"] == 1
        # Nach dem Ende liegt alles offen, auch auf der Tafel.
        assert len((await stand(tafel, code))["partie"]["felder"][0]["schiffe"]) == len(FLOTTE)

        # Revanche: Der andere faengt an.
        await aaron.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        z = (await stand(tafel, code))["partie"]
        assert z["phase"] == "aufstellen"
        assert (await stand(tafel, code))["partie_nummer"] == 2


async def test_ein_dritter_findet_keinen_platz(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b, geraet() as c:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        voll = await c.post(f"/spiele/tische/{code}/beitreten", json={"name": "Tom"})
        assert voll.status_code == 409
        # Und uebernehmen geht nicht, solange der Platz in Gebrauch ist.
        weg = await c.post(
            f"/spiele/tische/{code}/beitreten", json={"name": "Tom", "uebernehmen": 1}
        )
        assert weg.status_code == 409


async def test_wer_anlegt_und_einen_namen_nennt_sitzt_gleich(geraet: Geraete) -> None:
    async with geraet() as a:
        angelegt = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()
        assert angelegt["mein_sitz"] == 1
        # Nochmal beitreten aendert nichts.
        nochmal = await a.post(f"/spiele/tische/{angelegt['code']}/beitreten", json={"name": "X"})
        assert nochmal.json()["mein_sitz"] == 1


async def test_spielen_erst_zu_zweit(geraet: Geraete) -> None:
    async with geraet() as a:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        antwort = await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        assert antwort.status_code == 409


async def test_aufgeben_und_verlassen(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        assert (await a.post(f"/spiele/tische/{code}/aufgeben")).status_code == 409
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        aufgegeben = (await b.post(f"/spiele/tische/{code}/aufgeben")).json()
        assert aufgegeben["ergebnis"]["gewinner"] == 1
        # Wer geht, macht den Platz frei.
        weg = (await b.post(f"/spiele/tische/{code}/verlassen")).json()
        assert weg["sitze"][1]["name"] is None
        assert (await stand(b, code))["mein_sitz"] is None


async def test_verlassen_waehrend_der_partie_ist_aufgeben(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        await a.post(f"/spiele/tische/{code}/verlassen")
        assert (await stand(b, code))["ergebnis"]["gewinner"] == 2


async def test_unbekannter_tisch_und_falscher_zug(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        assert (await a.get("/spiele/tische/ZZZZZ")).status_code == 404
        assert (await a.get("/spiele/tische/quatsch!")).status_code == 404
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        ohne = await a.post(f"/spiele/tische/{code}/zug", json={"art": "zufall"})
        assert ohne.status_code == 409
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        falsch = await a.post(f"/spiele/tische/{code}/zug", json={"art": "mogeln"})
        assert falsch.status_code == 409
        unbekannt = await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "mikado"})
        assert unbekannt.status_code in (404, 409)


async def test_ein_zug_weckt_die_tafel(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        angelegt = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()
        code = angelegt["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        tisch_id = next(r for c, r in kanal._codes.items() if c == code)
        vorher = kanal.version(tisch_id)
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        await asyncio.wait_for(kanal.naechste(tisch_id, vorher, warte=1), 2)
        assert kanal.version(tisch_id) > vorher


async def test_vier_gewinnt_bis_zum_sieg(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "vier"})).json()
        assert partie["partie"]["spiel"] == "vier"
        erster, zweiter = (a, b) if partie["am_zug"] == [1] else (b, a)
        for spalte in (0, 1, 0, 1, 0, 1):
            await zug(erster if spalte == 0 else zweiter, code, art="einwurf", spalte=spalte)
        ende = await zug(erster, code, art="einwurf", spalte=0)
        assert ende["ergebnis"]["grund"] == "Vier in einer Reihe"
        assert len(ende["partie"]["gewinnreihe"]) == 4


async def test_die_tafel_vom_eigenen_handy_zeigt_keine_eigenen_schiffe(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schiffe"})
        await zug(a, code, art="zufall")
        assert len((await stand(a, code))["partie"]["felder"][0]["schiffe"]) == len(FLOTTE)
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["mein_sitz"] is None
        assert tafel["partie"]["felder"][0]["schiffe"] == []


async def test_schach_narrenmatt_und_die_zuege_nur_fuer_den_der_dran_ist(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "schach"})).json()
        weiss, schwarz = (a, b) if partie["partie"]["weiss"] == 1 else (b, a)
        assert sorted((await stand(weiss, code))["partie"]["zuege"]["e2"]) == ["e3", "e4"]
        assert (await stand(schwarz, code))["partie"]["zuege"] == {}
        assert (await weiss.get(f"/spiele/tische/{code}", params={"tafel": True})).json()["partie"][
            "zuege"
        ] == {}
        for spieler, von, nach in (
            (weiss, "f2", "f3"),
            (schwarz, "e7", "e5"),
            (weiss, "g2", "g4"),
        ):
            await zug(spieler, code, art="zug", von=von, nach=nach)
        ende = await zug(schwarz, code, art="zug", von="d8", nach="h4")
        assert ende["ergebnis"]["grund"] == "Schachmatt"
        assert ende["partie"]["notation"][-1] == "Dd8-h4#"


async def test_halma_ziele_nur_fuer_den_der_dran_ist_und_der_weg_auf_der_tafel(
    geraet: Geraete,
) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "halma"})).json()
        erster, zweiter = (a, b) if partie["partie"]["dran"] == partie["mein_sitz"] else (b, a)
        sicht = (await stand(erster, code))["partie"]
        assert sicht["zuege"]
        assert (await stand(zweiter, code))["partie"]["zuege"] == []
        bewegung = sicht["zuege"][0]
        nach = await zug(erster, code, art="zug", von=bewegung["von"], nach=bewegung["nach"][0])
        assert nach["partie"]["letzter"][0] == bewegung["von"]
        tafel = (await zweiter.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["letzter"] == nach["partie"]["letzter"]
        assert tafel["partie"]["zuege"] == []
        abgelehnt = await erster.post(
            f"/spiele/tische/{code}/zug", json={"art": "zug", "von": 0, "nach": 1}
        )
        assert abgelehnt.status_code == 409


async def test_muehle_setzen_muehle_schliessen_stein_nehmen(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "muehle"})).json()
        erster, zweiter = (a, b) if partie["partie"]["dran"] == partie["mein_sitz"] else (b, a)
        assert (await stand(erster, code))["partie"]["aktion"] == "setzen"
        assert (await stand(zweiter, code))["partie"]["aktion"] is None
        # a7, d7, g7 sind die Punkte 0, 1, 2; der andere setzt unten.
        for spieler, punkt in ((erster, 0), (zweiter, 6), (erster, 1), (zweiter, 4)):
            await zug(spieler, code, art="setzen", nach=punkt)
        muehle = await zug(erster, code, art="setzen", nach=2)
        assert muehle["partie"]["muss_schlagen"] is True
        assert muehle["partie"]["aktion"] == "schlagen"
        assert sorted(muehle["partie"]["ziele"]) == [4, 6]
        tafel = (await zweiter.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["muehle"] == [0, 1, 2]
        assert tafel["partie"]["ziele"] == []
        abgelehnt = await zweiter.post(
            f"/spiele/tische/{code}/zug", json={"art": "setzen", "nach": 9}
        )
        assert abgelehnt.status_code == 409
        nach = await zug(erster, code, art="schlagen", feld=6)
        assert nach["partie"]["steine"][6] == 0
        assert nach["partie"]["dran"] != nach["mein_sitz"]


ERSTE_ZUEGE: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "dame": lambda s: {"art": "zug", "weg": s["zuege"][0]},
    "reversi": lambda s: {"art": "setzen", "feld": s["ziele"][0]},
    "fuenf": lambda s: {"art": "setzen", "feld": 112},
    "kaese": lambda s: {"art": "strich", "richtung": "h", "x": 0, "y": 0},
    "kalaha": lambda s: {"art": "mulde", "mulde": 0},
    "hex": lambda s: {"art": "setzen", "feld": 40},
    "go": lambda s: {"art": "setzen", "feld": 40},
}


@pytest.mark.parametrize("spiel", sorted(ERSTE_ZUEGE))
async def test_die_brettspiele_im_wechsel(geraet: Geraete, spiel: str) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": spiel})).json()
        assert partie["partie"]["spiel"] == spiel
        erster, zweiter = (a, b) if partie["partie"]["dran"] == partie["mein_sitz"] else (b, a)
        sicht = (await stand(erster, code))["partie"]
        nach = await zug(erster, code, **ERSTE_ZUEGE[spiel](sicht))
        assert nach["partie"]["dran"] != nach["mein_sitz"]
        abgelehnt = await erster.post(f"/spiele/tische/{code}/zug", json=ERSTE_ZUEGE[spiel](sicht))
        assert abgelehnt.status_code == 409
        assert (await stand(zweiter, code))["am_zug"] == [3 - nach["mein_sitz"]]


async def test_codeknacker_der_code_bleibt_verdeckt_bis_zum_ende(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "code"})).json()
        assert partie["am_zug"] == [1, 2]
        await zug(a, code, art="verstecken", code=[0, 1, 2, 3])
        nach = await zug(b, code, art="verstecken", code=[5, 5, 4, 4])
        assert nach["partie"]["eigener_code"] == [5, 5, 4, 4]
        assert nach["partie"]["codes"][0] is None
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["codes"] == [None, None]
        geraten = await zug(a, code, art="raten", code=[5, 5, 4, 4])
        assert geraten["partie"]["versuche"][0][0]["schwarz"] == 4
        await zug(b, code, art="raten", code=[0, 0, 0, 0])
        ende = await stand(b, code)
        assert ende["ergebnis"]["gewinner"] == 1
        assert ende["partie"]["codes"] == [[0, 1, 2, 3], [5, 5, 4, 4]]


async def test_nebelschlacht_fremde_figuren_sind_verdeckt(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "nebel"})
        sicht = (await stand(a, code))["partie"]
        sitz = (await stand(a, code))["mein_sitz"]
        assert all(f["staerke"] is not None for f in sicht["figuren"] if f["sitz"] == sitz)
        assert all(f["staerke"] is None for f in sicht["figuren"] if f["sitz"] != sitz)
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert all(f["staerke"] is None for f in tafel["partie"]["figuren"])
        await zug(a, code, art="bereit")
        nach = await zug(b, code, art="bereit")
        assert nach["partie"]["phase"] == "gefecht"


async def test_backgammon_der_server_wuerfelt(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "backgammon"})).json()
        erster = a if partie["partie"]["dran"] == partie["mein_sitz"] else b
        sicht = (await stand(erster, code))["partie"]
        assert len(sicht["wurf"]) == 2
        schritt = sicht["zuege"][0]
        nach = await zug(erster, code, art="zug", von=schritt["von"], nach=schritt["nach"][0])
        assert nach["partie"]["letzte"] == [[schritt["von"], schritt["nach"][0]]]


async def test_sudoku_gemeinsam_und_aufgeloest_ohne_bilanz(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
        await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
        katalog = (await a.get("/spiele/")).json()["spiele"]
        assert next(s for s in katalog if s["kennung"] == "sudoku")["gemeinsam"] is True
        partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": "sudoku"})).json()
        assert partie["gemeinsam"] is True
        assert partie["am_zug"] == [1, 2]
        feld = partie["partie"]["vorgabe"].index(0)
        await zug(b, code, art="eintragen", feld=feld, zahl=4)
        sicht = (await stand(a, code))["partie"]
        assert sicht["eintraege"][feld] == 4
        assert sicht["loesung"] is None
        aufgeloest = (await a.post(f"/spiele/tische/{code}/aufgeben")).json()
        assert aufgeloest["ergebnis"] == {
            "gewinner": None,
            "grund": "Aufgelöst",
            "gemeinsam": True,
            "geschafft": False,
        }
        assert aufgeloest["partie"]["loesung"] is not None
        assert aufgeloest["bilanz"]["partien"] == 0


async def tisch_mit(a: AsyncClient, b: AsyncClient, spiel: str) -> tuple[str, dict[str, Any]]:
    code = (await a.post("/spiele/tische", json={"name": "Aaron"})).json()["code"]
    await b.post(f"/spiele/tische/{code}/beitreten", json={"name": "Lisa"})
    partie = (await a.post(f"/spiele/tische/{code}/spiel", json={"spiel": spiel})).json()
    return code, partie


async def test_jedes_spiel_bringt_seine_anleitung_mit(geraet: Geraete) -> None:
    async with geraet() as c:
        spiele = (await c.get("/spiele/")).json()["spiele"]
    assert len(spiele) >= 26
    assert all(s["ziel"] and len(s["ablauf"]) >= 2 for s in spiele)


async def test_mau_mau_die_hand_sieht_nur_ihr_besitzer(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code, partie = await tisch_mit(a, b, "maumau")
        assert len(partie["partie"]["hand"]) == 5
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["hand"] is None
        assert tafel["partie"]["karten"] == [5, 5]


async def test_wortduell_das_wort_bleibt_versteckt(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code, _ = await tisch_mit(a, b, "wortduell")
        await zug(a, code, art="verstecken", wort="tisch")
        nach = await zug(b, code, art="verstecken", wort="Stuhl")
        assert nach["partie"]["woerter"] == [None, "STUHL"] or nach["partie"]["woerter"] == [
            "STUHL",
            None,
        ]
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["woerter"] == [None, None]
        geraten = await zug(a, code, art="raten", wort="stuhl")
        assert (
            geraten["partie"]["versuche"][geraten["mein_sitz"] - 1][0]["wertung"] == ["richtig"] * 5
        )


async def test_entschaerfen_die_uhr_geht_nach_dem_server(geraet: Geraete) -> None:
    async with geraet() as a, geraet() as b:
        code, partie = await tisch_mit(a, b, "entschaerfen")
        assert partie["gemeinsam"] is True
        mein = partie["partie"]
        am_geraet, am_buch = (a, b) if mein["rolle"] == "geraet" else (b, a)
        buch = (await stand(am_buch, code))["partie"]
        assert buch["seriennummer"] is None and buch["handbuch"] is not None
        tafel = (await a.get(f"/spiele/tische/{code}", params={"tafel": True})).json()
        assert tafel["partie"]["seriennummer"] is None and tafel["partie"]["handbuch"] is None
        gestartet = await zug(am_buch, code, art="start", jetzt="2000-01-01T00:00:00Z")
        assert gestartet["partie"]["frist"] > "2026"
        sicht = (await stand(am_geraet, code))["partie"]
        wort = next(i for i, m in enumerate(sicht["module"]) if m["art"] == "wort")
        # Was der Browser als Zeit mitschickt, zählt nicht: kein Knall nach "2099".
        nach = await zug(
            am_geraet, code, art="einstellen", modul=wort, zahl=0, jetzt="2099-01-01T00:00:00Z"
        )
        assert nach["partie"]["ende"] is None
        zu_frueh = await am_buch.post(f"/spiele/tische/{code}/zug", json={"art": "zeit"})
        assert zu_frueh.status_code == 409
