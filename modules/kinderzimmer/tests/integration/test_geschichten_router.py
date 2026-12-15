"""Eine Geschichte vom Stichwort bis zum Ton - echte Datenbank, nachgestellte KIs."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Iterator, Sequence
from typing import Any

import pytest
from cryptography.fernet import Fernet
from homepi_core.fremddienste import speicher as fremddienste
from httpx import AsyncClient

from homepi_kinderzimmer.geschichten import ablauf, dienst, ki
from homepi_kinderzimmer.geschichten import router as geschichten_router
from homepi_kinderzimmer.geschichten.schemas import Geschichtstext, Gutachten, Urteil

pytestmark = pytest.mark.integration

BASIS = "/kinderzimmer/geschichten"
MP3 = (b"\xff\xf3\x44\xc4" + b"\x00" * 92) * 1000
PASSEND = "wort " * dienst.zielwoerter(1)


def urteil(*, ok: bool) -> Gutachten:
    gut = Urteil(ok=True, anmerkung="Passt.")
    return Gutachten(
        alter=gut,
        sprache=gut,
        geborgenheit=gut if ok else Urteil(ok=False, anmerkung="Der Hai macht Angst."),
        fakten=gut,
        wert=gut,
        ausklang=gut,
        aenderungen=[] if ok else ["Hai weglassen"],
        fazit="Fazit.",
    )


class Buehne:
    """Steht fuer Claude, Gemini und Google und merkt sich, was ankam."""

    def __init__(self) -> None:
        self.auftraege: list[str] = []
        self.gegengelesen: list[str] = []
        self.gesprochen: list[tuple[list[str], str]] = []
        #: Reihenfolge der Urteile; danach nur noch Lob.
        self.urteile: list[bool] = []
        self.fehler: Exception | None = None
        self.warte: asyncio.Event | None = None

    async def __aenter__(self) -> Buehne:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def _vielleicht(self) -> None:
        if self.warte is not None:
            await self.warte.wait()
        if self.fehler is not None:
            raise self.fehler

    async def schreibe(self, auftrag: str) -> Geschichtstext:
        self.auftraege.append(auftrag)
        await self._vielleicht()
        return Geschichtstext(
            titel=f"Fassung {len(self.auftraege)}",
            text=PASSEND,
            botschaft="Ruhe.",
            tatsachen=["Delfine atmen Luft."],
        )

    async def lies_gegen(self, auftrag: str) -> Gutachten:
        self.gegengelesen.append(auftrag)
        await self._vielleicht()
        return urteil(ok=self.urteile.pop(0) if self.urteile else True)

    async def sprich(self, stuecke: Sequence[str], stimme: str) -> bytes:
        self.gesprochen.append((list(stuecke), stimme))
        await self._vielleicht()
        return MP3


@pytest.fixture
def buehne(monkeypatch: pytest.MonkeyPatch) -> Iterator[Buehne]:
    b = Buehne()
    monkeypatch.setattr(ki, "Dienste", lambda _zugaenge: b)
    for name in (dienst.CLAUDE, dienst.GEMINI, dienst.STIMMEN):
        monkeypatch.setenv(name, "x")
    monkeypatch.setattr(geschichten_router, "_proben", {})
    yield b


async def geburtsdatum(client: AsyncClient) -> None:
    werte = (await client.get(BASIS)).json()["einstellungen"]
    geburt = (dt.date.today() - dt.timedelta(days=190)).isoformat()
    antwort = await client.put(f"{BASIS}/einstellungen", json=werte | {"geburtsdatum": geburt})
    assert antwort.status_code == 200, antwort.text


async def bestelle(client: AsyncClient) -> dict[str, Any]:
    antwort = await client.post(
        BASIS, json={"thema": "Delfine", "art": "fachwissen", "laenge_min": 1, "stimme": "b"}
    )
    assert antwort.status_code == 202, antwort.text
    return dict(antwort.json())


async def lies(client: AsyncClient, kennung: str) -> dict[str, Any]:
    antwort = await client.get(f"{BASIS}/{kennung}")
    assert antwort.status_code == 200, antwort.text
    return dict(antwort.json())


async def fertiger_entwurf(client: AsyncClient) -> dict[str, Any]:
    await geburtsdatum(client)
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    return await lies(client, kennung)


# --- Voraussetzungen --------------------------------------------------------------


async def test_die_uebersicht_sagt_was_noch_fehlt(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in (dienst.CLAUDE, dienst.GEMINI, dienst.STIMMEN):
        monkeypatch.delenv(name, raising=False)
    daten = (await client.get(BASIS)).json()
    assert daten["fehlende_zugaenge"] == [dienst.CLAUDE, dienst.GEMINI, dienst.STIMMEN]
    assert daten["stufe"] is None
    assert len(daten["stimmenangebot"]) == 30
    antwort = await client.post(BASIS, json={"thema": "Mond", "art": "reim", "laenge_min": 1})
    assert antwort.status_code == 503
    assert "Claude und Gemini" in antwort.json()["detail"]


async def test_was_in_der_verwaltung_steht_gilt_sofort(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ohne Neustart - dafuer ist die Seite da."""
    monkeypatch.delenv(dienst.CLAUDE, raising=False)
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    assert dienst.CLAUDE in (await client.get(BASIS)).json()["fehlende_zugaenge"]

    app = client._transport.app  # type: ignore[attr-defined]
    async with app.state.homepi.db.session() as sitzung:
        await fremddienste.setze(sitzung, dienst.CLAUDE, "neu", von="chefin")

    assert dienst.CLAUDE not in (await client.get(BASIS)).json()["fehlende_zugaenge"]


async def test_ohne_geburtsdatum_wird_nichts_geschrieben(
    client: AsyncClient, buehne: Buehne
) -> None:
    antwort = await client.post(BASIS, json={"thema": "Mond", "art": "reim", "laenge_min": 1})
    assert antwort.status_code == 409
    assert "Geburtsdatum" in antwort.json()["detail"]
    assert not buehne.auftraege


async def test_das_alter_steht_danach_in_der_uebersicht(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    assert (await client.get(BASIS)).json()["stufe"]["alter"] == "6 Monate"


# --- Der Weg einer Geschichte --------------------------------------------------------


async def test_vom_stichwort_bis_zum_ton(client: AsyncClient, buehne: Buehne) -> None:
    buehne.urteile = [False, True]
    entwurf = await fertiger_entwurf(client)

    # Geschrieben, beanstandet, ueberarbeitet, noch einmal gelesen - und dann Halt.
    assert entwurf["zustand"] == "entwurf"
    assert entwurf["titel"] == "Fassung 2"
    assert [b["bestanden"] for b in entwurf["berichte"]] == [False, True]
    assert entwurf["ueberarbeitungen"] == 1
    assert "Der Hai macht Angst." in buehne.auftraege[1]
    assert buehne.gesprochen == []
    assert (await client.get(f"{BASIS}/{entwurf['id']}/datei")).status_code == 404

    antwort = await client.post(f"{BASIS}/{entwurf['id']}/freigeben", json={"stimme": "a"})
    assert antwort.status_code == 202, antwort.text
    await ablauf.warte_auf_alle()

    fertig = await lies(client, entwurf["id"])
    assert fertig["zustand"] == "fertig"
    assert fertig["dauer_ms"] == 24_000
    assert buehne.gesprochen[0][1] == "Sulafat"

    ton = await client.get(f"{BASIS}/{entwurf['id']}/datei")
    assert ton.headers["content-type"] == "audio/mpeg"
    assert ton.content == MP3
    teil = await client.get(f"{BASIS}/{entwurf['id']}/datei", headers={"Range": "bytes=0-1"})
    assert (teil.status_code, teil.content) == (206, MP3[:2])
    assert teil.headers["content-range"] == f"bytes 0-1/{len(MP3)}"


async def test_weder_geburtsdatum_noch_name_gehen_an_die_kis(
    client: AsyncClient, buehne: Buehne
) -> None:
    await fertiger_entwurf(client)
    gesendet = " ".join(buehne.auftraege + buehne.gegengelesen)
    geburt = dt.date.today() - dt.timedelta(days=190)
    assert geburt.isoformat() not in gesendet
    assert "6 Monate" in gesendet


async def test_nach_zwei_ueberarbeitungen_entscheiden_die_eltern(
    client: AsyncClient, buehne: Buehne
) -> None:
    buehne.urteile = [False] * 9
    entwurf = await fertiger_entwurf(client)
    assert entwurf["zustand"] == "entwurf"
    assert entwurf["bestanden"] is False
    assert len(entwurf["berichte"]) == 3


async def test_eigene_aenderungen_nehmen_die_freigabe_zurueck(
    client: AsyncClient, buehne: Buehne
) -> None:
    entwurf = await fertiger_entwurf(client)
    pfad = f"{BASIS}/{entwurf['id']}"
    await client.post(f"{pfad}/freigeben", json={"stimme": "a"})
    await ablauf.warte_auf_alle()

    antwort = await client.put(pfad, json={"titel": "Neu", "text": "Eigener Text."})
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["zustand"] == "entwurf"
    assert antwort.json()["geprueft"] is False
    assert (await client.get(f"{pfad}/datei")).status_code == 404

    # Noch einmal gegenlesen: Die KI urteilt, schreibt aber nichts um.
    buehne.urteile = [False]
    assert (await client.post(f"{pfad}/gegenlesen")).status_code == 202
    await ablauf.warte_auf_alle()
    danach = await lies(client, entwurf["id"])
    assert danach["text"] == "Eigener Text."
    assert danach["geprueft"] is True
    assert len(buehne.auftraege) == 1


# --- Wenn etwas schiefgeht -------------------------------------------------------------


async def test_ein_fehler_steht_da_und_der_lauf_geht_dort_weiter(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.KiFehler("Claude ist gerade ausgelastet.")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    kaputt = await lies(client, kennung)
    assert kaputt["zustand"] == "gescheitert"
    assert kaputt["fehler"] == "Claude ist gerade ausgelastet."

    buehne.fehler = None
    assert (await client.post(f"{BASIS}/{kennung}/weiter")).status_code == 202
    await ablauf.warte_auf_alle()
    danach = await lies(client, kennung)
    assert (danach["zustand"], danach["fehler"]) == ("entwurf", None)


async def test_ein_unerwarteter_fehler_laesst_nichts_haengen(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.fehler = RuntimeError("geheimes Detail")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    kaputt = await lies(client, kennung)
    assert kaputt["zustand"] == "gescheitert"
    assert "geheim" not in kaputt["fehler"]


async def test_waehrend_der_arbeit_geht_kein_zweiter_lauf(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    kennung = (await bestelle(client))["id"]
    try:
        assert (await lies(client, kennung))["zustand"] == "schreiben"
        assert (await client.post(f"{BASIS}/{kennung}/weiter")).status_code == 409
        aendern = await client.put(f"{BASIS}/{kennung}", json={"titel": "x", "text": "y"})
        assert aendern.status_code == 409
    finally:
        buehne.warte.set()
    await ablauf.warte_auf_alle()
    assert len(buehne.auftraege) == 1


async def test_loeschen_waehrend_der_arbeit_ist_erlaubt(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    kennung = (await bestelle(client))["id"]
    assert (await client.delete(f"{BASIS}/{kennung}")).status_code == 204
    buehne.warte.set()
    await ablauf.warte_auf_alle()
    assert (await client.get(BASIS)).json()["geschichten"] == []


async def test_nach_einem_neustart_heisst_der_lauf_unterbrochen(
    client: AsyncClient, buehne: Buehne, monkeypatch: pytest.MonkeyPatch
) -> None:
    await geburtsdatum(client)
    with monkeypatch.context() as m:
        # Der Prozess stirbt, bevor der Lauf etwas tun konnte.
        m.setattr(ablauf, "starte", lambda _k, kennung: ablauf.gib_frei(kennung))
        kennung = (await bestelle(client))["id"]
    assert (await lies(client, kennung))["zustand"] == "unterbrochen"
    await client.post(f"{BASIS}/{kennung}/weiter")
    await ablauf.warte_auf_alle()
    assert (await lies(client, kennung))["zustand"] == "entwurf"


async def test_eine_abgelehnte_freigabe_blockiert_die_geschichte_nicht(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.KiFehler("weg")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    antwort = await client.post(f"{BASIS}/{kennung}/freigeben", json={"stimme": "a"})
    assert antwort.status_code == 409
    assert not ablauf.laeuft(uuid.UUID(kennung))
    buehne.fehler = None
    assert (await client.post(f"{BASIS}/{kennung}/weiter")).status_code == 202
    await ablauf.warte_auf_alle()


# --- Stimmen und Rechte --------------------------------------------------------------------


async def test_eine_hoerprobe_kostet_nur_einmal(client: AsyncClient, buehne: Buehne) -> None:
    for _ in range(2):
        antwort = await client.get(f"{BASIS}/stimmen/Kore/probe")
        assert antwort.status_code == 200
    assert len(buehne.gesprochen) == 1
    assert (await client.get(f"{BASIS}/stimmen/Quatsch/probe")).status_code == 404


async def test_eine_unbekannte_stimme_wird_abgelehnt(client: AsyncClient) -> None:
    werte = (await client.get(BASIS)).json()["einstellungen"]
    werte["stimme_a"] = {"name": "Mama", "google": "Quatsch"}
    assert (await client.put(f"{BASIS}/einstellungen", json=werte)).status_code == 422
