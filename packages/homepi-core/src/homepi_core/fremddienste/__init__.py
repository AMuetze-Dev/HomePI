"""Fremde Dienste: was ein Artefakt dafuer an Schluesseln und Adressen braucht.

Ein Artefakt meldet seine Dienste an ``Modul`` an:

    modul = Modul(
        id="wetter",
        ...,
        fremddienste=(
            Fremddienst(
                id="vorhersage",
                titel="Wetterdienst",
                werte=(Einstellwert("WETTER_SCHLUESSEL", "API-Schlüssel"),),
                pruefen=pruefe_wetterdienst,
            ),
        ),
    )

Damit erscheinen sie in der Verwaltung unter "Schlüssel & Dienste" und lassen
sich dort im laufenden Betrieb eintragen, aendern und pruefen. Gelesen wird
mit ``speicher.werte``: Was in der Verwaltung steht, geht vor; sonst gilt die
gleichnamige Umgebungsvariable.

Nur Angemeldetes ist aenderbar, und nur Variablen mit dem Namen des Artefakts
davor. Datenbank, Domain und Hauptschluessel bleiben in der .env: Sie werden
gebraucht, bevor es eine Oberflaeche gibt.

Diese Datei kommt mit der Standardbibliothek aus - ``modules`` braucht sie.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass

_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
_VARIABLE = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$")

#: Womit die Werte verschluesselt werden. Der erste verschluesselt, entschluesselt
#: wird mit jedem: So laesst sich HOMEPI_SCHLUESSEL nachruesten, ohne dass etwas
#: unlesbar wird, das mit dem des StaffelPilot abgelegt wurde.
HAUPTSCHLUESSEL = ("HOMEPI_SCHLUESSEL", "STAFFELPILOT_SCHLUESSEL")

#: Bekommt die geltenden Werte, antwortet mit einem Satz fuer Menschen und
#: wirft einen ``ServiceError``, wenn der Dienst sie nicht annimmt.
Pruefung = Callable[[Mapping[str, str]], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class Einstellwert:
    #: Zugleich die Umgebungsvariable, die sonst gilt.
    name: str
    titel: str
    hinweis: str = ""
    #: Geheimes wird nie wieder gezeigt, nur seine letzten Zeichen.
    geheim: bool = True
    #: Wohin die Geheimnisse dieses Dienstes gehen. Aendert sie sich, muessen
    #: sie neu eingegeben werden.
    adresse: bool = False

    def __post_init__(self) -> None:
        if not _VARIABLE.match(self.name):
            raise ValueError(f"'{self.name}' ist kein Name für eine Umgebungsvariable")


@dataclass(frozen=True, slots=True)
class Fremddienst:
    id: str
    titel: str
    werte: tuple[Einstellwert, ...]
    pruefen: Pruefung
    #: Wofuer er gebraucht wird und woher der Schluessel kommt.
    beschreibung: str = ""

    def __post_init__(self) -> None:
        if not _ID.match(self.id):
            raise ValueError(f"'{self.id}' ist keine gültige Kennung für einen Dienst")
        if not self.werte:
            raise ValueError(f"Dienst '{self.id}' braucht mindestens einen Wert")
        if len(set(self.namen)) != len(self.namen):
            raise ValueError(f"Dienst '{self.id}' nennt einen Wert doppelt")

    @property
    def namen(self) -> tuple[str, ...]:
        return tuple(w.name for w in self.werte)


def pruefe_anmeldung(modul_id: str, dienste: Sequence[Fremddienst]) -> None:
    """Wirft beim Start, nicht erst beim Verwalter."""
    kennungen = [d.id for d in dienste]
    namen = [n for d in dienste for n in d.namen]
    if len(set(kennungen)) != len(kennungen) or len(set(namen)) != len(namen):
        raise ValueError(f"Modul '{modul_id}' meldet einen Dienst oder Wert doppelt an")
    vorsatz = modul_id.upper().replace("-", "_") + "_"
    for name in namen:
        if not name.startswith(vorsatz):
            raise ValueError(
                f"Modul '{modul_id}' darf '{name}' nicht anmelden - nur Namen mit {vorsatz}"
            )
        if name in HAUPTSCHLUESSEL:
            raise ValueError(f"'{name}' ist ein Hauptschlüssel und bleibt in der .env")


__all__ = ["HAUPTSCHLUESSEL", "Einstellwert", "Fremddienst", "Pruefung", "pruefe_anmeldung"]
