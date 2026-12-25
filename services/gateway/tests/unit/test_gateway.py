"""Das Gateway selbst: findet es die Artefakte und haengt es sie richtig ein?"""

from __future__ import annotations

from httpx import AsyncClient


async def test_haushaltsbuch_modul_wird_gefunden(angemeldet: AsyncClient) -> None:
    """Der Entry Point ist die einzige Verdrahtung zwischen Artefakt und
    Gateway - ein Tippfehler dort faellt sonst erst im Betrieb auf."""
    eintraege = (await angemeldet.get("/module")).json()

    nach_id = {e["id"]: e for e in eintraege}
    assert "haushaltsbuch" in nach_id
    assert nach_id["haushaltsbuch"]["pfad"] == "/haushaltsbuch"
    assert nach_id["haushaltsbuch"]["status"] == "bereit"


async def test_kein_modul_ist_defekt(angemeldet: AsyncClient) -> None:
    defekt = [e for e in (await angemeldet.get("/module")).json() if e["status"] == "fehler"]

    assert not defekt, f"Module konnten nicht geladen werden: {defekt}"


async def test_ohne_anmeldung_ist_nur_das_oeffentliche_zu_sehen(client: AsyncClient) -> None:
    """Ein Besucher ohne Konto soll nicht erfahren, was hier sonst laeuft.

    Drei Artefakte sind oeffentlich: das Tischtennisturnier, dessen
    Dashboard-Ansicht ohne Anmeldung erreichbar sein soll
    (modules/tischtennis), das Quiz, bei dem Mitspieler ohne Konto
    beitreten (modules/quiz, bestaetigt am 2026-11-28), und die Spiele, an
    deren Tisch sich jeder ohne Konto setzt (modules/spiele, bestaetigt am
    2026-12-25: "Tische anlegen darf jeder"). Deshalb steht die
    Liste hier namentlich und nicht als "alles, was sich oeffentlich nennt" -
    ein weiteres oeffentliches Artefakt soll eine Entscheidung sein, die
    jemand hier bestaetigt, und kein Nebeneffekt.
    """
    sichtbar = {eintrag["id"] for eintrag in (await client.get("/module")).json()}

    assert sichtbar == {"tischtennis", "quiz", "spiele"}


async def test_info_nennt_nur_die_anzahl(client: AsyncClient) -> None:
    """/info braucht keine Anmeldung - die Namen der Artefakte gehen nur den
    etwas an, der sie sehen darf."""
    koerper = (await client.get("/info")).json()

    assert koerper["service"] == "gateway"
    assert koerper["module"] >= 1


async def test_router_haengt_unter_dem_praefix(angemeldet: AsyncClient) -> None:
    """Ohne Datenbank antwortet der Endpunkt mit 500 - aber eben nicht mit 404.
    Dass die Route existiert, ist hier die Frage; ob sie Daten liefert, prueft
    der Integrationstest des Moduls."""
    antwort = await angemeldet.get("/haushaltsbuch/personen")

    assert antwort.status_code == 500
    assert antwort.status_code != 404


async def test_ohne_recht_kommt_niemand_an_das_haushaltsbuch(client: AsyncClient) -> None:
    """Die Pruefung haengt am ganzen Router. Sie gilt damit auch fuer Endpunkte,
    die es heute noch gar nicht gibt."""
    antwort = await client.get("/haushaltsbuch/personen")

    assert antwort.status_code == 401
    assert "problem+json" in antwort.headers["content-type"]


async def test_openapi_beschreibt_die_modulpfade(client: AsyncClient) -> None:
    """Die generische Ansicht im Frontend liest genau dieses Schema. In
    Produktion ist es zu - siehe homepi_core."""
    pfade = (await client.get("/openapi.json")).json()["paths"]

    assert any(p.startswith("/haushaltsbuch") for p in pfade)


async def test_die_anmeldung_ist_erreichbar(client: AsyncClient) -> None:
    """Ohne diesen Endpunkt kaeme niemand an die geschuetzten Artefakte."""
    antwort = await client.post("/auth/anmelden", json={"name": "x", "passwort": "y"})

    # Ohne Datenbank scheitert der Aufruf - aber die Route ist da.
    assert antwort.status_code != 404


async def test_unbekannter_pfad_liefert_problem_json(client: AsyncClient) -> None:
    antwort = await client.get("/gibtsnicht")

    assert antwort.status_code == 404
    assert "problem+json" in antwort.headers["content-type"]


async def test_die_verwaltung_ist_geladen(angemeldet: AsyncClient) -> None:
    """Ohne dieses Artefakt kann niemand Konten anlegen oder Rechte vergeben -
    es gehoert zum Gateway wie die Anmeldung selbst."""
    nach_id = {e["id"]: e for e in (await angemeldet.get("/module")).json()}

    assert "verwaltung" in nach_id
    assert nach_id["verwaltung"]["status"] == "bereit"


async def test_die_ersteinrichtung_ist_erreichbar(client: AsyncClient) -> None:
    """Ohne Konto kaeme sonst niemand hinein - und ohne Anmeldung, denn es gibt
    ja noch niemanden, der sich anmelden koennte."""
    antwort = await client.get("/auth/einrichtung")

    # Ohne Datenbank scheitert die Abfrage - aber die Route ist da.
    assert antwort.status_code != 404


def test_die_tabellenklassen_aller_artefakte_vertragen_sich() -> None:
    """Alle Artefakte teilen ein Register fuer Tabellenklassen.

    Zwei gleichnamige Klassen (am 06.12.2026: `Spiel` in tischtennis und in
    schiedsrichter) machen jede Beziehung, die die Klasse beim Namen nennt,
    mehrdeutig. Das scheitert erst bei der ersten Abfrage - und dann im
    fremden Artefakt, nicht in dem, das den Namen doppelt vergeben hat.
    """
    from importlib.metadata import entry_points

    from sqlalchemy.orm import configure_mappers

    for eintrag in entry_points(group="homepi.module"):
        eintrag.load()

    configure_mappers()
