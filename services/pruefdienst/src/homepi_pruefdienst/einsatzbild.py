"""Die Einsatzübersicht einer Mannschaft zu einem Spiel — gerechnet, nicht gezeichnet.

Gewünscht am 10.12.2026: zu einem Spiel der Auszug, wer wo wie oft gespielt
hat — für das Sportgericht oder eine Mannschaft, die danach fragt. Was hier
entsteht, setzt `einsatzblatt` in ein PDF.

Rein: DFBnets JSON hinein, ein Blatt heraus. Kein Netz, kein Browser.

**Mannschaften werden über `teamId` getrennt, nicht über den Namen.** Herren,
Ü35 und Ü50 eines Vereins heißen in der Statistik alle gleich, und im Pokal
verrät auch die Spielklasse nichts („Qualifikationsrunde (+1)"). Über den Namen
gezählt, stünde ein Ü50-Pokalspiel als Einsatz in der ersten Mannschaft da —
auf einem Blatt, das vor einem Gericht liegt.
"""

from __future__ import annotations

import datetime as dt
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .aufstellung import name_zusammensetzen
from .regelwerk.spiel import (
    STAMMSPIELER_AB_SPIEL,
    STAMMSPIELER_QUOTE,
    altersklasse_der_spielklasse,
    datum_lesen,
)

#: § 68 (2) a) und c). Dieselben Zahlen wie in `20_stammspieler.py` — die
#: Regeldatei gehört dem Staffelleiter und lässt sich nicht importieren.
WARTEFRIST_TAGE = 5
LETZTE_SPIELTAGE = 4
U23_ALTER = 23

#: Wie viele Tage nach dem Spiel als „die Woche danach" gelten.
TAGE_DANACH = 8

_JUNIOREN = re.compile(r"junior|\b[A-G]-Jun|\bU\s?\d{2}\b", re.IGNORECASE)
_WOCHENTAGE = ("Mo.", "Di.", "Mi.", "Do.", "Fr.", "Sa.", "So.")


class KeineAufstellung(RuntimeError):
    """Zu diesem Spiel gibt es (noch) keine Aufstellung dieser Mannschaft."""


@dataclass(frozen=True)
class Kader:
    """Was DFBnet zu einer Mannschaft eines Spielberichts hergibt, ungedeutet."""

    #: Die Antwort der Aufstellung: `lineUpPlayers`, `reservePlayers`.
    lineup: Mapping[str, Any]
    #: Spielerkennung → Antwort der Einsatzstatistik. `None`: sie kam nicht.
    statistik: Mapping[str, Mapping[str, Any] | None]

    @property
    def spieler(self) -> list[str]:
        return [
            str(roh.get("playerId") or "")
            for feld in ("lineUpPlayers", "reservePlayers")
            for roh in self.lineup.get(feld) or []
        ]


@dataclass(frozen=True)
class Spielangabe:
    """Was im Kopf des Blattes steht. Kommt aus dem Artefakt."""

    heim: str
    gast: str
    datum: dt.date
    anstoss: str = ""
    spieltag: str = ""
    spielnummer: str = ""
    ergebnis: str = ""
    staffel: str = ""
    saison: str = ""
    #: 0 heißt nicht bekannt.
    spieltage: int = 0


@dataclass(frozen=True)
class Einsatz:
    """Ein Spiel in der Statistik eines Spielers — auch ohne Minute."""

    team: str
    spiel: str
    tag: dt.date
    uhrzeit: str
    heim: str
    gast: str
    mannschaft: str
    spielklasse: str
    wettbewerb: str
    minuten: int

    @property
    def pflicht(self) -> bool:
        return "freundschaft" not in self.wettbewerb.lower()

    @property
    def pokal(self) -> bool:
        return "pokal" in self.wettbewerb.lower()


@dataclass(frozen=True)
class Vereinsmannschaft:
    """Eine Spalte des Blattes: eine höhere Mannschaft, oder die eigene."""

    name: str
    hoeher: bool
    kennungen: frozenset[str]
    spielklasse: str = ""
    #: Pflichtspiele vor diesem Spiel.
    meisterschaft: int = 0
    pokal: int = 0

    @property
    def pflichtspiele(self) -> int:
        return self.meisterschaft + self.pokal


@dataclass(frozen=True)
class Spieler:
    nummer: int
    name: str
    geboren: dt.date | None
    u23: bool
    startelf: bool
    #: In diesem Spiel. `None`: nicht bekannt — das ist nicht null.
    minuten: int | None
    #: Seine Statistik kam nicht.
    unbekannt: bool
    #: Je Spalte seine Pflichtspiel-Einsätze (mit Minuten), nach Tag.
    einsaetze: tuple[tuple[Einsatz, ...], ...]
    #: Einsätze anderswo, etwa „Ü35: 2".
    sonstige: str
    _stichtag: dt.date = field(repr=False, default=dt.date.min)

    def vorher(self, spalte: int) -> tuple[int, int]:
        """(Einsätze, Minuten) vor diesem Spiel."""
        davor = [e for e in self.einsaetze[spalte] if e.tag < self._stichtag]
        return len(davor), sum(e.minuten for e in davor)

    def danach(self, tag: dt.date) -> tuple[str, ...]:
        """Einsätze in der Woche nach diesem Spiel, als Text."""
        grenze = tag + dt.timedelta(days=TAGE_DANACH)
        spaeter = sorted(
            (e for spalte in self.einsaetze for e in spalte if tag < e.tag <= grenze),
            key=lambda e: e.tag,
        )
        return tuple(f"{e.mannschaft} {e.tag:%d.%m.} {e.minuten}'" for e in spaeter)


@dataclass(frozen=True)
class Pruefzeile:
    """Ein Spieler mit Einsätzen in einer höheren Mannschaft, § 68 (2)."""

    spieler: Spieler
    mannschaft: str
    einsaetze: int
    spiele: int
    stammspieler: str
    letzter: dt.date
    tage: int
    wartefrist: str

    @property
    def anteil(self) -> float:
        return self.einsaetze / self.spiele if self.spiele else 0.0


@dataclass(frozen=True)
class Woche:
    """Eine Kalenderwoche rund um das Spiel, mit den Spielen je Spalte."""

    montag: dt.date
    spiele_je_mannschaft: tuple[tuple[str, ...], ...]

    @property
    def ueberschrift(self) -> str:
        sonntag = self.montag + dt.timedelta(days=6)
        anfang = (
            f"{self.montag:%d.}" if self.montag.month == sonntag.month else f"{self.montag:%d.%m.}"
        )
        return f"{anfang}–{sonntag:%d.%m.}"


@dataclass(frozen=True)
class Uebersicht:
    """Alles, was auf dem Blatt steht."""

    spiel: Spielangabe
    mannschaft: str
    mannschaften: tuple[Vereinsmannschaft, ...]
    spieler: tuple[Spieler, ...]
    wochen: tuple[Woche, ...]
    #: Ab diesem Geburtstag ist man U23.
    u23_ab: dt.date

    @property
    def hoehere(self) -> tuple[int, ...]:
        return tuple(i for i, m in enumerate(self.mannschaften) if m.hoeher)

    @property
    def hat_danach(self) -> bool:
        return any(s.danach(self.spiel.datum) for s in self.spieler)

    @property
    def unbekannte(self) -> tuple[str, ...]:
        return tuple(s.name for s in self.spieler if s.unbekannt)

    @property
    def u23_ausnahme_gilt(self) -> bool:
        """§ 68 (2) c) — nicht an den letzten vier Spieltagen. Ist Spieltag
        oder Saisonlänge nicht bekannt, gilt sie weiter, wie in der Regel."""
        ziffern = "".join(z for z in self.spiel.spieltag if z.isdigit())
        if not ziffern or not self.spiel.spieltage:
            return True
        return int(ziffern) <= self.spiel.spieltage - LETZTE_SPIELTAGE

    def _angabe(
        self, spieler: Spieler, *, mit_pokal: bool = True
    ) -> tuple[Vereinsmannschaft, int, int] | None:
        """Die höhere Mannschaft mit seinem größten Anteil."""
        beste: tuple[Vereinsmannschaft, int, int] | None = None
        for i in self.hoehere:
            m = self.mannschaften[i]
            spiele = m.pflichtspiele if mit_pokal else m.meisterschaft
            eigene = sum(
                1
                for e in spieler.einsaetze[i]
                if e.tag < self.spiel.datum and (mit_pokal or not e.pokal)
            )
            if not eigene or not spiele:
                continue
            if beste is None or eigene / spiele > beste[1] / beste[2]:
                beste = (m, eigene, spiele)
        return beste

    @staticmethod
    def _ist_stamm(angabe: tuple[Vereinsmannschaft, int, int] | None) -> bool:
        if angabe is None:
            return False
        _, eigene, spiele = angabe
        return spiele >= STAMMSPIELER_AB_SPIEL and eigene / spiele >= STAMMSPIELER_QUOTE

    def pruefung(self) -> tuple[Pruefzeile, ...]:
        """Wer eingesetzt wurde und vorher in einer höheren Mannschaft spielte."""
        zeilen = []
        for s in self.spieler:
            # `0` heißt: auf der Bank geblieben. § 68 (2) spricht vom Einsatz.
            if s.minuten == 0:
                continue
            angabe = self._angabe(s)
            if angabe is None:
                continue
            m, eigene, spiele = angabe
            ausnahme = s.u23 and self.u23_ausnahme_gilt
            stamm = "nein"
            if self._ist_stamm(angabe):
                stamm = "ja – U23, Ausnahme nach § 68 (2) c" if ausnahme else "ja"
            letzter = max(
                e.tag for i in self.hoehere for e in s.einsaetze[i] if e.tag < self.spiel.datum
            )
            tage = (self.spiel.datum - letzter).days
            if tage > WARTEFRIST_TAGE:
                frist = "eingehalten"
            elif ausnahme:
                frist = "U23, Ausnahme nach § 68 (2) c"
            else:
                frist = "nicht eingehalten"
            zeilen.append(Pruefzeile(s, m.name, eigene, spiele, stamm, letzter, tage, frist))
        return tuple(zeilen)

    @property
    def stammspieler_ohne_ausnahme(self) -> int:
        return sum(1 for z in self.pruefung() if z.stammspieler == "ja")

    @property
    def ohne_pokal_gleich(self) -> bool:
        """Ob dieselben Spieler Stammspieler sind, wenn der Pokal nicht zählt."""
        return all(
            self._ist_stamm(self._angabe(s)) == self._ist_stamm(self._angabe(s, mit_pokal=False))
            for s in self.spieler
        )


def montag_von(tag: dt.date) -> dt.date:
    return tag - dt.timedelta(days=tag.weekday())


def kalenderwochen(blatt: Uebersicht) -> tuple[dt.date, ...]:
    """Die Montage der Saisongrafik: vom ersten Einsatz bis zur letzten Woche."""
    tage = [e.tag for s in blatt.spieler for spalte in s.einsaetze for e in spalte]
    tage.append(blatt.spiel.datum)
    ende = montag_von(max(tage))
    montage, montag = [], montag_von(min(tage))
    while montag <= ende:
        montage.append(montag)
        montag += dt.timedelta(days=7)
    return tuple(montage)


# ── Aus DFBnets Antwort ───────────────────────────────────────────────────


def _norm(text: object) -> str:
    return " ".join(str(text or "").split()).casefold()


def _altersklasse(spielklasse: str) -> str:
    ue = altersklasse_der_spielklasse(spielklasse)
    if ue:
        return ue
    if _JUNIOREN.search(spielklasse):
        return "junioren"
    return "frauen" if "frauen" in spielklasse.lower() else ""


def _einsatz(roh: Mapping[str, Any]) -> Einsatz | None:
    """Ein Eintrag der Statistik. Ohne Tag oder Mannschaft: keiner."""
    anstoss = str(roh.get("kickoff") or "")
    tag = datum_lesen(anstoss[:10])
    team = str(roh.get("teamId") or "")
    if tag is None or not team:
        return None
    heim, gast = str(roh.get("homeTeamName") or ""), str(roh.get("awayTeamName") or "")
    return Einsatz(
        team=team,
        spiel=str(roh.get("matchId") or anstoss),
        tag=tag,
        uhrzeit=anstoss[11:16],
        heim=heim,
        gast=gast,
        mannschaft=gast if team == roh.get("awayTeamId") else heim,
        spielklasse=str(roh.get("divisionName") or ""),
        wettbewerb=str(roh.get("competitionTypeName") or ""),
        minuten=int(roh.get("playedMinutesNormalized") or 0),
    )


class _Mannschaften:
    """Welche Mannschaften in den Statistiken vorkommen, je `teamId`."""

    def __init__(self, einsaetze: Sequence[Einsatz]) -> None:
        self.spiele: dict[str, dict[str, Einsatz]] = {}
        for e in einsaetze:
            self.spiele.setdefault(e.team, {}).setdefault(e.spiel, e)

    def name(self, team: str) -> str:
        return next(iter(self.spiele[team].values())).mannschaft

    def altersklasse(self, team: str) -> str:
        """Eine Marke an einem einzigen Spiel genügt: im Pokal fehlt sie."""
        for e in self.spiele[team].values():
            if klasse := _altersklasse(e.spielklasse):
                return klasse
        return ""

    def spielklasse(self, teams: frozenset[str]) -> str:
        zaehler = Counter(
            e.spielklasse
            for t in teams
            for e in self.spiele[t].values()
            if e.pflicht and not e.pokal and e.spielklasse
        )
        return zaehler.most_common(1)[0][0] if zaehler else ""

    def eigene(self, spiel: Spielangabe, name: str) -> str:
        """Die `teamId` der Mannschaft, um die es geht.

        Am sichersten über dieses Spiel selbst. Steht es noch nicht in der
        Statistik, über den Namen — die mit den meisten Spielen.
        """
        for team, spiele in self.spiele.items():
            for e in spiele.values():
                if (
                    e.tag == spiel.datum
                    and _norm(e.mannschaft) == _norm(name)
                    and _norm(e.heim) == _norm(spiel.heim)
                    and _norm(e.gast) == _norm(spiel.gast)
                ):
                    return team
        gleich = [t for t in self.spiele if _norm(self.name(t)) == _norm(name)]
        # Herren und Ü35 heißen gleich: zuerst die Altersklasse der Staffel.
        klasse = _altersklasse(spiel.staffel)
        return max(
            gleich,
            key=lambda t: (self.altersklasse(t) == klasse, len(self.spiele[t])),
            default="",
        )

    def namens(self, name: str, altersklasse: str) -> frozenset[str]:
        return frozenset(
            t
            for t in self.spiele
            if _norm(self.name(t)) == _norm(name) and self.altersklasse(t) == altersklasse
        )

    def pflicht_vor(self, teams: frozenset[str], tag: dt.date) -> tuple[int, int]:
        """(Meisterschaft, Pokal) vor diesem Tag."""
        davor = [e for t in teams for e in self.spiele[t].values() if e.pflicht and e.tag < tag]
        pokal = sum(1 for e in davor if e.pokal)
        return len(davor) - pokal, pokal

    def in_der_woche(self, teams: frozenset[str], montag: dt.date) -> tuple[str, ...]:
        ende = montag + dt.timedelta(days=6)
        drin = sorted(
            (
                e
                for t in teams
                for e in self.spiele[t].values()
                if e.pflicht and montag <= e.tag <= ende
            ),
            key=lambda e: (e.tag, e.uhrzeit),
        )
        return tuple(
            f"{_WOCHENTAGE[e.tag.weekday()]} {e.tag:%d.%m.}"
            + (f", {e.uhrzeit} Uhr" if e.uhrzeit else "")
            for e in drin
        )


def _vermerk(team: str, mannschaften: _Mannschaften) -> str:
    klasse = mannschaften.altersklasse(team)
    if klasse.startswith("ue"):
        return f"Ü{klasse[2:]}"
    return mannschaften.name(team)


def _erster_juli(tag: dt.date) -> dt.date:
    """Der 1. Juli der Saison, in der dieser Tag liegt."""
    return dt.date(tag.year if tag.month >= 7 else tag.year - 1, 7, 1)


def _nummer(roh: Mapping[str, Any]) -> int:
    try:
        return int(str(roh.get("jerseyNumber") or "0"))
    except ValueError:
        return 0


def uebersicht_aus(
    spiel: Spielangabe,
    mannschaft: str,
    hoehere: Sequence[str],
    lineup: Mapping[str, Any],
    statistik: Mapping[str, Mapping[str, Any] | None],
) -> Uebersicht:
    """Das Blatt zu einer Mannschaft in einem Spiel.

    `statistik`: Spielerkennung → Antwort der Einsatzstatistik, oder `None`,
    wenn sie nicht kam. `hoehere` kommt aus der Staffelverwaltung.
    """
    stichtag = _erster_juli(spiel.datum)
    u23_ab = stichtag.replace(year=stichtag.year - U23_ALTER) + dt.timedelta(days=1)

    je_spieler = {
        kennung: [e for roh in (antwort or {}).get("appearances") or [] if (e := _einsatz(roh))]
        for kennung, antwort in statistik.items()
    }
    alle = _Mannschaften([e for liste in je_spieler.values() for e in liste])
    eigene_id = alle.eigene(spiel, mannschaft)
    klasse = alle.altersklasse(eigene_id) if eigene_id else ""

    spalten: list[Vereinsmannschaft] = []
    vergeben: set[str] = set()
    for name, hoeher in [*((h, True) for h in hoehere), (mannschaft, False)]:
        if hoeher and (_norm(name) == _norm(mannschaft) or any(s.name == name for s in spalten)):
            continue
        teams = alle.namens(name, klasse) if hoeher else frozenset({eigene_id} if eigene_id else ())
        vergeben |= teams
        meisterschaft, pokal = alle.pflicht_vor(teams, spiel.datum)
        spalten.append(
            Vereinsmannschaft(
                name=name,
                hoeher=hoeher,
                kennungen=teams,
                spielklasse=alle.spielklasse(teams),
                meisterschaft=meisterschaft,
                pokal=pokal,
            )
        )

    spieler: list[Spieler] = []
    for startelf, feld in ((True, "lineUpPlayers"), (False, "reservePlayers")):
        for roh in sorted(lineup.get(feld) or [], key=_nummer):
            kennung = str(roh.get("playerId") or "")
            antwort = statistik.get(kennung)
            liste = je_spieler.get(kennung, [])
            gespielt = sorted(
                (e for e in liste if e.pflicht and e.minuten > 0), key=lambda e: (e.tag, e.uhrzeit)
            )
            heute = [e.minuten for e in liste if e.tag == spiel.datum and e.team == eigene_id]
            anderswo = Counter(
                _vermerk(e.team, alle)
                for e in gespielt
                if e.team not in vergeben and e.tag < spiel.datum
            )
            geboren = datum_lesen(str(roh.get("dateOfBirth") or "")[:10])
            spieler.append(
                Spieler(
                    nummer=_nummer(roh),
                    name=name_zusammensetzen(
                        str(roh.get("firstName") or ""), str(roh.get("lastName") or "")
                    ),
                    geboren=geboren,
                    u23=geboren is not None and geboren >= u23_ab,
                    startelf=startelf,
                    minuten=sum(heute) if heute else None,
                    unbekannt=antwort is None,
                    einsaetze=tuple(
                        tuple(e for e in gespielt if e.team in s.kennungen) for s in spalten
                    ),
                    sonstige=", ".join(f"{k}: {n}" for k, n in sorted(anderswo.items())),
                    _stichtag=spiel.datum,
                )
            )

    diese = montag_von(spiel.datum)
    wochen = []
    for versatz in (-7, 0, 7):
        montag = diese + dt.timedelta(days=versatz)
        je = tuple(alle.in_der_woche(s.kennungen, montag) for s in spalten)
        # Die Woche danach nur, wenn dort schon etwas steht: vorher hieße ein
        # Strich „kein Spiel", und das weiß noch niemand.
        if versatz <= 0 or any(je):
            wochen.append(Woche(montag, je))

    return Uebersicht(
        spiel=spiel,
        mannschaft=mannschaft,
        mannschaften=tuple(spalten),
        spieler=tuple(spieler),
        wochen=tuple(wochen),
        u23_ab=u23_ab,
    )
