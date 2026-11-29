"""Die Joker - rein wie ``dienst``: keine Datenbank, kein ``await``.

Die Leitung waehlt je Runde, welche Joker es gibt. Jeder gewaehlte Joker
steht jedem Spieler einmal zur Verfuegung - mit Teams jedem Team einmal.
Hier steht, wann ein Joker geht und was er bewirkt; ``router`` speichert
nur, wer wann welchen eingesetzt hat.

Was bewusst fehlt: alles, was Eingabefelder sperrt oder den Bildschirm
anderer verdeckt. Ein Joker soll das Spiel wuerzen, nicht stoeren.
"""

from __future__ import annotations

import datetime as dt
import math
import random
import uuid
from collections import Counter
from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass

from homepi_core import ServiceError

from . import dienst
from .schemas import (
    AuswahlDaten,
    BildauswahlDaten,
    BildDaten,
    FrageDaten,
    FreitextDaten,
    HotspotDaten,
    SchaetzDaten,
    SortierDaten,
    ZahlDaten,
    Ziel,
    ZuordnenDaten,
)


class JokerUngueltig(ServiceError):
    status = 409
    title = "Joker nicht möglich"


#: Fragetypen, die das Quiz selbst bewertet - nur dort wirken Punkte-Joker.
AUTOMATISCH = frozenset(
    {
        "freitext",
        "zahl",
        "schaetzung",
        "auswahl",
        "bild",
        "hotspot",
        "sortieren",
        "zuordnen",
        "bildauswahl",
    }
)
AUSWAHLEN = frozenset({"auswahl", "bildauswahl"})

MEHR_ZEIT = dt.timedelta(seconds=15)
ZEITDRUCK = dt.timedelta(seconds=10)
NACHSPIELZEIT = dt.timedelta(seconds=10)
WETTE_MAX = 5
KLAU_PUNKTE = 1


@dataclass(frozen=True, slots=True)
class Joker:
    kennung: str
    name: str
    beschreibung: str
    gruppe: str
    #: Fragetypen, bei denen er geht. ``None``: bei jeder Frage.
    typen: frozenset[str] | None
    #: "offen" (Frage laeuft), "gesperrt" (nach dem Sperren), "laeuft"
    #: (jederzeit in der laufenden Runde).
    wann: str = "offen"
    ziel: bool = False
    einsatz: bool = False


_LISTE = [
    # Wissen
    Joker("fuenfzig", "50:50", "Zwei falsche Antworten verschwinden.", "Wissen", AUSWAHLEN),
    Joker("spion", "Spion", "Zeigt, was die anderen bisher gewählt haben.", "Wissen", AUSWAHLEN),
    Joker(
        "buchstabe",
        "Erster Buchstabe",
        "Zeigt den ersten Buchstaben und die Länge der Lösung.",
        "Wissen",
        frozenset({"freitext", "bild"}),
    ),
    Joker(
        "eingrenzen",
        "Eingrenzen",
        "Der Regler schrumpft auf die Hälfte - die Lösung liegt darin.",
        "Wissen",
        frozenset({"schaetzung"}),
    ),
    Joker(
        "richtung",
        "Richtung",
        "Verrät, ob die Zahl größer oder kleiner als ein Wert ist.",
        "Wissen",
        frozenset({"zahl"}),
    ),
    Joker(
        "sortierhilfe",
        "Sortierhilfe",
        "Das erste Element steht schon richtig.",
        "Wissen",
        frozenset({"sortieren"}),
    ),
    Joker(
        "zuordnenhilfe",
        "Zuordnungshilfe",
        "Ein Paar ist vorgegeben.",
        "Wissen",
        frozenset({"zuordnen"}),
    ),
    Joker(
        "lupe",
        "Lupe",
        "Der Zielkreis zählt für dich doppelt so groß.",
        "Wissen",
        frozenset({"hotspot"}),
    ),
    Joker(
        "telefon",
        "Telefonjoker",
        "20 Sekunden lang darfst du jemanden fragen.",
        "Wissen",
        None,
        ziel=True,
    ),
    # Punkte
    Joker(
        "doppelt", "Doppelte Punkte", "Diese Frage zählt für dich doppelt.", "Punkte", AUTOMATISCH
    ),
    Joker(
        "alles_oder_nichts",
        "Alles oder nichts",
        "Richtig zählt dreifach, falsch kostet die Punkte der Frage.",
        "Punkte",
        AUTOMATISCH,
    ),
    Joker(
        "netz",
        "Sicherheitsnetz",
        "Liegst du falsch, gibt es trotzdem die halben Punkte.",
        "Punkte",
        AUTOMATISCH,
    ),
    Joker(
        "freilos",
        "Freilos",
        "Du setzt aus und bekommst die halben Punkte.",
        "Punkte",
        AUTOMATISCH,
    ),
    Joker(
        "wette",
        "Wette",
        f"Setz 1 bis {WETTE_MAX} eigene Punkte - richtig gewinnst du sie, falsch sind sie weg.",
        "Punkte",
        AUTOMATISCH,
        einsatz=True,
    ),
    Joker(
        "jackpot",
        "Jackpot",
        "Liegst du als einzige Person richtig, zählt es vierfach.",
        "Punkte",
        AUTOMATISCH,
    ),
    # Gegeneinander
    Joker(
        "klau",
        "Punkteklau",
        "Nimmt jemandem einen Punkt und gibt ihn dir.",
        "Gegeneinander",
        None,
        ziel=True,
    ),
    Joker(
        "duell",
        "Duell",
        "Liegst du richtig und dein Gegenüber falsch, bekommst du die Punkte der Frage von "
        "ihm - und umgekehrt.",
        "Gegeneinander",
        AUTOMATISCH,
        ziel=True,
    ),
    Joker(
        "schild",
        "Schild",
        "Schützt dich einmal vor Punkteklau, Duell und Zeitdruck.",
        "Gegeneinander",
        None,
        wann="laeuft",
    ),
    Joker(
        "abschreiben",
        "Abschreiben",
        "Du übernimmst die Antwort der Spitze - ohne sie zu sehen.",
        "Gegeneinander",
        AUTOMATISCH,
    ),
    # Zeit
    Joker("mehrzeit", "Mehr Zeit", "15 Sekunden mehr für dich.", "Zeit", AUTOMATISCH),
    Joker(
        "nachspielzeit",
        "Nachspielzeit",
        "Nach dem Sperren noch 10 Sekunden antworten.",
        "Zeit",
        AUTOMATISCH,
        wann="gesperrt",
    ),
    Joker(
        "zweite_chance",
        "Zweite Chance",
        "Nach einem falschen Buzzer noch einmal drücken.",
        "Zeit",
        frozenset({"buzzer"}),
    ),
    Joker(
        "zeitdruck",
        "Zeitdruck",
        "Jemand bekommt 10 Sekunden weniger.",
        "Zeit",
        AUTOMATISCH,
        ziel=True,
    ),
    # Zufall
    Joker(
        "gluecksrad",
        "Glücksrad",
        "Zieht einen zufälligen Joker, der gerade passt.",
        "Zufall",
        None,
    ),
]

#: Alle Joker, in der Reihenfolge, in der sie angeboten werden.
KATALOG: dict[str, Joker] = {j.kennung: j for j in _LISTE}
#: Wer davon getroffen wird, kann sich mit dem Schild schuetzen.
ANGRIFFE = frozenset({"klau", "duell", "zeitdruck"})


def pruefe_wahl(kennungen: Iterable[str]) -> list[str]:
    """Die Auswahl der Leitung - nur bekannte Joker, in fester Reihenfolge."""
    gewaehlt = set(kennungen)
    unbekannt = sorted(gewaehlt - KATALOG.keys())
    if unbekannt:
        raise JokerUngueltig(f"Diesen Joker gibt es nicht: {', '.join(unbekannt)}.")
    return [k for k in KATALOG if k in gewaehlt]


def pruefe_pool(start: Iterable[str], verdienen: Iterable[str]) -> tuple[list[str], list[str]]:
    """Die Joker der Runde: die einen bekommt jeder zu Beginn, die anderen
    nur, wem die Leitung einen schenkt."""
    anfang = pruefe_wahl(start)
    spaeter = pruefe_wahl(verdienen)
    doppelt = [KATALOG[k].name for k in anfang if k in spaeter]
    if doppelt:
        raise JokerUngueltig(
            f"„{doppelt[0]}“ gibt es entweder für alle oder zum Verdienen - nicht beides."
        )
    return anfang, spaeter


def pruefe_gabe(kennung: str, *, pool: Set[str], status: str) -> None:
    eintrag = KATALOG.get(kennung)
    if eintrag is None:
        raise JokerUngueltig("Diesen Joker gibt es nicht.")
    if kennung not in pool:
        raise JokerUngueltig(f"„{eintrag.name}“ ist in dieser Runde nicht dabei.")
    if status == "beendet":
        raise JokerUngueltig("Die Runde ist vorbei - Joker gibt es keine mehr.")


@dataclass(frozen=True, slots=True)
class JokerLage:
    """Was ueber die Runde bekannt sein muss, um ueber einen Einsatz zu entscheiden."""

    status: str
    phase: str
    daten: FrageDaten | None
    hat_frist: bool
    frist_vorbei: bool
    mein_urteil: str | None
    bin_fuehrender: bool


def _richtige(daten: AuswahlDaten | BildauswahlDaten) -> list[int]:
    return dienst._richtige(daten)


def _passt_zur_frage(kennung: str, daten: FrageDaten) -> bool:
    if kennung == "fuenfzig":
        if not isinstance(daten, AuswahlDaten | BildauswahlDaten):
            return False
        richtige = _richtige(daten)
        return len(richtige) == 1 and len(daten.optionen) - 1 >= 2
    if kennung == "buchstabe":
        return isinstance(daten, FreitextDaten | BildDaten) and bool(daten.loesungen)
    return True


def _pruefe(
    eintrag: Joker,
    lage: JokerLage,
    *,
    ziel_ist_ich: bool | None,
    einsatz: int | None,
) -> None:
    if lage.status != "laeuft":
        raise JokerUngueltig("Die Runde läuft gerade nicht.")
    if eintrag.wann == "laeuft":
        return
    if lage.daten is None:
        raise JokerUngueltig("Gerade ist keine Frage offen.")
    typ = lage.daten.typ
    if eintrag.wann == "gesperrt":
        if not (lage.phase == "gesperrt" or (lage.phase == "offen" and lage.frist_vorbei)):
            raise JokerUngueltig("Die Nachspielzeit gibt es erst, wenn die Eingabe zu ist.")
    elif lage.phase != "offen":
        raise JokerUngueltig("Joker gehen, solange die Frage offen ist.")
    if (eintrag.typen is not None and typ not in eintrag.typen) or not _passt_zur_frage(
        eintrag.kennung, lage.daten
    ):
        raise JokerUngueltig(f"„{eintrag.name}“ passt nicht zu dieser Frage.")
    if eintrag.kennung in ("mehrzeit", "zeitdruck") and not lage.hat_frist:
        raise JokerUngueltig("Diese Frage läuft ohne Timer.")
    if eintrag.kennung == "zweite_chance" and lage.mein_urteil != "falsch":
        raise JokerUngueltig("Die zweite Chance gibt es erst nach einem falschen Buzzer.")
    if eintrag.kennung == "abschreiben" and lage.bin_fuehrender:
        raise JokerUngueltig("Du liegst selbst vorn - von wem willst du abschreiben?")
    if eintrag.ziel:
        if ziel_ist_ich is None:
            raise JokerUngueltig("Wähle, wen der Joker treffen soll.")
        if ziel_ist_ich:
            raise JokerUngueltig("Nicht gegen dich selbst.")
    if eintrag.einsatz and (einsatz is None or not 1 <= einsatz <= WETTE_MAX):
        raise JokerUngueltig(f"Setz zwischen 1 und {WETTE_MAX} Punkte.")


def pruefe_einsatz(
    kennung: str,
    *,
    aktiv: set[str],
    vorrat: Mapping[str, int],
    benutzt: Set[str] = frozenset(),
    lage: JokerLage,
    ziel_ist_ich: bool | None = None,
    einsatz: int | None = None,
) -> None:
    """Ob ein Joker jetzt geht. Die Meldungen erreichen den Spieler woertlich.

    ``aktiv`` sind die Joker der Runde, ``vorrat`` die eigenen (siehe
    :func:`vorrat`), ``benutzt`` die schon eingesetzten - fuer die Meldung.
    """
    eintrag = KATALOG.get(kennung)
    if eintrag is None:
        raise JokerUngueltig("Diesen Joker gibt es nicht.")
    if kennung not in aktiv:
        raise JokerUngueltig(f"„{eintrag.name}“ ist in dieser Runde nicht dabei.")
    if vorrat.get(kennung, 0) <= 0:
        if kennung in benutzt:
            raise JokerUngueltig(f"„{eintrag.name}“ hast du schon eingesetzt.")
        raise JokerUngueltig(f"„{eintrag.name}“ musst du dir erst verdienen.")
    _pruefe(eintrag, lage, ziel_ist_ich=ziel_ist_ich, einsatz=einsatz)


def anwendbar(kennung: str, lage: JokerLage) -> bool:
    """Ob ein Joker zur Lage passt - ohne Ziel und Einsatz, fuer die Anzeige."""
    eintrag = KATALOG[kennung]
    try:
        _pruefe(
            eintrag,
            lage,
            ziel_ist_ich=False if eintrag.ziel else None,
            einsatz=1 if eintrag.einsatz else None,
        )
    except JokerUngueltig:
        return False
    return True


def gluecksrad(aktiv: set[str], benutzt: set[str], lage: JokerLage, zufall: random.Random) -> str:
    """Ein zufaelliger Joker, der gerade passt - nichts mit Ziel oder Einsatz,
    das muesste jemand erst auswaehlen."""
    moegliche = sorted(
        k
        for k in aktiv - benutzt - {"gluecksrad"}
        if not KATALOG[k].ziel and not KATALOG[k].einsatz and anwendbar(k, lage)
    )
    if not moegliche:
        raise JokerUngueltig("Das Glücksrad findet gerade nichts Passendes.")
    return zufall.choice(moegliche)


# ------------------------------------------------------------- Hilfen


def fuenfzig_weg(daten: AuswahlDaten | BildauswahlDaten, frage_id: uuid.UUID) -> list[int]:
    """Zwei falsche Antworten - immer dieselben, eine falsche bleibt stehen."""
    richtige = set(_richtige(daten))
    falsche = [i for i in range(len(daten.optionen)) if i not in richtige]
    anzahl = max(0, min(2, len(falsche) - 1))
    return sorted(random.Random(f"{frage_id}:fuenfzig").sample(falsche, anzahl))


def buchstabe(daten: FreitextDaten | BildDaten) -> tuple[str, int]:
    loesung = daten.loesungen[0].strip()
    return loesung[:1], len(loesung)


def eingrenzen(daten: SchaetzDaten, frage_id: uuid.UUID) -> tuple[float, float]:
    """Der halbe Bereich, der die Loesung enthaelt - nicht immer mittig, sonst
    waere die Mitte die Loesung."""
    breite = (daten.maximum - daten.minimum) / 2
    tiefst = max(daten.minimum, daten.loesung - breite)
    hoechst = min(daten.loesung, daten.maximum - breite)
    unten = tiefst + random.Random(f"{frage_id}:eingrenzen").random() * (hoechst - tiefst)
    gerastert = daten.minimum + round((unten - daten.minimum) / daten.schritt) * daten.schritt
    unten = min(max(gerastert, tiefst), hoechst)
    return unten, unten + breite


def richtung(daten: ZahlDaten, frage_id: uuid.UUID) -> str:
    abstand = max(abs(daten.loesung) * 0.25, 1)
    groesser = random.Random(f"{frage_id}:richtung").random() < 0.5
    wert = daten.loesung - abstand if groesser else daten.loesung + abstand
    wert = round(wert) if abs(daten.loesung) >= 10 else round(wert, 1)
    return f"{'größer' if groesser else 'kleiner'} als {dienst._zahl(wert)}"


def sortierhilfe(daten: SortierDaten, frage_id: uuid.UUID) -> tuple[str, str]:
    """Kennung und Text des Elements, das an erster Stelle steht."""
    return dienst.elementkennung(frage_id, 0), daten.elemente[0]


def zuordnenhilfe(daten: ZuordnenDaten, frage_id: uuid.UUID) -> tuple[str, str]:
    """Zeile links (als Text) und die passende Kennung rechts."""
    index = random.Random(f"{frage_id}:zuordnen").randrange(len(daten.paare))
    return str(index), dienst.rechtskennung(frage_id, index)


def lupen_daten(daten: HotspotDaten) -> HotspotDaten:
    return HotspotDaten(
        ziele=[Ziel(x=z.x, y=z.y, radius=min(50, z.radius * 2)) for z in daten.ziele]
    )


# ------------------------------------------------------------- Zeit


def persoenliche_frist(
    frist: dt.datetime | None, *, eigene: set[str], zeitdruck: int
) -> dt.datetime | None:
    if frist is None:
        return None
    if "mehrzeit" in eigene:
        frist += MEHR_ZEIT
    return frist - ZEITDRUCK * zeitdruck


def nachspielzeit_bis(eingesetzt: dt.datetime) -> dt.datetime:
    return eingesetzt + NACHSPIELZEIT


# ------------------------------------------------------------- Wertung


def _haelfte(punkte: int) -> int:
    return math.ceil(punkte / 2)


def wertung(
    basis: dienst.Bewertung, frage_punkte: int, eigene: set[str], *, einzig: bool
) -> dienst.Bewertung:
    """Die Punkte einer Antwort nach den Jokern dieses Spielers."""
    if "freilos" in eigene:
        return dienst.Bewertung(_haelfte(frage_punkte), None)
    if basis.punkte is None:
        return basis
    punkte, richtig = basis.punkte, basis.richtig
    if "netz" in eigene and not richtig:
        punkte = max(punkte, _haelfte(frage_punkte))
    if "doppelt" in eigene:
        punkte *= 2
    if "alles_oder_nichts" in eigene:
        punkte = punkte * 3 if richtig else -frage_punkte
    if "jackpot" in eigene and richtig and einzig:
        punkte *= 4
    return dienst.Bewertung(punkte, richtig)


def wette(
    spieler: uuid.UUID, einsatz: int, richtig: Mapping[uuid.UUID, bool | None]
) -> list[tuple[uuid.UUID, int]]:
    ergebnis = richtig.get(spieler)
    if ergebnis is None:
        return []
    return [(spieler, einsatz if ergebnis else -einsatz)]


def duell(
    herausforderer: uuid.UUID,
    gegner: uuid.UUID,
    punkte: int,
    richtig: Mapping[uuid.UUID, bool | None],
) -> list[tuple[uuid.UUID, int]]:
    """Nur wer richtig liegt, waehrend der andere falsch liegt, gewinnt."""
    a, b = richtig.get(herausforderer), richtig.get(gegner)
    if a is True and b is False:
        return [(herausforderer, punkte), (gegner, -punkte)]
    if b is True and a is False:
        return [(gegner, punkte), (herausforderer, -punkte)]
    return []


# ------------------------------------------------------------- Einsaetze


@dataclass(frozen=True, slots=True)
class Einsatz:
    """Ein gespeicherter Einsatz, wie ``router`` ihn aus der Datenbank liest."""

    id: uuid.UUID
    kennung: str
    spieler_id: uuid.UUID
    team_id: uuid.UUID | None
    frage_id: uuid.UUID | None
    ziel_id: uuid.UUID | None
    wert: Mapping[str, object]


def gehoert(einsatz: Einsatz, spieler_id: uuid.UUID, team_id: uuid.UUID | None) -> bool:
    """Mit Teams gehoeren Joker dem Team, sonst dem Spieler."""
    if team_id is not None:
        return einsatz.team_id == team_id
    return einsatz.spieler_id == spieler_id and einsatz.team_id is None


def benutzt(
    einsaetze: Iterable[Einsatz], spieler_id: uuid.UUID, team_id: uuid.UUID | None
) -> set[str]:
    """Was dieser Spieler oder sein Team schon verbraucht hat. Was das
    Gluecksrad gezogen hat, verbraucht nichts - verbraucht ist das Rad."""
    return {
        e.kennung
        for e in einsaetze
        if gehoert(e, spieler_id, team_id) and not e.wert.get("gluecksrad")
    }


@dataclass(frozen=True, slots=True)
class Gabe:
    """Ein Joker, den die Leitung verschenkt hat - verdient, nicht von Beginn an."""

    kennung: str
    spieler_id: uuid.UUID
    team_id: uuid.UUID | None


def vorrat(
    *,
    start: Iterable[str],
    gaben: Iterable[Gabe],
    einsaetze: Iterable[Einsatz],
    spieler_id: uuid.UUID,
    team_id: uuid.UUID | None,
) -> dict[str, int]:
    """Welche Joker jemand noch hat und wie oft - in der Reihenfolge des Katalogs.

    Jeder Start-Joker einmal, dazu jedes Geschenk, abzueglich des Eingesetzten.
    Mit Teams zaehlt, was dem Team gehoert; ein Geschenk aus der Zeit vor der
    Teamwahl bleibt beim Spieler.
    """
    anzahl: Counter[str] = Counter(set(start))
    for gabe in gaben:
        if (team_id is not None and gabe.team_id == team_id) or (
            gabe.spieler_id == spieler_id and gabe.team_id is None
        ):
            anzahl[gabe.kennung] += 1
    for einsatz in einsaetze:
        if gehoert(einsatz, spieler_id, team_id) and not einsatz.wert.get("gluecksrad"):
            anzahl[einsatz.kennung] -= 1
    return {k: anzahl[k] for k in KATALOG if anzahl[k] > 0}


def aktiver_schild(
    einsaetze: Iterable[Einsatz], spieler_id: uuid.UUID, team_id: uuid.UUID | None
) -> Einsatz | None:
    return next(
        (
            e
            for e in einsaetze
            if e.kennung == "schild"
            and gehoert(e, spieler_id, team_id)
            and not e.wert.get("verbraucht")
        ),
        None,
    )


def bei_frage(einsaetze: Iterable[Einsatz], frage_id: uuid.UUID | None) -> list[Einsatz]:
    return [e for e in einsaetze if frage_id is not None and e.frage_id == frage_id]


def eigene(einsaetze: Iterable[Einsatz], spieler_id: uuid.UUID) -> set[str]:
    """Die wirksamen Joker eines Spielers - abgewehrte zaehlen nicht."""
    return {
        e.kennung for e in einsaetze if e.spieler_id == spieler_id and not e.wert.get("geblockt")
    }


def zeitdruck_gegen(einsaetze: Iterable[Einsatz], spieler_id: uuid.UUID) -> int:
    return sum(
        1
        for e in einsaetze
        if e.kennung == "zeitdruck" and e.ziel_id == spieler_id and not e.wert.get("geblockt")
    )
