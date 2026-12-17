"""Der ganze Weg: einrichten, Rezepte, Woche, Einkauf, Kochen, Bewerten, Ideen."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from homepi_vorkochen import ablauf, ipp, ki, kiauftrag, speicher

pytestmark = pytest.mark.integration

EINSTELLUNGEN = {
    "personen": [
        {"name": "Kochender", "art": "baukasten", "portionen": 10, "kcal": 1100, "eiweiss": 60},
        {"name": "Geniesserin", "art": "gerichte", "portionen": 5},
    ],
    "kochtag": 6,
}

SCHRITT = {"text": "Garen.", "geraet": "herd", "aktiv_min": 5, "passiv_min": 15}


def _rezept(name: str, art: str, zutaten: list[tuple[str, float]], **mehr: Any) -> dict[str, Any]:
    return {
        "name": name,
        "art": art,
        "kueche": mehr.pop("kueche", "gemischt"),
        "portionen": mehr.pop("portionen", 5),
        "ertrag_faktor": mehr.pop("ertrag_faktor", 1.0),
        "zutaten": [{"name": n, "gramm": g} for n, g in zutaten],
        "schritte": mehr.pop("schritte", [SCHRITT]),
    }


BIBLIOTHEK = [
    _rezept(
        "Hähnchen aus dem Ofen",
        "eiweiss",
        [("Hähnchenbrust", 1500)],
        ertrag_faktor=0.75,
        kueche="indisch",
        schritte=[
            {
                "text": "Backen.",
                "geraet": "ofen",
                "aktiv_min": 5,
                "passiv_min": 25,
                "temperatur": 200,
            }
        ],
    ),
    _rezept(
        "Rinderhack-Pfanne",
        "eiweiss",
        [("Rinderhackfleisch", 1000)],
        ertrag_faktor=0.8,
        kueche="mexikanisch",
    ),
    _rezept(
        "Reis",
        "beilage",
        [("Basmatireis", 600), ("Wasser", 900)],
        ertrag_faktor=1.0,
        schritte=[
            {"text": "Kochen.", "geraet": "schnellkochtopf", "aktiv_min": 2, "passiv_min": 20}
        ],
    ),
    _rezept("Ofenkartoffeln", "beilage", [("Kartoffeln", 1500)], ertrag_faktor=0.85),
    _rezept("Brokkoli", "gemuese", [("Brokkoli", 1000)]),
    _rezept("Möhren", "gemuese", [("Möhren", 1000)]),
    _rezept("Joghurt-Kräuter", "sosse", [("Joghurt", 400)]),
    _rezept("Tomatensoße", "sosse", [("Tomaten", 500)]),
    _rezept("Erdnuss", "sosse", [("Erdnussmus", 150), ("Sojasauce", 50)]),
    _rezept("Pesto", "sosse", [("Basilikum", 60), ("Olivenöl", 100)]),
    _rezept("Linsen-Dal", "gericht", [("Linsen", 500), ("Zwiebel", 200)], portionen=4),
    _rezept("Lasagne", "gericht", [("Rinderhackfleisch", 600), ("Nudeln", 400)], portionen=4),
]


async def _einrichten(client: AsyncClient) -> None:
    antwort = await client.put("/vorkochen/einstellungen", json=EINSTELLUNGEN)
    assert antwort.status_code == 200, antwort.text
    for r in BIBLIOTHEK:
        antwort = await client.post("/vorkochen/rezepte", json=r)
        assert antwort.status_code == 201, antwort.text


async def test_frisch_erklaert_der_stand_was_fehlt(client: AsyncClient) -> None:
    stand = (await client.get("/vorkochen/stand")).json()

    assert stand["eingerichtet"] is False
    assert stand["plan"]["boxen"] == []
    assert stand["plan"]["luecken"], "ohne Rezepte muss die Woche sagen, was fehlt"


async def test_eine_woche_von_der_planung_bis_zur_bewertung(client: AsyncClient) -> None:
    await _einrichten(client)

    plan = (await client.get("/vorkochen/stand")).json()["plan"]
    assert len([b for b in plan["boxen"] if b["person"] == "Kochender"]) == 10
    assert sum(g["portionen"] for g in plan["gerichte"]) == 5
    assert plan["luecken"] == []
    box = plan["boxen"][0]
    assert 900 < box["naehrwerte"]["kcal"] < 1300, box
    assert any(p["text"].startswith("Hähnchenbrust") for p in plan["einkauf"])

    # Eine Soße austauschen
    sosse = next(t for t in box["teile"] if t["art"] == "sosse")
    getauscht = await client.post(
        f"/vorkochen/plaene/{plan['id']}/tauschen", json={"rezept_id": sosse["rezept_id"]}
    )
    assert getauscht.status_code == 200, getauscht.text
    namen = {t["rezept_id"] for b in getauscht.json()["boxen"] for t in b["teile"]}
    assert sosse["rezept_id"] not in namen

    # Einkaufen friert die Woche ein
    eingekauft = await client.post(
        f"/vorkochen/plaene/{plan['id']}/status", json={"status": "einkauf"}
    )
    assert eingekauft.status_code == 200, eingekauft.text
    gesperrt = await client.post(f"/vorkochen/plaene/{plan['id']}/neu")
    assert gesperrt.status_code == 409
    assert "eingekauft" in gesperrt.json()["detail"]

    # Kochanzeige
    ablauf_ = (await client.get(f"/vorkochen/plaene/{plan['id']}/ablauf")).json()
    assert ablauf_["schritte"] and ablauf_["dauer_min"] > 0
    erster = ablauf_["schritte"][0]
    assert erster["zutaten"], "der erste Schritt eines Rezepts nennt, was abgewogen wird"
    assert (
        await client.put(f"/vorkochen/plaene/{plan['id']}/schritt", json={"schritt": 3})
    ).status_code == 204

    reis = next(p for p in ablauf_["packen"] if p["name"] == "Reis")
    gewogen = await client.put(
        f"/vorkochen/plaene/{plan['id']}/gewogen",
        json={"rezept_id": reis["rezept_id"], "gramm": reis["geplant_g"] * 1.2},
    )
    assert gewogen.status_code == 200, gewogen.text
    neu = next(p for p in gewogen.json()["packen"] if p["name"] == "Reis")
    assert sum(neu["portionen"]) > sum(reis["portionen"])

    # Gekocht: Jetzt wird bewertet
    gekocht = await client.post(
        f"/vorkochen/plaene/{plan['id']}/status", json={"status": "gekocht"}
    )
    assert gekocht.status_code == 200
    stand = (await client.get("/vorkochen/stand")).json()
    assert stand["woche"]["id"] == plan["id"]
    assert stand["plan"]["id"] != plan["id"], "die naechste Woche steht vorn"
    assert stand["bewerten"]
    eins = stand["bewerten"][0]
    bewertet = await client.post(
        f"/vorkochen/rezepte/{eins['rezept']['id']}/bewertung",
        json={"gut": True, "plan_id": eins["plan_id"]},
    )
    assert bewertet.status_code == 200
    doppelt = await client.post(
        f"/vorkochen/rezepte/{eins['rezept']['id']}/bewertung",
        json={"gut": True, "plan_id": eins["plan_id"]},
    )
    assert doppelt.status_code == 409
    stand = (await client.get("/vorkochen/stand")).json()
    assert eins["rezept"]["id"] not in {b["rezept"]["id"] for b in stand["bewerten"]}


async def test_probieren_kommt_in_zwei_boxen(client: AsyncClient) -> None:
    await _einrichten(client)
    neu = await client.post(
        "/vorkochen/rezepte",
        json=_rezept("Chipotle-Soße", "sosse", [("Magerquark", 300)]),
    )
    rid = neu.json()["id"]
    await client.post(f"/vorkochen/rezepte/{rid}/status", json={"status": "probe"})

    plan = (await client.get("/vorkochen/stand")).json()["plan"]
    mit_probe = [b for b in plan["boxen"] if any(t["rezept_id"] == rid for t in b["teile"])]
    assert len(mit_probe) == 2
    assert all(b["probe"] for b in mit_probe)


async def test_zutat_bekommt_preis_und_naehrwerte(client: AsyncClient) -> None:
    await _einrichten(client)
    zutaten = (await client.get("/vorkochen/zutaten")).json()
    haehnchen = next(z for z in zutaten if z["name"] == "Hähnchenbrust")
    assert haehnchen["lebensmittel"]["quelle"] == "bls"
    assert haehnchen["geprueft"] is False

    geaendert = await client.patch(
        f"/vorkochen/zutaten/{haehnchen['id']}",
        json={"packung_g": 2000, "packung_preis": 9.99, "preis_netto": True},
    )
    assert geaendert.status_code == 200, geaendert.text
    assert geaendert.json()["preis_je_kg"] == pytest.approx(5.34, abs=0.01)

    treffer = (await client.get("/vorkochen/lebensmittel", params={"q": "Putenbrust"})).json()
    assert treffer and "Pute" in treffer[0]["name"]

    eigen = await client.post(
        "/vorkochen/lebensmittel",
        json={"name": "Proteinpudding", "kcal": 70, "eiweiss": 10, "fett": 1, "kh": 5},
    )
    assert eigen.status_code == 201
    zugeordnet = await client.patch(
        f"/vorkochen/zutaten/{haehnchen['id']}", json={"lebensmittel": eigen.json()["code"]}
    )
    assert zugeordnet.json()["geprueft"] is True
    assert zugeordnet.json()["lebensmittel"]["quelle"] == "hand"


def _antwort() -> kiauftrag.KiIdeen:
    return kiauftrag.KiIdeen(
        rezepte=[
            kiauftrag.KiRezept(
                name="Chipotle-Limetten-Soße",
                art="sosse",
                kueche="mexikanisch",
                beschreibung="Rauchig und frisch.",
                portionen=5,
                ertrag_faktor=0.95,
                zutaten=[
                    kiauftrag.KiZutat(
                        name="Magerquark", gramm=250, lebensmittel="Speisequark mager"
                    )
                ],
                schritte=[
                    kiauftrag.KiSchritt(text="Pürieren.", geraet="mixer", aktiv_min=3, passiv_min=0)
                ],
            )
        ]
    )


async def test_ideen_kommen_ueber_die_schlange(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def schluessel(_sitzung: object) -> str:
        return "test-schluessel"

    async def ideen(_self: object, _auftrag: str) -> kiauftrag.KiIdeen:
        return _antwort()

    monkeypatch.setattr(speicher, "schluessel", schluessel)
    monkeypatch.setattr(ki.Dienste, "ideen", ideen)

    bestellt = await client.post(
        "/vorkochen/auftraege", json={"wuensche": [{"art": "sosse", "anzahl": 1}]}
    )
    assert bestellt.status_code == 201, bestellt.text
    await ablauf.warte_auf_alle()

    stand = (await client.get("/vorkochen/stand")).json()
    assert [i["name"] for i in stand["ideen"]] == ["Chipotle-Limetten-Soße"]
    assert stand["auftraege"][0]["zustand"] == "fertig"
    assert stand["ideen"][0]["schritte"][0]["geraet"] == "mixer"


async def test_leeres_kontingent_laesst_den_auftrag_warten(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def schluessel(_sitzung: object) -> str:
        return "test-schluessel"

    async def ideen(_self: object, _auftrag: str) -> kiauftrag.KiIdeen:
        raise ki.KontingentLeer(
            "Das Gratis-Kontingent bei Google ist gerade aufgebraucht.", sekunden=3600
        )

    monkeypatch.setattr(speicher, "schluessel", schluessel)
    monkeypatch.setattr(ki.Dienste, "ideen", ideen)

    await client.post("/vorkochen/auftraege", json={"wuensche": [{"art": "gericht", "anzahl": 2}]})
    await ablauf.warte_auf_alle()

    stand = (await client.get("/vorkochen/stand")).json()
    assert stand["auftraege"][0]["zustand"] == "wartet"
    assert "Nächster Versuch um" in stand["hindernis"]


async def test_ohne_schluessel_wartet_es_mit_erklaerung(client: AsyncClient) -> None:
    await client.post("/vorkochen/auftraege", json={"wuensche": [{"art": "gericht", "anzahl": 1}]})
    await ablauf.warte_auf_alle()

    stand = (await client.get("/vorkochen/stand")).json()
    assert stand["schluessel"] is False
    assert "Schlüssel" in stand["hindernis"]


async def test_gleichzeitige_aufrufe_legen_die_woche_nur_einmal_an(client: AsyncClient) -> None:
    """Zwei Telefone oeffnen die Seite im selben Moment."""
    import asyncio

    antworten = await asyncio.gather(*(client.get("/vorkochen/stand") for _ in range(4)))

    assert [a.status_code for a in antworten] == [200] * 4
    assert len({a.json()["plan"]["id"] for a in antworten}) == 1


# --- Etiketten ---------------------------------------------------------------------------


async def _eingekaufte_woche(client: AsyncClient) -> dict[str, Any]:
    await _einrichten(client)
    plan = (await client.get("/vorkochen/stand")).json()["plan"]
    antwort = await client.post(
        f"/vorkochen/plaene/{plan['id']}/status", json={"status": "einkauf"}
    )
    assert antwort.status_code == 200
    return antwort.json()


async def test_jede_box_hat_eine_adresse_mit_ihrem_inhalt(client: AsyncClient) -> None:
    plan = await _eingekaufte_woche(client)

    antwort = await client.get(f"/vorkochen/plaene/{plan['id']}")

    assert antwort.status_code == 200
    assert antwort.json()["boxen"] == plan["boxen"]


async def test_etiketten_der_woche_als_pdf(client: AsyncClient) -> None:
    plan = await _eingekaufte_woche(client)
    anzahl = len(plan["boxen"]) + sum(g["portionen"] for g in plan["gerichte"])

    antwort = await client.get(
        f"/vorkochen/plaene/{plan['id']}/etiketten.pdf", params={"basis": "https://haus.example"}
    )

    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "application/pdf"
    assert antwort.content.startswith(b"%PDF")
    assert antwort.content.count(b"/Type /Page ") == -(-anzahl // 24)


async def test_ein_rezept_als_etiketten(client: AsyncClient) -> None:
    await _einrichten(client)
    rezept = (await client.get("/vorkochen/rezepte")).json()[0]

    einzeln = await client.get(f"/vorkochen/rezepte/{rezept['id']}")
    pdf = await client.get(
        f"/vorkochen/rezepte/{rezept['id']}/etiketten.pdf", params={"anzahl": 30}
    )

    assert einzeln.json()["name"] == rezept["name"]
    assert pdf.content.count(b"/Type /Page ") == 2


async def test_drucken_ohne_drucker_erklaert_sich(client: AsyncClient) -> None:
    plan = await _eingekaufte_woche(client)

    antwort = await client.post(f"/vorkochen/plaene/{plan['id']}/drucken", json={})

    assert antwort.status_code == 409
    assert "Drucker" in antwort.json()["detail"]


async def _mit_drucker(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, formate: tuple[str, ...]
) -> list[tuple[str, bytes, str, str]]:
    gedruckt: list[tuple[str, bytes, str, str]] = []

    async def pruefe(adresse: str) -> ipp.Drucker:
        return ipp.Drucker("Testdrucker", formate)

    async def drucke(adresse: str, dokument: bytes, format: str, name: str) -> None:
        gedruckt.append((adresse, dokument, format, name))

    monkeypatch.setattr(ipp, "pruefe", pruefe)
    monkeypatch.setattr(ipp, "drucke", drucke)
    return gedruckt


@pytest.mark.parametrize(
    ("formate", "format", "anfang"),
    [
        (("application/pdf", "image/pwg-raster"), "application/pdf", b"%PDF"),
        (("application/vnd.hp-PCL", "image/pwg-raster"), "image/pwg-raster", b"RaS2"),
    ],
)
async def test_drucken_schickt_was_der_drucker_kann(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    formate: tuple[str, ...],
    format: str,
    anfang: bytes,
) -> None:
    gedruckt = await _mit_drucker(client, monkeypatch, formate)
    plan = await _eingekaufte_woche(client)
    werte = (await client.get("/vorkochen/einstellungen")).json()
    assert (
        await client.put("/vorkochen/einstellungen", json={**werte, "drucker": "192.168.178.40"})
    ).status_code == 200

    antwort = await client.post(f"/vorkochen/plaene/{plan['id']}/drucken", json={})

    assert (await client.get("/vorkochen/stand")).json()["drucker"] is True
    assert antwort.status_code == 200
    assert antwort.json()["etiketten"] == len(plan["boxen"]) + sum(
        g["portionen"] for g in plan["gerichte"]
    )
    (adresse, dokument, gesendet, name), *_ = gedruckt
    assert adresse == "192.168.178.40"
    assert gesendet == format
    assert dokument.startswith(anfang)
    assert "Vorkochen" in name


async def test_drucker_ohne_passendes_format_erklaert_sich(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    gedruckt = await _mit_drucker(client, monkeypatch, ("application/vnd.hp-PCL",))
    plan = await _eingekaufte_woche(client)
    werte = (await client.get("/vorkochen/einstellungen")).json()
    await client.put("/vorkochen/einstellungen", json={**werte, "drucker": "192.168.178.40"})

    antwort = await client.post(f"/vorkochen/plaene/{plan['id']}/drucken", json={})

    assert antwort.status_code == 409
    assert "Testdrucker" in antwort.json()["detail"]
    assert "PDF" in antwort.json()["detail"]
    assert gedruckt == []


async def test_drucker_ohne_ipp_adresse_wird_abgelehnt(client: AsyncClient) -> None:
    await _einrichten(client)
    werte = (await client.get("/vorkochen/einstellungen")).json()

    antwort = await client.put("/vorkochen/einstellungen", json={**werte, "drucker": "http://x/"})

    assert antwort.status_code == 422
