"""Die Statistik der Saison -- rein, ohne Datenbank.

Am 30.11.2026 kamen die Karten je Mannschaft dazu, am 25.12.2026 der Rest:
Ergebnisse, Spielminuten, Verlauf, Vergleich der Staffeln. Eigene Datei, weil
`dienst.py` von der Spielpruefung handelt und das hier von keiner Entscheidung
eines Staffelleiters abhaengt.

Gezaehlt wird nur, was gespielt wurde. Ein ausgefallenes Spiel hat weder
Ergebnis noch Karten; in den Durchschnitten zaehlte es sonst als Spiel ohne
Tore und ohne Karten.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date

#: § 58 (2) a) und b): die fuenfte Verwarnung sperrt, danach je fuenf weitere.
VERWARNUNGEN_JE_SPERRE = 5

#: Die Fair-Play-Wertung des DFB. Gelb-Rot steht fuer beide Karten des Spielers.
FAIRNESS = {"gelb": 1, "gelbrot": 3, "rot": 5}


# ── Was hereinkommt ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class KarteSicht:
    art: str
    mannschaft: str
    person: str
    pass_nr: str
    #: Die Kennung des Spiels. Zwei Karten desselben Spiels gehoeren zusammen.
    spiel: str = ""
    datum: date = date.min
    wettbewerb: str = ""
    minute: str = ""


@dataclass(frozen=True)
class SpielSicht:
    kennung: str
    staffel: str
    datum: date
    heim: str
    gast: str
    ergebnis: str
    befunde: int = 0


# ── Einzelne Werte lesen ──────────────────────────────────────────────────


def farbe(art: str) -> str:
    text = (art or "").lower()
    if "gelb" in text and "rot" in text:
        return "gelbrot"
    if "rot" in text:
        return "rot"
    return "gelb"


def tore(ergebnis: str) -> tuple[int, int] | None:
    """ "2 : 1" -- oder nichts, wenn kein Ergebnis dasteht."""
    treffer = re.match(r"\s*(\d+)\s*:\s*(\d+)", ergebnis or "")
    return (int(treffer.group(1)), int(treffer.group(2))) if treffer else None


#: Viertelstunden. Die Nachspielzeit gehoert zu ihrer Halbzeit: "45+2" ist
#: nicht die 47. Minute, sondern das Ende der ersten Haelfte.
ABSCHNITTE = (15, 30, 45, 60, 75)
ABSCHNITT_WORT = ("1-15", "16-30", "31-45", "46-60", "61-75", "ab 76")


def abschnitt(minute: str) -> int | None:
    treffer = re.match(r"\s*(\d+)", minute or "")
    if treffer is None:
        return None
    return sum(1 for grenze in ABSCHNITTE if int(treffer.group(1)) > grenze)


def ist_meisterschaft(wettbewerb: str) -> bool:
    """§ 58 (2) zaehlt Pokal und Turnier getrennt. Unbekanntes ist Meisterschaft
    -- dieselbe Einteilung wie `wettbewerbskategorie` im Pruefdienst."""
    text = (wettbewerb or "").lower()
    return "pokal" not in text and "turnier" not in text


# ── Karten je Mannschaft ──────────────────────────────────────────────────


@dataclass
class Kartenzahl:
    gelb: int = 0
    gelbrot: int = 0
    rot: int = 0

    @property
    def summe(self) -> int:
        return self.gelb + self.gelbrot + self.rot

    def zaehle(self, art: str) -> None:
        welche = farbe(art)
        setattr(self, welche, getattr(self, welche) + 1)


@dataclass
class SpielerKarten(Kartenzahl):
    person: str = ""
    pass_nr: str = ""
    #: Verwarnungen in der Meisterschaft seit der letzten Sperre.
    verwarnungen: int = 0

    @property
    def vorwarnung(self) -> bool:
        """Die naechste Gelbe sperrt."""
        return self.verwarnungen == VERWARNUNGEN_JE_SPERRE - 1


@dataclass
class MannschaftKarten(Kartenzahl):
    mannschaft: str = ""
    spiele: int = 0
    fairness: int = 0
    spieler: list[SpielerKarten] = field(default_factory=list)


def _nach_spielen(karten: Iterable[KarteSicht]) -> list[list[KarteSicht]]:
    """Gebuendelt nach Spiel, aeltestes zuerst. Ohne Kennung steht jede fuer sich."""
    gebuendelt: dict[str, list[KarteSicht]] = {}
    for stelle, karte in enumerate(karten):
        gebuendelt.setdefault(karte.spiel or f"#{stelle}", []).append(karte)
    return sorted(gebuendelt.values(), key=lambda im_spiel: im_spiel[0].datum)


def verwarnungen_seit_sperre(karten: Iterable[KarteSicht]) -> int:
    """Der Zaehler nach § 58, fuer eine Person in der Meisterschaft.

    Die gelbe Karte eines Spiels mit Gelb-Rot oder Rot ist verbraucht, und nach
    jeder Sperre beginnt der Zaehler von vorn. Bis zum 25.12.2026 stand hier
    die blosse Zahl der gelben Karten: wer Gelb-Rot gesehen hatte, galt damit
    zu frueh als vorgewarnt. Dieselbe Zaehlweise wie `auskunft.py` im
    Pruefdienst.
    """
    zaehler = 0
    for im_spiel in _nach_spielen(k for k in karten if ist_meisterschaft(k.wettbewerb)):
        if any(farbe(k.art) != "gelb" for k in im_spiel):
            zaehler = 0
        else:
            zaehler = (zaehler + 1) % VERWARNUNGEN_JE_SPERRE
    return zaehler


def fairnesspunkte(karten: Iterable[KarteSicht]) -> int:
    """Strafpunkte einer Person: weniger ist fairer."""
    punkte = 0
    for im_spiel in _nach_spielen(karten):
        farben = [farbe(k.art) for k in im_spiel]
        if "gelbrot" in farben:
            # Die erste Gelbe steckt in der Gelb-Roten.
            farben.remove("gelbrot")
            farben = [f for f in farben if f != "gelb"]
            punkte += FAIRNESS["gelbrot"]
        punkte += sum(FAIRNESS[f] for f in farben)
    return punkte


def kartenstatistik(
    karten: Iterable[KarteSicht], spiele: Iterable[SpielSicht] = ()
) -> list[MannschaftKarten]:
    """Je Mannschaft gezaehlt, darunter je Spieler nach Passnummer.

    Nach Passnummer und nicht nach Namen: dieselbe Person heisst im Bericht mal
    "Mueller, Max" und mal "Müller, Max". Der erste Name gilt fuer die Anzeige.
    Die meisten Karten zuerst -- danach fragt ein Verein. Mit `spiele` stehen
    auch die Mannschaften ohne eine einzige Karte da.
    """
    liste = list(karten)
    je_mannschaft: dict[str, MannschaftKarten] = {}
    je_spieler: dict[tuple[str, str], list[KarteSicht]] = {}

    def zeile(name: str) -> MannschaftKarten:
        return je_mannschaft.setdefault(name, MannschaftKarten(mannschaft=name))

    for spiel in gespielte(spiele, liste):
        for name in (spiel.heim, spiel.gast):
            zeile(name).spiele += 1

    for karte in liste:
        zeile(karte.mannschaft).zaehle(karte.art)
        schluessel = (karte.mannschaft, karte.pass_nr or karte.person)
        je_spieler.setdefault(schluessel, []).append(karte)

    for (mannschaft, _), seine in je_spieler.items():
        spieler = SpielerKarten(
            person=seine[0].person,
            pass_nr=seine[0].pass_nr,
            verwarnungen=verwarnungen_seit_sperre(seine),
        )
        for karte in seine:
            spieler.zaehle(karte.art)
        zeile(mannschaft).spieler.append(spieler)
        zeile(mannschaft).fairness += fairnesspunkte(seine)

    for z in je_mannschaft.values():
        z.spieler.sort(key=lambda s: (-s.summe, s.person))
    return sorted(je_mannschaft.values(), key=lambda z: (-z.summe, z.mannschaft))


# ── Die Saison ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Partie:
    datum: date
    heim: str
    gast: str
    ergebnis: str


@dataclass
class Monat(Kartenzahl):
    monat: str = ""
    spiele: int = 0
    mit_ergebnis: int = 0
    tore: int = 0


@dataclass
class Spielabschnitt(Kartenzahl):
    wort: str = ""


@dataclass
class MannschaftTore:
    mannschaft: str
    spiele: int = 0
    tore: int = 0
    gegentore: int = 0


@dataclass
class StaffelZahlen(Kartenzahl):
    staffel: str = ""
    spiele: int = 0
    mit_ergebnis: int = 0
    tore: int = 0
    befunde: int = 0


@dataclass
class Saison(Kartenzahl):
    spiele: int = 0
    mit_ergebnis: int = 0
    tore: int = 0
    heimsiege: int = 0
    remis: int = 0
    auswaertssiege: int = 0
    ohne_karte: int = 0
    torreichstes: Partie | None = None
    hoechster_sieg: Partie | None = None
    monate: list[Monat] = field(default_factory=list)
    abschnitte: list[Spielabschnitt] = field(default_factory=list)
    mannschaften: list[MannschaftTore] = field(default_factory=list)
    staffeln: list[StaffelZahlen] = field(default_factory=list)


def gespielte(spiele: Iterable[SpielSicht], karten: Iterable[KarteSicht]) -> list[SpielSicht]:
    """Was stattgefunden hat: ein Ergebnis oder wenigstens eine Karte."""
    mit_karte = {k.spiel for k in karten if k.spiel}
    return [s for s in spiele if tore(s.ergebnis) is not None or s.kennung in mit_karte]


def _monatsreihe(tage: Sequence[date]) -> dict[str, Monat]:
    """Alle Monate vom ersten bis zum letzten Spiel, auch die leeren.

    Fehlte die Winterpause, stuenden November und Maerz nebeneinander, als
    laegen sie das auch.
    """
    if not tage:
        return {}
    monate: dict[str, Monat] = {}
    jahr, monat = min(tage).year, min(tage).month
    ende = (max(tage).year, max(tage).month)
    while (jahr, monat) <= ende:
        name = f"{jahr:04d}-{monat:02d}"
        monate[name] = Monat(monat=name)
        jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
    return monate


def saisonstatistik(spiele: Iterable[SpielSicht], karten: Iterable[KarteSicht]) -> Saison:
    alle_karten = list(karten)
    alle = sorted(gespielte(spiele, alle_karten), key=lambda s: (s.datum, s.heim))
    je_spiel = {s.kennung: s for s in alle}

    saison = Saison(spiele=len(alle))
    monate = _monatsreihe([s.datum for s in alle])
    staffeln: dict[str, StaffelZahlen] = {}
    mannschaften: dict[str, MannschaftTore] = {}
    abschnitte = [Spielabschnitt(wort=wort) for wort in ABSCHNITT_WORT]
    meiste_tore = groesster_abstand = 0

    for s in alle:
        monat = monate[s.datum.strftime("%Y-%m")]
        staffel = staffeln.setdefault(s.staffel, StaffelZahlen(staffel=s.staffel))
        staffel.befunde += s.befunde
        monat.spiele += 1
        staffel.spiele += 1

        stand = tore(s.ergebnis)
        if stand is None:
            continue
        heim, gast = stand
        for topf in (saison, monat, staffel):
            topf.mit_ergebnis += 1
            topf.tore += heim + gast
        saison.heimsiege += heim > gast
        saison.remis += heim == gast
        saison.auswaertssiege += heim < gast
        for name, eigene, fremde in ((s.heim, heim, gast), (s.gast, gast, heim)):
            m = mannschaften.setdefault(name, MannschaftTore(name))
            m.spiele += 1
            m.tore += eigene
            m.gegentore += fremde

        # Echt groesser: bei Gleichstand bleibt das fruehere Spiel stehen.
        partie = Partie(datum=s.datum, heim=s.heim, gast=s.gast, ergebnis=f"{heim}:{gast}")
        if heim + gast > meiste_tore:
            meiste_tore, saison.torreichstes = heim + gast, partie
        if abs(heim - gast) > groesster_abstand:
            groesster_abstand, saison.hoechster_sieg = abs(heim - gast), partie

    for karte in alle_karten:
        saison.zaehle(karte.art)
        spiel = je_spiel.get(karte.spiel)
        if spiel is not None:
            monate[spiel.datum.strftime("%Y-%m")].zaehle(karte.art)
            staffeln[spiel.staffel].zaehle(karte.art)
        stelle = abschnitt(karte.minute)
        if stelle is not None:
            abschnitte[stelle].zaehle(karte.art)

    saison.ohne_karte = len(je_spiel.keys() - {k.spiel for k in alle_karten})
    saison.monate = list(monate.values())
    saison.abschnitte = abschnitte
    saison.mannschaften = sorted(
        mannschaften.values(), key=lambda m: (-m.tore, m.gegentore, m.mannschaft)
    )
    saison.staffeln = sorted(staffeln.values(), key=lambda z: z.staffel)
    return saison
