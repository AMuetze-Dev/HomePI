"""Eine Geschichte vom Stichwort bis zum Ton - echte Datenbank, nachgestellte KIs."""

from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import hashlib
import io
import wave
from collections.abc import AsyncIterator, Sequence
from typing import Any

import pytest
from httpx import AsyncClient, Response

from homepi_kinderzimmer.geschichten import ablauf, dienst, ki, proben
from homepi_kinderzimmer.geschichten.schemas import Geschichtstext, Gutachten, Urteil

pytestmark = pytest.mark.integration

BASIS = "/kinderzimmer/geschichten"
MP3 = b"\xff\xf3" * 500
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
    """Steht fuer Gemini und merkt sich, was ankam."""

    def __init__(self) -> None:
        self.auftraege: list[str] = []
        self.gegengelesen: list[str] = []
        self.gesprochen: list[tuple[list[str], str]] = []
        #: Reihenfolge der Urteile; danach nur noch Lob.
        self.urteile: list[bool] = []
        self.fehler: Exception | None = None
        self.stimme_leer: Exception | None = None
        self.stimmmodelle: list[tuple[str, ...]] = []
        self.warte: asyncio.Event | None = None
        self.begonnen = asyncio.Event()

    async def __aenter__(self) -> Buehne:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def _vielleicht(self) -> None:
        self.begonnen.set()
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

    async def sprich(
        self, stuecke: list[str], stimme: str, modelle: Sequence[str] = ki.STIMMMODELLE
    ) -> tuple[bytes, int]:
        self.gesprochen.append((stuecke, stimme))
        self.stimmmodelle.append(tuple(modelle))
        if self.stimme_leer is not None:
            raise self.stimme_leer
        await self._vielleicht()
        return MP3, 24_000


@pytest.fixture
async def buehne(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Buehne]:
    b = Buehne()
    monkeypatch.setattr(ki, "Dienste", lambda _schluessel: b)
    monkeypatch.setenv(dienst.SCHLUESSEL, "geheim")
    yield b
    await ablauf.halt_an()


async def geburtsdatum(client: AsyncClient) -> None:
    geburt = (dt.date.today() - dt.timedelta(days=190)).isoformat()
    antwort = await client.put(f"{BASIS}/einstellungen", json={"geburtsdatum": geburt})
    assert antwort.status_code == 200, antwort.text


async def bestelle(client: AsyncClient, thema: str = "Delfine") -> dict[str, Any]:
    antwort = await client.post(
        BASIS, json={"thema": thema, "art": "fachwissen", "laenge_min": 1, "stimme": "b"}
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


async def test_ohne_schluessel_steht_das_da(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(dienst.SCHLUESSEL, raising=False)
    daten = (await client.get(BASIS)).json()
    assert daten["eingerichtet"] is False
    assert daten["stufe"] is None
    assert len(daten["stimmenangebot"]) == 30
    antwort = await client.post(BASIS, json={"thema": "Mond", "art": "reim", "laenge_min": 1})
    assert antwort.status_code == 503
    assert "Schlüssel & Dienste" in antwort.json()["detail"]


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
    (stueck,), stimme = buehne.gesprochen[0]
    assert stueck.startswith("Fassung 2. <long pause> ")
    assert stimme == "Sulafat"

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


# --- Warteschlange ---------------------------------------------------------------------


async def zustaende(client: AsyncClient) -> dict[str, tuple[str, int | None]]:
    daten = (await client.get(BASIS)).json()["geschichten"]
    return {g["thema"]: (g["zustand"], g["platz"]) for g in daten}


async def test_mehrere_geschichten_entstehen_nacheinander(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    for thema in ("Mond", "Igel", "Regen"):
        await bestelle(client, thema)
    await buehne.begonnen.wait()

    # Eine in Arbeit, der Rest steht an.
    assert await zustaende(client) == {
        "Mond": ("schreiben", None),
        "Igel": ("wartet", 1),
        "Regen": ("wartet", 2),
    }
    assert len(buehne.auftraege) == 1

    buehne.warte.set()
    await ablauf.warte_auf_alle()
    assert {z for z, _ in (await zustaende(client)).values()} == {"entwurf"}
    assert ["Mond" in a for a in buehne.auftraege] == [True, False, False]
    assert "Regen" in buehne.auftraege[2]


async def test_freigegebenes_wird_vor_neuem_vertont(client: AsyncClient, buehne: Buehne) -> None:
    entwurf = await fertiger_entwurf(client)
    buehne.warte, buehne.begonnen = asyncio.Event(), asyncio.Event()
    await bestelle(client, "Mond")
    await buehne.begonnen.wait()
    await bestelle(client, "Igel")
    await client.post(f"{BASIS}/{entwurf['id']}/freigeben", json={"stimme": "a"})
    assert await zustaende(client) == {
        "Mond": ("schreiben", None),
        "Delfine": ("wartet", 1),
        "Igel": ("wartet", 2),
    }
    buehne.warte.set()
    await ablauf.warte_auf_alle()


async def test_nach_einem_neustart_geht_die_schlange_von_selbst_weiter(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    await bestelle(client, "Mond")
    await bestelle(client, "Igel")
    await buehne.begonnen.wait()
    await ablauf.halt_an()  # der Prozess stirbt
    assert len(buehne.auftraege) == 1

    buehne.warte = None
    app = client._transport.app  # type: ignore[attr-defined]
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)  # das tut der Start
    await ablauf.warte_auf_alle()
    assert await zustaende(client) == {"Mond": ("entwurf", None), "Igel": ("entwurf", None)}


async def test_bei_leerem_kontingent_wartet_die_schlange(
    client: AsyncClient, buehne: Buehne, monkeypatch: pytest.MonkeyPatch
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.Pause("Das Gratis-Kontingent bei Google ist gerade aufgebraucht.")
    await bestelle(client, "Mond")
    await ablauf.warte_auf_alle()
    await bestelle(client, "Igel")
    app = client._transport.app  # type: ignore[attr-defined]
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)
    await ablauf.warte_auf_alle()
    daten = (await client.get(BASIS)).json()
    assert "aufgebraucht. Nächster Versuch um " in daten["hindernis"]
    assert await zustaende(client) == {"Mond": ("wartet", 1), "Igel": ("wartet", 2)}
    # Auch vergebliche Anfragen zaehlen, also wird nicht weiter geklopft.
    assert len(buehne.auftraege) == 1

    buehne.fehler = None
    for arbeit, pause in ablauf._bank.pausen.items():
        vorbei = dataclasses.replace(pause, bis=dt.datetime.now(dt.UTC))
        monkeypatch.setitem(ablauf._bank.pausen, arbeit, vorbei)
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)
    await ablauf.warte_auf_alle()
    daten = (await client.get(BASIS)).json()
    assert daten["hindernis"] is None
    assert {g["zustand"] for g in daten["geschichten"]} == {"entwurf"}


async def test_ist_das_vorlesen_leer_wird_trotzdem_geschrieben(
    client: AsyncClient, buehne: Buehne
) -> None:
    entwurf = await fertiger_entwurf(client)
    buehne.stimme_leer = ki.KontingentLeer("Aufgebraucht.", sekunden=9000)
    await client.post(f"{BASIS}/{entwurf['id']}/freigeben", json={"stimme": "a"})
    await ablauf.warte_auf_alle()
    await bestelle(client, "Mond")
    await ablauf.warte_auf_alle()
    assert await zustaende(client) == {"Delfine": ("wartet", 1), "Mond": ("entwurf", None)}
    hindernis = (await client.get(BASIS)).json()["hindernis"]
    assert hindernis.startswith("Das Vorlesen wartet. Aufgebraucht. Nächster Versuch um ")
    # Auch in der Geschichte selbst steht, worauf sie wartet - und nur dort.
    wartend = (await client.get(f"{BASIS}/{entwurf['id']}")).json()
    assert wartend["hindernis"] == hindernis
    mond = next(g for g in (await client.get(BASIS)).json()["geschichten"] if g["thema"] == "Mond")
    assert (await client.get(f"{BASIS}/{mond['id']}")).json()["hindernis"] is None
    assert len(buehne.gesprochen) == 1


async def test_ein_neuer_schluessel_beendet_die_pause(
    client: AsyncClient, buehne: Buehne, monkeypatch: pytest.MonkeyPatch
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.Pause("leer")
    await bestelle(client, "Mond")
    await ablauf.warte_auf_alle()
    buehne.fehler = None
    monkeypatch.setenv(dienst.SCHLUESSEL, "ein anderer")
    app = client._transport.app  # type: ignore[attr-defined]
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)
    await ablauf.warte_auf_alle()
    assert await zustaende(client) == {"Mond": ("entwurf", None)}


async def test_loeschen_bricht_die_laufende_arbeit_ab_und_die_naechste_beginnt(
    client: AsyncClient, buehne: Buehne
) -> None:
    """Sonst ginge Kontingent fuer etwas drauf, das niemand will."""
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()  # wird nie gesetzt
    mond = (await bestelle(client, "Mond"))["id"]
    await bestelle(client, "Igel")
    await buehne.begonnen.wait()
    warte, buehne.warte = buehne.warte, None
    assert (await client.delete(f"{BASIS}/{mond}")).status_code == 204
    await asyncio.wait_for(ablauf.warte_auf_alle(), 5)
    assert not warte.is_set()
    assert await zustaende(client) == {"Igel": ("entwurf", None)}


async def test_eine_wartende_laesst_sich_loeschen(client: AsyncClient, buehne: Buehne) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    await bestelle(client, "Mond")
    igel = (await bestelle(client, "Igel"))["id"]
    assert (await client.delete(f"{BASIS}/{igel}")).status_code == 204
    buehne.warte.set()
    await ablauf.warte_auf_alle()
    assert list(await zustaende(client)) == ["Mond"]


# --- Wenn etwas schiefgeht -------------------------------------------------------------


async def test_ein_fehler_steht_da_und_der_lauf_geht_dort_weiter(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.KiFehler("Die Antwort war unlesbar.")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    kaputt = await lies(client, kennung)
    assert kaputt["zustand"] == "gescheitert"
    assert kaputt["fehler"] == "Die Antwort war unlesbar."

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


async def test_eine_gescheiterte_haelt_die_schlange_nicht_auf(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    buehne.fehler = ki.KiFehler("Die Antwort war unlesbar.")
    await bestelle(client, "Mond")
    await bestelle(client, "Igel")
    buehne.warte.set()
    await ablauf.warte_auf_alle()
    assert len(buehne.auftraege) == 2
    assert {z for z, _ in (await zustaende(client)).values()} == {"gescheitert"}


async def test_was_in_der_schlange_steht_laesst_sich_nicht_aendern(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    mond = (await bestelle(client, "Mond"))["id"]
    igel = (await bestelle(client, "Igel"))["id"]
    await buehne.begonnen.wait()
    for kennung in (mond, igel):
        pfad = f"{BASIS}/{kennung}"
        assert (await client.post(f"{pfad}/weiter")).status_code == 409
        aendern = await client.put(pfad, json={"titel": "x", "text": "y"})
        assert aendern.status_code == 409
    buehne.warte.set()
    await ablauf.warte_auf_alle()


async def test_eine_abgelehnte_freigabe_blockiert_die_geschichte_nicht(
    client: AsyncClient, buehne: Buehne
) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.KiFehler("weg")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    antwort = await client.post(f"{BASIS}/{kennung}/freigeben", json={"stimme": "a"})
    assert antwort.status_code == 409
    buehne.fehler = None
    assert (await client.post(f"{BASIS}/{kennung}/weiter")).status_code == 202
    await ablauf.warte_auf_alle()


# --- Stimmen ---------------------------------------------------------------------------


async def regelmaessig(client: AsyncClient) -> None:
    app = client._transport.app  # type: ignore[attr-defined]
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)
    await ablauf.warte_auf_alle()


async def vorraetig(client: AsyncClient) -> list[str]:
    angebot = (await client.get(BASIS)).json()["stimmenangebot"]
    return [s["google"] for s in angebot if s["probe"]]


async def test_eine_stimme_wird_nur_einmal_vom_kontingent_bezahlt(
    client: AsyncClient, buehne: Buehne
) -> None:
    for _ in range(2):
        antwort = await client.get(f"{BASIS}/stimmen/Kore/probe")
        assert antwort.status_code == 200
        assert antwort.headers["content-type"] == "audio/mpeg"
        assert antwort.content == MP3
        # Auch nach einem Neustart: Die Probe liegt in der Datenbank.
        await ablauf.halt_an()
    assert len(buehne.gesprochen) == 1
    assert await vorraetig(client) == ["Kore"]
    assert (await client.get(f"{BASIS}/stimmen/Quatsch/probe")).status_code == 404


async def test_zwei_klicks_zugleich_kosten_nur_eine_anfrage(
    client: AsyncClient, buehne: Buehne
) -> None:
    adresse = f"{BASIS}/stimmen/Kore/probe"
    antworten = await asyncio.gather(client.get(adresse), client.get(adresse))
    assert [a.status_code for a in antworten] == [200, 200]
    assert len(buehne.gesprochen) == 1


async def test_proben_sammeln_sich_von_selbst_mit_demselben_satz(
    client: AsyncClient, buehne: Buehne
) -> None:
    for _ in range(proben.AM_TAG + 3):
        await regelmaessig(client)
    stimmen = [stimme for _, stimme in buehne.gesprochen]
    assert len(stimmen) == len(set(stimmen)) == proben.AM_TAG
    assert {tuple(stuecke) for stuecke, _ in buehne.gesprochen} == {(proben.SATZ,)}
    assert set(await vorraetig(client)) == set(stimmen)
    assert set(buehne.stimmmodelle) == {ki.PROBENMODELLE}


async def test_geschichten_gehen_vor(client: AsyncClient, buehne: Buehne) -> None:
    await geburtsdatum(client)
    buehne.warte = asyncio.Event()
    await bestelle(client)
    await buehne.begonnen.wait()
    app = client._transport.app  # type: ignore[attr-defined]
    await ablauf.REGELMAESSIG.ausfuehren(app.state.homepi)
    assert buehne.gesprochen == []
    buehne.warte.set()
    await ablauf.warte_auf_alle()


async def test_scheitert_eine_probe_ist_erst_einmal_ruhe(
    client: AsyncClient, buehne: Buehne
) -> None:
    """Auch vergebliche Anfragen zaehlen."""
    buehne.fehler = ki.Pause("leer")
    for _ in range(3):
        await regelmaessig(client)
    assert len(buehne.gesprochen) == 1
    assert (await client.get(BASIS)).json()["hindernis"] is None
    assert await vorraetig(client) == []


async def test_ohne_schluessel_werden_keine_proben_geholt(
    client: AsyncClient, buehne: Buehne, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(dienst.SCHLUESSEL)
    await regelmaessig(client)
    assert buehne.gesprochen == []


# --- Von der Familie vorgelesen -----------------------------------------------------


def wav(sekunden: float = 2.0, rate: int = 24_000) -> bytes:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(1)
        datei.setsampwidth(2)
        datei.setframerate(rate)
        datei.writeframes(b"\x01\x00" * int(sekunden * rate))
    return puffer.getvalue()


async def lies_ein(
    client: AsyncClient, kennung: str, wer: str = "Oma", daten: bytes | None = None
) -> Response:
    return await client.post(
        f"{BASIS}/{kennung}/lesungen",
        params={"vorleser": wer},
        content=wav() if daten is None else daten,
        headers={"Content-Type": "audio/wav"},
    )


async def test_die_familie_liest_vor_ganz_ohne_google(client: AsyncClient, buehne: Buehne) -> None:
    entwurf = await fertiger_entwurf(client)
    assert entwurf["lesungen"] == []
    await lies_ein(client, entwurf["id"], "Oma")
    antwort = await lies_ein(client, entwurf["id"], " Papa ")
    assert antwort.status_code == 201
    lesungen = antwort.json()["lesungen"]
    assert [(x["vorleser"], x["dauer_ms"]) for x in lesungen] == [("Oma", 2000), ("Papa", 2000)]

    (kurz,) = (await client.get(BASIS)).json()["geschichten"]
    assert kurz["vorleser"] == ["Oma", "Papa"]

    ton = await client.get(
        f"{BASIS}/{entwurf['id']}/lesungen/{lesungen[0]['id']}/datei",
        headers={"Range": "bytes=0-9"},
    )
    assert (ton.status_code, ton.headers["content-type"]) == (206, "audio/mpeg")
    assert buehne.gesprochen == []


@pytest.mark.usefixtures("buehne")
async def test_eine_lesung_bleibt_wenn_der_text_sich_aendert(client: AsyncClient) -> None:
    """Googles Stimme laesst sich neu holen, Omas nicht."""
    entwurf = await fertiger_entwurf(client)
    await lies_ein(client, entwurf["id"])
    neu = await client.put(f"{BASIS}/{entwurf['id']}", json={"titel": "Neu", "text": "Anders."})
    assert [x["vorleser"] for x in neu.json()["lesungen"]] == ["Oma"]


@pytest.mark.usefixtures("buehne")
async def test_eine_lesung_laesst_sich_einzeln_loeschen(client: AsyncClient) -> None:
    entwurf = await fertiger_entwurf(client)
    await lies_ein(client, entwurf["id"], "Oma")
    oma, papa = (await lies_ein(client, entwurf["id"], "Papa")).json()["lesungen"]
    adresse = f"{BASIS}/{entwurf['id']}/lesungen/{oma['id']}"
    assert (await client.delete(adresse)).status_code == 204
    assert (await lies(client, entwurf["id"]))["lesungen"] == [papa]
    assert (await client.get(f"{adresse}/datei")).status_code == 404
    assert (await client.delete(adresse)).status_code == 404


@pytest.mark.usefixtures("buehne")
async def test_mit_der_geschichte_gehen_ihre_lesungen(client: AsyncClient) -> None:
    entwurf = await fertiger_entwurf(client)
    (oma,) = (await lies_ein(client, entwurf["id"])).json()["lesungen"]
    assert (await client.delete(f"{BASIS}/{entwurf['id']}")).status_code == 204
    adresse = f"{BASIS}/{entwurf['id']}/lesungen/{oma['id']}/datei"
    assert (await client.get(adresse)).status_code == 404


@pytest.mark.parametrize(
    "daten",
    [b"", b"kein Ton", wav(1, rate=22_050), wav(0)],
    ids=["leer", "kein Ton", "falsche Rate", "null Sekunden"],
)
@pytest.mark.usefixtures("buehne")
async def test_was_keine_lesung_ist_wird_abgelehnt(client: AsyncClient, daten: bytes) -> None:
    entwurf = await fertiger_entwurf(client)
    assert (await lies_ein(client, entwurf["id"], daten=daten)).status_code == 422
    assert (await lies(client, entwurf["id"]))["lesungen"] == []


async def test_ohne_text_gibt_es_nichts_vorzulesen(client: AsyncClient, buehne: Buehne) -> None:
    await geburtsdatum(client)
    buehne.fehler = ki.Pause("leer")
    kennung = (await bestelle(client))["id"]
    await ablauf.warte_auf_alle()
    assert (await lies_ein(client, kennung)).status_code == 409


async def test_wer_vorliest_steht_in_den_einstellungen(client: AsyncClient) -> None:
    werte = (await client.get(BASIS)).json()["einstellungen"]
    assert werte["vorleser"] == ["Mama", "Papa"]
    werte["vorleser"] = [" Oma ", "Papa", "", "Oma"]
    antwort = await client.put(f"{BASIS}/einstellungen", json=werte)
    assert antwort.json()["vorleser"] == ["Oma", "Papa"]


# --- Heute Abend: die Figur "Gute Nacht" ----------------------------------------------

ABEND = "/kinderzimmer/abend"


async def geraet_token(client: AsyncClient) -> dict[str, str]:
    antwort = await client.post("/kinderzimmer/geraete", json={"name": "Spielkiste"})
    assert antwort.status_code == 201, antwort.text
    return {"Authorization": f"Bearer {antwort.json()['token']}"}


async def vertonte(client: AsyncClient) -> dict[str, Any]:
    entwurf = await fertiger_entwurf(client)
    await client.post(f"{BASIS}/{entwurf['id']}/freigeben", json={"stimme": "a"})
    await ablauf.warte_auf_alle()
    geschichte = await lies(client, entwurf["id"])
    assert geschichte["dauer_ms"], geschichte
    return geschichte


async def test_ohne_auswahl_ist_heute_abend_nichts(client: AsyncClient) -> None:
    antwort = await client.get(ABEND)
    assert (antwort.status_code, antwort.json()) == (200, None)


@pytest.mark.usefixtures("buehne")
async def test_die_abendgeschichte_geht_aufs_geraet(client: AsyncClient) -> None:
    geschichte = await vertonte(client)
    kopf = await geraet_token(client)
    vorher = (await client.get("/kinderzimmer/geraet/stand", headers=kopf)).json()

    antwort = await client.put(ABEND, json={"geschichte": geschichte["id"]})

    assert antwort.status_code == 200, antwort.text
    gewaehlt = antwort.json()
    assert (gewaehlt["titel"], gewaehlt["vorleser"], gewaehlt["lesung"]) == (
        geschichte["titel"],
        None,
        None,
    )
    assert (await client.get(ABEND)).json() == gewaehlt
    manifest = (await client.get("/kinderzimmer/geraet/stand", headers=kopf)).json()
    assert manifest["stand"] != vorher["stand"]
    (datei,) = manifest["dateien"]
    assert manifest["abend"] == datei["id"]
    assert (datei["typ"], datei["art"], datei["bytes"]) == ("mp3", "geschichte", len(MP3))
    ton = await client.get(f"/kinderzimmer/geraet/dateien/{datei['id']}", headers=kopf)
    assert (ton.status_code, ton.headers["content-type"]) == (200, "audio/mpeg")
    assert ton.content == MP3
    assert hashlib.sha256(ton.content).hexdigest() == datei["sha256"]


@pytest.mark.usefixtures("buehne")
async def test_abends_liest_auch_die_familie(client: AsyncClient) -> None:
    entwurf = await fertiger_entwurf(client)
    (oma,) = (await lies_ein(client, entwurf["id"], "Oma")).json()["lesungen"]

    antwort = await client.put(ABEND, json={"geschichte": entwurf["id"], "lesung": oma["id"]})

    assert antwort.status_code == 200, antwort.text
    assert (antwort.json()["vorleser"], antwort.json()["dauer_ms"]) == ("Oma", 2000)
    manifest = (
        await client.get("/kinderzimmer/geraet/stand", headers=await geraet_token(client))
    ).json()
    assert manifest["abend"] == oma["id"]


@pytest.mark.usefixtures("buehne")
async def test_eine_unvertonte_geschichte_wird_keine_abendgeschichte(client: AsyncClient) -> None:
    entwurf = await fertiger_entwurf(client)

    antwort = await client.put(ABEND, json={"geschichte": entwurf["id"]})

    assert antwort.status_code == 422
    assert "noch nicht vertont" in antwort.json()["detail"]


@pytest.mark.usefixtures("buehne")
async def test_mit_der_lesung_geht_die_auswahl(client: AsyncClient) -> None:
    entwurf = await fertiger_entwurf(client)
    (oma,) = (await lies_ein(client, entwurf["id"], "Oma")).json()["lesungen"]
    await client.put(ABEND, json={"geschichte": entwurf["id"], "lesung": oma["id"]})

    await client.delete(f"{BASIS}/{entwurf['id']}/lesungen/{oma['id']}")

    assert (await client.get(ABEND)).json() is None


@pytest.mark.usefixtures("buehne")
async def test_ein_neuer_text_nimmt_den_ton_und_die_abendgeschichte(client: AsyncClient) -> None:
    geschichte = await vertonte(client)
    await client.put(ABEND, json={"geschichte": geschichte["id"]})

    await client.put(f"{BASIS}/{geschichte['id']}", json={"titel": "Neu", "text": "Anders."})

    assert (await client.get(ABEND)).json() is None
    manifest = (
        await client.get("/kinderzimmer/geraet/stand", headers=await geraet_token(client))
    ).json()
    assert (manifest["abend"], manifest["dateien"]) == (None, [])


@pytest.mark.usefixtures("buehne")
async def test_die_auswahl_laesst_sich_zuruecknehmen(client: AsyncClient) -> None:
    geschichte = await vertonte(client)
    await client.put(ABEND, json={"geschichte": geschichte["id"]})

    assert (await client.delete(ABEND)).status_code == 204
    assert (await client.get(ABEND)).json() is None


@pytest.mark.usefixtures("buehne")
async def test_zur_wahl_steht_was_sich_anhoeren_laesst(client: AsyncClient) -> None:
    vertont = await vertonte(client)
    entwurf = await fertiger_entwurf(client)
    (oma,) = (await lies_ein(client, entwurf["id"], "Oma")).json()["lesungen"]
    await fertiger_entwurf(client)  # ohne Ton: steht nicht zur Wahl

    antwort = await client.get(f"{ABEND}/angebot")

    assert antwort.status_code == 200, antwort.text
    angebot = {(a["geschichte"], a["lesung"], a["vorleser"]) for a in antwort.json()}
    assert angebot == {(vertont["id"], None, None), (entwurf["id"], oma["id"], "Oma")}
    assert all(a["dauer_ms"] > 0 and a["titel"] for a in antwort.json())
