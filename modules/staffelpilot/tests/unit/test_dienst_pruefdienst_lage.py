"""Ob jemand den Auftrag abholt -- ohne Datenbank.

Ein Auftrag, der auf "angefordert" steht, sieht von aussen gleich aus, ob der
Pruefdienst gleich kommt oder nie. Die Oberflaeche soll das unterscheiden
koennen: sonst wartet der Staffelleiter vor einer Anmeldung, die nie beginnt.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homepi_staffelpilot import dienst

JETZT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
LANGE_HER = JETZT - timedelta(hours=1)


def lage(
    *,
    dienstkonto: str = "pruefdienst",
    zuletzt: datetime | None = None,
    seit: datetime = LANGE_HER,
) -> str:
    return dienst.pruefdienst_lage(
        dienstkonto=dienstkonto, zuletzt=zuletzt, gateway_seit=seit, jetzt=JETZT
    )


class TestPruefdienstLage:
    def test_ohne_benanntes_konto_fehlt_er(self) -> None:
        """Dann holt nie jemand ab -- egal, wie lange man wartet."""
        assert lage(dienstkonto="") == "fehlt"
        assert lage(dienstkonto="   ", zuletzt=JETZT) == "fehlt"

    def test_eben_gesehen_ist_er_bereit(self) -> None:
        assert lage(zuletzt=JETZT - timedelta(seconds=5)) == "bereit"

    def test_im_leerlauf_fragt_er_seltener_und_ist_trotzdem_da(self) -> None:
        """Im Leerlauf fragt er hoechstens alle halbe Minute -- das ist kein
        Ausfall."""
        assert lage(zuletzt=JETZT - timedelta(seconds=dienst.PRUEFDIENST_STILL_S - 1)) == "bereit"

    def test_lange_nicht_gesehen_ist_er_still(self) -> None:
        assert lage(zuletzt=JETZT - timedelta(seconds=dienst.PRUEFDIENST_STILL_S + 1)) == "still"

    def test_nie_gesehen_ist_er_still(self) -> None:
        assert lage(zuletzt=None) == "still"

    def test_kurz_nach_dem_start_des_gateways_ist_nie_gesehen_noch_kein_ausfall(self) -> None:
        """Nach einem Neustart weiss das Gateway noch nichts. Der Dienst meldet
        sich binnen Sekunden; bis dahin waere "meldet sich nicht" falsch."""
        assert lage(zuletzt=None, seit=JETZT - timedelta(seconds=10)) == "bereit"
