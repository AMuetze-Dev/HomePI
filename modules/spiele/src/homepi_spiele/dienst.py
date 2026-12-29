"""Die Entscheidungen rund um den Tisch.

REIN: keine Datenbank, kein await. Die Spielregeln selbst stehen je Spiel
in ``regeln/`` - hier steht, was fuer alle gilt: wer sich wohin setzt, wann
eine Partie beginnt, wer anfaengt, was Aufgeben heisst und wie die Bilanz
zwischen zwei Namen aussieht.

Ein **Tisch** ist der Abend: ein Code, bis zu vier Plaetze, eine Tafel. Auf
ihm laeuft hoechstens eine **Partie**, danach die naechste - gleiches Spiel
oder ein anderes. Die Plaetze bleiben dabei besetzt.

Wer mitspielt, haengt an der Spielart: ein **Duell** und ein gemeinsames
Spiel an Platz 1 und 2, ein **Allein**-Spiel an dem, der es gewaehlt hat,
**2 gegen 2** an allen vier. Wer sonst sitzt, schaut zu und sieht die Tafel.
"""

from __future__ import annotations

import datetime as dt
import random
import re
import secrets
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from homepi_core import ServiceError
from pydantic import BaseModel

from .regeln import Ergebnis, Regelverstoss, Spiel, Stufe, gegner
from .regeln.allein import (
    CODE_ALLEIN,
    KREUZWORT_ALLEIN,
    SUDOKU_ALLEIN,
    TATORT_ALLEIN,
    WORT_ALLEIN,
)
from .regeln.backgammon import BACKGAMMON
from .regeln.basar import BASAR
from .regeln.blackjack import BLACKJACK
from .regeln.blindflug import BLINDFLUG
from .regeln.codeknacker import CODE
from .regeln.dame import DAME
from .regeln.einzel import MINENFELD, PATIENCE, PATIENCE_ZUSAMMEN
from .regeln.entschaerfen import ENTSCHAERFEN
from .regeln.expedition import EXPEDITION
from .regeln.fuenf import FUENF
from .regeln.gleichtakt import GLEICHTAKT
from .regeln.go import GO
from .regeln.grenzsteine import GRENZE
from .regeln.halma import HALMA
from .regeln.hex import HEX
from .regeln.hoehertiefer import HOEHER
from .regeln.kaesekaestchen import KAESE
from .regeln.kalaha import KALAHA
from .regeln.kennen import KENNEN, PAARE
from .regeln.kreuzwort import KREUZWORT
from .regeln.kunterbunt import KUNTERBUNT, TEAMBUNT
from .regeln.ludo import LUDO, TEAMLUDO
from .regeln.maexchen import MAEXCHEN_SPIEL
from .regeln.maumau import MAUMAU
from .regeln.memory import MEMORY, MEMORY_ALLEIN, MEMORY_KLEIN
from .regeln.muehle import MUEHLE
from .regeln.nebel import NEBEL
from .regeln.party import BEGRIFFE, BEGRIFFE_ZU_ZWEIT, ZEICHNEN, ZEICHNEN_ZU_ZWEIT
from .regeln.poker import POKER
from .regeln.raetsel import (
    NONOGRAMM,
    NONOGRAMM_ZUSAMMEN,
    SCHIEBEPUZZLE,
    SCHIEBEPUZZLE_KLEIN,
    STECKBRETT,
)
from .regeln.reversi import REVERSI
from .regeln.romme import ROMME
from .regeln.schach import SCHACH
from .regeln.schiffe import SCHIFFE
from .regeln.schocken import SCHOCKEN
from .regeln.schwimmen import SCHWIMMEN
from .regeln.sechsundsechzig import SECHSUNDSECHZIG
from .regeln.seilschaft import SEILSCHAFT
from .regeln.solitaer import FREIE_ZELLEN, PYRAMIDE
from .regeln.stadtland import STADTLAND, STADTLAND_TEAM
from .regeln.stichauftrag import STICH
from .regeln.sudoku import SUDOKU
from .regeln.tagesduell import TAGESDUELLE
from .regeln.tagesquiz import QUIZTAG
from .regeln.tandem import TANDEM
from .regeln.tatort import TATORT
from .regeln.teams import TEAMBRETTER, TEAMSCHIFFE, team
from .regeln.viergewinnt import VIER
from .regeln.wettlauf import SUDOKU_RENNEN, TAGESWORT, WORTRENNEN
from .regeln.whist import WHIST
from .regeln.wortduell import WORTDUELL
from .regeln.wuerfelpoker import WUERFELPOKER
from .regeln.zankstapel import ZANKSTAPEL
from .regeln.zusammen import FLUCHT, LOTSE

#: Alle Spiele, in der Reihenfolge der Auswahl.
_ALLE: tuple[Spiel[Any], ...] = (
    SCHIFFE,
    VIER,
    SCHACH,
    HALMA,
    MUEHLE,
    DAME,
    REVERSI,
    FUENF,
    KAESE,
    KALAHA,
    CODE,
    NEBEL,
    BACKGAMMON,
    LUDO,
    TATORT,
    SUDOKU,
    KREUZWORT,
    WUERFELPOKER,
    HEX,
    GO,
    MAUMAU,
    BLACKJACK,
    POKER,
    HOEHER,
    MAEXCHEN_SPIEL,
    SCHOCKEN,
    ZANKSTAPEL,
    BASAR,
    SCHWIMMEN,
    SECHSUNDSECHZIG,
    ROMME,
    WORTDUELL,
    KENNEN,
    MEMORY,
    MEMORY_KLEIN,
    ENTSCHAERFEN,
    KUNTERBUNT,
    EXPEDITION,
    GRENZE,
    STADTLAND,
    SUDOKU_RENNEN,
    WORTRENNEN,
    TAGESWORT,
    QUIZTAG,
    *TAGESDUELLE,
    SEILSCHAFT,
    GLEICHTAKT,
    BLINDFLUG,
    STICH,
    PATIENCE_ZUSAMMEN,
    NONOGRAMM_ZUSAMMEN,
    LOTSE,
    BEGRIFFE_ZU_ZWEIT,
    ZEICHNEN_ZU_ZWEIT,
    FLUCHT,
    MINENFELD,
    PATIENCE,
    PYRAMIDE,
    FREIE_ZELLEN,
    NONOGRAMM,
    STECKBRETT,
    SCHIEBEPUZZLE,
    SCHIEBEPUZZLE_KLEIN,
    MEMORY_ALLEIN,
    SUDOKU_ALLEIN,
    KREUZWORT_ALLEIN,
    TATORT_ALLEIN,
    WORT_ALLEIN,
    CODE_ALLEIN,
    TEAMSCHIFFE,
    *TEAMBRETTER,
    TEAMBUNT,
    TEAMLUDO,
    STADTLAND_TEAM,
    TANDEM,
    PAARE,
    WHIST,
    BEGRIFFE,
    ZEICHNEN,
)
SPIELE: dict[str, Spiel[Any]] = {s.kennung: s for s in _ALLE}

PLAETZE = 4

CODEALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODELAENGE = 5
_CODEMUSTER = re.compile(rf"^[{CODEALPHABET}]{{{CODELAENGE}}}$")

NAME_MAX = 30
#: So lange gilt ein Geraet als da, ohne sich gemeldet zu haben. Die Seite
#: fragt im Ruhetakt alle zwanzig Sekunden nach.
VERBUNDEN = dt.timedelta(seconds=50)
#: Erst nach so langer Stille darf ein anderes Geraet den Platz uebernehmen
#: - fuer den Fall, dass ein Handy leer ist. Kuerzer hiesse: Wer den Code
#: kennt, schaut dem anderen in die Karten.
UEBERNAHME_NACH = dt.timedelta(minutes=2)


class TischUnbekannt(ServiceError):
    status = 404
    title = "Tisch unbekannt"


class TischVoll(ServiceError):
    status = 409
    title = "Tisch voll"


class PlatzBesetzt(ServiceError):
    status = 409
    title = "Platz besetzt"


class NameUngueltig(ServiceError):
    status = 422
    title = "Name ungültig"


class SpielUnbekannt(ServiceError):
    status = 404
    title = "Spiel unbekannt"


class NichtAmTisch(ServiceError):
    status = 403
    title = "Nicht am Tisch"


# ------------------------------------------------------------------- Code


def neuer_code() -> str:
    return "".join(secrets.choice(CODEALPHABET) for _ in range(CODELAENGE))


def normalisiere_code(code: str) -> str:
    """So, wie der Code eingetippt wird: klein, mit Leerzeichen, mit Strich."""
    roh = re.sub(r"[\s-]", "", code).upper()
    if not _CODEMUSTER.match(roh):
        raise TischUnbekannt("Zu diesem Code gibt es keinen Tisch.")
    return roh


# ---------------------------------------------------------------- Plaetze


def pruefe_name(name: str) -> str:
    sauber = " ".join(name.split())
    if not sauber:
        raise NameUngueltig("Wie heißt du?")
    if len(sauber) > NAME_MAX:
        raise NameUngueltig(f"Höchstens {NAME_MAX} Zeichen.")
    return sauber


def pruefe_neuer_name(name: str, sitze: Sequence[str | None]) -> str:
    sauber = pruefe_name(name)
    if any(s is not None and s.casefold() == sauber.casefold() for s in sitze):
        raise NameUngueltig(f"„{sauber}“ sitzt schon am Tisch - nimm einen anderen Namen.")
    return sauber


def freier_sitz(sitze: Sequence[str | None]) -> int:
    for nummer, name in enumerate(sitze, start=1):
        if name is None:
            return nummer
    raise TischVoll("An diesem Tisch sitzen schon vier.")


def verbunden(zuletzt: dt.datetime | None, jetzt: dt.datetime) -> bool:
    return zuletzt is not None and jetzt - zuletzt <= VERBUNDEN


def pruefe_uebernahme(zuletzt: dt.datetime | None, jetzt: dt.datetime) -> None:
    if zuletzt is not None and jetzt - zuletzt < UEBERNAHME_NACH:
        raise PlatzBesetzt(
            "Dieser Platz ist noch in Gebrauch. Übernehmen geht erst, "
            "wenn das andere Gerät zwei Minuten weg war."
        )


# ---------------------------------------------------------------- Partien


class Partie(BaseModel):
    """Was in der Datenbank beim Tisch steht. Der Zustand ist der des
    Spiels, als JSON - er verlaesst den Server nie, nur seine Sicht."""

    spiel: str
    zustand: dict[str, Any]
    beginner: int
    nummer: int = 1
    aufgegeben: int | None = None
    #: Das Ergebnis ist in der Bilanz - nicht noch einmal ablegen.
    abgerechnet: bool = False
    #: Bei einem Spiel des Tages: von welchem Tag das Rätsel ist.
    tag: dt.date | None = None
    #: Wie schwer - nur bei Spielen, die Stufen kennen.
    stufe: Stufe | None = None


def _spiel(kennung: str) -> Spiel[Any]:
    spiel = SPIELE.get(kennung)
    if spiel is None:
        raise SpielUnbekannt(f"Das Spiel „{kennung}“ gibt es hier nicht.")
    return spiel


def _ohne_gegner(spiel: Spiel[Any]) -> bool:
    """Gemeinsam oder allein: Es gibt keinen Sieger, nur geschafft oder nicht."""
    return spiel.modus in ("gemeinsam", "einzel")


def spieler(partie: Partie) -> frozenset[int]:
    """Wer bei dieser Partie mitspielt - die anderen am Tisch schauen zu."""
    match _spiel(partie.spiel).modus:
        case "einzel":
            return frozenset({partie.beginner})
        case "teams":
            return frozenset(range(1, PLAETZE + 1))
        case _:
            return frozenset({1, 2})


def spielt_mit(partie: Partie, sitz: int) -> bool:
    return sitz in spieler(partie)


def _pruefe_mitspieler(partie: Partie, sitz: int) -> None:
    if not spielt_mit(partie, sitz):
        raise Regelverstoss("Bei dieser Partie spielst du nicht mit - du schaust zu.")


def ergebnis(partie: Partie) -> Ergebnis | None:
    spiel = _spiel(partie.spiel)
    if partie.aufgegeben is not None:
        if _ohne_gegner(spiel):
            # Das Spiel weiss am besten, was zum Aufloesen zu sagen ist.
            eigenes = spiel.ergebnis(spiel.laden(partie.zustand))
            return eigenes or Ergebnis(gewinner=None, grund="Aufgelöst", gemeinsam=True)
        # Bei 2 gegen 2 gibt das ganze Team auf; Platz 1 und 2 sind Team 1 und 2.
        return Ergebnis(gewinner=gegner(team(partie.aufgegeben)), grund="Der andere hat aufgegeben")
    return spiel.ergebnis(spiel.laden(partie.zustand))


def am_zug(partie: Partie) -> frozenset[int]:
    if ergebnis(partie) is not None:
        return frozenset()
    spiel = _spiel(partie.spiel)
    return spiel.am_zug(spiel.laden(partie.zustand))


def neue_partie(
    kennung: str,
    vorige: Partie | None,
    *,
    besetzt: Iterable[int],
    zufall: random.Random,
    waehler: int = 1,
    heute: dt.date | None = None,
    vorgabe: Any = None,
    stufe: Stufe | None = None,
) -> Partie:
    """``besetzt``: die Plaetze, an denen jemand sitzt. ``waehler`` spielt ein
    Allein-Spiel selbst. ``heute`` macht tagesgebundene Spiele fuer alle
    gleich - gemischt wird dann mit dem Datum, nicht mit dem Zufall.
    ``stufe`` gilt nur, wo das Spiel Stufen kennt; ohne ist es mittel."""
    spiel = _spiel(kennung)
    if stufe is not None and not spiel.stufen:
        raise Regelverstoss(f"{spiel.titel} hat keine Schwierigkeit zum Einstellen.")
    if spiel.stufen:
        stufe = stufe or "mittel"
    da = set(besetzt)
    match spiel.modus:
        case "einzel":
            pass
        case "teams":
            fehlen = PLAETZE - len(da & set(range(1, PLAETZE + 1)))
            if fehlen:
                raise Regelverstoss(
                    f"Für 2 gegen 2 braucht es vier am Tisch - es fehlen noch {fehlen}."
                )
        case _:
            # Ein Spiel des Tages spielt jeder für sich, wann er will - der
            # andere kommt später dazu, an diesem Tisch oder einem anderen.
            if not ist_tagesspiel(kennung) and not {1, 2} <= da:
                raise Regelverstoss("Gespielt wird zu zweit - es fehlt noch jemand am Tisch.")
    # Ein offenes Spiel des Tages hält nichts fest: Jeder Teil ist aufgehoben.
    if vorige is not None and ergebnis(vorige) is None and not _ist_tagesspiel(vorige):
        raise Regelverstoss("Es läuft noch eine Partie. Erst zu Ende spielen oder aufgeben.")
    if spiel.modus == "einzel":
        beginner = waehler
    else:
        # Wer zuletzt angefangen hat, faengt diesmal nicht an. Die erste
        # Partie des Abends entscheidet das Los.
        letzter = vorige.beginner if vorige is not None else None
        beginner = gegner(team(letzter)) if letzter is not None else zufall.choice((1, 2))
    if spiel.tagesgebunden and heute is not None:
        zufall = random.Random(f"{kennung}-{heute.isoformat()}")
    if spiel.vorgabe:
        zustand = spiel.neu_mit(beginner, zufall, vorgabe)
    elif stufe is not None:
        zustand = spiel.neu_auf(stufe, beginner, zufall)
    else:
        zustand = spiel.neu(beginner, zufall)
    return Partie(
        spiel=kennung,
        zustand=zustand.model_dump(mode="json"),
        beginner=beginner,
        nummer=vorige.nummer + 1 if vorige is not None else 1,
        tag=heute if ist_tagesspiel(kennung) else None,
        stufe=stufe,
    )


# ------------------------------------------------------- Spiele des Tages


def ist_tagesspiel(kennung: str) -> bool:
    """Ein Spiel des Tages zum Vergleichen - allein gegen das Rätsel des Tages
    zählt nicht, dort gibt es niemanden zum Vergleich."""
    spiel = _spiel(kennung)
    return spiel.tagesgebunden and spiel.modus != "einzel"


def _ist_tagesspiel(partie: Partie) -> bool:
    return ist_tagesspiel(partie.spiel)


def tagesteil_gilt(partie: Partie, heute: dt.date) -> bool:
    """Gehört diese Partie zu den Spielen von heute? Nur dann wird ihr Teil
    aufgehoben und ein aufgehobener eingesetzt."""
    return _ist_tagesspiel(partie) and partie.tag == heute


def tagesteil(partie: Partie, sitz: int) -> dict[str, Any] | None:
    """Was ``sitz`` vom Spiel des Tages schon gespielt hat."""
    spiel = _spiel(partie.spiel)
    return spiel.tagesteil(spiel.laden(partie.zustand), sitz)


def tagesteile_einsetzen(partie: Partie, teile: Mapping[int, Mapping[str, Any]]) -> Partie:
    """Setzt aufgehobene Teile ein. Der aufgehobene gilt, auch wenn hier
    schon angefangen wurde: Jeder Zug an jedem Tisch hebt seinen Teil auf,
    was hier steht, ist also höchstens älter."""
    spiel = _spiel(partie.spiel)
    zustand = spiel.laden(partie.zustand)
    for sitz, teil in teile.items():
        zustand = spiel.mit_tagesteil(zustand, sitz, teil)
    return partie.model_copy(update={"zustand": zustand.model_dump(mode="json")})


def ziehen(
    partie: Partie,
    sitz: int,
    zug: Mapping[str, Any],
    zufall: random.Random,
    jetzt: dt.datetime | None = None,
) -> Partie:
    if ergebnis(partie) is not None:
        raise Regelverstoss("Die Partie ist vorbei.")
    _pruefe_mitspieler(partie, sitz)
    spiel = _spiel(partie.spiel)
    if spiel.zeitgebunden:
        # Die Zeit kommt vom Server, nie aus dem Browser.
        zug = {**zug, "jetzt": jetzt.isoformat() if jetzt else None}
    neu = spiel.ziehen(spiel.laden(partie.zustand), sitz, zug, zufall)
    return partie.model_copy(update={"zustand": neu.model_dump(mode="json")})


def aufgeben(partie: Partie, sitz: int) -> Partie:
    """Gegeneinander gewinnt damit der andere. Gemeinsam heisst es: Wir
    loesen auf - das Spiel deckt seine Loesung auf."""
    if ergebnis(partie) is not None:
        raise Regelverstoss("Die Partie ist schon vorbei.")
    _pruefe_mitspieler(partie, sitz)
    spiel = _spiel(partie.spiel)
    if ist_tagesspiel(partie.spiel):
        raise Regelverstoss(
            "Ein Spiel des Tages gibt man nicht auf - wähl einfach ein anderes, "
            "dein Stand bleibt aufgehoben."
        )
    zustand = partie.zustand
    if _ohne_gegner(spiel):
        zustand = spiel.aufloesen(spiel.laden(zustand)).model_dump(mode="json")
    return partie.model_copy(update={"aufgegeben": sitz, "zustand": zustand})


def gemeinsam(kennung: str) -> bool:
    return _spiel(kennung).gemeinsam


def abzurechnen(partie: Partie) -> bool:
    """Nur Duelle zaehlen in der Bilanz: Gemeinsam und allein gibt es keinen
    Sieger, und die Bilanz steht zwischen zwei Namen, nicht zwei Teams."""
    return (
        not partie.abgerechnet
        and _spiel(partie.spiel).modus == "duell"
        and ergebnis(partie) is not None
    )


def abgerechnet(partie: Partie) -> Partie:
    return partie.model_copy(update={"abgerechnet": True})


def sicht(partie: Partie, sitz: int | None) -> BaseModel:
    """Wer zuschaut, sieht die Tafel - bei einem Allein-Spiel das Spiel selbst,
    denn dort gibt es nichts vor dem Mitspieler zu verbergen."""
    spiel = _spiel(partie.spiel)
    if sitz is not None and not spielt_mit(partie, sitz) and spiel.modus != "einzel":
        sitz = None
    ansicht = spiel.sicht(spiel.laden(partie.zustand), sitz)
    if partie.aufgegeben is None:
        return ansicht
    # Vom Aufgeben wissen die Regeln nichts - ihr Zustand sagt weiter, wer
    # dran waere. Die Sicht darf das nicht: sonst bleiben Karten und Felder
    # einer beendeten Partie antippbar.
    felder = type(ansicht).model_fields
    vorbei = {k: v for k, v in _NIEMAND_DRAN.items() if k in felder}
    return ansicht.model_copy(update=vorbei)


_NIEMAND_DRAN: dict[str, Any] = {"dran": None, "am_zug": [], "schuetze": None}


# ----------------------------------------------------------------- Bilanz


@dataclass(frozen=True, slots=True)
class Abgelegt:
    """Eine beendete Partie, so wie sie in der Bilanz zaehlt."""

    spiel: str
    namen: tuple[str, str]
    #: Platz 1 oder 2 in ``namen``; ``None`` heisst unentschieden.
    gewinner: int | None


@dataclass(frozen=True, slots=True)
class Bilanz:
    #: Siege je Platz am aktuellen Tisch.
    siege: list[int]
    remis: int
    partien: int


def bilanz(partien: Iterable[Abgelegt], namen: tuple[str | None, str | None]) -> Bilanz:
    """Wie es zwischen diesen beiden steht - ueber alle Abende, egal wer auf
    welchem Platz sass."""
    a, b = namen
    if a is None or b is None:
        return Bilanz(siege=[0, 0], remis=0, partien=0)
    paar = (a.casefold(), b.casefold())
    siege = [0, 0]
    remis = 0
    anzahl = 0
    for p in partien:
        gespielt = (p.namen[0].casefold(), p.namen[1].casefold())
        if set(gespielt) != set(paar) or paar[0] == paar[1]:
            continue
        anzahl += 1
        if p.gewinner is None:
            remis += 1
            continue
        sieger = gespielt[p.gewinner - 1]
        siege[0 if sieger == paar[0] else 1] += 1
    return Bilanz(siege=siege, remis=remis, partien=anzahl)
