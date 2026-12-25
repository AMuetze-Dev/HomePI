"""Schlechtes Netz soll nicht verlieren.

Zwei Wege, auf denen ein Handy mit schwachem Empfang bisher hinten lag:

* **Bilder.** Erst mit der Frage oeffentlich, dann erst geladen - Megabytes,
  waehrend die anderen schon raten. Jetzt liegen sie vorab verschluesselt
  und klein auf dem Handy; mit der Frage kommt nur der Schluessel.
* **Buzzer.** Wer zuerst beim Server ankam, war dran. Jetzt zaehlt die
  Reaktion, die das Handy misst - in Grenzen, die der Server zieht.
"""

from __future__ import annotations

import asyncio
import base64
import datetime as dt
import importlib
import io
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractAsyncContextManager
from typing import Any

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from httpx import AsyncClient
from PIL import Image

from homepi_quiz import dienst, kanal

quiz_router = importlib.import_module("homepi_quiz.router")

pytestmark = [pytest.mark.integration, pytest.mark.buzzer_wartet]

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]


def _foto(breite: int = 2400, hoehe: int = 1600) -> bytes:
    puffer = io.BytesIO()
    Image.effect_noise((breite, hoehe), 40).convert("RGB").save(puffer, "JPEG", quality=92)
    return puffer.getvalue()


FOTO = _foto()


def _frage(daten: dict[str, Any], **mehr: Any) -> dict[str, Any]:
    return {"text": "Frage?", "punkte": 2, **mehr, "daten": daten}


BILDFRAGE = _frage({"typ": "bild", "loesungen": ["Turm"]})
FREITEXT = _frage({"typ": "freitext", "loesungen": ["Berlin"]})
BUZZER = _frage({"typ": "buzzer", "loesung": "Zugspitze"}, punkte=3)
BILDAUSWAHL = _frage(
    {"typ": "bildauswahl", "optionen": [{"text": "A", "richtig": True}, {"text": "B"}]}
)


async def _katalog(client: AsyncClient, *fragen: dict[str, Any]) -> tuple[str, list[str]]:
    katalog_id: str = (await client.post("/quiz/kataloge", json={"titel": "Abend"})).json()["id"]
    ids = []
    for frage in fragen:
        antwort = await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=frage)
        assert antwort.status_code == 201, antwort.text
        ids.append(antwort.json()["id"])
    return katalog_id, ids


async def _runde(client: AsyncClient, katalog_id: str) -> dict[str, Any]:
    return dict((await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json())


async def _steuern(client: AsyncClient, runde_id: str, aktion: str, **daten: Any) -> dict[str, Any]:
    antwort = await client.post(f"/quiz/leitung/{runde_id}/{aktion}", json=daten or None)
    assert antwort.status_code == 200, antwort.text
    return dict(antwort.json())


async def _bild(client: AsyncClient, frage_id: str, inhalt: bytes = FOTO) -> None:
    antwort = await client.put(
        f"/quiz/fragen/{frage_id}/bild", content=inhalt, headers={"content-type": "image/jpeg"}
    )
    assert antwort.status_code == 200, antwort.text


def _entschluesseln(schluessel: str, geheim: bytes) -> bytes:
    roh = base64.urlsafe_b64decode(schluessel + "=" * (-len(schluessel) % 4))
    return AESGCM(roh).decrypt(geheim[:12], geheim[12:], None)


class Uhr:
    """Die Uhr des Servers, vorstellbar - der Buzzer wartet echte Sekunden."""

    def __init__(self) -> None:
        self.versatz = dt.timedelta()

    def jetzt(self) -> dt.datetime:
        return dt.datetime.now(dt.UTC) + self.versatz

    def vor(self, ms: int) -> None:
        self.versatz += dt.timedelta(milliseconds=ms)


@pytest.fixture
def uhr(monkeypatch: pytest.MonkeyPatch) -> Iterator[Uhr]:
    eigene = Uhr()
    monkeypatch.setattr(quiz_router, "_jetzt", eigene.jetzt)
    yield eigene


# ===================================================================== Vorrat


async def test_der_vorrat_ist_vor_dem_zeigen_da_aber_verschlossen(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, FREITEXT, BILDFRAGE)
    await _bild(client, ids[1])
    runde = await _runde(client, katalog_id)
    code = runde["code"]

    vorrat = await besucher.get(f"/quiz/runden/{code}/vorrat")
    assert vorrat.status_code == 200
    [teil] = vorrat.json()
    assert teil["frage"] == 2 and teil["teil"] == "bild" and teil["mime"] == "image/webp"

    datei = await besucher.get(f"/quiz/runden/{code}/vorrat/2/bild?v={teil['version']}")
    assert datei.status_code == 200
    assert datei.headers["content-type"] == "application/octet-stream"
    # Darf im Browser liegen bleiben: ohne Schluessel ist es Rauschen.
    assert "max-age" in datei.headers["cache-control"]
    assert len(datei.content) < len(FOTO) // 4

    stand = (await besucher.get(f"/quiz/runden/{code}")).json()
    assert stand["schluessel"] == {}

    await _steuern(client, runde["id"], "frage", frage_id=ids[1])
    assert (await besucher.get(f"/quiz/runden/{code}")).json()["schluessel"] == {}, (
        "ausgewaehlt ist noch nicht gezeigt"
    )

    await _steuern(client, runde["id"], "zeigen", timer=False)
    schluessel = (await besucher.get(f"/quiz/runden/{code}")).json()["schluessel"]
    klein = _entschluesseln(schluessel["bild"], datei.content)
    with Image.open(io.BytesIO(klein)) as bild:
        assert bild.format == "WEBP" and max(bild.size) == 960

    # Verbirgt die Leitung das Bild, ist auch der Schluessel weg.
    await _steuern(client, runde["id"], "bild", sichtbar=False)
    assert (await besucher.get(f"/quiz/runden/{code}")).json()["schluessel"] == {}


async def test_der_schluessel_der_einen_frage_oeffnet_keine_andere(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, BILDFRAGE, BILDFRAGE)
    await _bild(client, ids[0])
    await _bild(client, ids[1], _foto(1800, 1200))
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    await _steuern(client, runde["id"], "frage", frage_id=ids[0])
    await _steuern(client, runde["id"], "zeigen", timer=False)

    schluessel = (await besucher.get(f"/quiz/runden/{code}")).json()["schluessel"]["bild"]
    zweite = (await besucher.get(f"/quiz/runden/{code}/vorrat/2/bild")).content
    with pytest.raises(Exception, match=""):
        _entschluesseln(schluessel, zweite)


async def test_eine_andere_runde_hat_andere_schluessel(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, BILDFRAGE)
    await _bild(client, ids[0])
    erste, zweite = await _runde(client, katalog_id), await _runde(client, katalog_id)
    for runde in (erste, zweite):
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
    a = (await besucher.get(f"/quiz/runden/{erste['code']}")).json()["schluessel"]["bild"]
    b = (await besucher.get(f"/quiz/runden/{zweite['code']}")).json()["schluessel"]["bild"]
    assert a != b


async def test_antwortbilder_haben_eigene_schluessel(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, BILDAUSWAHL)
    for i in (0, 1):
        await client.put(
            f"/quiz/fragen/{ids[0]}/medien/option-{i}",
            content=_foto(1200, 1200),
            headers={"content-type": "image/jpeg"},
        )
    runde = await _runde(client, katalog_id)
    code = runde["code"]

    teile = [t["teil"] for t in (await besucher.get(f"/quiz/runden/{code}/vorrat")).json()]
    assert teile == ["option-0", "option-1"]

    await _steuern(client, runde["id"], "frage", frage_id=ids[0])
    await _steuern(client, runde["id"], "zeigen", timer=False)
    schluessel = (await besucher.get(f"/quiz/runden/{code}")).json()["schluessel"]
    assert set(schluessel) == {"option-0", "option-1"}
    geheim = (await besucher.get(f"/quiz/runden/{code}/vorrat/1/option-1")).content
    assert _entschluesseln(schluessel["option-1"], geheim)


async def test_ein_neues_bild_bekommt_eine_neue_version(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, BILDFRAGE)
    await _bild(client, ids[0])
    runde = await _runde(client, katalog_id)
    vorher = (await besucher.get(f"/quiz/runden/{runde['code']}/vorrat")).json()[0]["version"]
    await _bild(client, ids[0], _foto(1000, 1000))
    nachher = (await besucher.get(f"/quiz/runden/{runde['code']}/vorrat")).json()[0]["version"]
    assert vorher != nachher


async def test_ohne_bilder_ist_der_vorrat_leer(client: AsyncClient, besucher: AsyncClient) -> None:
    katalog_id, _ = await _katalog(client, FREITEXT)
    runde = await _runde(client, katalog_id)
    assert (await besucher.get(f"/quiz/runden/{runde['code']}/vorrat")).json() == []
    fehlt = await besucher.get(f"/quiz/runden/{runde['code']}/vorrat/1/bild")
    assert fehlt.status_code == 404


async def test_unbekannte_teile_und_runden(client: AsyncClient, besucher: AsyncClient) -> None:
    katalog_id, ids = await _katalog(client, BILDFRAGE)
    await _bild(client, ids[0])
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    assert (await besucher.get(f"/quiz/runden/{code}/vorrat/9/bild")).status_code == 404
    assert (await besucher.get(f"/quiz/runden/{code}/vorrat/0/bild")).status_code == 404
    assert (await besucher.get(f"/quiz/runden/{code}/vorrat/1/ton")).status_code == 404
    assert (await besucher.get("/quiz/runden/ZZZZZZ/vorrat")).status_code == 404


async def test_kaputtes_bild_fehlt_im_vorrat_statt_zu_stoeren(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    katalog_id, ids = await _katalog(client, BILDFRAGE, BILDFRAGE)
    await client.put(
        f"/quiz/fragen/{ids[0]}/bild",
        content=b"\x89PNG\r\n\x1a\n" + b"\0" * 64,
        headers={"content-type": "image/png"},
    )
    await _bild(client, ids[1])
    runde = await _runde(client, katalog_id)
    teile = (await besucher.get(f"/quiz/runden/{runde['code']}/vorrat")).json()
    assert [t["frage"] for t in teile] == [2]


async def test_die_kleine_fassung_direkt_erst_mit_der_frage(
    client: AsyncClient, besucher: AsyncClient
) -> None:
    # Ohne WebCrypto (eine Seite ohne https) gibt es keinen Vorrat - dann
    # wenigstens klein laden statt in voller Groesse.
    katalog_id, ids = await _katalog(client, BILDFRAGE)
    await _bild(client, ids[0])
    runde = await _runde(client, katalog_id)
    adresse = f"/quiz/runden/{runde['code']}/bild?groesse=klein"
    await _steuern(client, runde["id"], "frage", frage_id=ids[0])
    assert (await besucher.get(adresse)).status_code == 404

    await _steuern(client, runde["id"], "zeigen", timer=False)
    klein = await besucher.get(adresse)
    assert klein.headers["content-type"] == "image/webp"
    assert len(klein.content) < len(FOTO) // 4
    gross = await besucher.get(f"/quiz/runden/{runde['code']}/bild")
    assert gross.content == FOTO


# ===================================================================== Buzzer


async def _drueck(handy: AsyncClient, code: str, reaktion: int | None = None) -> int:
    daten = None if reaktion is None else {"reaktion_ms": reaktion}
    return (await handy.post(f"/quiz/runden/{code}/buzzer", json=daten)).status_code


async def _buzzerrunde(client: AsyncClient, **mehr: Any) -> dict[str, Any]:
    katalog_id, ids = await _katalog(client, {**BUZZER, **mehr})
    runde = await _runde(client, katalog_id)
    await _steuern(client, runde["id"], "frage", frage_id=ids[0])
    return runde


async def test_vor_der_freigabe_zaehlt_kein_druck(
    client: AsyncClient, spieler: Spielerfabrik, uhr: Uhr
) -> None:
    # Der Quizabend am 25.12.2026: Ein Handy sah die Frage zehn Sekunden
    # spaeter - und das andere Team hatte laengst gebuzzert.
    runde = await _buzzerrunde(client)
    rid, code = runde["id"], runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        leitung = await _steuern(client, rid, "zeigen", timer=False)
        assert leitung["phase"] == "offen" and leitung["buzzer_frei_seit"] is None

        stand = (await anna.get(f"/quiz/runden/{code}")).json()
        assert stand["frage"]["text"] == "Frage?", "die Frage ist da, nur der Buzzer nicht"
        assert stand["buzzer_frei_seit"] is None
        zu_frueh = await anna.post(f"/quiz/runden/{code}/buzzer", json={"reaktion_ms": 100})
        assert zu_frueh.status_code == 409
        assert "noch nicht freigegeben" in zu_frueh.json()["detail"]

        uhr.vor(10_000)
        leitung = await _steuern(client, rid, "buzzer/freigeben", timer=False)
        assert leitung["buzzer_frei_seit"] is not None and leitung["buzzer"] == []
        stand = (await anna.get(f"/quiz/runden/{code}")).json()
        assert stand["buzzer_frei_seit"] == leitung["buzzer_frei_seit"]

        uhr.vor(700)
        assert await _drueck(anna, code, reaktion=650) == 200
        # Gemessen ab der Freigabe, nicht ab der Frage.
        [druck] = (await client.get(f"/quiz/leitung/{rid}")).json()["buzzer"]
        assert druck["reaktion_ms"] == 650 and druck["ausgleich_ms"] < 1050


async def test_die_uhr_laeuft_beim_buzzer_erst_ab_der_freigabe(client: AsyncClient) -> None:
    runde = await _buzzerrunde(client)
    rid = runde["id"]
    assert (await _steuern(client, rid, "zeigen", timer=True, sekunden=20))["frist"] is None
    stand = await _steuern(client, rid, "buzzer/freigeben", timer=True, sekunden=20)
    rest = dt.datetime.fromisoformat(stand["frist"]) - dt.datetime.fromisoformat(
        stand["buzzer_frei_seit"]
    )
    assert rest == dt.timedelta(seconds=20)
    assert (await _steuern(client, rid, "buzzer/zuruecksetzen"))["frist"] is None


async def test_freigeben_geht_nur_einmal_und_nur_bei_gezeigter_buzzerfrage(
    client: AsyncClient,
) -> None:
    runde = await _buzzerrunde(client)
    adresse = f"/quiz/leitung/{runde['id']}/buzzer/freigeben"
    assert (await client.post(adresse, json={"timer": False})).status_code == 409
    await _steuern(client, runde["id"], "zeigen", timer=False)
    assert (await client.post(adresse, json={"timer": False})).status_code == 200
    doppelt = await client.post(adresse, json={"timer": False})
    assert doppelt.status_code == 409 and "schon frei" in doppelt.json()["detail"]


async def test_zuruecksetzen_sperrt_den_buzzer_wieder(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    runde = await _buzzerrunde(client)
    rid, code = runde["id"], runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await _steuern(client, rid, "zeigen", timer=False)
        await _steuern(client, rid, "buzzer/freigeben", timer=False)
        assert await _drueck(anna, code) == 200
        stand = await _steuern(client, rid, "buzzer/zuruecksetzen")
        assert stand["buzzer"] == [] and stand["buzzer_frei_seit"] is None
        assert await _drueck(anna, code) == 409


async def test_neu_gezeigt_faengt_der_buzzer_von_vorn_an(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    # Weggeblaettert und zurueck: Weder die alte Freigabe noch ein alter
    # Druck gelten weiter.
    runde = await _buzzerrunde(client)
    rid, code = runde["id"], runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await _steuern(client, rid, "zeigen", timer=False)
        stand = await _steuern(client, rid, "buzzer/freigeben", timer=False)
        await _drueck(anna, code)
        await _steuern(client, rid, "frage", frage_id=stand["frage"]["id"])
        stand = await _steuern(client, rid, "zeigen", timer=False)
        assert stand["buzzer"] == [] and stand["buzzer_frei_seit"] is None


async def test_die_schnellere_reaktion_gewinnt_trotz_spaeterem_eingang(
    client: AsyncClient, spieler: Spielerfabrik, uhr: Uhr
) -> None:
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as anna, spieler() as ben:
        for handy, name in ((anna, "Anna"), (ben, "Ben")):
            await handy.post(f"/quiz/runden/{code}/beitreten", json={"name": name})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)

        uhr.vor(850)
        assert await _drueck(anna, code, reaktion=800) == 200  # gutes Netz
        uhr.vor(450)
        assert await _drueck(ben, code, reaktion=500) == 200  # schlechtes Netz

        # Noch kann jemand mit besserer Reaktion ankommen: niemand ist dran.
        stand = (await ben.get(f"/quiz/runden/{code}")).json()
        assert stand["buzzer"] is None and stand["buzzer_wertet"] is True
        urteil = await client.post(f"/quiz/leitung/{runde['id']}/buzzer", json={"richtig": True})
        assert urteil.status_code == 409
        assert "ausgewertet" in urteil.json()["detail"]

        uhr.vor(dienst.BUZZER_AUSGLEICH_MS)
        stand = (await ben.get(f"/quiz/runden/{code}")).json()
        assert stand["buzzer"] == "Ben" and stand["buzzer_wertet"] is False
        assert stand["ich"]["buzzer_position"] == 1
        assert (await anna.get(f"/quiz/runden/{code}")).json()["ich"]["buzzer_position"] == 2

        leitung = (await client.get(f"/quiz/leitung/{runde['id']}")).json()
        assert [(b["spieler"], b["reaktion_ms"]) for b in leitung["buzzer"]] == [
            ("Ben", 500),
            ("Anna", 800),
        ]
        # 800 ms Netz, dazu was der Testlauf selbst an echter Zeit braucht.
        assert 800 <= leitung["buzzer"][0]["ausgleich_ms"] < 1800
        assert leitung["buzzer_wertet"] is False


async def test_eine_behauptete_nullzeit_bringt_hoechstens_den_ausgleich(
    client: AsyncClient, spieler: Spielerfabrik, uhr: Uhr
) -> None:
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as ehrlich, spieler() as schummler:
        await ehrlich.post(f"/quiz/runden/{code}/beitreten", json={"name": "Ehrlich"})
        await schummler.post(f"/quiz/runden/{code}/beitreten", json={"name": "Schummler"})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)

        uhr.vor(1000)
        await _drueck(ehrlich, code, reaktion=950)
        uhr.vor(dienst.BUZZER_AUSGLEICH_MS + 500)
        await _drueck(schummler, code, reaktion=0)
        uhr.vor(dienst.BUZZER_AUSGLEICH_MS * 2)

        assert (await ehrlich.get(f"/quiz/runden/{code}")).json()["buzzer"] == "Ehrlich"


async def test_ohne_messung_gilt_der_eingang_wie_bisher(
    client: AsyncClient, spieler: Spielerfabrik, uhr: Uhr
) -> None:
    # Ein Handy mit der alten Seite im Speicher schickt keinen Koerper.
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as anna, spieler() as ben:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await ben.post(f"/quiz/runden/{code}/beitreten", json={"name": "Ben"})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)
        uhr.vor(300)
        assert await _drueck(ben, code) == 200
        uhr.vor(300)
        assert await _drueck(anna, code) == 200
        uhr.vor(dienst.BUZZER_AUSGLEICH_MS)
        assert (await anna.get(f"/quiz/runden/{code}")).json()["buzzer"] == "Ben"


@pytest.mark.parametrize("reaktion", [-1, 600_001, "schnell"])
async def test_unsinnige_messungen_werden_abgewiesen(
    client: AsyncClient, spieler: Spielerfabrik, reaktion: object
) -> None:
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)
        antwort = await anna.post(f"/quiz/runden/{code}/buzzer", json={"reaktion_ms": reaktion})
        assert antwort.status_code == 422


async def test_zuruecksetzen_misst_von_neuem(
    client: AsyncClient, spieler: Spielerfabrik, uhr: Uhr
) -> None:
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)
        uhr.vor(60_000)
        await _steuern(client, runde["id"], "buzzer/zuruecksetzen")
        uhr.vor(5_000)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)
        uhr.vor(700)
        await _drueck(anna, code, reaktion=650)
        leitung = (await client.get(f"/quiz/leitung/{runde['id']}")).json()
        # Gemessen ab dem Freigeben, nicht ab dem ersten Zeigen.
        assert leitung["buzzer"][0]["reaktion_ms"] == 650
        assert 50 <= leitung["buzzer"][0]["ausgleich_ms"] < 1050


async def test_nach_der_auswertung_kommt_von_selbst_ein_neuer_stand(
    client: AsyncClient, spieler: Spielerfabrik, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ohne diesen Weckruf saehe das Handy "wird ausgewertet", bis es von
    # sich aus wieder fragt - im Ruhetakt also bis zu zwanzig Sekunden.
    monkeypatch.setattr(dienst, "BUZZER_AUSGLEICH_MS", 1000)
    katalog_id, ids = await _katalog(client, BUZZER)
    runde = await _runde(client, katalog_id)
    code = runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await _steuern(client, runde["id"], "frage", frage_id=ids[0])
        await _steuern(client, runde["id"], "zeigen", timer=False)
        await _steuern(client, runde["id"], "buzzer/freigeben", timer=False)
        await _drueck(anna, code, reaktion=10)
        vorher = kanal.kanal.version(_runden_id(runde))
        assert (await anna.get(f"/quiz/runden/{code}")).json()["buzzer_wertet"] is True
        await asyncio.sleep(1.2)
        assert kanal.kanal.version(_runden_id(runde)) > vorher
        assert (await anna.get(f"/quiz/runden/{code}")).json()["buzzer"] == "Anna"


def _runden_id(runde: dict[str, Any]) -> uuid.UUID:
    return uuid.UUID(runde["id"])
