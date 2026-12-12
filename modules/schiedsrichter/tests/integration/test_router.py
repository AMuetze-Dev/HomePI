"""Der Router gegen eine echte Datenbank.

    HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
        uv run pytest -m 'not smoke'
"""

from __future__ import annotations

import datetime as dt
import io
import time
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from pypdf import PdfReader

from homepi_schiedsrichter import dienst, strecke

pytestmark = pytest.mark.integration

MORGEN = (dt.date.today() + dt.timedelta(days=1)).isoformat()
GESTERN = (dt.date.today() - dt.timedelta(days=1)).isoformat()


def _spiel(kennung: str, datum: str = MORGEN, klasse: str = "Stadtliga A") -> dict[str, Any]:
    return {
        "kennung": kennung,
        "datum": datum,
        "uhrzeit": "11:00",
        "heim": "SG Gebergrund Goppeln",
        "gast": "Dresdner SC 1898 2",
        "spielklasse": klasse,
        "mannschaftsart": "Herren",
        "spielstaette": {
            "name": "SpA Wittgensdorfer Str.",
            "strasse": "Wittgensdorfer Str. 1",
            "plz": "01257",
            "ort": "Dresden",
        },
        "gespann": [
            {
                "rolle": "SR",
                "name": "Max Muster",
                "strasse": "A-Str. 1",
                "plz": "01067",
                "ort": "Dresden",
            },
            {
                "rolle": "SRA1",
                "name": "Paul Probe",
                "strasse": "B-Str. 2",
                "plz": "01069",
                "ort": "Dresden",
            },
        ],
    }


async def _konto(client: AsyncClient) -> str:
    return str((await client.get("/auth/ich")).json()["id"])


async def _mit_spielen(
    client: AsyncClient, dienst_c: AsyncClient, spiele: list[dict[str, Any]]
) -> None:
    """Zugang hinterlegen und den Pruefdienst die Spiele einspielen lassen."""
    antwort = await client.put(
        "/schiedsrichter/zugang", json={"benutzer": "sr-123", "passwort": "geheim"}
    )
    assert antwort.status_code == 200, antwort.text
    auftrag = (await dienst_c.get("/schiedsrichter/auftraege/offen")).json()
    konto = auftrag["konto"]
    eingespielt = await dienst_c.put(
        "/schiedsrichter/spiele",
        params={"konto": konto},
        json={"auftrag_id": auftrag["id"], "spiele": spiele},
    )
    assert eingespielt.status_code == 200, eingespielt.text
    fertig = await dienst_c.post(
        f"/schiedsrichter/auftraege/{auftrag['id']}/abschluss",
        json={"zustand": "fertig", "meldung": f"{len(spiele)} Spiele geholt"},
    )
    assert fertig.status_code == 200, fertig.text


# ── Zugang und Abruf ──────────────────────────────────────────────────────


async def test_erstzustand(client: AsyncClient) -> None:
    antwort = (await client.get("/schiedsrichter/")).json()
    assert antwort["zugang"] is None
    assert antwort["spiele"] == []
    assert antwort["auftrag"] is None
    assert antwort["pruefdienst"] == "still"


async def test_ohne_anmeldung_401(app: Any) -> None:
    from httpx import ASGITransport

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as anonym:
        assert (await anonym.get("/schiedsrichter/")).status_code == 401


async def test_zugang_hinterlegen_fordert_den_abruf_an(client: AsyncClient) -> None:
    antwort = await client.put(
        "/schiedsrichter/zugang", json={"benutzer": " sr-123 ", "passwort": "geheim"}
    )
    daten = antwort.json()
    assert daten["zugang"] == "sr-123"
    assert daten["auftrag"]["zustand"] == "angefordert"
    # Das Passwort kommt nie zurueck.
    assert "geheim" not in antwort.text


async def test_ohne_schluessel_wird_nichts_abgelegt(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SCHIEDSRICHTER_SCHLUESSEL")
    antwort = await client.put("/schiedsrichter/zugang", json={"benutzer": "x", "passwort": "y"})
    assert antwort.status_code == 503
    assert "SCHIEDSRICHTER_SCHLUESSEL" in antwort.json()["detail"]


async def test_abruf_ohne_zugang_sagt_was_fehlt(client: AsyncClient) -> None:
    antwort = await client.post("/schiedsrichter/auftraege")
    assert antwort.status_code == 409
    assert antwort.json()["detail"] == "Zuerst den DFBnet-Zugang hinterlegen."


async def test_zweiter_abruf_waehrend_einer_laeuft_ist_derselbe(client: AsyncClient) -> None:
    erster = (
        await client.put("/schiedsrichter/zugang", json={"benutzer": "a", "passwort": "b"})
    ).json()
    zweiter = (await client.post("/schiedsrichter/auftraege")).json()
    assert zweiter["id"] == erster["auftrag"]["id"]


async def test_der_pruefdienst_holt_den_zugang_ab(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await client.put("/schiedsrichter/zugang", json={"benutzer": "sr-123", "passwort": "geheim"})
    auftrag = (
        await pruefdienst.get("/schiedsrichter/auftraege/offen", params={"warten": 1})
    ).json()
    assert auftrag["art"] == "spiele"

    zugang = await pruefdienst.post(
        "/schiedsrichter/zugang/abholen", params={"konto": auftrag["konto"]}
    )
    assert zugang.json() == {"benutzer": "sr-123", "passwort": "geheim"}

    fortschritt = await pruefdienst.post(
        f"/schiedsrichter/auftraege/{auftrag['id']}/fortschritt",
        json={"schritt": "Lese Eigene Daten", "fortschritt": 40},
    )
    assert fortschritt.json()["zustand"] == "laeuft"
    stand = (await client.get(f"/schiedsrichter/auftraege/{auftrag['id']}")).json()
    assert stand["schritt"] == "Lese Eigene Daten"


async def test_nur_der_pruefdienst_bekommt_das_passwort(client: AsyncClient) -> None:
    await client.put("/schiedsrichter/zugang", json={"benutzer": "a", "passwort": "b"})
    antwort = await client.post("/schiedsrichter/zugang/abholen")
    assert antwort.status_code == 403


async def test_warten_endet_ohne_arbeit_mit_null(pruefdienst: AsyncClient) -> None:
    assert (
        await pruefdienst.get("/schiedsrichter/auftraege/offen", params={"warten": 1})
    ).json() is None


async def test_verpasster_weckruf_laesst_nicht_bis_zum_ende_warten(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    """Der Weckruf kommt vor dem Commit. Wer ihn zu frueh abholt, sieht nichts
    und darf deshalb nicht bis zum Ende der Wartezeit schlafen."""
    from homepi_schiedsrichter import speicher

    erster = (
        await client.put("/schiedsrichter/zugang", json={"benutzer": "a", "passwort": "b"})
    ).json()
    speicher.PRUEFDIENST.vielleicht_arbeit = False

    beginn = time.monotonic()
    offen = (await pruefdienst.get("/schiedsrichter/auftraege/offen", params={"warten": 6})).json()

    assert offen["id"] == erster["auftrag"]["id"]
    assert time.monotonic() - beginn < 2.5


async def test_gescheiterter_abruf_steht_mit_grund_da(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await client.put("/schiedsrichter/zugang", json={"benutzer": "a", "passwort": "b"})
    auftrag = (await pruefdienst.get("/schiedsrichter/auftraege/offen")).json()
    await pruefdienst.post(
        f"/schiedsrichter/auftraege/{auftrag['id']}/abschluss",
        json={"zustand": "gescheitert", "meldung": "DFBnet: Benutzerkennung oder Passwort falsch"},
    )
    daten = (await client.get("/schiedsrichter/")).json()
    assert daten["auftrag"]["zustand"] == "gescheitert"
    assert daten["auftrag"]["meldung"] == "DFBnet: Benutzerkennung oder Passwort falsch"
    nochmal = await pruefdienst.post(
        f"/schiedsrichter/auftraege/{auftrag['id']}/abschluss", json={"zustand": "fertig"}
    )
    assert nochmal.status_code == 409


async def test_spiele_kommen_an_und_sind_sortiert(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _mit_spielen(client, pruefdienst, [_spiel("alt", GESTERN), _spiel("neu", MORGEN)])
    daten = (await client.get("/schiedsrichter/")).json()
    assert [s["kennung"] for s in daten["spiele"]] == ["neu", "alt"]
    assert daten["spiele_geholt"] is not None
    assert daten["auftrag"]["zustand"] == "fertig"


async def test_ein_erneuter_abruf_behaelt_die_kennung(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _mit_spielen(client, pruefdienst, [_spiel("a"), _spiel("b")])
    vorher = {
        s["kennung"]: s["id"] for s in (await client.get("/schiedsrichter/")).json()["spiele"]
    }
    await client.post("/schiedsrichter/auftraege")
    auftrag = (await pruefdienst.get("/schiedsrichter/auftraege/offen")).json()
    await pruefdienst.put(
        "/schiedsrichter/spiele",
        params={"konto": auftrag["konto"]},
        json={"auftrag_id": auftrag["id"], "spiele": [_spiel("a")]},
    )
    nachher = {
        s["kennung"]: s["id"] for s in (await client.get("/schiedsrichter/")).json()["spiele"]
    }
    assert nachher == {"a": vorher["a"]}


async def test_zugang_aendern_behaelt_die_spiele_und_holt_neu(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    """ "Zugang ändern" in der Oberfläche: neues Passwort, Liste bleibt."""
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    daten = (
        await client.put("/schiedsrichter/zugang", json={"benutzer": "sr-123", "passwort": "neu"})
    ).json()
    assert [s["kennung"] for s in daten["spiele"]] == ["a"]
    assert daten["auftrag"]["zustand"] == "angefordert"

    auftrag = (await pruefdienst.get("/schiedsrichter/auftraege/offen")).json()
    zugang = await pruefdienst.post(
        "/schiedsrichter/zugang/abholen", params={"konto": auftrag["konto"]}
    )
    assert zugang.json() == {"benutzer": "sr-123", "passwort": "neu"}


async def test_zugang_loeschen_nimmt_die_spiele_mit(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    assert (await client.delete("/schiedsrichter/zugang")).status_code == 204
    daten = (await client.get("/schiedsrichter/")).json()
    assert daten["zugang"] is None
    assert daten["spiele"] == []


# ── Vorgaben und Strecken ─────────────────────────────────────────────────


async def test_vorgaben_aus_der_spielklasse(client: AsyncClient, pruefdienst: AsyncClient) -> None:
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    spiel_id = (await client.get("/schiedsrichter/")).json()["spiele"][0]["id"]
    vorgaben = (await client.get(f"/schiedsrichter/spiele/{spiel_id}/vorgaben")).json()
    assert vorgaben["km_abrechnung"] is False
    assert Decimal(vorgaben["spesen"]["sr"]) == 30
    assert Decimal(vorgaben["saetze"]["fahrer_km"]) == Decimal("0.30")
    assert vorgaben["ort_und_datum"].startswith("Dresden, ")


async def test_landesklasse_ohne_spesenvorgabe(
    client: AsyncClient, pruefdienst: AsyncClient
) -> None:
    await _mit_spielen(client, pruefdienst, [_spiel("a", klasse="Landesklasse Mitte")])
    spiel_id = (await client.get("/schiedsrichter/")).json()["spiele"][0]["id"]
    vorgaben = (await client.get(f"/schiedsrichter/spiele/{spiel_id}/vorgaben")).json()
    assert vorgaben["km_abrechnung"] is True
    assert vorgaben["spesen"] is None


async def test_fremdes_spiel_gibt_es_nicht(client: AsyncClient) -> None:
    antwort = await client.get(
        "/schiedsrichter/spiele/00000000-0000-0000-0000-000000000000/vorgaben"
    )
    assert antwort.status_code == 404


async def test_strecken_werden_einmal_gerechnet(
    client: AsyncClient, pruefdienst: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[tuple[str, str]] = []

    async def gerechnet(starts: list[str], ziel: str, ankunft: str) -> list[strecke.Ergebnis]:
        aufrufe.extend((start, ziel) for start in starts)
        return [
            strecke.Ergebnis(
                km=Decimal(21), oepnv=dienst.oepnv_vorschlag(zonen=1, minuten=29), hinweis=""
            )
            for _ in starts
        ]

    monkeypatch.setattr(strecke, "rechnen_alle", gerechnet)
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    spiel_id = (await client.get("/schiedsrichter/")).json()["spiele"][0]["id"]

    erste = (await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")).json()
    zweite = (await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")).json()

    assert erste == zweite
    assert len(aufrufe) == 2
    sr = erste[0]
    assert sr["rolle"] == "SR"
    assert sr["start"] == "A-Str. 1, 01067 Dresden"
    assert sr["ziel"] == "Wittgensdorfer Str. 1, 01257 Dresden"
    assert Decimal(sr["km"]) == 21
    assert Decimal(sr["oepnv"]["betrag"]) == Decimal("7.20")
    assert sr["google_kfz"].startswith("https://www.google.com/maps/dir/")


async def test_gescheiterte_strecke_wird_nicht_gemerkt(
    client: AsyncClient, pruefdienst: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[str] = []

    async def gescheitert(starts: list[str], ziel: str, ankunft: str) -> list[strecke.Ergebnis]:
        aufrufe.extend(starts)
        return [
            strecke.Ergebnis(km=None, oepnv=None, hinweis="Kilometer bitte von Hand eintragen")
            for _ in starts
        ]

    monkeypatch.setattr(strecke, "rechnen_alle", gescheitert)
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    spiel_id = (await client.get("/schiedsrichter/")).json()["spiele"][0]["id"]
    erste = (await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")).json()
    await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")
    assert erste[0]["hinweis"] == "Kilometer bitte von Hand eintragen"
    assert len(aufrufe) == 4


async def test_strecke_nach_alter_rechenart_wird_neu_gerechnet(
    client: AsyncClient, pruefdienst: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rechnet die Auskunft anders als frueher, gilt das Gedaechtnis nicht mehr."""
    aufrufe: list[str] = []

    async def gerechnet(starts: list[str], ziel: str, ankunft: str) -> list[strecke.Ergebnis]:
        aufrufe.extend(starts)
        return [
            strecke.Ergebnis(km=Decimal(21), oepnv=dienst.oepnv_vorschlag(1, 29), hinweis="")
            for _ in starts
        ]

    monkeypatch.setattr(strecke, "rechnen_alle", gerechnet)
    await _mit_spielen(client, pruefdienst, [_spiel("a")])
    spiel_id = (await client.get("/schiedsrichter/")).json()["spiele"][0]["id"]
    await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")
    monkeypatch.setattr(strecke, "RECHENSTAND", strecke.RECHENSTAND + 1)
    await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")
    await client.get(f"/schiedsrichter/spiele/{spiel_id}/strecken")
    assert len(aufrufe) == 4


# ── Quittung ──────────────────────────────────────────────────────────────

QUITTUNG = {
    "kopf": {
        "datum": "2026-12-06",
        "spielort": "SpA Wittgensdorfer Str.",
        "heim": "SG Gebergrund Goppeln",
        "gast": "Dresdner SC 1898 2",
        "ort_und_datum": "Dresden, 06.12.2026",
    },
    "personen": [
        {
            "rolle": "SR",
            "name": "Max Muster",
            "verkehrsmittel": "kfz",
            "km_selbst": "200",
            "spesen": "25",
        },
        {
            "rolle": "SRA1",
            "verkehrsmittel": "mitfahrer",
            "mitfahrt_bei": "SR",
            "km_mit": "150",
            "spesen": "20",
        },
        {
            "rolle": "SRA2",
            "verkehrsmittel": "mitfahrer",
            "mitfahrt_bei": "SR",
            "km_mit": "100",
            "km_selbst": "50",
            "spesen": "20",
        },
    ],
}


async def test_quittung_rechnen(client: AsyncClient) -> None:
    antwort = (await client.post("/schiedsrichter/quittung/berechnen", json=QUITTUNG)).json()
    assert [Decimal(p["fahrtkosten"]) for p in antwort["personen"]] == [
        Decimal("67.50"),
        Decimal("0.00"),
        Decimal("15.00"),
    ]
    assert Decimal(antwort["gesamt"]) == Decimal("147.50")


async def test_ungueltige_quittung_sagt_warum(client: AsyncClient) -> None:
    falsch = {**QUITTUNG, "personen": [{"rolle": "SR", "verkehrsmittel": "mitfahrer"}]}
    antwort = await client.post("/schiedsrichter/quittung/berechnen", json=falsch)
    assert antwort.status_code == 422
    assert antwort.json()["detail"] == "SR fährt mit - aber bei wem?"


async def test_quittung_als_pdf(client: AsyncClient) -> None:
    antwort = await client.post("/schiedsrichter/quittung/pdf", json=QUITTUNG)
    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "application/pdf"
    assert "SR-Quittung%202026-12-06" in antwort.headers["content-disposition"]
    felder = PdfReader(io.BytesIO(antwort.content)).get_fields() or {}
    werte = {str(f.get("/T")): f.get("/V") for f in felder.values()}
    assert werte["Text-maYCP-Hla8"] == "147,50"
    assert werte["Text-LD5EH3S1RY"] == "Max Muster"
