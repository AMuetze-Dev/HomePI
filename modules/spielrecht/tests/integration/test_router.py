"""Der Router gegen eine echte Datenbank.

Drei Arten von Aufrufern: der Trainer (nutzer), ein Verwalter, der nicht der
Pruefdienst ist, und der Pruefdienst. Die wichtigsten Tests hier sind die,
in denen jemand etwas **nicht** sieht.

    HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
        uv run pytest -m 'not smoke'
"""

from __future__ import annotations

import time
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

KENNUNG = "02TK7M5HIG000000VS5489B3VVDH3E4E"
LINK = f"https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/{KENNUNG}"


async def _zugang(c: AsyncClient) -> None:
    antwort = await c.put("/spielrecht/zugang", json={"benutzer": "verein01", "passwort": "geheim"})
    assert antwort.status_code == 200, antwort.text


async def _mannschaft(c: AsyncClient, name: str = "SV Muster 2", **mehr: Any) -> dict[str, Any]:
    antwort = await c.post("/spielrecht/mannschaften", json={"name": name, **mehr})
    assert antwort.status_code == 201, antwort.text
    return dict(antwort.json())


async def _spiel(c: AsyncClient, mannschaft_id: str, link: str = LINK) -> dict[str, Any]:
    antwort = await c.post(f"/spielrecht/mannschaften/{mannschaft_id}/spiele", json={"link": link})
    assert antwort.status_code == 201, antwort.text
    return dict(antwort.json())


async def _pruefung_vorbereitet(c: AsyncClient) -> tuple[dict, dict, dict]:
    await _zugang(c)
    mannschaft = await _mannschaft(c, spieltage=26)
    spiel = await _spiel(c, mannschaft["id"])
    antwort = await c.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")
    assert antwort.status_code == 201, antwort.text
    return mannschaft, spiel, antwort.json()


ERGEBNIS = {
    "spiel": {
        "kennung": KENNUNG,
        "heim": "SV Muster 2",
        "gast": "FC Probe",
        "datum": "2099-12-13",
        "uhrzeit": "14:00",
        "spieltag": 15,
        "spielklasse": "Kreisoberliga",
        "wettbewerb": "Meisterschaft",
    },
    "spieler": [
        {"name": "Muster, Max", "pass_nr": "1", "trikot": "1", "aufstellung": "startelf"},
        {"name": "Probe, Paul", "pass_nr": "2", "trikot": "14", "aufstellung": "bank"},
    ],
    "befunde": [
        {
            "regel": "stammspieler_wartefrist",
            "regelname": "Einsatz vor Ablauf der Wartefrist",
            "schwere": "kritisch",
            "paragraf": "§ 68 (2) a) SpO SFV",
            "text": "Probe, Paul spielte am 10.12.2026 in einer höheren Mannschaft",
            "person": "Probe, Paul",
            "pass_nr": "2",
        }
    ],
    "regeln": [
        {
            "schluessel": "stammspieler_wartefrist",
            "name": "Einsatz vor Ablauf der Wartefrist",
            "paragraf": "§ 68 (2) a) SpO SFV",
            "beschreibung": "…",
            "schwere": "kritisch",
        }
    ],
    "hoehere": ["SV Muster"],
    "vorschlag_hoehere": ["SV Muster"],
}


# ── Erstzustand und Zugang ────────────────────────────────────────────────


async def test_leerer_ueberblick(client: AsyncClient) -> None:
    daten = (await client.get("/spielrecht/")).json()

    assert daten["zugang"] is None
    assert daten["mannschaften"] == []
    assert daten["auftraege"] == []
    herren = next(k for k in daten["altersklassen"] if k["schluessel"] == "herren")
    assert herren["freigegeben"]


async def test_zugang_nennt_nie_das_passwort(client: AsyncClient) -> None:
    await _zugang(client)

    daten = (await client.get("/spielrecht/")).json()
    assert daten["zugang"] == "verein01"
    assert "geheim" not in str(daten)


async def test_zugang_entfernen(client: AsyncClient) -> None:
    await _zugang(client)

    assert (await client.delete("/spielrecht/zugang")).status_code == 204
    assert (await client.get("/spielrecht/")).json()["zugang"] is None


# ── Mannschaften ──────────────────────────────────────────────────────────


async def test_mannschaft_anlegen_und_doppelt(client: AsyncClient) -> None:
    angelegt = await _mannschaft(client, "  SV  Muster 2 ")

    assert angelegt["name"] == "SV Muster 2"
    assert angelegt["hoehere_bestaetigt"] is False
    doppelt = await client.post("/spielrecht/mannschaften", json={"name": "SV Muster 2"})
    assert doppelt.status_code == 409
    assert "problem+json" in doppelt.headers["content-type"]


async def test_jugend_ist_noch_gesperrt(client: AsyncClient) -> None:
    antwort = await client.post(
        "/spielrecht/mannschaften", json={"name": "SV Muster A1", "altersklasse": "a_junioren"}
    )

    assert antwort.status_code == 422
    assert "Jugend" in antwort.json()["detail"]


async def test_hoehere_bestaetigen(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)

    antwort = await client.patch(
        f"/spielrecht/mannschaften/{mannschaft['id']}",
        json={"hoehere": ["SV Muster", "SV Muster 2"], "hoehere_bestaetigt": True},
    )

    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["hoehere"] == ["SV Muster"]
    assert antwort.json()["hoehere_bestaetigt"] is True


async def test_geaenderte_liste_ohne_bestaetigung_ist_unbestaetigt(client: AsyncClient) -> None:
    """Wer die Liste aendert, ohne zu bestaetigen, hat sie nicht bestaetigt."""
    mannschaft = await _mannschaft(client)
    pfad = f"/spielrecht/mannschaften/{mannschaft['id']}"
    await client.patch(pfad, json={"hoehere": ["SV Muster"], "hoehere_bestaetigt": True})

    antwort = await client.patch(pfad, json={"hoehere": ["SV Muster", "SV Muster 1"]})

    assert antwort.json()["hoehere_bestaetigt"] is False


async def test_mannschaft_loeschen_nimmt_die_spiele_mit(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)
    await _spiel(client, mannschaft["id"])

    assert (await client.delete(f"/spielrecht/mannschaften/{mannschaft['id']}")).status_code == 204
    daten = (await client.get("/spielrecht/")).json()
    assert daten["mannschaften"] == []
    assert daten["spiele"] == []


# ── Spiele ────────────────────────────────────────────────────────────────


async def test_spiel_per_link(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)

    spiel = await _spiel(client, mannschaft["id"])

    assert spiel["kennung"] == KENNUNG
    assert spiel["mannschaft_id"] == mannschaft["id"]
    assert spiel["pruefung"] is None
    doppelt = await client.post(
        f"/spielrecht/mannschaften/{mannschaft['id']}/spiele", json={"link": KENNUNG}
    )
    assert doppelt.status_code == 409


async def test_dasselbe_spiel_fuer_zwei_eigene_mannschaften(client: AsyncClient) -> None:
    """Klare Trennung: dasselbe Spiel kann es je Mannschaft einmal geben."""
    erste = await _mannschaft(client, "SV Muster 2")
    zweite = await _mannschaft(client, "SV Muster 3")

    await _spiel(client, erste["id"])
    await _spiel(client, zweite["id"])

    assert len((await client.get("/spielrecht/")).json()["spiele"]) == 2


async def test_unbrauchbarer_link(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)

    antwort = await client.post(
        f"/spielrecht/mannschaften/{mannschaft['id']}/spiele", json={"link": "irgendwas"}
    )

    assert antwort.status_code == 422
    assert "Spielkennung" in antwort.json()["detail"]


async def test_pruefen_ohne_zugang(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)
    spiel = await _spiel(client, mannschaft["id"])

    antwort = await client.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")

    assert antwort.status_code == 409
    assert "Zugang" in antwort.json()["detail"]


async def test_zweimal_pruefen_ist_ein_auftrag(client: AsyncClient) -> None:
    _, spiel, auftrag = await _pruefung_vorbereitet(client)

    noch = await client.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")

    assert noch.json()["id"] == auftrag["id"]


# ── Der ganze Weg ─────────────────────────────────────────────────────────


async def test_warten_findet_auch_einen_auftrag_ohne_weckruf(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    """Der Weckruf kommt vor dem Commit. Holt ein wartender Pruefdienst ihn
    zu frueh ab, sieht er nichts - und darf dann nicht bis zum Ende seiner
    Wartezeit schlafen. Beim Durchklicken waren das neun Sekunden."""
    from homepi_spielrecht import speicher

    _, _, auftrag = await _pruefung_vorbereitet(client)
    speicher.PRUEFDIENST.vielleicht_arbeit = False

    beginn = time.monotonic()
    offen = (await pruefdienst.get("/spielrecht/auftraege/offen", params={"warten": 6})).json()

    assert offen["id"] == auftrag["id"]
    assert time.monotonic() - beginn < 2.5


async def test_pruefung_von_anfang_bis_ende(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    mannschaft, _, auftrag = await _pruefung_vorbereitet(client)

    offen = (await pruefdienst.get("/spielrecht/auftraege/offen")).json()
    assert offen["id"] == auftrag["id"]
    assert offen["art"] == "pruefung"
    assert offen["angaben"]["mannschaft"] == {
        "name": "SV Muster 2",
        "altersklasse": "maenner",
        "spieltage": 26,
        "hoehere": None,
    }
    assert offen["angaben"]["spiel"]["kennung"] == KENNUNG

    konto = offen["konto"]
    zugang = await pruefdienst.post("/spielrecht/zugang/abholen", params={"konto": konto})
    assert zugang.json() == {"benutzer": "verein01", "passwort": "geheim"}

    schritt = await pruefdienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/fortschritt",
        json={"schritt": "Aufstellung lesen", "fortschritt": 40},
    )
    assert schritt.json()["zustand"] == "laeuft"
    stand = (await client.get(f"/spielrecht/auftraege/{auftrag['id']}")).json()
    assert stand["schritt"] == "Aufstellung lesen"

    eingespielt = await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/ergebnis", json={**ERGEBNIS, "entwurf": True}
    )
    assert eingespielt.status_code == 204, eingespielt.text
    await pruefdienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )

    daten = (await client.get("/spielrecht/")).json()
    assert daten["spiele"][0]["pruefung"]["entwurf"] is True
    gelesen = daten["spiele"][0]
    assert gelesen["heim"] == "SV Muster 2"
    assert gelesen["spieltag"] == 15
    pruefung = gelesen["pruefung"]
    assert pruefung["gesamt"] == "nicht_zulaessig"
    assert pruefung["vorlaeufig"] is True
    assert pruefung["hoehere"] == ["SV Muster"]
    assert [s["urteil"] for s in pruefung["spieler"]] == [
        "spielberechtigt",
        "nicht_spielberechtigt",
    ]
    assert pruefung["spieler"][1]["hinweis"] == "Darf nicht eingewechselt werden."
    assert pruefung["spieler"][1]["befunde"][0]["paragraf"] == "§ 68 (2) a) SpO SFV"
    assert pruefung["regeln"][0]["schluessel"] == "stammspieler_wartefrist"
    assert daten["mannschaften"][0]["vorschlag"] == ["SV Muster"]
    assert daten["auftraege"][0]["zustand"] == "fertig"
    # Das Datum kam erst mit der Pruefung - jetzt ist es das naechste Spiel.
    assert daten["naechste"] == {mannschaft["id"]: gelesen["id"]}


async def test_bestaetigte_hoehere_gehen_mit(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    await _zugang(client)
    mannschaft = await _mannschaft(client)
    await client.patch(
        f"/spielrecht/mannschaften/{mannschaft['id']}",
        json={"hoehere": ["SV Muster"], "hoehere_bestaetigt": True},
    )
    spiel = await _spiel(client, mannschaft["id"])
    await client.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")

    offen = (await pruefdienst.get("/spielrecht/auftraege/offen")).json()

    assert offen["angaben"]["mannschaft"]["hoehere"] == ["SV Muster"]


async def test_spiele_holen(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    await _zugang(client)
    mannschaft = await _mannschaft(client)
    antwort = await client.post(f"/spielrecht/mannschaften/{mannschaft['id']}/abrufen")
    assert antwort.status_code == 201, antwort.text
    auftrag = antwort.json()
    assert auftrag["art"] == "spiele"

    eingespielt = await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/spiele",
        json={"spiele": [ERGEBNIS["spiel"], {**ERGEBNIS["spiel"], "kennung": "ANDERES1234"}]},
    )
    assert eingespielt.status_code == 204, eingespielt.text

    spiele = (await client.get("/spielrecht/")).json()["spiele"]
    assert sorted(s["kennung"] for s in spiele) == sorted([KENNUNG, "ANDERES1234"])


async def test_ergebnis_nur_fuer_pruefauftraege(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _zugang(client)
    mannschaft = await _mannschaft(client)
    auftrag = (await client.post(f"/spielrecht/mannschaften/{mannschaft['id']}/abrufen")).json()

    antwort = await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/ergebnis", json=ERGEBNIS
    )

    assert antwort.status_code == 409


async def test_abgeschlossener_auftrag_nimmt_kein_ergebnis(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, _, auftrag = await _pruefung_vorbereitet(client)
    await pruefdienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss",
        json={"zustand": "gescheitert", "meldung": "DFBnet nicht erreichbar"},
    )

    antwort = await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/ergebnis", json=ERGEBNIS
    )

    assert antwort.status_code == 409
    daten = (await client.get("/spielrecht/")).json()
    assert daten["auftraege"][0]["meldung"] == "DFBnet nicht erreichbar"


# ── Gegenpruefung ─────────────────────────────────────────────────────────

GEGNER = {
    "gegner": "FC Probe 2",
    "anzahl": 15,
    "befunde": [
        {
            "regel": "stammspieler_wartefrist",
            "regelname": "Einsatz vor Ablauf der Wartefrist",
            "schwere": "kritisch",
            "paragraf": "§ 68 (2) a) SpO SFV",
            "text": "Fremd, Fritz spielte zu früh wieder",
            "person": "Fremd, Fritz",
        }
    ],
    "hoehere": ["FC Probe"],
    "luecken": [],
}


async def _gespielt(
    c: AsyncClient, dienst: AsyncClient, datum: str = "2026-01-10"
) -> tuple[dict, dict]:
    """Ein Spiel mit Datum, wie es der Abruf liefert."""
    await _zugang(c)
    mannschaft = await _mannschaft(c, spieltage=26)
    auftrag = (await c.post(f"/spielrecht/mannschaften/{mannschaft['id']}/abrufen")).json()
    await dienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/spiele",
        json={"spiele": [{**ERGEBNIS["spiel"], "datum": datum}]},
    )
    await dienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )
    return mannschaft, (await c.get("/spielrecht/")).json()["spiele"][0]


async def test_gegner_pruefen_von_anfang_bis_ende(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    mannschaft, spiel = await _gespielt(client, pruefdienst)
    assert spiel["gegner"] is None

    antwort = await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")
    assert antwort.status_code == 201, antwort.text
    auftrag = antwort.json()
    assert auftrag["art"] == "gegner"

    eingespielt = await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/gegner", json=GEGNER
    )
    assert eingespielt.status_code == 204, eingespielt.text

    daten = (await client.get("/spielrecht/")).json()
    gelesen = daten["spiele"][0]
    assert gelesen["gegner"]["gesamt"] == "verstoss"
    assert gelesen["gegner"]["gegner"] == "FC Probe 2"
    assert gelesen["gegner"]["befunde"][0]["person"] == "Fremd, Fritz"
    assert gelesen["gegner"]["geprueft"]
    # Die eigene Pruefung und die eigene Mannschaft bleiben unberuehrt.
    assert gelesen["pruefung"] is None
    assert daten["mannschaften"][0]["vorschlag"] == []
    assert daten["mannschaften"][0]["id"] == mannschaft["id"]


async def test_nochmal_pruefen_ersetzt_das_ergebnis_des_gegners(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _gespielt(client, pruefdienst)
    for befunde in (GEGNER["befunde"], []):
        auftrag = (await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")).json()
        await pruefdienst.put(
            f"/spielrecht/auftraege/{auftrag['id']}/gegner", json={**GEGNER, "befunde": befunde}
        )
        await pruefdienst.post(
            f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
        )

    gelesen = (await client.get("/spielrecht/")).json()["spiele"][0]
    assert gelesen["gegner"]["gesamt"] == "sauber"


async def test_vor_dem_spiel_kein_gegner(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    _, spiel = await _gespielt(client, pruefdienst, "2099-12-13")

    antwort = await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")

    assert antwort.status_code == 409
    assert "Spieltag" in antwort.json()["detail"]


async def test_jedes_ergebnis_passt_nur_zu_seinem_auftrag(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _gespielt(client, pruefdienst)
    gegner = (await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")).json()
    eigene = (await client.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")).json()
    pfad = "/spielrecht/auftraege/{}/{}"

    falsch = [
        await pruefdienst.put(pfad.format(gegner["id"], "ergebnis"), json=ERGEBNIS),
        await pruefdienst.put(pfad.format(eigene["id"], "gegner"), json=GEGNER),
    ]

    assert [a.status_code for a in falsch] == [409, 409]


async def test_gegner_nur_fuer_den_trainer_des_spiels(
    client: AsyncClient, anderer: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _gespielt(client, pruefdienst)
    auftrag = (await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")).json()

    assert (await anderer.post(f"/spielrecht/spiele/{spiel['id']}/gegner")).status_code == 404
    eigenmaechtig = await client.put(f"/spielrecht/auftraege/{auftrag['id']}/gegner", json=GEGNER)
    assert eigenmaechtig.status_code == 403


async def test_mit_dem_spiel_geht_der_gegner(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    _, spiel = await _gespielt(client, pruefdienst)
    auftrag = (await client.post(f"/spielrecht/spiele/{spiel['id']}/gegner")).json()
    await pruefdienst.put(f"/spielrecht/auftraege/{auftrag['id']}/gegner", json=GEGNER)

    assert (await client.delete(f"/spielrecht/spiele/{spiel['id']}")).status_code == 204
    assert (await client.get("/spielrecht/")).json()["spiele"] == []


# ── Wer was nicht sieht ───────────────────────────────────────────────────


async def test_ein_anderer_trainer_sieht_nichts(client: AsyncClient, anderer: AsyncClient) -> None:
    mannschaft, spiel, auftrag = await _pruefung_vorbereitet(client)

    daten = (await anderer.get("/spielrecht/")).json()
    assert daten["mannschaften"] == []
    assert daten["spiele"] == []
    assert daten["zugang"] is None
    assert daten["auftraege"] == []
    assert (await anderer.get(f"/spielrecht/auftraege/{auftrag['id']}")).status_code == 404
    assert (await anderer.post(f"/spielrecht/spiele/{spiel['id']}/pruefen")).status_code == 404
    assert (await anderer.delete(f"/spielrecht/spiele/{spiel['id']}")).status_code == 404
    assert (
        await anderer.patch(f"/spielrecht/mannschaften/{mannschaft['id']}", json={"spieltage": 3})
    ).status_code == 404
    assert (
        await anderer.post(
            f"/spielrecht/mannschaften/{mannschaft['id']}/spiele", json={"link": LINK}
        )
    ).status_code == 404


async def test_ein_trainer_kommt_nicht_an_die_dienstwege(client: AsyncClient) -> None:
    _, _, auftrag = await _pruefung_vorbereitet(client)
    konto = auftrag["konto"]

    assert (
        await client.post("/spielrecht/zugang/abholen", params={"konto": konto})
    ).status_code == 403
    assert (
        await client.put(f"/spielrecht/auftraege/{auftrag['id']}/ergebnis", json=ERGEBNIS)
    ).status_code == 403
    assert (
        await client.post(
            f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
        )
    ).status_code == 403


async def test_ein_verwalter_ist_noch_nicht_der_pruefdienst(
    client: AsyncClient, chef: AsyncClient
) -> None:
    """Verwalter heisst nicht: sieht die Zugaenge der Trainer."""
    _, _, auftrag = await _pruefung_vorbereitet(client)

    assert (await chef.get("/spielrecht/auftraege/offen")).json() is None
    assert (
        await chef.post("/spielrecht/zugang/abholen", params={"konto": auftrag["konto"]})
    ).status_code == 403
    assert (await chef.get("/spielrecht/")).json()["spiele"] == []


async def test_der_pruefdienst_braucht_das_konto_fuer_den_zugang(pruefdienst: AsyncClient) -> None:
    antwort = await pruefdienst.post("/spielrecht/zugang/abholen")

    assert antwort.status_code == 403


async def test_spiel_loeschen(client: AsyncClient) -> None:
    mannschaft = await _mannschaft(client)
    spiel = await _spiel(client, mannschaft["id"])

    assert (await client.delete(f"/spielrecht/spiele/{spiel['id']}")).status_code == 204
    assert (await client.get("/spielrecht/")).json()["spiele"] == []


# ── Kaderplaner ───────────────────────────────────────────────────────────


def _kader(*spieler: tuple[str, str]) -> dict[str, Any]:
    return {
        "kennung": KENNUNG,
        "datum": "2099-12-13",
        "wappen": "id=W",
        "spieler": [
            {
                "playerIdCardNumber": p,
                "firstName": "Max",
                "lastName": n,
                "dateOfBirth": "2000-01-01",
                "einsaetze": [],
            }
            for p, n in spieler
        ],
        "spiele": [{"matchId": "M1"}],
    }


async def _geplant(c: AsyncClient, dienst: AsyncClient) -> tuple[dict, dict]:
    """Eine Mannschaft mit einem kommenden Spiel und ihrer Spielerliste."""
    mannschaft, spiel = await _gespielt(c, dienst, datum="2099-12-13")
    planer = (await c.post("/spielrecht/planer/kader")).json()
    auftrag = planer["mannschaften"][0]["auftrag"]
    assert auftrag["art"] == "kader"
    eingespielt = await dienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/kader",
        json=_kader(("0001-0001", "Muster"), ("0002-0002", "Probe")),
    )
    assert eingespielt.status_code == 204, eingespielt.text
    await dienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )
    return mannschaft, spiel


async def test_planer_erstzustand(client: AsyncClient) -> None:
    daten = (await client.get("/spielrecht/planer")).json()

    assert daten["mannschaften"] == []
    assert daten["spieler"] == []
    assert daten["spiele"] == []


async def test_spielerliste_holen(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    mannschaft, spiel = await _geplant(client, pruefdienst)

    daten = (await client.get("/spielrecht/planer")).json()

    assert [s["name"] for s in daten["spieler"]] == ["Muster, Max", "Probe, Max"]
    assert daten["spieler"][0]["mannschaften"] == [mannschaft["id"]]
    assert daten["spiele"][0]["id"] == spiel["id"]
    assert daten["mannschaften"][0]["kader"]["anzahl"] == 2
    # Das Geburtsdatum braucht nur die Regel.
    assert "2000-01-01" not in str(daten)


async def test_nochmal_holen_ersetzt_die_liste(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _geplant(client, pruefdienst)
    auftrag = (await client.post("/spielrecht/planer/kader")).json()["mannschaften"][0]["auftrag"]
    await pruefdienst.put(
        f"/spielrecht/auftraege/{auftrag['id']}/kader", json=_kader(("0003-0003", "Neu"))
    )

    daten = (await client.get("/spielrecht/planer")).json()
    assert [s["name"] for s in daten["spieler"]] == ["Neu, Max"]


async def test_laeuft_das_holen_schon_gibt_es_keinen_zweiten(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _gespielt(client, pruefdienst, datum="2099-12-13")
    eins = (await client.post("/spielrecht/planer/kader")).json()
    zwei = (await client.post("/spielrecht/planer/kader")).json()

    assert eins["mannschaften"][0]["auftrag"]["id"] == zwei["mannschaften"][0]["auftrag"]["id"]


async def test_ohne_spiele_keine_spielerliste(client: AsyncClient) -> None:
    await _zugang(client)
    await _mannschaft(client)

    antwort = await client.post("/spielrecht/planer/kader")

    assert antwort.status_code == 409
    assert "Spiele" in antwort.json()["detail"]


async def test_jede_mannschaft_bekommt_ihre_liste(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    eine, _ = await _gespielt(client, pruefdienst, datum="2099-12-13")
    andere = await _mannschaft(client, "SV Muster")
    ohne = await _mannschaft(client, "SV Muster 4")
    await _spiel(client, andere["id"])

    daten = (await client.post("/spielrecht/planer/kader")).json()

    je = {m["id"]: m for m in daten["mannschaften"]}
    assert je[eine["id"]]["auftrag"] and je[andere["id"]]["auftrag"]
    assert je[ohne["id"]]["auftrag"] is None


SIMULIERT = {
    "name": "Muster, Max",
    "u23": True,
    "ab": "2099-12-14",
    "mannschaften": [],
    "spiele": [],
}


async def _simulation(c: AsyncClient, spiel: dict, pass_nr: str = "0001-0001") -> Any:
    return await c.post(
        "/spielrecht/planer/simulation", json={"pass_nr": pass_nr, "spiele": [spiel["id"]]}
    )


async def test_simulation_von_anfang_bis_ende(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    mannschaft, spiel = await _geplant(client, pruefdienst)

    antwort = await _simulation(client, spiel)
    assert antwort.status_code == 201, antwort.text
    auftrag = antwort.json()
    assert auftrag["art"] == "simulation"
    # Im Ueberblick der Pruefung hat sie nichts zu suchen.
    ueberblick = (await client.get("/spielrecht/")).json()
    assert all(a["art"] != "simulation" for a in ueberblick["auftraege"])

    pfad = f"/spielrecht/auftraege/{auftrag['id']}/simulation"
    angaben = (await pruefdienst.get(pfad)).json()
    assert angaben["pass_nr"] == "0001-0001"
    assert angaben["gewaehlt"] == [spiel["id"]]
    (m,) = angaben["mannschaften"]
    assert (m["id"], m["altersklasse"], m["hoehere"]) == (mannschaft["id"], "maenner", None)
    assert m["kader"]["spieler"]["lastName"] == "Muster"
    assert "Probe" not in str(m["kader"]), "nur der eine Spieler geht hinaus"
    assert angaben["spiele"][0]["mannschaft_id"] == mannschaft["id"]

    ergebnis = {
        **SIMULIERT,
        "spiele": [
            {
                "id": spiel["id"],
                "befunde": [{"regel": "r", "schwere": "kritisch", "text": "Wartefrist"}],
                "liste": "ja",
                "stammspieler": None,
                "befreit": False,
                "frei_ab": "2099-12-19",
            }
        ],
        "mannschaften": [{"id": mannschaft["id"], "liste": "ja", "frei_ab": "2099-12-19"}],
    }
    assert (await pruefdienst.put(pfad, json=ergebnis)).status_code == 204
    await pruefdienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )

    ausgabe = (await client.get(f"/spielrecht/planer/simulation/{auftrag['id']}")).json()
    assert ausgabe["u23"] is True
    assert ausgabe["spiele"][0]["urteil"] == "nicht_spielberechtigt"
    assert ausgabe["spiele"][0]["frei_ab"] == "2099-12-19"
    assert ausgabe["mannschaften"][0]["mannschaft_id"] == mannschaft["id"]


async def test_abgeholt_ist_die_simulation_weg(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _geplant(client, pruefdienst)
    auftrag = (await _simulation(client, spiel)).json()
    pfad = f"/spielrecht/planer/simulation/{auftrag['id']}"
    await pruefdienst.put(f"/spielrecht/auftraege/{auftrag['id']}/simulation", json=SIMULIERT)
    await pruefdienst.post(
        f"/spielrecht/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )

    assert (await client.delete(pfad)).status_code == 204
    assert (await client.get(pfad)).status_code == 404
    assert (await client.get(f"/spielrecht/auftraege/{auftrag['id']}")).status_code == 404


async def test_eine_neue_simulation_raeumt_die_alte_weg(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _geplant(client, pruefdienst)
    alt = (await _simulation(client, spiel)).json()
    neu = (await _simulation(client, spiel)).json()

    assert (await client.get(f"/spielrecht/auftraege/{alt['id']}")).status_code == 404
    assert (await client.get(f"/spielrecht/auftraege/{neu['id']}")).status_code == 200


async def test_simulation_noch_ohne_ergebnis(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    _, spiel = await _geplant(client, pruefdienst)
    auftrag = (await _simulation(client, spiel)).json()

    antwort = await client.get(f"/spielrecht/planer/simulation/{auftrag['id']}")

    assert antwort.status_code == 404


async def test_unbekannter_spieler_im_planer(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    _, spiel = await _geplant(client, pruefdienst)

    antwort = await _simulation(client, spiel, "9999-9999")

    assert antwort.status_code == 404
    assert "Spielerliste" in antwort.json()["detail"]


async def test_fremde_sehen_weder_liste_noch_simulation(
    client: AsyncClient, anderer: AsyncClient, pruefdienst: AsyncClient
) -> None:
    _, spiel = await _geplant(client, pruefdienst)
    auftrag = (await _simulation(client, spiel)).json()

    assert (await anderer.get("/spielrecht/planer")).json()["spieler"] == []
    assert (await _simulation(anderer, spiel)).status_code == 404
    pfad = f"/spielrecht/planer/simulation/{auftrag['id']}"
    assert (await anderer.get(pfad)).status_code == 404
    assert (await anderer.delete(pfad)).status_code == 404
    intern = f"/spielrecht/auftraege/{auftrag['id']}/simulation"
    assert (await client.get(intern)).status_code == 403


async def test_mit_der_mannschaft_verschwindet_die_spielerliste(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    mannschaft, _ = await _geplant(client, pruefdienst)

    await client.delete(f"/spielrecht/mannschaften/{mannschaft['id']}")

    assert (await client.get("/spielrecht/planer")).json()["spieler"] == []
