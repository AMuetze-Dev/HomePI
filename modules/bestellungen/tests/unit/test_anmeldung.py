"""Die Anmeldung selbst - ohne sie erscheint das Artefakt nirgends."""

from __future__ import annotations

from homepi_core import Modul, Zugang
from homepi_core.auth import Rolle


def test_modul_ist_korrekt_beschrieben(modul: Modul) -> None:
    assert modul.id == "bestellungen"
    assert modul.titel == "Bestellungen"
    assert modul.praefix == "/bestellungen"
    assert modul.version


def test_der_zugang_ist_bewusst_gesetzt(modul: Modul) -> None:
    """Waere das Artefakt versehentlich oeffentlich, saehe es jeder Besucher -
    auch die, fuer die es nicht gedacht ist."""
    assert modul.zugang is Zugang.GESCHUETZT
    assert not modul.sichtbar_fuer(None)
    # Wer hineinkommt, sieht Passwoerter im Klartext - ein Leser also nicht.
    assert not modul.sichtbar_fuer({"bestellungen": Rolle.LESER})
    assert modul.sichtbar_fuer({"bestellungen": Rolle.NUTZER})


def test_manifest_hat_die_felder_der_kachel(modul: Modul) -> None:
    eintrag = modul.manifest()

    assert eintrag["status"] == "bereit"
    assert eintrag["pfad"] == "/bestellungen"


def test_entry_point_zeigt_auf_dieses_modul() -> None:
    """Prueft die Verdrahtung in pyproject.toml - ein Tippfehler dort faellt
    sonst erst auf, wenn die Kachel im Betrieb fehlt."""
    from importlib.metadata import entry_points

    punkte = {p.name: p for p in entry_points(group="homepi.module")}

    assert "bestellungen" in punkte, "Artefakt ist nicht als homepi.module angemeldet"
    assert punkte["bestellungen"].load().id == "bestellungen"


def test_jeder_endpunkt_hat_eine_beschreibung(modul: Modul) -> None:
    """Ohne summary bleibt der Endpunkt in der generischen Ansicht namenlos."""
    ohne = [
        f"{methode.upper()} {route.path}"
        for route in modul.router.routes
        for methode in getattr(route, "methods", set()) - {"HEAD", "OPTIONS"}
        if not getattr(route, "summary", None)
    ]

    assert not ohne, f"ohne summary: {', '.join(ohne)}"
