"""Geht diese Patience auf? Löser für Pyramide und Patience.

Nicht jedes gemischte Blatt lässt sich gewinnen: Liegen alle Zweien unter
einem Buben, bleibt die Pyramide stehen, was immer man tut. Deshalb wird
beim Austeilen gemischt, bis einer dieser Löser einen Weg findet.

Die Löser kennen alle Karten, auch die verdeckten - sie beweisen nur, dass
es einen Weg gibt. Ihn zu finden, bleibt Sache dessen, der spielt.

Jeder Löser gibt seinen Weg als Züge im Format des Spiels zurück - die
Tests spielen ihn durch die echten Regeln. ``None`` heißt: kein Weg
gefunden. Das kann auch „zu lange gesucht" sein; das Blatt wird dann
ebenfalls verworfen. Lieber einmal zu oft gemischt als einmal unlösbar.
Die Grenzen sind so gewählt, dass ein Blatt auf dem Pi in unter einer
Sekunde gefunden ist; die schwersten lösbaren fallen dabei mit heraus.

Freie Zellen braucht keinen: Von 78 000 Blättern ist dort etwa eines
unlösbar. Ein Löser bräuchte auf dem Pi Sekunden - für nichts.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .karten import farbe, rang

_RANG = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K")
ZIELFARBEN = ("herz", "karo", "pik", "kreuz")

Zug = dict[str, Any]


def _wert(karte: str) -> int:
    return _RANG.index(rang(karte)) + 1


def _rot(karte: str) -> bool:
    return farbe(karte) in ("herz", "karo")


def _passt_auf(unten: str, oben: str) -> bool:
    """Darf ``oben`` in einer Reihe auf ``unten`` liegen?"""
    return _rot(unten) != _rot(oben) and _wert(unten) == _wert(oben) + 1


class _ZuLange(Exception):
    pass


# ---------------------------------------------------------------- Pyramide

_REIHEN = 7


def _decken() -> list[tuple[int, int] | None]:
    """Je Platz die beiden Plätze, die auf ihm liegen."""
    decken: list[tuple[int, int] | None] = []
    for reihe in range(_REIHEN):
        for spalte in range(reihe + 1):
            if reihe == _REIHEN - 1:
                decken.append(None)
            else:
                unten = (reihe + 1) * (reihe + 2) // 2 + spalte
                decken.append((unten, unten + 1))
    return decken


_DECKEN = _decken()


def _kegel() -> list[int]:
    """Je Platz alle Plätze, die (auch mittelbar) auf ihm liegen - als Maske."""
    kegel = [0] * 28
    for i in reversed(range(28)):
        deck = _DECKEN[i]
        if deck is not None:
            a, b = deck
            kegel[i] = (1 << a) | (1 << b) | kegel[a] | kegel[b]
    return kegel


_KEGEL = _kegel()
#: Je Platz die beiden Plätze direkt darauf - als Maske.
_AUFLAGE = [0 if d is None else (1 << d[0]) | (1 << d[1]) for d in _DECKEN]


def pyramide_unmoeglich(pyramide: Sequence[str | None]) -> bool:
    """Ohne zu suchen zu sehen: Eine Karte, deren vier Partner zu 13 alle in
    der Pyramide liegen - und alle auf ihr oder alle unter ihr -, geht nie
    weg. Liegen sie auf ihr, müssen sie fort, bevor sie frei wird; liegen sie
    unter ihr, wird keiner frei, solange sie da ist. Der Fall vom Abend:
    ein Bube über allen vier Zweien."""
    werte = [_wert(k) if k is not None else 0 for k in pyramide]
    for i, w in enumerate(werte):
        if w in (0, 13):
            continue
        partner = [j for j, v in enumerate(werte) if v == 13 - w]
        if len(partner) < 4:
            continue
        if all(_KEGEL[i] >> j & 1 for j in partner):
            return True
        if all(_KEGEL[j] >> i & 1 for j in partner):
            return True
    return False


def pyramiden_weg(
    pyramide: Sequence[str | None],
    stapel: Sequence[str],
    *,
    durchgaenge: int = 2,
    grenze: int = 4_000,
) -> list[Zug] | None:
    """Ein Weg, die Pyramide abzuräumen - nach den Regeln von ``Pyramide``:
    Paare zu 13 aus freien Karten und der obersten des Abfalls, ein König
    allein, der Stapel läuft ``durchgaenge``-mal durch.

    Der Stapel wird in jedem Durchgang in derselben Reihenfolge gezogen.
    Sein Zustand ist deshalb: welche Karten schon weg sind und wie weit
    in diesem Durchgang gezogen ist."""
    if pyramide_unmoeglich(pyramide):
        return None
    karten = list(pyramide)
    werte = [_wert(k) if k is not None else 0 for k in karten]
    # In Zugreihenfolge: Gezogen wird vom Ende des Stapels.
    deck = list(reversed(stapel))
    dwerte = [_wert(k) for k in deck]
    n = len(deck)
    anfang = sum(1 << i for i, k in enumerate(karten) if k is not None)
    gesehen: set[tuple[int, int, int, int]] = set()
    zaehler = [0]

    def oben(weg_: int, zeiger: int) -> int:
        """Die oberste Karte des Abfalls - oder -1."""
        for d in range(zeiger - 1, -1, -1):
            if not weg_ >> d & 1:
                return d
        return -1

    def suche(maske: int, weg_: int, zeiger: int, durchgang: int) -> list[Zug] | None:
        if not maske:
            return []
        schluessel = (maske, weg_, zeiger, durchgang)
        if schluessel in gesehen:
            return None
        gesehen.add(schluessel)
        zaehler[0] += 1
        if zaehler[0] > grenze:
            raise _ZuLange
        offen = [i for i in range(28) if maske >> i & 1 and not maske & _AUFLAGE[i]]
        o = oben(weg_, zeiger)
        # Ein König geht allein - ihn wegzunehmen schadet nie.
        for i in offen:
            if werte[i] == 13:
                rest = suche(maske & ~(1 << i), weg_, zeiger, durchgang)
                return None if rest is None else [{"art": "paar", "karten": [karten[i]]}, *rest]
        if o >= 0 and dwerte[o] == 13:
            rest = suche(maske, weg_ | 1 << o, zeiger, durchgang)
            return None if rest is None else [{"art": "paar", "karten": [deck[o]]}, *rest]
        for a_stelle, a in enumerate(offen):
            for b in offen[a_stelle + 1 :]:
                if werte[a] + werte[b] == 13:
                    rest = suche(maske & ~(1 << a) & ~(1 << b), weg_, zeiger, durchgang)
                    if rest is not None:
                        return [{"art": "paar", "karten": [karten[a], karten[b]]}, *rest]
            if o >= 0 and werte[a] + dwerte[o] == 13:
                rest = suche(maske & ~(1 << a), weg_ | 1 << o, zeiger, durchgang)
                if rest is not None:
                    return [{"art": "paar", "karten": [karten[a], deck[o]]}, *rest]
        # Ziehen: die nächste Karte, die noch da ist.
        naechste = zeiger
        while naechste < n and weg_ >> naechste & 1:
            naechste += 1
        if naechste < n:
            rest = suche(maske, weg_, naechste + 1, durchgang)
        elif durchgang < durchgaenge and o >= 0:
            rest = suche(maske, weg_, 0, durchgang + 1)
        else:
            return None
        return None if rest is None else [{"art": "ziehen"}, *rest]

    try:
        return suche(anfang, 0, 0, 1)
    except _ZuLange:
        return None


# ----------------------------------------------------------------- Patience


@dataclass(frozen=True, slots=True)
class Talonzug:
    """Eine Karte aus Stapel oder Abfall. Der Stapel läuft beliebig oft
    durch - jede Karte darin kommt also irgendwann nach oben."""

    karte: str
    nach: str


_Reihe = tuple[tuple[str, ...], tuple[str, ...]]


def patience_weg(
    reihen: Sequence[Sequence[str]],
    verdeckt: Sequence[int],
    stapel: Sequence[str],
    *,
    grenze: int = 1_000,
) -> list[Talonzug | Zug] | None:
    """Ein Weg, alle Karten auf die Ziele zu bringen - nach den Regeln von
    ``Patience``: eine Karte je Ziehen, der Stapel beginnt beliebig oft von
    vorn. Damit ist jede Karte aus Stapel und Abfall jederzeit erreichbar."""
    anfang: tuple[_Reihe, ...] = tuple(
        (tuple(r[:v]), tuple(r[v:])) for r, v in zip(reihen, verdeckt, strict=True)
    )
    gesehen: set[Any] = set()
    zaehler = [0]

    def sicher(karte: str, ziele: dict[str, int]) -> bool:
        """Aufs Ziel, ohne je zu fehlen: Die Karten, die darauf passen
        könnten, liegen schon auf den Zielen der anderen Farbe."""
        w = _wert(karte)
        if w <= 2:
            return True
        andere = [f for f in ZIELFARBEN if _rot(f"{f}-A") != _rot(karte)]
        return all(ziele[f] >= w - 1 for f in andere)

    def umdrehen(reihe: _Reihe) -> _Reihe:
        verdeckt_, offen = reihe
        if not offen and verdeckt_:
            return verdeckt_[:-1], (verdeckt_[-1],)
        return reihe

    def suche(
        reihen_: tuple[_Reihe, ...], ziele: dict[str, int], talon: frozenset[str]
    ) -> list[Talonzug | Zug] | None:
        if all(v == 13 for v in ziele.values()):
            return []
        # Gezählt wird jeder Besuch, auch ein schon gesehener: Die Grenze
        # soll die Arbeit begrenzen, nicht nur die Zahl der Stellungen.
        zaehler[0] += 1
        if zaehler[0] > grenze:
            raise _ZuLange
        schluessel = (tuple(sorted(reihen_)), tuple(ziele.values()), talon)
        if schluessel in gesehen:
            return None
        gesehen.add(schluessel)

        def weiter(
            zug: Talonzug | Zug,
            neue_reihen: tuple[_Reihe, ...],
            neue_ziele: dict[str, int],
            neuer_talon: frozenset[str],
        ) -> list[Talonzug | Zug] | None:
            rest = suche(neue_reihen, neue_ziele, neuer_talon)
            return None if rest is None else [zug, *rest]

        def aufs_ziel(karte: str) -> dict[str, int] | None:
            f = farbe(karte)
            if ziele[f] + 1 != _wert(karte):
                return None
            return {**ziele, f: ziele[f] + 1}

        # Sichere Züge aufs Ziel zuerst - und nur sie, wenn es einen gibt.
        for i, (_, offen) in enumerate(reihen_):
            if offen and (z := aufs_ziel(offen[-1])) and sicher(offen[-1], ziele):
                neu = list(reihen_)
                neu[i] = umdrehen((reihen_[i][0], offen[:-1]))
                zug: Zug = {
                    "art": "bewegen",
                    "von": f"reihe-{i}",
                    "karte": offen[-1],
                    "nach": "ziel",
                }
                return weiter(zug, tuple(neu), z, talon)
        for karte in sorted(talon):
            if (z := aufs_ziel(karte)) and sicher(karte, ziele):
                return weiter(Talonzug(karte, "ziel"), reihen_, z, talon - {karte})

        kandidaten: list[
            tuple[int, Talonzug | Zug, tuple[_Reihe, ...], dict[str, int], frozenset[str]]
        ] = []
        # Reihe zu Reihe: eine ganze offene Folge, wenn darunter etwas
        # aufgedeckt oder die Reihe leer wird - oder ein Teil, wenn die
        # Karte darunter danach aufs Ziel kann.
        for i, (verdeckt_i, offen_i) in enumerate(reihen_):
            for stelle in range(len(offen_i)):
                folge = offen_i[stelle:]
                ganz = stelle == 0
                if ganz and not verdeckt_i and _wert(folge[0]) == 13:
                    continue  # Ein König von ganz unten in eine leere Reihe: nichts gewonnen.
                darunter = offen_i[stelle - 1] if not ganz else None
                if not ganz and (darunter is None or aufs_ziel(darunter) is None):
                    continue
                for j, (_, offen_j) in enumerate(reihen_):
                    if j == i:
                        continue
                    if offen_j:
                        if not _passt_auf(offen_j[-1], folge[0]):
                            continue
                    elif reihen_[j][0] or _wert(folge[0]) != 13:
                        continue
                    neu = list(reihen_)
                    neu[i] = umdrehen((verdeckt_i, offen_i[:stelle]))
                    neu[j] = (reihen_[j][0], offen_j + folge)
                    zug = {
                        "art": "bewegen",
                        "von": f"reihe-{i}",
                        "karte": folge[0],
                        "nach": f"reihe-{j}",
                    }
                    wichtig = 0 if (ganz and verdeckt_i) else 1
                    kandidaten.append((wichtig, zug, tuple(neu), ziele, talon))
        # Reihe aufs Ziel, auch wenn es nicht sicher ist.
        for i, (verdeckt_i, offen_i) in enumerate(reihen_):
            if offen_i and (z := aufs_ziel(offen_i[-1])):
                neu = list(reihen_)
                neu[i] = umdrehen((verdeckt_i, offen_i[:-1]))
                zug = {"art": "bewegen", "von": f"reihe-{i}", "karte": offen_i[-1], "nach": "ziel"}
                kandidaten.append((1 if len(offen_i) > 1 else 0, zug, tuple(neu), z, talon))
        # Vom Talon: aufs Ziel oder in eine Reihe.
        for karte in sorted(talon):
            if z := aufs_ziel(karte):
                kandidaten.append((2, Talonzug(karte, "ziel"), reihen_, z, talon - {karte}))
            for j, (verdeckt_j, offen_j) in enumerate(reihen_):
                passt = (
                    _passt_auf(offen_j[-1], karte)
                    if offen_j
                    else not verdeckt_j and _wert(karte) == 13
                )
                if passt:
                    neu = list(reihen_)
                    neu[j] = (verdeckt_j, (*offen_j, karte))
                    kandidaten.append(
                        (2, Talonzug(karte, f"reihe-{j}"), tuple(neu), ziele, talon - {karte})
                    )
        kandidaten.sort(key=lambda k: k[0])
        for _, schritt, neu_reihen, neu_ziele, neu_talon in kandidaten:
            rest = suche(neu_reihen, neu_ziele, neu_talon)
            if rest is not None:
                return [schritt, *rest]
        return None

    try:
        return suche(anfang, dict.fromkeys(ZIELFARBEN, 0), frozenset(stapel))
    except _ZuLange:
        return None
