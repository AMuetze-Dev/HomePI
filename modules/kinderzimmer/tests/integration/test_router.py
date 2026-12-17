"""Der Router gegen eine echte Datenbank - Elternseite und Geraeteseite.

    HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
        uv run pytest -m 'not smoke'
"""

from __future__ import annotations

import io
import wave
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

UID = "04A1B2C3D4E5F6"


def wav(sekunden: float = 1.0, rate: int = 22050) -> bytes:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(1)
        datei.setsampwidth(2)
        datei.setframerate(rate)
        datei.writeframes(b"\x01\x00" * int(sekunden * rate))
    return puffer.getvalue()


async def hochladen(
    client: AsyncClient, titel: str = "Oma sagt Hallo", art: str = "stimme", daten: bytes = b""
) -> Any:
    antwort = await client.post(
        "/kinderzimmer/aufnahmen",
        params={"titel": titel, "art": art},
        content=daten or wav(),
        headers={"Content-Type": "audio/wav"},
    )
    return antwort


async def geraet(client: AsyncClient, name: str = "Spielkiste") -> dict[str, Any]:
    antwort = await client.post("/kinderzimmer/geraete", json={"name": name})
    assert antwort.status_code == 201, antwort.text
    return dict(antwort.json())


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Zugang --------------------------------------------------------------------


async def test_ohne_anmeldung_bleibt_alles_zu(client: AsyncClient) -> None:
    await client.post("/auth/abmelden")

    assert (await client.get("/kinderzimmer/")).status_code == 401
    assert (await client.get("/kinderzimmer/geraet/stand")).status_code == 401


# --- Uebersicht und Einstellungen -------------------------------------------------


async def test_uebersicht_nennt_alle_spiele(client: AsyncClient) -> None:
    antwort = await client.get("/kinderzimmer/")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert len(daten["spiele"]) == 13
    assert [s["id"] for s in daten["spiele"] if s["aktiv"]] == [
        "licht-und-klang",
        "stimmen",
        "rituale",
    ]
    assert len(daten["phasen"]) == 4
    assert len(daten["stand"]) == 16
    assert daten["zahlen"] == {"figuren": 0, "aufnahmen": 0, "geraete": 0}


async def test_einstellungen_haben_voreinstellungen_und_lassen_sich_aendern(
    client: AsyncClient,
) -> None:
    vorher = (await client.get("/kinderzimmer/einstellungen")).json()
    assert vorher["lautstaerke_max"] == 40

    klang = (await hochladen(client, "Glocke", "klang")).json()
    neu = {
        **vorher,
        "lautstaerke_max": 30,
        "knoepfe": [{"nummer": 1, "farbe": "#00aaff", "klang": klang["id"]}],
    }
    antwort = await client.put("/kinderzimmer/einstellungen", json=neu)

    assert antwort.status_code == 200, antwort.text
    gelesen = (await client.get("/kinderzimmer/einstellungen")).json()
    assert gelesen["lautstaerke_max"] == 30
    assert gelesen["knoepfe"][0] == {
        "nummer": 1,
        "farbe": "#00AAFF",
        "klang": klang["id"],
        "stimme": None,
        "symbol": None,
    }


async def test_geplantes_spiel_laesst_sich_nicht_einschalten(client: AsyncClient) -> None:
    werte = (await client.get("/kinderzimmer/einstellungen")).json()
    werte["spiele_aktiv"] = ["licht-und-klang", "farben"]

    antwort = await client.put("/kinderzimmer/einstellungen", json=werte)

    assert antwort.status_code == 422
    assert "Finde etwas Rotes" in antwort.json()["detail"]


async def test_knopf_mit_unbekannter_aufnahme_wird_abgelehnt(client: AsyncClient) -> None:
    werte = (await client.get("/kinderzimmer/einstellungen")).json()
    werte["knoepfe"] = [
        {"nummer": 1, "farbe": "#FFB000", "klang": "00000000-0000-0000-0000-000000000000"}
    ]

    antwort = await client.put("/kinderzimmer/einstellungen", json=werte)

    assert antwort.status_code == 422


# --- Aufnahmen -----------------------------------------------------------------


async def test_aufnahme_hochladen_anhoeren_umbenennen(client: AsyncClient) -> None:
    daten = wav(2.0)
    angelegt = await hochladen(client, daten=daten)

    assert angelegt.status_code == 201, angelegt.text
    eintrag = angelegt.json()
    assert eintrag["dauer_ms"] == 2000
    assert eintrag["bytes"] == len(daten)

    datei = await client.get(f"/kinderzimmer/aufnahmen/{eintrag['id']}/datei")
    assert datei.status_code == 200
    assert datei.headers["content-type"] == "audio/wav"
    assert datei.content == daten

    umbenannt = await client.put(
        f"/kinderzimmer/aufnahmen/{eintrag['id']}", json={"titel": "  Oma  ", "art": "stimme"}
    )
    assert umbenannt.json()["titel"] == "Oma"


async def test_falsches_format_wird_mit_grund_abgelehnt(client: AsyncClient) -> None:
    antwort = await hochladen(client, daten=wav(rate=44100))

    assert antwort.status_code == 422
    assert "22050" in antwort.json()["detail"]


async def test_doppelter_titel_wird_abgelehnt(client: AsyncClient) -> None:
    await hochladen(client, "Oma")

    antwort = await hochladen(client, "Oma")

    assert antwort.status_code == 409
    assert "Namen" in antwort.json()["detail"]


async def test_benutzte_aufnahme_bleibt(client: AsyncClient) -> None:
    aufnahme = (await hochladen(client)).json()
    await client.post(
        "/kinderzimmer/figuren", json={"uid": UID, "name": "Oma", "stimme": aufnahme["id"]}
    )

    antwort = await client.delete(f"/kinderzimmer/aufnahmen/{aufnahme['id']}")

    assert antwort.status_code == 409
    assert "Figur „Oma“" in antwort.json()["detail"]


async def test_unbenutzte_aufnahme_geht(client: AsyncClient) -> None:
    aufnahme = (await hochladen(client)).json()

    assert (await client.delete(f"/kinderzimmer/aufnahmen/{aufnahme['id']}")).status_code == 204
    assert (await client.get(f"/kinderzimmer/aufnahmen/{aufnahme['id']}/datei")).status_code == 404


# --- Figuren -------------------------------------------------------------------


async def test_figur_anlegen_aendern_loeschen(client: AsyncClient) -> None:
    angelegt = await client.post(
        "/kinderzimmer/figuren",
        json={"uid": "04:a1:b2:c3:d4:e5:f6", "name": "Kuh", "art": "tier", "farbe": "rot"},
    )
    assert angelegt.status_code == 201, angelegt.text
    figur = angelegt.json()
    assert figur["uid"] == UID

    geaendert = await client.put(
        f"/kinderzimmer/figuren/{figur['id']}",
        json={"uid": UID, "name": "Rote Kuh", "art": "tier", "farbe": "rot"},
    )
    assert geaendert.json()["name"] == "Rote Kuh"

    assert (await client.delete(f"/kinderzimmer/figuren/{figur['id']}")).status_code == 204
    assert (await client.get("/kinderzimmer/figuren")).json() == []


async def test_doppelte_uid_wird_beim_namen_genannt(client: AsyncClient) -> None:
    await client.post("/kinderzimmer/figuren", json={"uid": UID, "name": "Kuh"})

    antwort = await client.post("/kinderzimmer/figuren", json={"uid": UID, "name": "Schaf"})

    assert antwort.status_code == 409
    assert "UID" in antwort.json()["detail"]


async def test_falsche_uid_nennt_das_problem(client: AsyncClient) -> None:
    antwort = await client.post("/kinderzimmer/figuren", json={"uid": "123", "name": "Kuh"})

    assert antwort.status_code == 422


async def test_unbekannte_figur_ergibt_404(client: AsyncClient) -> None:
    antwort = await client.delete("/kinderzimmer/figuren/00000000-0000-0000-0000-000000000000")

    assert antwort.status_code == 404


# --- Geraet --------------------------------------------------------------------


async def test_geraet_holt_manifest_und_dateien(client: AsyncClient) -> None:
    aufnahme = (await hochladen(client)).json()
    unbenutzt = (await hochladen(client, "Unbenutzt")).json()
    await client.post(
        "/kinderzimmer/figuren", json={"uid": UID, "name": "Oma", "stimme": aufnahme["id"]}
    )
    token = (await geraet(client))["token"]

    manifest = await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))

    assert manifest.status_code == 200, manifest.text
    daten = manifest.json()
    assert daten["format"] == 1
    assert daten["figuren"][0]["stimme"] == aufnahme["id"]
    # Auch die unbenutzte: am Elternpult laesst sie sich auf einen Knopf legen.
    assert {d["id"] for d in daten["dateien"]} == {aufnahme["id"], unbenutzt["id"]}
    assert {d["titel"] for d in daten["dateien"]} == {"Oma sagt Hallo", "Unbenutzt"}
    assert daten["stand"] == (await client.get("/kinderzimmer/")).json()["stand"]

    datei = await client.get(
        f"/kinderzimmer/geraet/dateien/{aufnahme['id']}", headers=bearer(token)
    )
    assert datei.status_code == 200
    assert datei.headers["etag"] == f'"{aufnahme["sha256"]}"'


async def test_falsches_token_kommt_nicht_hinein(client: AsyncClient) -> None:
    await geraet(client)

    antwort = await client.get("/kinderzimmer/geraet/stand", headers=bearer("geraten"))

    assert antwort.status_code == 401
    assert "Gerätetoken" in antwort.json()["detail"]


async def test_ereignisse_kommen_an_und_doppeltes_geht_unter(client: AsyncClient) -> None:
    await client.post("/kinderzimmer/figuren", json={"uid": UID, "name": "Oma"})
    token = (await geraet(client))["token"]
    sendung = {
        "start": 3,
        "jetzt_ms": 10000,
        "firmware": "0.1.0",
        "stand": "alt",
        "ereignisse": [
            {"nr": 1, "ms": 1000, "art": "start"},
            {"nr": 2, "ms": 4000, "art": "knopf", "knopf": 1},
            {"nr": 3, "ms": 5000, "art": "figur_auf", "uid": "04:a1:b2:c3:d4:e5:f6"},
            {"nr": 4, "ms": 6000, "art": "figur_auf", "uid": "04FFFFFF"},
        ],
    }

    erste = await client.post(
        "/kinderzimmer/geraet/ereignisse", json=sendung, headers=bearer(token)
    )
    zweite = await client.post(
        "/kinderzimmer/geraet/ereignisse", json=sendung, headers=bearer(token)
    )

    assert erste.status_code == 200, erste.text
    assert erste.json()["neu"] == 4
    assert zweite.json() == {"neu": 0, "doppelt": 4, "stand": erste.json()["stand"]}

    texte = [e["text"] for e in (await client.get("/kinderzimmer/protokoll")).json()]
    assert "„Oma“ aufgelegt" in texte
    assert "Knopf 1 gedrückt" in texte
    assert "Unbekannte Figur 04FFFFFF aufgelegt" in texte

    unbekannt = (await client.get("/kinderzimmer/figuren/unbekannt")).json()
    assert [u["uid"] for u in unbekannt] == ["04FFFFFF"]

    eintrag = (await client.get("/kinderzimmer/geraete")).json()[0]
    assert eintrag["firmware"] == "0.1.0"
    assert eintrag["stand_aktuell"] is False
    assert eintrag["zuletzt_gesehen"] is not None


async def test_neues_token_sperrt_das_alte_aus(client: AsyncClient) -> None:
    angelegt = await geraet(client)

    neu = await client.post(f"/kinderzimmer/geraete/{angelegt['id']}/token")

    assert neu.status_code == 200
    alt = await client.get("/kinderzimmer/geraet/stand", headers=bearer(angelegt["token"]))
    assert alt.status_code == 401
    jetzt = await client.get("/kinderzimmer/geraet/stand", headers=bearer(neu.json()["token"]))
    assert jetzt.status_code == 200


async def test_geraet_entfernen(client: AsyncClient) -> None:
    angelegt = await geraet(client)

    assert (await client.delete(f"/kinderzimmer/geraete/{angelegt['id']}")).status_code == 204
    assert (await client.get("/kinderzimmer/geraete")).json() == []
    weg = await client.delete(f"/kinderzimmer/geraete/{angelegt['id']}")
    assert weg.status_code == 404


async def test_doppelter_geraetename(client: AsyncClient) -> None:
    await geraet(client)

    antwort = await client.post("/kinderzimmer/geraete", json={"name": "Spielkiste"})

    assert antwort.status_code == 409


# --- Tagebuch ------------------------------------------------------------------


async def test_tagebuch(client: AsyncClient) -> None:
    angelegt = await client.post(
        "/kinderzimmer/tagebuch",
        json={"datum": "2026-11-20", "text": "  Hat zum ersten Mal den Knopf selbst gedrückt. "},
    )
    assert angelegt.status_code == 201
    assert angelegt.json()["text"] == "Hat zum ersten Mal den Knopf selbst gedrückt."

    liste = (await client.get("/kinderzimmer/tagebuch")).json()
    assert len(liste) == 1

    entfernt = await client.delete(f"/kinderzimmer/tagebuch/{liste[0]['id']}")
    assert entfernt.status_code == 204
    weg = await client.delete(f"/kinderzimmer/tagebuch/{liste[0]['id']}")
    assert weg.status_code == 404


async def test_leerer_tagebucheintrag_wird_abgelehnt(client: AsyncClient) -> None:
    antwort = await client.post(
        "/kinderzimmer/tagebuch", json={"datum": "2026-11-20", "text": "  "}
    )

    assert antwort.status_code == 422


# --- Symbole auf den Knoepfen ----------------------------------------------------


async def symbol_anlegen(
    client: AsyncClient, name: str, klang: str | None = None
) -> dict[str, Any]:
    antwort = await client.post("/kinderzimmer/symbole", json={"name": name, "klang": klang})
    assert antwort.status_code == 201, antwort.text
    return dict(antwort.json())


async def test_symbol_anlegen_aendern_loeschen(client: AsyncClient) -> None:
    muh = (await hochladen(client, "Muh", "klang")).json()
    kuh = await symbol_anlegen(client, "Kuh", muh["id"])
    assert kuh["art"] == "tier"

    geaendert = await client.put(
        f"/kinderzimmer/symbole/{kuh['id']}", json={"name": "Rote Kuh", "klang": muh["id"]}
    )
    assert geaendert.json()["name"] == "Rote Kuh"
    assert [s["name"] for s in (await client.get("/kinderzimmer/symbole")).json()] == ["Rote Kuh"]

    assert (await client.delete(f"/kinderzimmer/symbole/{kuh['id']}")).status_code == 204
    assert (await client.delete(f"/kinderzimmer/symbole/{kuh['id']}")).status_code == 404


async def test_doppelter_symbolname(client: AsyncClient) -> None:
    await symbol_anlegen(client, "Kuh")

    antwort = await client.post("/kinderzimmer/symbole", json={"name": "Kuh"})

    assert antwort.status_code == 409


async def test_symbol_mit_unbekanntem_klang(client: AsyncClient) -> None:
    antwort = await client.post(
        "/kinderzimmer/symbole",
        json={"name": "Kuh", "klang": "00000000-0000-0000-0000-000000000000"},
    )

    assert antwort.status_code == 422


async def test_symbol_auf_knopf_klingt_am_geraet(client: AsyncClient) -> None:
    muh = (await hochladen(client, "Muh", "klang")).json()
    kuh = await symbol_anlegen(client, "Kuh", muh["id"])
    werte = (await client.get("/kinderzimmer/einstellungen")).json()
    werte["knoepfe"] = [{"nummer": 1, "farbe": "#FF69B4", "klang": None, "symbol": kuh["id"]}]
    assert (await client.put("/kinderzimmer/einstellungen", json=werte)).status_code == 200
    token = (await geraet(client))["token"]

    manifest = (await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))).json()

    knopf = manifest["einstellungen"]["knoepfe"][0]
    assert knopf["klang"] == muh["id"]
    assert knopf["symbol"] == "Kuh"
    assert [d["id"] for d in manifest["dateien"]] == [muh["id"]]

    # Liegt die Kuh noch auf dem Knopf, bleiben Symbol und sein Klang.
    weg = await client.delete(f"/kinderzimmer/symbole/{kuh['id']}")
    assert weg.status_code == 409
    assert "Knopf 1" in weg.json()["detail"]
    klang_weg = await client.delete(f"/kinderzimmer/aufnahmen/{muh['id']}")
    assert klang_weg.status_code == 409
    assert "Symbol „Kuh“" in klang_weg.json()["detail"]


async def test_unbekanntes_symbol_auf_knopf(client: AsyncClient) -> None:
    werte = (await client.get("/kinderzimmer/einstellungen")).json()
    werte["knoepfe"] = [
        {"nummer": 1, "farbe": "#FF69B4", "symbol": "00000000-0000-0000-0000-000000000000"}
    ]

    antwort = await client.put("/kinderzimmer/einstellungen", json=werte)

    assert antwort.status_code == 422


async def test_mischen_verteilt_neu_und_speichert(client: AsyncClient) -> None:
    kuh = await symbol_anlegen(client, "Kuh")
    hund = await symbol_anlegen(client, "Hund")
    werte = (await client.get("/kinderzimmer/einstellungen")).json()
    werte["knoepfe"] = [
        {"nummer": 1, "farbe": "#FF69B4", "symbol": kuh["id"]},
        {"nummer": 2, "farbe": "#1E90FF", "symbol": hund["id"]},
        {"nummer": 3, "farbe": "#FF69B4"},
    ]
    await client.put("/kinderzimmer/einstellungen", json=werte)

    antwort = await client.post("/kinderzimmer/einstellungen/mischen")

    assert antwort.status_code == 200, antwort.text
    neu = {k["symbol"]: k["nummer"] for k in antwort.json()["knoepfe"] if k["symbol"]}
    assert set(neu) == {kuh["id"], hund["id"]}
    assert neu[kuh["id"]] != 1
    assert neu[hund["id"]] != 2
    gelesen = (await client.get("/kinderzimmer/einstellungen")).json()
    assert gelesen["knoepfe"] == antwort.json()["knoepfe"]
    assert [k["farbe"] for k in gelesen["knoepfe"]] == ["#FF69B4", "#1E90FF", "#FF69B4"]


async def test_mischen_ohne_symbole(client: AsyncClient) -> None:
    antwort = await client.post("/kinderzimmer/einstellungen/mischen")

    assert antwort.status_code == 422
    assert "kein Knopf" in antwort.json()["detail"]


async def test_belegung_vom_elternpult_kommt_in_die_einstellungen(client: AsyncClient) -> None:
    """Am Pult legt jemand Mama auf Knopf 2 beim Spiel Stimmen. Die Box
    meldet das wie jedes Ereignis - danach steht es auf der Website, und der
    naechste Abgleich ueberschreibt es nicht."""
    mama = (await hochladen(client, titel="Mama sagt Hallo")).json()
    await client.put(
        "/kinderzimmer/einstellungen",
        json={"knoepfe": [{"nummer": 1}, {"nummer": 2}]},
    )
    token = (await geraet(client))["token"]
    stand_vorher = (await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))).json()[
        "stand"
    ]
    sendung = {
        "start": 4,
        "jetzt_ms": 9000,
        "ereignisse": [
            {
                "nr": 7,
                "ms": 8000,
                "art": "belegung",
                "spiel": "stimmen",
                "knopf": 2,
                "aufnahme": mama["id"],
            }
        ],
    }

    antwort = await client.post(
        "/kinderzimmer/geraet/ereignisse", json=sendung, headers=bearer(token)
    )

    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["stand"] != stand_vorher
    knoepfe = (await client.get("/kinderzimmer/einstellungen")).json()["knoepfe"]
    assert [k["stimme"] for k in knoepfe] == [None, mama["id"]]
    manifest = (await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))).json()
    assert manifest["einstellungen"]["knoepfe"][1]["stimme"] == mama["id"]
    texte = [e["text"] for e in (await client.get("/kinderzimmer/protokoll")).json()]
    assert "Knopf 2 bei „Vertraute Stimmen“ belegt: „Mama sagt Hallo“" in texte

    # Dieselbe Sendung noch einmal, nachdem auf der Website umgestellt wurde:
    # das Doppelte darf die neuere Wahl nicht zuruecksetzen.
    await client.put(
        "/kinderzimmer/einstellungen",
        json={"knoepfe": [{"nummer": 1}, {"nummer": 2}]},
    )
    await client.post("/kinderzimmer/geraet/ereignisse", json=sendung, headers=bearer(token))
    knoepfe = (await client.get("/kinderzimmer/einstellungen")).json()["knoepfe"]
    assert knoepfe[1]["stimme"] is None


async def test_plaettchen_vom_elternpult_wird_umgesteckt(client: AsyncClient) -> None:
    """Am Pult steckt jemand die Kuh von Knopf 1 auf Knopf 2. Danach steht
    sie auf der Website auf Knopf 2, und die Box bekommt die Plaettchen samt
    Klang, um selbst umschalten zu koennen."""
    muh = (await hochladen(client, "Muh", "klang")).json()
    lob = (await hochladen(client, titel="Toll gemacht")).json()
    kuh = await symbol_anlegen(client, "Kuh", muh["id"])
    antwort = await client.put(
        "/kinderzimmer/einstellungen",
        json={
            "knoepfe": [{"nummer": 1, "symbol": kuh["id"]}, {"nummer": 2}],
            "lob": lob["id"],
            "spiele_aktiv": ["licht-und-klang", "finden"],
        },
    )
    assert antwort.status_code == 200, antwort.text
    token = (await geraet(client))["token"]
    manifest = (await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))).json()
    assert manifest["symbole"] == [{"id": kuh["id"], "name": "Kuh", "klang": muh["id"]}]
    assert manifest["einstellungen"]["lob"] == lob["id"]
    assert manifest["einstellungen"]["knoepfe"][0]["plaettchen"] == kuh["id"]

    sendung = {
        "start": 5,
        "jetzt_ms": 9000,
        "ereignisse": [
            {"nr": 3, "ms": 8000, "art": "plaettchen", "knopf": 2, "symbol": kuh["id"]},
            {"nr": 4, "ms": 8500, "art": "frage", "knopf": 2, "symbol": kuh["id"]},
        ],
    }
    antwort = await client.post(
        "/kinderzimmer/geraet/ereignisse", json=sendung, headers=bearer(token)
    )

    assert antwort.status_code == 200, antwort.text
    knoepfe = (await client.get("/kinderzimmer/einstellungen")).json()["knoepfe"]
    assert [k["symbol"] for k in knoepfe] == [None, kuh["id"]]
    texte = [e["text"] for e in (await client.get("/kinderzimmer/protokoll")).json()]
    assert "Plättchen „Kuh“ auf Knopf 2 gesteckt" in texte
    assert "Gefragt: Wo ist „Kuh“?" in texte

    # Das Lob ist in Gebrauch und laesst sich nicht loeschen.
    weg = await client.delete(f"/kinderzimmer/aufnahmen/{lob['id']}")
    assert weg.status_code == 409


# --- Lieder ---------------------------------------------------------------------


async def test_ein_lied_wird_zum_mp3_und_geht_so_aufs_geraet(client: AsyncClient) -> None:
    roh = wav(2.0, rate=24000)

    antwort = await hochladen(client, "Zähneputzlied", "lied", roh)

    assert antwort.status_code == 201, antwort.text
    lied = antwort.json()
    assert (lied["art"], lied["dauer_ms"]) == ("lied", 2000)
    assert lied["bytes"] < len(roh) / 4
    ton = await client.get(f"/kinderzimmer/aufnahmen/{lied['id']}/datei")
    assert ton.headers["content-type"] == "audio/mpeg"
    assert len(ton.content) == lied["bytes"]

    token = (await geraet(client))["token"]
    manifest = (await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))).json()
    (datei,) = manifest["dateien"]
    assert (datei["typ"], datei["sha256"]) == ("mp3", lied["sha256"])
    holen = await client.get(f"/kinderzimmer/geraet/dateien/{lied['id']}", headers=bearer(token))
    assert holen.headers["content-type"] == "audio/mpeg"


async def test_ein_lied_kommt_mit_24000_hz(client: AsyncClient) -> None:
    antwort = await hochladen(client, "Zähneputzlied", "lied", wav(2.0, rate=22050))

    assert antwort.status_code == 422


async def test_ein_lied_bleibt_ein_lied(client: AsyncClient) -> None:
    lied = (await hochladen(client, "Zähneputzlied", "lied", wav(1.0, rate=24000))).json()

    antwort = await client.put(
        f"/kinderzimmer/aufnahmen/{lied['id']}", json={"titel": "Putzen", "art": "klang"}
    )

    assert antwort.status_code == 422
    assert "Lied" in antwort.json()["detail"]


async def test_eine_figur_spielt_ein_lied(client: AsyncClient) -> None:
    lied = (await hochladen(client, "Zähneputzlied", "lied", wav(1.0, rate=24000))).json()

    antwort = await client.post(
        "/kinderzimmer/figuren",
        json={"uid": UID, "name": "Zahnbürste", "art": "ritual", "klang": lied["id"]},
    )

    assert antwort.status_code == 201, antwort.text
    loeschen = await client.delete(f"/kinderzimmer/aufnahmen/{lied['id']}")
    assert loeschen.status_code == 409


# --- Abgleich ohne Download -----------------------------------------------------


async def test_mit_aktuellem_stand_kommt_kein_manifest(client: AsyncClient) -> None:
    token = (await geraet(client))["token"]
    erstes = await client.get("/kinderzimmer/geraet/stand", headers=bearer(token))
    stand = erstes.json()["stand"]
    assert erstes.headers["etag"] == f'"{stand}"'

    gleich = await client.get(
        "/kinderzimmer/geraet/stand", headers={**bearer(token), "If-None-Match": f'"{stand}"'}
    )
    assert (gleich.status_code, gleich.content) == (304, b"")

    await hochladen(client, "Muh", "klang")
    neu = await client.get(
        "/kinderzimmer/geraet/stand", headers={**bearer(token), "If-None-Match": f'"{stand}"'}
    )
    assert neu.status_code == 200
    assert neu.json()["stand"] != stand
