"""Wer Regeldateien schreiben darf - ohne Datenbank.

Regeldateien sind Programmcode: der Pruefdienst fuehrt sie aus, mit seinem
Konto und seiner Umgebung. Wer sie schreibt, kommt an das Passwort des
Dienstkontos und darueber an die DFBnet-Zugaenge ALLER Staffelleiter
(Sicherheitspruefung am 03.12.2026). "Verwalten" im StaffelPilot reicht
dafuer nicht.
"""

from __future__ import annotations

import pytest
from homepi_core.auth import Rolle

from homepi_staffelpilot import dienst


class TestRegelnSchreiben:
    def test_der_betreiber_darf(self) -> None:
        rechte = {"staffelpilot": Rolle.VERWALTER, "verwaltung": Rolle.VERWALTER}

        assert dienst.darf_regeln_schreiben(rechte, ist_dienst=False)

    def test_ein_staffelleiter_mit_verwalterrecht_darf_nicht(self) -> None:
        assert not dienst.darf_regeln_schreiben({"staffelpilot": Rolle.VERWALTER}, ist_dienst=False)

    def test_die_verwaltung_allein_reicht_auch_nicht(self) -> None:
        """Ohne Recht im StaffelPilot sieht er die Regeln gar nicht."""
        assert not dienst.darf_regeln_schreiben({"verwaltung": Rolle.VERWALTER}, ist_dienst=False)

    @pytest.mark.parametrize("rolle", [Rolle.LESER, Rolle.NUTZER])
    def test_weniger_als_verwalten_in_der_verwaltung_reicht_nicht(self, rolle: Rolle) -> None:
        rechte = {"staffelpilot": Rolle.VERWALTER, "verwaltung": rolle}

        assert not dienst.darf_regeln_schreiben(rechte, ist_dienst=False)

    def test_der_pruefdienst_darf_seine_vorlagen_anbieten(self) -> None:
        """Er bringt sie mit; sie liegen ohnehin in seinem Abbild."""
        assert dienst.darf_regeln_schreiben({}, ist_dienst=True)

    def test_die_ablehnung_sagt_warum_und_wer(self) -> None:
        with pytest.raises(dienst.RegelnNurBetreiber) as fehler:
            dienst.pruefe_regeln_schreiben({"staffelpilot": Rolle.VERWALTER}, ist_dienst=False)

        assert fehler.value.status == 403
        assert "Programmcode" in str(fehler.value)
        assert "Verwaltung" in str(fehler.value)
