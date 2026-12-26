"""Jede Sicht muss durch den Vertrag nach aussen passen.

Die Antwort des Tisches (``Tischstand.partie``) unterscheidet die Spiele am
Feld ``spiel``. Fehlt dort eine Sicht, rechnet der Server die Partie zwar
aus, kann sie aber nicht ausliefern - der Benutzer sieht nur "Die Anfrage
konnte nicht verarbeitet werden".
"""

from __future__ import annotations

import random
from typing import Any

import pytest
from pydantic import TypeAdapter

from homepi_spiele.dienst import SPIELE
from homepi_spiele.regeln import Spiel
from homepi_spiele.schemas import PartieSicht

_VERTRAG: TypeAdapter[Any] = TypeAdapter(PartieSicht)


@pytest.mark.parametrize("spiel", list(SPIELE.values()), ids=list(SPIELE))
def test_jede_sicht_passt_in_den_vertrag(spiel: Spiel[Any]) -> None:
    zustand = spiel.neu(1, random.Random(3))
    plaetze = (1, 2, 3, 4) if spiel.modus == "teams" else (1, 2)
    for sitz in (None, *plaetze):
        sicht = spiel.sicht(zustand, sitz)
        _VERTRAG.validate_python(sicht)
        _VERTRAG.validate_json(sicht.model_dump_json())
