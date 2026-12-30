"""Die Spielregeln - rein, ohne Datenbank, ohne Netz.

Jedes Spiel ist eine Unterklasse von ``Spiel``: Es legt einen Zustand an,
wendet Zuege darauf an, sagt, wer dran ist und wer gewonnen hat, und baut
fuer jeden Platz eine **Sicht**. Die Sicht ist das Einzige, was je ein
Browser bekommt; der Zustand bleibt auf dem Server. Was ein Spieler nicht
wissen darf (die gegnerischen Schiffe), steht deshalb gar nicht erst in
seiner Antwort - es gibt nichts, was man im Browser aufdecken koennte.

Plaetze heissen 1 und 2. ``None`` ist die Tafel: der Fernseher, den beide
sehen. Sie bekommt nur, was beide Spieler wissen duerfen.

Ein **gemeinsames** Spiel (``gemeinsam = True``) spielen beide zusammen gegen
das Raetsel: Beide duerfen jederzeit, es gibt keinen Sieger, und Aufgeben
heisst Aufloesen - das Spiel deckt dann seine Loesung auf.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, ClassVar, Literal

from homepi_core import ServiceError
from pydantic import BaseModel, TypeAdapter, ValidationError


class Regelverstoss(ServiceError):
    status = 409
    title = "Zug nicht erlaubt"


@dataclass(frozen=True, slots=True)
class Ergebnis:
    #: 1 oder 2; ``None`` heisst unentschieden.
    gewinner: int | None
    #: In einem Satz, so wie er auf der Tafel steht: "Schachmatt".
    grund: str
    #: Zusammen gegen das Raetsel - dann zaehlt nur, ob es geschafft ist.
    gemeinsam: bool = False
    geschafft: bool = False


@dataclass(frozen=True, slots=True)
class Tageswert:
    """Was einer im Spiel des Tages erreicht hat - für die Rangliste aller.

    Verglichen wird in dieser Reihenfolge: fertig vor laufend, geschafft vor
    gescheitert, weniger ``fehler``, dann weniger Sekunden. Die Zeit ist nur
    die Verfeinerung, wenn alles andere gleich ist."""

    fertig: bool
    geschafft: bool = False
    #: Was zählt und wo weniger besser ist: Züge, Versuche, falsche Antworten.
    fehler: int = 0
    #: Ab Los bis fertig. ``None``, wo das Spiel keine Uhr hat.
    sekunden: float | None = None
    #: So steht es in der Liste: "14 Züge · 2:07".
    text: str = ""

    def rang(self) -> tuple[bool, bool, int, int]:
        """Kleiner ist besser. Sekunden ganz - Bruchteile sind keine Leistung."""
        sekunden = round(self.sekunden) if self.sekunden is not None else 0
        return (not self.fertig, not self.geschafft, self.fehler, sekunden)


def gegner(sitz: int) -> int:
    return 3 - sitz


#: Wie viele gegen wen. Die Übersicht gruppiert danach. ``einzel`` und
#: ``teams`` (2 gegen 2) sind vorgesehen, aber noch ohne Spiel - der Tisch
#: hat heute genau zwei Plätze.
Modus = Literal["einzel", "duell", "gemeinsam", "teams"]
#: Welche Art Spiel - die zweite Ebene der Übersicht.
Familie = Literal["brett", "karten", "raten"]

#: Wie schwer ein Rätsel ist, das der Computer legt. Ohne Angabe: mittel.
Stufe = Literal["leicht", "mittel", "schwer"]
STUFEN: tuple[Stufe, ...] = ("leicht", "mittel", "schwer")


class Spiel[Z: BaseModel](ABC):
    kennung: ClassVar[str]
    titel: ClassVar[str]
    beschreibung: ClassVar[str]
    #: Hinter dem i: worum es geht, in einem Satz ...
    ziel: ClassVar[str]
    #: ... und wie gespielt wird, in wenigen Schritten.
    ablauf: ClassVar[tuple[str, ...]]
    #: Fuer den Zustand in der Datenbank (JSONB).
    zustand_typ: ClassVar[type[BaseModel]]
    #: Duell, gemeinsam gegen das Spiel, später allein oder 2 gegen 2.
    modus: ClassVar[Modus] = "duell"
    familie: ClassVar[Familie]
    #: Das Spiel ist an den Tag gebunden: Der Dienst mischt mit dem Datum,
    #: heute bekommen alle dasselbe Rätsel.
    tagesgebunden: ClassVar[bool] = False
    #: Das Spiel braucht die Uhr: Der Dienst gibt jedem Zug ``jetzt`` mit
    #: (ISO-Zeitpunkt, vom Server - was der Browser schickt, wird ersetzt).
    zeitgebunden: ClassVar[bool] = False
    #: Das Spiel bekommt etwas aus der Datenbank mit - etwa die Fragen des
    #: Tages. Der Router holt es, ``neu_mit`` bekommt es; ohne bleibt ``neu``.
    vorgabe: ClassVar[str | None] = None
    #: Je Stufe in einem Satz, was sie ausmacht: "38 Zahlen stehen schon da".
    #: Leer heißt: Hier gibt es nichts einzustellen - zwei Menschen spielen
    #: gegeneinander, oder das Rätsel ist für alle gleich.
    stufen: ClassVar[Mapping[Stufe, str]] = {}

    @property
    def gemeinsam(self) -> bool:
        """Beide zusammen gegen das Rätsel, statt gegeneinander."""
        return self.modus == "gemeinsam"

    @abstractmethod
    def neu(self, beginner: int, zufall: random.Random) -> Z: ...

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> Z:
        """Wie ``neu``, auf einer Stufe. Wer ``stufen`` nennt, legt hier fest,
        was sie bedeuten; ``neu`` ist dann die mittlere."""
        return self.neu(beginner, zufall)

    def neu_mit(self, beginner: int, zufall: random.Random, vorgabe: Any) -> Z:
        """Wie ``neu``, mit dem, was ``vorgabe`` aus der Datenbank verlangt."""
        return self.neu(beginner, zufall)

    @abstractmethod
    def ziehen(self, zustand: Z, sitz: int, zug: Mapping[str, Any], zufall: random.Random) -> Z:
        """Wendet einen Zug an und gibt den neuen Zustand zurueck. Der alte
        bleibt unberuehrt - ein abgelehnter Zug hinterlaesst nichts."""

    @abstractmethod
    def am_zug(self, zustand: Z) -> frozenset[int]:
        """Wer gerade etwas tun darf. Leer, wenn das Spiel vorbei ist."""

    @abstractmethod
    def ergebnis(self, zustand: Z) -> Ergebnis | None: ...

    @abstractmethod
    def sicht(self, zustand: Z, sitz: int | None) -> BaseModel: ...

    def aufloesen(self, zustand: Z) -> Z:
        """Ein gemeinsames Spiel wird aufgegeben: Danach zeigt die Sicht die
        Loesung. Gegeneinander gibt es nichts aufzuloesen."""
        return zustand

    def laden(self, daten: Mapping[str, Any]) -> Z:
        return self.zustand_typ.model_validate(daten)  # type: ignore[return-value]

    # -- Nur für Spiele des Tages: Jeder spielt seinen Teil, wann er will -
    #    auch an einem anderen Tisch. Der Dienst hebt ihn unter dem Namen auf.

    def tagesteil(self, zustand: Z, sitz: int) -> dict[str, Any] | None:
        """Was ``sitz`` von diesem Spiel schon gespielt hat - ``None``, solange
        er nicht angefangen hat."""
        raise NotImplementedError(f"{self.kennung} ist kein Spiel des Tages.")

    def mit_tagesteil(self, zustand: Z, sitz: int, teil: Mapping[str, Any]) -> Z:
        """Setzt einen aufgehobenen Teil auf ``sitz`` ein."""
        raise NotImplementedError(f"{self.kennung} ist kein Spiel des Tages.")

    def tageswerte(
        self, teile: Mapping[str, Mapping[str, Any]], raetsel: Callable[[], Z]
    ) -> dict[str, Tageswert]:
        """Je Name, was er mit seinem Teil erreicht hat - für die Rangliste
        über alle Tische. ``raetsel`` legt das Rätsel des Tages, falls ein
        Spiel es zum Werten braucht; die meisten haben alles im Teil."""
        raise NotImplementedError(f"{self.kennung} ist kein Spiel des Tages.")


def lies_zug[Zug](adapter: TypeAdapter[Zug], zug: Mapping[str, Any]) -> Zug:
    """Ein Zug aus dem Netz, gegen sein Modell geprueft. Was nicht passt, ist
    kein Absturz, sondern ein abgelehnter Zug mit Grund."""
    try:
        return adapter.validate_python(zug)
    except ValidationError as fehler:
        raise Regelverstoss("Diesen Zug gibt es in diesem Spiel nicht.") from fehler


def pruefe_dran(spiel: Spiel[Any], zustand: Any, sitz: int) -> None:
    if spiel.ergebnis(zustand) is not None:
        raise Regelverstoss("Die Partie ist vorbei.")
    if sitz not in spiel.am_zug(zustand):
        raise Regelverstoss("Du bist nicht dran.")
