"""Der Router gegen eine echte Datenbank.

    HOMEPI_TEST_DATABASE_URL='postgresql+asyncpg://app:app@127.0.0.1:15432/test' \
        uv run pytest -m 'not smoke'
"""

from __future__ import annotations

import datetime as dt
import io
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from openpyxl import Workbook
from pypdf import PdfReader
from sqlalchemy import text, update

from homepi_bestellungen.modelle import Bestellung

pytestmark = pytest.mark.integration

B = "/bestellungen"
NIRGENDS = "00000000-0000-0000-0000-000000000000"


async def verkaeufer(client: AsyncClient, name: str = "Hof", nummer: str = "") -> str:
    antwort = await client.post(f"{B}/verkaeufer", json={"name": name, "kundennummer": nummer})
    assert antwort.status_code == 201, antwort.text
    return str(antwort.json()["id"])


async def produkt(
    client: AsyncClient, vid: str, name: str = "Salz", packung: str = "Kilo", menge: float = 0
) -> str:
    antwort = await client.post(
        f"{B}/verkaeufer/{vid}/produkte", json={"name": name, "packung": packung}
    )
    assert antwort.status_code == 201, antwort.text
    pid = str(antwort.json()["id"])
    if menge:
        await setze(client, pid, menge)
    return pid


async def setze(client: AsyncClient, pid: str, menge: float) -> None:
    antwort = await client.put(f"{B}/produkte/{pid}/menge", json={"menge": menge})
    assert antwort.status_code == 204, antwort.text


async def liste(client: AsyncClient) -> list[dict[str, Any]]:
    return list((await client.get(f"{B}/")).json()["verkaeufer"])


async def mengen(client: AsyncClient) -> dict[str, float]:
    return {p["name"]: p["menge"] for v in await liste(client) for p in v["produkte"]}


def mappe(**blaetter: list[list[object]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, zeilen in blaetter.items():
        blatt = wb.create_sheet(name)
        for zeile in zeilen:
            blatt.append(zeile)
    puffer = io.BytesIO()
    wb.save(puffer)
    return puffer.getvalue()


# ── Zugang ────────────────────────────────────────────────────────────────


async def test_ohne_anmeldung_kommt_niemand_hinein(gast: AsyncClient) -> None:
    for pfad in ("/", f"/verkaeufer/{NIRGENDS}/zugang", "/archiv", "/einfuehrung/zettel"):
        assert (await gast.get(f"{B}{pfad}")).status_code == 401, pfad


async def test_nur_lesen_reicht_nicht(leser: AsyncClient) -> None:
    """Wer hineinkommt, liest Passwoerter im Klartext."""
    assert (await leser.get(f"{B}/")).status_code in (403, 404)


# ── Verkaeufer und Produkte ───────────────────────────────────────────────


async def test_am_anfang_ist_alles_leer(client: AsyncClient) -> None:
    assert (await client.get(f"{B}/")).json() == {
        "verkaeufer": [],
        "zugang_fehler": "",
        "eingefuehrt": False,
    }


async def test_verkaeufer_mit_kundennummer_anlegen(client: AsyncClient) -> None:
    await verkaeufer(client, "  Der   Hof ", "4711")
    (v,) = await liste(client)
    assert (v["name"], v["kundennummer"], v["produkte"]) == ("Der Hof", "4711", [])


async def test_verkaeufer_bleiben_in_der_reihenfolge_des_anlegens(client: AsyncClient) -> None:
    for name in ("Zett", "Aber", "Mitte"):
        await verkaeufer(client, name)
    assert [v["name"] for v in await liste(client)] == ["Zett", "Aber", "Mitte"]


async def test_derselbe_verkaeufer_geht_nur_einmal(client: AsyncClient) -> None:
    await verkaeufer(client, "Hof")
    antwort = await client.post(f"{B}/verkaeufer", json={"name": " hof "})
    assert antwort.status_code == 409
    assert "gibt es schon" in antwort.json()["detail"]


async def test_umbenennen_auch_auf_einen_vergebenen_namen(client: AsyncClient) -> None:
    vid = await verkaeufer(client, "Hof")
    await verkaeufer(client, "Gut")
    assert (await client.patch(f"{B}/verkaeufer/{vid}", json={"name": "Gut"})).status_code == 409
    assert (
        await client.patch(f"{B}/verkaeufer/{vid}", json={"name": "Hofladen"})
    ).status_code == 204
    assert [v["name"] for v in await liste(client)] == ["Hofladen", "Gut"]


async def test_ohne_namen_wird_nichts_angelegt(client: AsyncClient) -> None:
    antwort = await client.post(f"{B}/verkaeufer", json={"name": "   "})
    assert antwort.status_code == 422
    assert any("name" in f["feld"] for f in antwort.json()["fehler"])


async def test_verkaeufer_entfernen_und_zurueckholen(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    await produkt(client, vid)
    assert (await client.delete(f"{B}/verkaeufer/{vid}")).status_code == 204
    assert await liste(client) == []

    assert (await client.post(f"{B}/verkaeufer/{vid}/zurueckholen")).status_code == 204
    (v,) = await liste(client)
    assert [p["name"] for p in v["produkte"]] == ["Salz"]


async def test_der_name_eines_entfernten_ist_wieder_frei(client: AsyncClient) -> None:
    alt = await verkaeufer(client, "Hof")
    await client.delete(f"{B}/verkaeufer/{alt}")
    await verkaeufer(client, "Hof")
    antwort = await client.post(f"{B}/verkaeufer/{alt}/zurueckholen")
    assert antwort.status_code == 409


async def test_produkt_hinzufuegen_aendern_entfernen(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    pid = await produkt(client, vid, "Salz", "Kilo")
    assert (
        await client.patch(f"{B}/produkte/{pid}", json={"name": "Meersalz", "packung": "Sack"})
    ).status_code == 204
    (p,) = (await liste(client))[0]["produkte"]
    assert (p["name"], p["packung"], p["menge"]) == ("Meersalz", "Sack", 0)

    await client.delete(f"{B}/produkte/{pid}")
    assert (await liste(client))[0]["produkte"] == []
    await client.post(f"{B}/produkte/{pid}/zurueckholen")
    assert len((await liste(client))[0]["produkte"]) == 1


async def test_dasselbe_produkt_nur_einmal(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    pid = await produkt(client, vid, "Milch", "Kiste")
    await produkt(client, vid, "Milch", "Liter")
    antwort = await client.post(
        f"{B}/verkaeufer/{vid}/produkte", json={"name": "milch", "packung": "KISTE"}
    )
    assert antwort.status_code == 409
    # Sich selbst darf ein Produkt behalten.
    eigene = await client.patch(f"{B}/produkte/{pid}", json={"name": "Milch", "packung": "kiste"})
    assert eigene.status_code == 204


@pytest.mark.parametrize("menge", [-1, 10000, "viel"])
async def test_unsinnige_mengen(client: AsyncClient, menge: object) -> None:
    pid = await produkt(client, await verkaeufer(client))
    antwort = await client.put(f"{B}/produkte/{pid}/menge", json={"menge": menge})
    assert antwort.status_code == 422


async def test_halbe_mengen(client: AsyncClient) -> None:
    pid = await produkt(client, await verkaeufer(client))
    await setze(client, pid, 2.5)
    assert await mengen(client) == {"Salz": 2.5}


async def test_unbekannte_kennungen(client: AsyncClient) -> None:
    for weg, pfad in (
        ("DELETE", f"/verkaeufer/{NIRGENDS}"),
        ("DELETE", f"/produkte/{NIRGENDS}"),
        ("GET", f"/archiv/{NIRGENDS}"),
        ("POST", f"/verkaeufer/{NIRGENDS}/zuruecksetzen"),
    ):
        antwort = await client.request(weg, f"{B}{pfad}")
        assert antwort.status_code == 404, pfad
        assert "problem+json" in antwort.headers["content-type"]


# ── Zugangsdaten ──────────────────────────────────────────────────────────

ANGABEN = {
    "kundennummer": "K-1",
    "telefon": "0351 1",
    "benutzername": "muster",
    "passwort": " geheim wort ",
    "webadresse": "https://example.org",
    "notiz": "erste Zeile\nzweite Zeile",
}


async def test_zugangsdaten_speichern_und_lesen(client: AsyncClient, app: FastAPI) -> None:
    vid = await verkaeufer(client)
    assert (await client.get(f"{B}/verkaeufer/{vid}/zugang")).json() == dict.fromkeys(ANGABEN, "")

    assert (await client.put(f"{B}/verkaeufer/{vid}/zugang", json=ANGABEN)).status_code == 204
    antwort = await client.get(f"{B}/verkaeufer/{vid}/zugang")
    assert antwort.json() == ANGABEN
    assert antwort.headers["cache-control"] == "no-store"

    (v,) = await liste(client)
    assert (v["kundennummer"], v["telefon"]) == ("K-1", "0351 1")
    assert "geheim wort" not in (await client.get(f"{B}/")).text, "erst auf Knopfdruck"

    async with app.state.homepi.db.session() as sitzung:
        roh = await sitzung.scalar(text("select geheim from bestellungen_verkaeufer"))
    assert roh and not any(w in roh for w in ("K-1", "geheim", "muster"))


async def test_leere_zugangsdaten_loeschen_den_eintrag(client: AsyncClient) -> None:
    vid = await verkaeufer(client, nummer="5")
    await client.put(f"{B}/verkaeufer/{vid}/zugang", json={})
    assert (await liste(client))[0]["kundennummer"] == ""


async def test_ohne_schluessel_geht_das_bestellen_weiter(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    vid = await verkaeufer(client, nummer="4711")
    await produkt(client, vid, menge=1)
    monkeypatch.delenv("BESTELLUNGEN_SCHLUESSEL")

    ueberblick = (await client.get(f"{B}/")).json()
    assert ueberblick["verkaeufer"][0]["kundennummer"] == ""
    assert "Schlüssel" in ueberblick["zugang_fehler"]
    assert (await client.get(f"{B}/verkaeufer/{vid}/zugang")).status_code == 503
    b = await client.post(f"{B}/verkaeufer/{vid}/bestellung")
    assert b.status_code == 200
    assert (await client.get(f"{B}/archiv/{b.json()['id']}/pdf")).status_code == 200
    # Ohne Kundennummer ist nichts zu verschluesseln.
    await verkaeufer(client, "Ohne")


# ── Bestellen ─────────────────────────────────────────────────────────────


async def test_ohne_auswahl_gibt_es_keine_bestellung(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    await produkt(client, vid)
    antwort = await client.post(f"{B}/verkaeufer/{vid}/bestellung")
    assert antwort.status_code == 409
    assert (await client.get(f"{B}/archiv")).json() == []


async def test_bestellung_enthaelt_nur_was_bestellt_wird(client: AsyncClient) -> None:
    vid = await verkaeufer(client, nummer="4711")
    await produkt(client, vid, "Salz", "Kilo", 2.5)
    await produkt(client, vid, "Dill", "Bund")
    weg = await produkt(client, vid, "Weg", "Kiste", 1)
    await client.delete(f"{B}/produkte/{weg}")

    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    assert b["posten"] == [{"menge": 2.5, "packung": "Kilo", "name": "Salz"}]
    assert b["offen"] and b["verkaeufer_aktiv"]

    pdf = await client.get(f"{B}/archiv/{b['id']}/pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    inhalt = PdfReader(io.BytesIO(pdf.content)).pages[0].extract_text()
    assert "2,5" in inhalt and "Salz" in inhalt and "4711" in inhalt
    assert "Dill" not in inhalt


async def test_das_passwort_steht_nie_auf_dem_zettel(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    await client.put(f"{B}/verkaeufer/{vid}/zugang", json=ANGABEN)
    await produkt(client, vid, menge=1)
    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    pdf = await client.get(f"{B}/archiv/{b['id']}/pdf")
    inhalt = PdfReader(io.BytesIO(pdf.content)).pages[0].extract_text()
    assert "geheim" not in inhalt and "muster" not in inhalt and "0351 1" in inhalt


async def test_noch_ein_pdf_am_selben_tag_ist_dieselbe_bestellung(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    pid = await produkt(client, vid, menge=1)
    eins = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    await setze(client, pid, 7)
    zwei = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    assert eins["id"] == zwei["id"]
    assert zwei["posten"][0]["menge"] == 7


async def test_vergessenes_zuruecksetzen_laesst_die_alte_bestellung_stehen(
    client: AsyncClient, app: FastAPI
) -> None:
    vid = await verkaeufer(client)
    pid = await produkt(client, vid, menge=1)
    alt = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    async with app.state.homepi.db.session() as sitzung:
        gestern = dt.date.today() - dt.timedelta(days=1)
        await sitzung.execute(update(Bestellung).values(datum=gestern))

    await setze(client, pid, 9)
    neu = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    assert neu["id"] != alt["id"]
    damals = (await client.get(f"{B}/archiv/{alt['id']}")).json()
    assert damals["posten"][0]["menge"] == 1
    assert not damals["offen"]


async def test_zuruecksetzen_und_rueckgaengig(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    pid = await produkt(client, vid, menge=3)
    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()

    vorher = (await client.post(f"{B}/verkaeufer/{vid}/zuruecksetzen")).json()
    assert vorher == {"mengen": {pid: 3}, "bestellung_id": b["id"]}
    assert await mengen(client) == {"Salz": 0}
    assert not (await client.get(f"{B}/archiv/{b['id']}")).json()["offen"]

    antwort = await client.put(f"{B}/verkaeufer/{vid}/mengen", json=vorher)
    assert antwort.status_code == 204
    assert await mengen(client) == {"Salz": 3}
    assert (await client.get(f"{B}/archiv/{b['id']}")).json()["offen"]


async def test_rueckgaengig_nur_beim_eigenen_verkaeufer(client: AsyncClient) -> None:
    vid, anderer = await verkaeufer(client, "Hof"), await verkaeufer(client, "Gut")
    await produkt(client, vid, menge=3)
    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    antwort = await client.put(
        f"{B}/verkaeufer/{anderer}/mengen", json={"mengen": {}, "bestellung_id": b["id"]}
    )
    assert antwort.status_code == 404


# ── Letzte Bestellungen ───────────────────────────────────────────────────


async def test_alte_bestellungen_aendern_sich_nicht_mehr(client: AsyncClient) -> None:
    vid = await verkaeufer(client, "Hof")
    pid = await produkt(client, vid, "Salz", "Kilo", 2)
    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()

    await client.patch(f"{B}/produkte/{pid}", json={"name": "Pfeffer", "packung": "Dose"})
    await client.delete(f"{B}/produkte/{pid}")
    await client.patch(f"{B}/verkaeufer/{vid}", json={"name": "Anders"})
    await client.delete(f"{B}/verkaeufer/{vid}")

    (kurz,) = (await client.get(f"{B}/archiv")).json()
    assert (kurz["verkaeufer"], kurz["anzahl"]) == ("Hof", 1)
    ganz = (await client.get(f"{B}/archiv/{b['id']}")).json()
    assert ganz["posten"] == [{"menge": 2, "packung": "Kilo", "name": "Salz"}]
    assert ganz["verkaeufer_aktiv"] is False


async def test_archiv_neueste_zuerst_und_je_verkaeufer(client: AsyncClient) -> None:
    for name in ("Hof", "Gut"):
        vid = await verkaeufer(client, name)
        await produkt(client, vid, menge=1)
        await client.post(f"{B}/verkaeufer/{vid}/bestellung")
    alle = (await client.get(f"{B}/archiv")).json()
    assert [b["verkaeufer"] for b in alle] == ["Gut", "Hof"]
    nur = (await client.get(f"{B}/archiv", params={"verkaeufer_id": vid})).json()
    assert [b["verkaeufer"] for b in nur] == ["Gut"]


async def test_mengen_einer_alten_bestellung_uebernehmen(client: AsyncClient) -> None:
    vid = await verkaeufer(client)
    await produkt(client, vid, "Salz", "Kilo", 2)
    b = (await client.post(f"{B}/verkaeufer/{vid}/bestellung")).json()
    await client.post(f"{B}/verkaeufer/{vid}/zuruecksetzen")
    dill = await produkt(client, vid, "Dill", "Bund", 5)

    vorher = (await client.post(f"{B}/archiv/{b['id']}/uebernehmen")).json()
    assert await mengen(client) == {"Salz": 2, "Dill": 0}
    assert vorher["mengen"][dill] == 5


# ── Excel einlesen ────────────────────────────────────────────────────────

KOPF: list[object] = ["Produkt", "Verpackungsgröße", "Menge", "Kndr:", "77"]


async def test_vorschau_aendert_nichts(client: AsyncClient) -> None:
    datei = mappe(Hof=[KOPF, ["Salz", "Kilo", 4]])
    antwort = await client.post(f"{B}/import/vorschau", content=datei)
    (b,) = antwort.json()["blaetter"]
    assert (b["verkaeufer"], b["neu"], b["kundennummer"]) == ("Hof", True, True)
    assert b["produkte_neu"] == [{"name": "Salz", "packung": "Kilo"}]
    assert await liste(client) == []


async def test_einlesen_legt_alles_unter_den_namen_der_datei_an(client: AsyncClient) -> None:
    datei = mappe(**{"Egal was": [KOPF, ["Salz", "Kilo", 4]], "Noch einer": [["Artikel"], ["Öl"]]})
    antwort = await client.post(f"{B}/import", content=datei)
    assert antwort.status_code == 200, antwort.text
    eins, zwei = await liste(client)
    assert (eins["name"], eins["kundennummer"]) == ("Egal was", "77")
    assert eins["produkte"][0]["menge"] == 0, "Mengen einer alten Liste sind keine Bestellung"
    assert (zwei["name"], [p["name"] for p in zwei["produkte"]]) == ("Noch einer", ["Öl"])


async def test_nochmal_einlesen_verdoppelt_nichts(client: AsyncClient) -> None:
    datei = mappe(Hof=[KOPF, ["Salz", "Kilo"], ["Dill", "Bund"]])
    await client.post(f"{B}/import", content=datei)
    weg = (await liste(client))[0]["produkte"][1]["id"]
    await setze(client, weg, 3)
    await client.delete(f"{B}/produkte/{weg}")

    (b,) = (await client.post(f"{B}/import", content=datei)).json()["blaetter"]
    assert (b["produkte_neu"], b["produkte_wieder"], b["produkte_vorhanden"]) == ([], 1, 1)
    assert await mengen(client) == {"Salz": 0, "Dill": 0}


async def test_nur_ausgewaehlte_blaetter(client: AsyncClient) -> None:
    datei = mappe(Hof=[KOPF], Gut=[KOPF])
    await client.post(f"{B}/import", params={"blatt": ["Gut"]}, content=datei)
    assert [v["name"] for v in await liste(client)] == ["Gut"]


async def test_ein_entfernter_verkaeufer_kommt_zurueck(client: AsyncClient) -> None:
    vid = await verkaeufer(client, "Hof", "eigene")
    await client.delete(f"{B}/verkaeufer/{vid}")
    await client.post(f"{B}/import", content=mappe(Hof=[KOPF, ["Salz", "Kilo"]]))
    (v,) = await liste(client)
    assert (v["id"], v["kundennummer"]) == (vid, "eigene")


async def test_einlesen_ohne_schluessel_sagt_was_fehlt(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    alt = await verkaeufer(client, "Alt", "1")
    monkeypatch.delenv("BESTELLUNGEN_SCHLUESSEL")
    antwort = await client.post(f"{B}/import", content=mappe(Hof=[KOPF, ["Salz"]], Alt=[KOPF]))
    for b in antwort.json()["blaetter"]:
        assert any("Kundennummer nicht übernommen" in h for h in b["hinweise"]), b
    assert {v["name"] for v in await liste(client)} == {"Hof", "Alt"}
    monkeypatch.undo()
    assert alt


async def test_falsche_datei(client: AsyncClient) -> None:
    antwort = await client.post(f"{B}/import/vorschau", content=b"kein Excel")
    assert antwort.status_code == 422
    assert "Excel" in antwort.json()["detail"]


async def test_zu_grosse_datei_wird_nicht_zu_ende_gelesen(client: AsyncClient) -> None:
    antwort = await client.post(f"{B}/import/vorschau", content=b"x" * (6 * 1024 * 1024))
    assert antwort.status_code == 422
    assert "groß" in antwort.json()["detail"]


# ── Einfuehrung ───────────────────────────────────────────────────────────


async def test_die_einfuehrung_merkt_sich_jedes_konto_fuer_sich(
    client: AsyncClient, anderer: AsyncClient
) -> None:
    for _ in range(2):
        assert (await client.put(f"{B}/einfuehrung")).status_code == 204
    assert (await client.get(f"{B}/")).json()["eingefuehrt"] is True
    assert (await anderer.get(f"{B}/")).json()["eingefuehrt"] is False


async def test_beispielzettel(client: AsyncClient) -> None:
    antwort = await client.get(f"{B}/einfuehrung/zettel")
    assert antwort.content.startswith(b"%PDF")
    assert (await client.get(f"{B}/archiv")).json() == []
