"""Das Passwort noch einmal, bevor etwas Heikles geschieht."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from homepi_core.auth import Benutzer
from homepi_core.auth.bestaetigung import bestaetige_passwort
from homepi_core.auth.dienst import PasswortFalsch, ZuVieleVersuche
from homepi_core.auth.drossel import Anmeldedrossel
from homepi_core.auth.passwoerter import hashe_passwort

PASSWORT = "korrekt-pferd-batterie"
JETZT = datetime(2026, 12, 15, 12, tzinfo=UTC)


@pytest.fixture(scope="module")
def chefin() -> Benutzer:
    return Benutzer(name="chefin", passwort_hash=hashe_passwort(PASSWORT), passwort_wechseln=False)


def test_das_richtige_geht_durch_und_vergisst_fehlversuche(chefin: Benutzer) -> None:
    drossel = Anmeldedrossel()
    drossel.vermerke("chefin", JETZT)
    bestaetige_passwort(drossel, chefin, PASSWORT, JETZT)
    assert drossel.fehlversuche("chefin") == []


def test_das_falsche_ist_kein_401(chefin: Benutzer) -> None:
    """401 hiesse "nicht angemeldet" - das stimmt ja nicht."""
    drossel = Anmeldedrossel()
    with pytest.raises(PasswortFalsch) as fehler:
        bestaetige_passwort(drossel, chefin, "falsch", JETZT)
    assert fehler.value.status == 403
    assert len(drossel.fehlversuche("chefin")) == 1


def test_wer_raet_wird_gebremst_auch_mit_dem_richtigen(chefin: Benutzer) -> None:
    drossel = Anmeldedrossel()
    for _ in range(20):
        drossel.vermerke("chefin", JETZT)
    with pytest.raises(ZuVieleVersuche):
        bestaetige_passwort(drossel, chefin, PASSWORT, JETZT + timedelta(seconds=1))
