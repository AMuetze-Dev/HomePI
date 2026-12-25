"""Die Anmeldung selbst - ohne sie erscheint das Artefakt nirgends."""

from __future__ import annotations

from homepi_core import Modul, Zugang


def test_modul_ist_korrekt_beschrieben(modul: Modul) -> None:
    assert modul.id == "spiele"
    assert modul.titel == "Spiele"
    assert modul.praefix == "/spiele"
    assert modul.version


def test_der_zugang_ist_bewusst_offen(modul: Modul) -> None:
    """Offen wie das Quiz: Die Handys am Tisch und der Fernseher haben kein
    Konto. Was verdeckt ist, schuetzt das Token des Platzes, nicht die
    Anmeldung - und Tische sind begrenzt (``TISCHE_HOECHSTENS``)."""
    assert modul.zugang is Zugang.OEFFENTLICH
    assert modul.sichtbar_fuer(None)


def test_manifest_hat_die_felder_der_kachel(modul: Modul) -> None:
    eintrag = modul.manifest()

    assert eintrag["status"] == "bereit"
    assert eintrag["pfad"] == "/spiele"


def test_entry_point_zeigt_auf_dieses_modul() -> None:
    """Prueft die Verdrahtung in pyproject.toml - ein Tippfehler dort faellt
    sonst erst auf, wenn die Kachel im Betrieb fehlt."""
    from importlib.metadata import entry_points

    punkte = {p.name: p for p in entry_points(group="homepi.module")}

    assert "spiele" in punkte, "Artefakt ist nicht als homepi.module angemeldet"
    assert punkte["spiele"].load().id == "spiele"


def test_jeder_endpunkt_hat_eine_beschreibung(modul: Modul) -> None:
    """Ohne summary bleibt der Endpunkt in der generischen Ansicht namenlos."""
    ohne = [
        f"{methode.upper()} {route.path}"
        for route in modul.router.routes
        for methode in getattr(route, "methods", set()) - {"HEAD", "OPTIONS"}
        if not getattr(route, "summary", None)
    ]

    assert not ohne, f"ohne summary: {', '.join(ohne)}"
