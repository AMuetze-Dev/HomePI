"""Joker in einer echten Runde: waehlen, einsetzen, wirken lassen."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]

AUSWAHL = {
    "text": "Welche Farbe?",
    "punkte": 2,
    "daten": {
        "typ": "auswahl",
        "optionen": [
            {"text": "Rot", "richtig": True},
            {"text": "Blau"},
            {"text": "Grün"},
            {"text": "Gelb"},
        ],
    },
}
BUZZER = {"text": "Wer?", "punkte": 3, "daten": {"typ": "buzzer", "loesung": "Ich"}}


@dataclass
class Abend:
    client: AsyncClient
    rid: str
    code: str
    fragen: list[str]
    spieler: dict[str, AsyncClient]

    async def joker_waehlen(self, *kennungen: str) -> dict[str, Any]:
        antwort = await self.client.put(
            f"/quiz/leitung/{self.rid}/joker", json={"joker": list(kennungen)}
        )
        assert antwort.status_code == 200, antwort.text
        return dict(antwort.json())

    async def frage(self, index: int, timer: bool = False) -> None:
        await self.client.post(
            f"/quiz/leitung/{self.rid}/frage", json={"frage_id": self.fragen[index]}
        )
        zeit = {"timer": True, "sekunden": 30} if timer else {"timer": False}
        await self.client.post(f"/quiz/leitung/{self.rid}/zeigen", json=zeit)

    async def joker(self, wer: str, kennung: str, **mehr: Any) -> Any:
        return await self.spieler[wer].post(
            f"/quiz/runden/{self.code}/joker", json={"joker": kennung, **mehr}
        )

    async def antwort(self, wer: str, **wert: Any) -> Any:
        return await self.spieler[wer].put(f"/quiz/runden/{self.code}/antwort", json=wert)

    async def stand(self, wer: str) -> dict[str, Any]:
        return dict((await self.spieler[wer].get(f"/quiz/runden/{self.code}")).json())

    async def punkte(self) -> dict[str, int]:
        stand = (await self.client.get(f"/quiz/leitung/{self.rid}")).json()
        return {s["name"]: s["punkte"] for s in stand["spieler"]}


@asynccontextmanager
async def _abend(
    client: AsyncClient, spieler: Spielerfabrik, *namen: str, fragen: tuple[Any, ...] = (AUSWAHL,)
) -> AsyncIterator[Abend]:
    katalog_id = (await client.post("/quiz/kataloge", json={"titel": "Joker"})).json()["id"]
    for frage in fragen:
        await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=frage)
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    ids = [f["id"] for f in (await client.get(f"/quiz/leitung/{runde['id']}")).json()["fragen"]]
    async with AsyncExitStack() as stapel:
        geraete = {}
        for name in namen:
            geraet = await stapel.enter_async_context(spieler())
            await geraet.post(f"/quiz/runden/{runde['code']}/beitreten", json={"name": name})
            geraete[name] = geraet
        yield Abend(client, runde["id"], runde["code"], ids, geraete)


async def test_katalog_ist_oeffentlich(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with spieler() as gast:
        katalog = (await gast.get("/quiz/joker")).json()
    assert len(katalog) == 24
    assert katalog[0] == {
        "kennung": "fuenfzig",
        "name": "50:50",
        "beschreibung": "Zwei falsche Antworten verschwinden.",
        "gruppe": "Wissen",
        "ziel": False,
        "einsatz": False,
    }


async def test_leitung_waehlt_und_handy_sieht_was_noch_da_ist(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Anna", "Ben") as abend:
        steuerung = await abend.joker_waehlen("spion", "fuenfzig")
        assert steuerung["joker"] == ["fuenfzig", "spion"]
        unbekannt = await client.put(f"/quiz/leitung/{abend.rid}/joker", json={"joker": ["x"]})
        assert unbekannt.status_code == 409

        await abend.frage(0)
        stand = await abend.stand("Anna")
        assert stand["joker"] == ["fuenfzig", "spion"]
        assert stand["ich"]["joker"]["verfuegbar"] == ["fuenfzig", "spion"]
        assert stand["ich"]["joker"]["passend"] == ["fuenfzig", "spion"]

        # 50:50 nimmt zwei falsche - und nur Anna sieht welche.
        await abend.antwort("Ben", auswahl=[1])
        nach = (await abend.joker("Anna", "fuenfzig")).json()
        weg = nach["ich"]["joker"]["hilfe"]["weg"]
        assert len(weg) == 2 and 0 not in weg
        assert nach["ich"]["joker"]["verfuegbar"] == ["spion"]
        assert nach["joker_einsaetze"] == [
            {"name": "Anna", "joker": "fuenfzig", "ziel": None, "geblockt": False}
        ]
        assert (await abend.stand("Ben"))["ich"]["joker"]["hilfe"]["weg"] == []
        assert (await abend.joker("Anna", "fuenfzig")).status_code == 409

        # Der Spion zeigt, was die anderen bisher gewaehlt haben.
        spion = (await abend.joker("Anna", "spion")).json()["ich"]["joker"]["hilfe"]["spion"]
        assert spion == [0, 1, 0, 0]

        leitung = (await client.get(f"/quiz/leitung/{abend.rid}")).json()
        assert [e["joker"] for e in leitung["joker_einsaetze"]] == ["fuenfzig", "spion"]


async def test_punkte_joker_wirken_beim_aufloesen(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Anna", "Ben", "Cem", "Dana", "Eva") as abend:
        await abend.joker_waehlen("doppelt", "alles_oder_nichts", "netz", "wette", "freilos")
        await abend.frage(0)
        assert (await abend.joker("Anna", "doppelt")).status_code == 200
        assert (await abend.joker("Ben", "alles_oder_nichts")).status_code == 200
        assert (await abend.joker("Cem", "netz")).status_code == 200
        assert (await abend.joker("Dana", "wette", einsatz=6)).status_code == 409
        assert (await abend.joker("Dana", "wette", einsatz=3)).status_code == 200
        assert (await abend.joker("Eva", "freilos")).status_code == 200
        await abend.antwort("Anna", auswahl=[0])
        await abend.antwort("Ben", auswahl=[1])
        await abend.antwort("Cem", auswahl=[1])
        await abend.antwort("Dana", auswahl=[0])
        freilos = await abend.antwort("Eva", auswahl=[0])
        assert freilos.status_code == 409
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        assert await abend.punkte() == {"Anna": 4, "Ben": -2, "Cem": 1, "Dana": 5, "Eva": 1}

        # Ein zweites Aufloesen gibt es nicht - die Wette zaehlt einmal.
        assert (await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")).status_code == 409
        assert (await abend.punkte())["Dana"] == 5


async def test_gegeneinander_mit_schild(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler, "Anna", "Ben", "Cem") as abend:
        await abend.joker_waehlen("klau", "schild", "duell")
        await abend.frage(0)
        assert (await abend.joker("Anna", "klau")).status_code == 409  # ohne Ziel
        assert (await abend.joker("Anna", "klau", ziel="Anna")).status_code == 409
        assert (await abend.joker("Anna", "klau", ziel="Niemand")).status_code == 404

        assert (await abend.joker("Ben", "schild")).status_code == 200
        assert (await abend.stand("Ben"))["ich"]["joker"]["schild"] is True
        geblockt = (await abend.joker("Anna", "klau", ziel="Ben")).json()
        assert geblockt["joker_einsaetze"][-1] == {
            "name": "Anna",
            "joker": "klau",
            "ziel": "Ben",
            "geblockt": True,
        }
        assert (await abend.stand("Ben"))["ich"]["joker"]["schild"] is False
        assert await abend.punkte() == {"Anna": 0, "Ben": 0, "Cem": 0}

        await abend.joker("Cem", "klau", ziel="Ben")
        assert await abend.punkte() == {"Anna": 0, "Ben": -1, "Cem": 1}

        await abend.joker("Anna", "duell", ziel="Cem")
        await abend.antwort("Anna", auswahl=[0])
        await abend.antwort("Cem", auswahl=[2])
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        assert await abend.punkte() == {"Anna": 4, "Ben": -1, "Cem": -1}


async def test_joker_gehoeren_dem_team(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler) as abend:
        team = (await client.post(f"/quiz/leitung/{abend.rid}/teams", json={"name": "Rot"})).json()[
            "teams"
        ][0]["id"]
        async with AsyncExitStack() as stapel:
            for name in ("Anna", "Ben"):
                geraet = await stapel.enter_async_context(spieler())
                await geraet.post(
                    f"/quiz/runden/{abend.code}/beitreten", json={"name": name, "team_id": team}
                )
                abend.spieler[name] = geraet
            await abend.joker_waehlen("doppelt")
            await abend.frage(0)
            assert (await abend.joker("Anna", "doppelt")).status_code == 200
            zweiter = await abend.joker("Ben", "doppelt")
            assert zweiter.status_code == 409
            assert "schon eingesetzt" in zweiter.json()["detail"]
            assert (await abend.stand("Ben"))["ich"]["joker"]["verfuegbar"] == []


async def test_zeit_und_abschreiben(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler, "Anna", "Ben", fragen=(AUSWAHL, AUSWAHL)) as abend:
        await abend.joker_waehlen("mehrzeit", "zeitdruck", "abschreiben", "nachspielzeit")
        await abend.frage(0, timer=True)
        frist = (await abend.stand("Anna"))["frist"]
        mehr = (await abend.joker("Anna", "mehrzeit")).json()["ich"]["joker"]["frist"]
        assert mehr > frist
        await abend.joker("Anna", "zeitdruck", ziel="Ben")
        assert (await abend.stand("Ben"))["ich"]["joker"]["frist"] < frist

        # Ben fuehrt nach der ersten Frage - Anna schreibt bei der zweiten ab.
        await abend.antwort("Ben", auswahl=[0])
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        await abend.frage(1)
        await abend.antwort("Ben", auswahl=[0])
        assert (await abend.joker("Ben", "abschreiben")).status_code == 409
        assert (await abend.joker("Anna", "abschreiben")).status_code == 200

        # Nach dem Sperren noch antworten - mit Nachspielzeit.
        await client.post(f"/quiz/leitung/{abend.rid}/sperren")
        assert (await abend.antwort("Anna", auswahl=[1])).status_code == 409
        assert (await abend.joker("Anna", "nachspielzeit")).status_code == 200
        assert (await abend.antwort("Anna", auswahl=[1])).status_code == 200

        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        # Abgeschrieben zaehlt Bens Antwort - nicht Annas eigene.
        assert await abend.punkte() == {"Anna": 2, "Ben": 4}


async def test_zweite_chance_und_gluecksrad(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler, "Anna", "Ben", fragen=(BUZZER, AUSWAHL)) as abend:
        await abend.joker_waehlen("zweite_chance", "gluecksrad", "doppelt")
        await abend.frage(0)
        await client.post(f"/quiz/leitung/{abend.rid}/buzzer/freigeben", json={"timer": False})
        await abend.spieler["Ben"].post(f"/quiz/runden/{abend.code}/buzzer")
        assert (await abend.joker("Ben", "zweite_chance")).status_code == 409
        await client.post(f"/quiz/leitung/{abend.rid}/buzzer", json={"richtig": False})
        assert (await abend.joker("Ben", "zweite_chance")).status_code == 200
        nochmal = await abend.spieler["Ben"].post(f"/quiz/runden/{abend.code}/buzzer")
        assert nochmal.status_code == 200

        # Das Gluecksrad zieht bei einer Auswahlfrage, was passt: hier Doppelt.
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        await abend.frage(1)
        rad = (await abend.joker("Anna", "gluecksrad")).json()
        assert [e["joker"] for e in rad["joker_einsaetze"]] == ["gluecksrad", "doppelt"]
        assert rad["ich"]["joker"]["verfuegbar"] == ["doppelt", "zweite_chance"]
        await abend.antwort("Anna", auswahl=[0])
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        # 4 fuer die Frage und 1, weil Ben falsch gebuzzert hat - den behaelt sie
        # auch, wenn er danach seine zweite Chance nimmt.
        assert (await abend.punkte())["Anna"] == 5


async def test_wissens_joker_je_fragetyp(client: AsyncClient, spieler: Spielerfabrik) -> None:
    fragen = (
        {"text": "Stadt?", "daten": {"typ": "freitext", "loesungen": ["Paris"]}},
        {
            "text": "Wie hoch?",
            "daten": {"typ": "schaetzung", "minimum": 0, "maximum": 100, "loesung": 40},
        },
        {"text": "Wie viel?", "daten": {"typ": "zahl", "loesung": 50}},
        {"text": "Ordne!", "daten": {"typ": "sortieren", "elemente": ["a", "b", "c"]}},
        {
            "text": "Paare!",
            "daten": {
                "typ": "zuordnen",
                "paare": [{"links": "X", "rechts": "1"}, {"links": "Y", "rechts": "2"}],
            },
        },
    )
    async with _abend(client, spieler, "Anna", fragen=fragen) as abend:
        await abend.joker_waehlen(
            "buchstabe", "eingrenzen", "richtung", "sortierhilfe", "zuordnenhilfe"
        )
        erwartet = [
            ("buchstabe", lambda h: h["buchstabe"] == "P" and h["laenge"] == 5),
            ("eingrenzen", lambda h: h["bereich"][0] <= 40 <= h["bereich"][1]),
            ("richtung", lambda h: h["richtung"].startswith(("größer", "kleiner"))),
            ("sortierhilfe", lambda h: h["fest"]["text"] == "a"),
            ("zuordnenhilfe", lambda h: h["paar"]["links"] in ("0", "1")),
        ]
        for index, (kennung, passt) in enumerate(erwartet):
            await abend.frage(index)
            antwort = await abend.joker("Anna", kennung)
            assert antwort.status_code == 200, antwort.text
            assert passt(antwort.json()["ich"]["joker"]["hilfe"]), kennung


async def test_zu_verdienen_heisst_geschenkt(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler, "Anna", "Ben") as abend:
        gewaehlt = await client.put(
            f"/quiz/leitung/{abend.rid}/joker",
            json={"joker": ["spion"], "verdienen": ["doppelt"]},
        )
        assert gewaehlt.status_code == 200, gewaehlt.text
        steuerung = gewaehlt.json()
        assert steuerung["joker"] == ["spion"]
        assert steuerung["joker_verdienen"] == ["doppelt"]
        anna = next(s["id"] for s in steuerung["spieler"] if s["name"] == "Anna")

        await abend.frage(0)
        stand = await abend.stand("Anna")
        assert stand["joker"] == ["spion", "doppelt"]
        assert stand["ich"]["joker"]["verfuegbar"] == ["spion"]
        nicht = await abend.joker("Anna", "doppelt")
        assert nicht.status_code == 409
        assert "verdienen" in nicht.json()["detail"]

        schenken = f"/quiz/leitung/{abend.rid}/joker/gaben"
        geschenkt = await client.post(schenken, json={"joker": "doppelt", "spieler_id": anna})
        assert geschenkt.status_code == 200, geschenkt.text
        assert [(g["joker"], g["an"]) for g in geschenkt.json()["joker_gaben"]] == [
            ("doppelt", "Anna")
        ]
        mein = (await abend.stand("Anna"))["ich"]["joker"]
        assert mein["verfuegbar"] == ["spion", "doppelt"]
        assert mein["anzahl"] == {"spion": 1, "doppelt": 1}
        assert (await abend.stand("Ben"))["ich"]["joker"]["verfuegbar"] == ["spion"]
        assert (await abend.joker("Anna", "doppelt")).status_code == 200
        assert (await abend.stand("Anna"))["ich"]["joker"]["verfuegbar"] == ["spion"]

        # Auch ein Start-Joker laesst sich ein zweites Mal verdienen.
        await client.post(schenken, json={"joker": "spion", "spieler_id": anna})
        assert (await abend.stand("Anna"))["ich"]["joker"]["anzahl"] == {"spion": 2}

        # Verschenkt ist nicht endgueltig: die Leitung nimmt es zurueck.
        letzte = (await client.get(f"/quiz/leitung/{abend.rid}")).json()["joker_gaben"][-1]
        zurueck = await client.delete(f"{schenken}/{letzte['id']}")
        assert zurueck.status_code == 200
        assert (await abend.stand("Anna"))["ich"]["joker"]["anzahl"] == {"spion": 1}

        fremd = await client.post(schenken, json={"joker": "klau", "spieler_id": anna})
        assert fremd.status_code == 409
        niemand = await client.post(
            schenken,
            json={"joker": "spion", "spieler_id": "00000000-0000-0000-0000-000000000000"},
        )
        assert niemand.status_code == 404
        async with spieler() as gast:
            assert (
                await gast.post(schenken, json={"joker": "spion", "spieler_id": anna})
            ).status_code == 401


async def test_ein_joker_nicht_beides(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler, "Anna") as abend:
        antwort = await client.put(
            f"/quiz/leitung/{abend.rid}/joker", json={"joker": ["spion"], "verdienen": ["spion"]}
        )
        assert antwort.status_code == 409


# ------------------------------------------------- Richtig oder falsch von Hand

FREITEXT = {
    "text": "Hauptstadt von Peru?",
    "punkte": 2,
    "daten": {"typ": "freitext", "loesungen": ["Lima"]},
}


async def _werten(abend: Abend, wer: str, **wertung: Any) -> Any:
    stand = (await abend.client.get(f"/quiz/leitung/{abend.rid}")).json()
    antwort = next(a for a in stand["antworten"] if a["spieler"] == wer)
    return await abend.client.put(
        f"/quiz/leitung/{abend.rid}/antworten/{antwort['id']}", json=wertung
    )


async def test_falsch_gewertete_eingabe_wird_von_hand_richtig(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Anna", "Ben", fragen=(FREITEXT,)) as abend:
        await abend.frage(0)
        await abend.antwort("Anna", text="Lama")
        await abend.antwort("Ben", text="Alpaka")
        zu_frueh = await _werten(abend, "Anna", richtig=True)
        assert zu_frueh.status_code == 409, "vor dem Aufloesen wuerde es ueberschrieben"
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        assert await abend.punkte() == {"Anna": 0, "Ben": 0}

        # Mehrere duerfen richtig liegen, und der Punktestand steht sofort.
        stand = (await _werten(abend, "Anna", richtig=True)).json()
        assert {s["name"]: s["punkte"] for s in stand["spieler"]} == {"Anna": 2, "Ben": 0}
        await _werten(abend, "Ben", richtig=True)
        assert (await abend.stand("Ben"))["ich"]["punkte"] == 2
        assert (await abend.stand("Ben"))["ich"]["antwort"]["richtig"] is True

        await _werten(abend, "Ben", richtig=False)
        assert await abend.punkte() == {"Anna": 2, "Ben": 0}

        # Das Beenden wertet nicht noch einmal darueber.
        await client.post(f"/quiz/leitung/{abend.rid}/beenden")
        assert await abend.punkte() == {"Anna": 2, "Ben": 0}


async def test_werten_verlangt_genau_eine_angabe(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Anna", fragen=(FREITEXT,)) as abend:
        await abend.frage(0)
        await abend.antwort("Anna", text="Lama")
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        assert (await _werten(abend, "Anna")).status_code == 422
        assert (await _werten(abend, "Anna", punkte=1, richtig=True)).status_code == 422


async def test_werten_von_hand_nimmt_joker_wette_und_duell_mit(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Anna", "Ben", "Cem", "Dana", fragen=(FREITEXT,)) as abend:
        await abend.joker_waehlen("doppelt", "wette", "duell")
        await abend.frage(0)
        assert (await abend.joker("Anna", "doppelt")).status_code == 200
        assert (await abend.joker("Ben", "wette", einsatz=3)).status_code == 200
        assert (await abend.joker("Cem", "duell", ziel="Dana")).status_code == 200
        for wer in ("Anna", "Ben", "Cem", "Dana"):
            await abend.antwort(wer, text="Lama")
        await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
        assert await abend.punkte() == {"Anna": 0, "Ben": -3, "Cem": 0, "Dana": 0}

        await _werten(abend, "Anna", richtig=True)
        await _werten(abend, "Ben", richtig=True)
        await _werten(abend, "Cem", richtig=True)
        assert await abend.punkte() == {"Anna": 4, "Ben": 5, "Cem": 4, "Dana": -2}

        # Zieht Dana nach, ist das Duell unentschieden.
        await _werten(abend, "Dana", richtig=True)
        assert await abend.punkte() == {"Anna": 4, "Ben": 5, "Cem": 2, "Dana": 2}

        # Eigene Punkte bleiben, wie sie eingegeben sind - auch ohne Joker.
        await _werten(abend, "Anna", punkte=1)
        assert (await abend.punkte())["Anna"] == 1
