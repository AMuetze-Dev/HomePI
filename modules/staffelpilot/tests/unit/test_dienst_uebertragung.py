"""Gescheiterte Übertragungen: was dasteht, und wann „selbst geprüft" geht."""

from __future__ import annotations

import pytest

from homepi_staffelpilot import dienst


class TestSelbstGeprueft:
    def test_eine_gescheiterte_freigabe(self) -> None:
        assert dienst.selbst_pruefen("prueferfreigabe", "fehler") == "selbst"

    @pytest.mark.parametrize("zustand", ["offen", "laeuft", "fertig", "selbst"])
    def test_nur_was_gescheitert_ist(self, zustand: str) -> None:
        """Solange der Prüfdienst noch dran ist, meldet er selbst."""
        with pytest.raises(dienst.ZustandUnmoeglich):
            dienst.selbst_pruefen("prueferfreigabe", zustand)

    def test_keine_fallanlage(self) -> None:
        """Dort fehlte danach das Aktenzeichen, und ohne das gibt es keine
        Mail an den Sportrichter."""
        with pytest.raises(dienst.ZustandUnmoeglich, match="Fallanlage"):
            dienst.selbst_pruefen("fallanlage", "fehler")


class TestGrundUndEinzelheiten:
    def test_die_erste_zeile_ist_der_grund(self) -> None:
        assert dienst.fehler_teilen("Kein Knopf.\nKnöpfe: A\nAdresse: B") == (
            "Kein Knopf.",
            "Knöpfe: A\nAdresse: B",
        )

    def test_eine_zeile_hat_keine_einzelheiten(self) -> None:
        assert dienst.fehler_teilen("Zeitüberschreitung") == ("Zeitüberschreitung", "")

    def test_ohne_meldung_steht_das_da(self) -> None:
        assert dienst.fehler_teilen("")[0] == "Der Prüfdienst hat keinen Grund genannt."


def test_die_adresse_fuehrt_auf_den_bericht() -> None:
    assert dienst.bericht_adresse("031CG98") == (
        "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/031CG98?dmg_company=DFBNET"
    )
