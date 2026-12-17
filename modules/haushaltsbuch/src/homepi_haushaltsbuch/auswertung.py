"""Was die Buchungen über Monate hinweg zeigen. Rein - keine DB.

Drei Dinge, alle mit festen Regeln und ohne Modell:

* **Vorschläge** für feste Posten: Wiederkehrendes am Rhythmus und an einem
  stabilen Betrag erkennen - neu, geändert oder entfallen.
* **Jahr**: Einnahmen und Ausgaben je Monat, Budgets als Heatmap, Vorjahr.
* **Statistik**: Median, P90 und Schwankung je Kategorie, Wochentage,
  Fixkostenquote und Auffälligkeiten mit der Schwelle, die sie auslöst.

Wer wissen will, warum hier etwas steht, findet die Schwelle als Konstante
oben und in Worten in der Antwort.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import itertools
import math
import statistics
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from homepi_core import ServiceError

from .abgleich import TAGE_SPIELRAUM, TOLERANZ, Art, BuchungSicht, RegelSicht
from .dienst import NULL, OHNE_KATEGORIE, KategorieSicht, PostenSicht, geld, monatsrate
from .schemas import (
    Auffaelligkeit,
    Beleg,
    Heatzeile,
    Jahresmonat,
    Jahresstand,
    KategorieStatistik,
    PostenAendern,
    PostenAnlegen,
    Quotenmonat,
    Statistik,
    Vorschlag,
    Wochentag,
)

__all__ = [
    "KontoFehlt",
    "Vorschlag",
    "VorschlagUnbekannt",
    "annahme",
    "jahr_ohne_zahlen",
    "jahresstand",
    "regel_fuer",
    "statistik",
    "statistik_ohne_zahlen",
    "vorschlaege",
    "vorschlaege_ohne_zahlen",
]

#: (Monate, kürzester, längster Abstand in Tagen). Was dazwischen liegt, ist
#: kein Rhythmus - ein Wochenende oder Feiertag verschiebt höchstens ein paar Tage.
RHYTHMEN: tuple[tuple[int, int, int], ...] = (
    (1, 28, 35),
    (3, 85, 97),
    (6, 175, 190),
    (12, 355, 375),
)
RHYTHMUSWORT = {1: "monatlich", 3: "vierteljährlich", 6: "halbjährlich", 12: "jährlich"}
#: Mindestens so viele Buchungen, bevor etwas ein Rhythmus ist. Jährliches
#: ist die Ausnahme: zwei Jahre Auszüge hat kaum jemand.
MINDESTENS = 3
MINDESTENS_JAEHRLICH = 2
#: Nur die jüngsten Buchungen zählen für Rhythmus und Belege - ein Abo, das
#: vor zwei Jahren einmal ausgesetzt hat, soll heute trotzdem erkannt werden.
JUENGSTE = 6
#: So weit dürfen die letzten Beträge vom Median abweichen.
STREUUNG = Decimal("0.05")
#: Abschläge für Strom, Gas und Wasser werden angepasst - das ist kein neuer Vertrag.
STREUUNG_ENERGIE = Decimal("0.15")
ENERGIEWOERTER = ("energie", "strom", "gas", "heiz", "wasser", "nebenkosten", "stadtwerke")
TAGE_JE_MONAT = 30.44

BUDGET_GRENZE = 110
TREND_GRENZE = Decimal("1.08")
EINZEL_FAKTOR = 3
WOCHENTAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


class KontoFehlt(ServiceError):
    status = 422
    title = "Konto fehlt"


class VorschlagUnbekannt(ServiceError):
    status = 404
    title = "Vorschlag nicht gefunden"


def _ganzzahl(wert: Decimal) -> int:
    return int(wert.to_integral_value(rounding=ROUND_HALF_UP))


def _quote(teil: Decimal, ganzes: Decimal) -> int | None:
    return _ganzzahl(teil / ganzes * 100) if ganzes > 0 else None


def _schluessel(art: str, *teile: object) -> str:
    roh = "|".join(str(t) for t in teile).encode()
    return f"{art}-{hashlib.sha256(roh).hexdigest()[:24]}"


def _tage(intervall: int) -> int:
    return round(intervall * TAGE_JE_MONAT)


def _rhythmus(tage: Sequence[dt.date]) -> int | None:
    """Der gemeinsame Rhythmus aller Abstände - oder keiner."""
    klassen = set()
    for vorher, nachher in itertools.pairwise(tage):
        abstand = (nachher - vorher).days
        klasse = next((m for m, von, bis in RHYTHMEN if von <= abstand <= bis), None)
        if klasse is None:
            return None
        klassen.add(klasse)
    return klassen.pop() if len(klassen) == 1 else None


# ------------------------------------------------------------ Vorschläge


@dataclass(slots=True)
class _Gruppe:
    feld: str
    merkmal: str
    mandat: str
    buchungen: list[BuchungSicht] = field(default_factory=list)


def _gruppenschluessel(b: BuchungSicht) -> tuple[str, str, str, str] | None:
    """Woran Buchungen als dieselbe Sache erkannt werden - in dieser Rangfolge."""
    richtung = "+" if b.betrag > 0 else "-"
    if b.glaeubiger_id:
        return f"g:{b.glaeubiger_id}/{b.mandat}{richtung}", "glaeubiger", b.glaeubiger_id, b.mandat
    if b.iban:
        return f"i:{b.iban}{richtung}", "iban", b.iban, ""
    name = " ".join(b.name.lower().split())
    if not name:
        return None
    return f"n:{name}{richtung}", "text", b.name.strip(), ""


def _meiste[T](werte: Iterable[T | None]) -> T | None:
    zaehlung = Counter(w for w in werte if w is not None)
    return zaehlung.most_common(1)[0][0] if zaehlung else None


def _ist_energie(name: str, kategorie: KategorieSicht | None) -> bool:
    text = f"{name} {kategorie.name if kategorie else ''}".lower()
    return any(wort in text for wort in ENERGIEWOERTER)


def _belege(buchungen: Sequence[BuchungSicht]) -> list[Beleg]:
    return [Beleg(tag=b.tag, betrag=b.betrag) for b in buchungen]


def _abstand(tage: Sequence[dt.date]) -> int | None:
    abstaende = [(b - a).days for a, b in itertools.pairwise(tage)]
    return statistics.median_low(abstaende) if abstaende else None


def vorschlaege(
    buchungen: Sequence[BuchungSicht],
    posten: Sequence[PostenSicht],
    kategorien: Sequence[KategorieSicht],
    ignoriert: frozenset[str] = frozenset(),
) -> list[Vorschlag]:
    """Feste Posten, die die Buchungen nahelegen.

    * **neu**: mindestens drei Buchungen (jährlich zwei) im selben Rhythmus,
      die letzten Beträge höchstens 5 % (Energie 15 %) vom Median entfernt,
      die letzte noch nicht überfällig - und kein Posten, der schon so aussieht.
    * **geändert**: Buchungen eines Postens im Rhythmus, die letzte weicht um
      mehr als 3 % vom Posten ab.
    * **entfallen**: Ein Posten, der Buchungen hatte, hat zwei Rhythmen lang keine mehr.

    Gemessen wird am Stand der Daten, nicht am Kalender: Wer drei Monate keine
    Auszüge eingelesen hat, bekommt keine falschen "entfallen".
    """
    if not buchungen:
        return []
    datenstand = max(b.tag for b in buchungen)
    kategorie_von = {k.id: k for k in kategorien}
    posten_von = {p.id: p for p in posten}

    gruppen: dict[str, _Gruppe] = {}
    for b in buchungen:
        if b.zuordnung is Art.UMBUCHUNG or b.betrag == 0:
            continue
        schluessel = _gruppenschluessel(b)
        if schluessel is None:
            continue
        kennung, feld_, merkmal, mandat = schluessel
        gruppen.setdefault(kennung, _Gruppe(feld_, merkmal, mandat)).buchungen.append(b)

    ergebnis: list[Vorschlag] = []
    behandelt: set[uuid.UUID] = set()

    for eintrag in posten:
        if not eintrag.aktiv or eintrag.anlage_gewicht is not None or eintrag.betrag <= 0:
            continue
        eigene = sorted((b for b in buchungen if b.posten_id == eintrag.id), key=lambda b: b.tag)
        if not eigene:
            continue
        zuletzt_am = eigene[-1].tag
        tage = (datenstand - zuletzt_am).days
        if tage <= 2 * _tage(eintrag.intervall_monate) + 2 * TAGE_SPIELRAUM:
            continue
        behandelt.add(eintrag.id)
        ergebnis.append(
            Vorschlag(
                schluessel=_schluessel("entfallen", eintrag.id, zuletzt_am),
                art="entfallen",
                name=eintrag.name,
                richtung="einnahme" if eintrag.art == "einnahme" else "ausgabe",
                intervall_monate=eintrag.intervall_monate,  # type: ignore[arg-type]
                faelligkeitsmonat=eintrag.faelligkeitsmonat,
                abbuchungstag=eintrag.abbuchungstag,
                betrag=None,
                bisher=eintrag.betrag,
                monatsrate=None,
                abweichung=None,
                streuung=0,
                abstand_tage=_abstand([b.tag for b in eigene]),
                posten_id=eintrag.id,
                kategorie_id=eintrag.kategorie_id,
                bankkonto_id=eigene[-1].bankkonto_id,
                begruendung=(
                    f"Seit {tage} Tagen keine Buchung mehr, "
                    f"obwohl sie {RHYTHMUSWORT[eintrag.intervall_monate]} kommt"
                ),
                belege=_belege(eigene[-JUENGSTE:]),
            )
        )

    for kennung, gruppe in gruppen.items():
        alle = sorted(gruppe.buchungen, key=lambda b: (b.tag, b.betrag))
        juengste = alle[-JUENGSTE:]
        intervall = _rhythmus([b.tag for b in juengste])
        if intervall is None:
            continue
        if len(alle) < (MINDESTENS_JAEHRLICH if intervall == 12 else MINDESTENS):
            continue
        letzte = juengste[-1]
        richtung = "einnahme" if letzte.betrag > 0 else "ausgabe"
        name = (letzte.name.strip() or gruppe.merkmal)[:80]
        faellig = ((letzte.tag.month - 1) % intervall) + 1
        tag = statistics.median_low(b.tag.day for b in juengste)
        gemeinsam = {
            "richtung": richtung,
            "intervall_monate": intervall,
            "faelligkeitsmonat": faellig,
            "abbuchungstag": tag,
            "abstand_tage": _abstand([b.tag for b in juengste]),
            "bankkonto_id": letzte.bankkonto_id,
            "belege": _belege(juengste),
            "merkmal_feld": gruppe.feld,
            "merkmal": gruppe.merkmal,
            "mandat": gruppe.mandat,
        }

        posten_id = _meiste(b.posten_id for b in alle)
        if posten_id is not None:
            p = posten_von.get(posten_id)
            if p is None or not p.aktiv or p.betrag <= 0 or p.id in behandelt:
                continue
            zuletzt = abs(letzte.betrag)
            abweichung = (zuletzt - p.betrag) / p.betrag
            if abs(abweichung) <= TOLERANZ:
                continue
            prozent = _ganzzahl(abs(abweichung) * 100)
            ergebnis.append(
                Vorschlag(
                    schluessel=_schluessel("geaendert", p.id, zuletzt),
                    art="geaendert",
                    name=p.name,
                    betrag=geld(zuletzt),
                    bisher=p.betrag,
                    monatsrate=monatsrate(zuletzt, intervall) if intervall > 1 else None,
                    abweichung=prozent,
                    streuung=0,
                    posten_id=p.id,
                    kategorie_id=p.kategorie_id,
                    begruendung=(
                        f"Zuletzt {prozent} % {'mehr' if abweichung > 0 else 'weniger'} "
                        "als im Posten geplant"
                    ),
                    **gemeinsam,  # type: ignore[arg-type]
                )
            )
            continue

        if (datenstand - letzte.tag).days > _tage(intervall) + 2 * TAGE_SPIELRAUM:
            continue
        basis = [abs(b.betrag) for b in alle[-(2 if intervall == 12 else 3) :]]
        median = Decimal(statistics.median(basis))
        streuung = max(abs(w - median) for w in basis) / median
        kategorie_id = _meiste(b.kategorie_id for b in alle)
        kategorie = kategorie_von.get(kategorie_id) if kategorie_id else None
        if streuung > (STREUUNG_ENERGIE if _ist_energie(name, kategorie) else STREUUNG):
            continue
        if any(
            p.aktiv
            and p.art == richtung
            and p.intervall_monate == intervall
            and abs(p.betrag - median) <= median * TOLERANZ
            for p in posten
        ):
            continue
        prozent = _ganzzahl(streuung * 100)
        ergebnis.append(
            Vorschlag(
                schluessel=_schluessel("neu", kennung),
                art="neu",
                name=name,
                betrag=geld(median),
                bisher=None,
                monatsrate=monatsrate(median, intervall) if intervall > 1 else None,
                abweichung=None,
                streuung=prozent,
                posten_id=None,
                kategorie_id=kategorie_id,
                begruendung=(
                    f"{len(alle)} Buchungen, {RHYTHMUSWORT[intervall]}, "
                    f"Betrag weicht höchstens {prozent} % ab"
                ),
                **gemeinsam,  # type: ignore[arg-type]
            )
        )

    rang = {"entfallen": 0, "geaendert": 1, "neu": 2}
    return sorted(
        (v for v in ergebnis if v.schluessel not in ignoriert),
        key=lambda v: (rang[v.art], v.name.lower()),
    )


def vorschlaege_ohne_zahlen(liste: Sequence[Vorschlag]) -> list[Vorschlag]:
    return [
        v.model_copy(
            update={
                "betrag": None,
                "bisher": None,
                "monatsrate": None,
                "belege": [b.model_copy(update={"betrag": None}) for b in v.belege],
            }
        )
        for v in liste
    ]


def annahme(
    v: Vorschlag,
    konto_id: uuid.UUID | None,
    kategorie_id: uuid.UUID | None,
    name: str | None,
) -> PostenAnlegen | PostenAendern:
    """Was Annehmen bedeutet: anlegen, Betrag ändern oder stilllegen.

    Stilllegen statt löschen - ein entfallener Posten hat Buchungen, und die
    sollen ihren Posten behalten.
    """
    if v.art == "entfallen":
        return PostenAendern(aktiv=False)
    if v.art == "geaendert":
        return PostenAendern(betrag=v.betrag)
    if konto_id is None:
        raise KontoFehlt(
            "Wähle das Konto, von dem es abgeht. Ist das Bankkonto einem Konto des "
            "Plans zugeordnet, steht es von selbst da."
        )
    assert v.betrag is not None  # bei "neu" immer gesetzt
    return PostenAnlegen(
        name=name or v.name,
        art=v.richtung,
        betrag=v.betrag,
        intervall_monate=v.intervall_monate,
        faelligkeitsmonat=v.faelligkeitsmonat,
        abbuchungstag=v.abbuchungstag,
        konto_id=konto_id,
        kategorie_id=kategorie_id or v.kategorie_id,
    )


def regel_fuer(v: Vorschlag, posten_id: uuid.UUID, kategorie_id: uuid.UUID | None) -> RegelSicht:
    """Damit künftige Buchungen den neuen Posten von selbst finden."""
    return RegelSicht(uuid.uuid4(), v.merkmal_feld, v.merkmal, v.mandat, kategorie_id, posten_id)


# ----------------------------------------------------------- Monatssummen


@dataclass(slots=True)
class _Monat:
    einnahmen: Decimal = NULL
    feste: Decimal = NULL
    alltag: Decimal = NULL
    sparen: Decimal = NULL
    je_kategorie: dict[uuid.UUID | None, Decimal] = field(
        default_factory=lambda: defaultdict(lambda: NULL)
    )

    @property
    def ausgaben(self) -> Decimal:
        return self.feste + self.alltag


def _monate(
    buchungen: Iterable[BuchungSicht], sparen: set[uuid.UUID]
) -> dict[tuple[int, int], _Monat]:
    """Je Monat die drei Töpfe wie in ``abgleich.monatsstand`` - Umbuchungen zählen nicht.

    Ein Monat steht nur drin, wenn er überhaupt Buchungen hat: Ein Monat vor
    dem ersten Auszug ist kein Monat mit null Ausgaben.
    """
    monate: dict[tuple[int, int], _Monat] = {}
    for b in buchungen:
        m = monate.setdefault((b.tag.year, b.tag.month), _Monat())
        if b.zuordnung is Art.UMBUCHUNG:
            continue
        if b.betrag > 0:
            m.einnahmen += b.betrag
            continue
        betrag = -b.betrag
        if b.posten_id is not None:
            m.feste += betrag
        else:
            m.alltag += betrag
            m.je_kategorie[b.kategorie_id] += betrag
        if b.kategorie_id in sparen:
            m.sparen += betrag
    return monate


def _reihenfolge(
    kategorien: Sequence[KategorieSicht], benutzt: Iterable[uuid.UUID | None]
) -> list[tuple[uuid.UUID | None, str]]:
    vorhanden = set(benutzt)
    zeilen: list[tuple[uuid.UUID | None, str]] = [
        (k.id, k.name) for k in kategorien if k.id in vorhanden
    ]
    if None in vorhanden:
        zeilen.append((None, OHNE_KATEGORIE))
    return zeilen


def _vorher(jahr: int, monat: int, schritte: int) -> tuple[int, int]:
    index = jahr * 12 + monat - 1 - schritte
    return index // 12, index % 12 + 1


# ------------------------------------------------------------------ Jahr


def jahresstand(
    jahr: int,
    buchungen: Sequence[BuchungSicht],
    budgets: Mapping[uuid.UUID, Decimal],
    kategorien: Sequence[KategorieSicht],
) -> Jahresstand:
    """Zwölf Monate nebeneinander, dazu das Vorjahr über dieselben Monate."""
    sparen = {k.id for k in kategorien if k.zaehlt_als_sparen}
    monate = _monate(buchungen, sparen)
    diese = {m: monate[(jahr, m)] for m in range(1, 13) if (jahr, m) in monate}
    vorige = {m: monate[(jahr - 1, m)] for m in range(1, 13) if (jahr - 1, m) in monate}

    def oder_nichts(m: _Monat | None, wert: Decimal | None) -> Decimal | None:
        return geld(wert) if m is not None and wert is not None else None

    zeilen = []
    for nummer in range(1, 13):
        m, v = diese.get(nummer), vorige.get(nummer)
        zeilen.append(
            Jahresmonat(
                monat=nummer,
                hat_buchungen=m is not None,
                einnahmen=oder_nichts(m, m.einnahmen if m else None),
                ausgaben=oder_nichts(m, m.ausgaben if m else None),
                feste=oder_nichts(m, m.feste if m else None),
                alltag=oder_nichts(m, m.alltag if m else None),
                sparen=oder_nichts(m, m.sparen if m else None),
                ausgabenquote=_quote(m.ausgaben, m.einnahmen) if m else None,
                vorjahr_einnahmen=oder_nichts(v, v.einnahmen if v else None),
                vorjahr_ausgaben=oder_nichts(v, v.ausgaben if v else None),
            )
        )

    einnahmen = sum((m.einnahmen for m in diese.values()), NULL)
    ausgaben = sum((m.ausgaben for m in diese.values()), NULL)
    feste = sum((m.feste for m in diese.values()), NULL)
    gespart = sum((m.sparen for m in diese.values()), NULL)

    gemeinsam = sorted(set(diese) & set(vorige))
    vorjahr = sum((vorige[m].ausgaben for m in gemeinsam), NULL) if gemeinsam else None
    dieses = sum((diese[m].ausgaben for m in gemeinsam), NULL)
    veraenderung = (
        _ganzzahl((dieses - vorjahr) / vorjahr * 100)
        if vorjahr is not None and vorjahr > 0
        else None
    )

    benutzt = {k for m in diese.values() for k in m.je_kategorie} | set(budgets)
    heatmap = []
    for kennung, name in _reihenfolge(kategorien, benutzt):
        budget = budgets.get(kennung) if kennung is not None else None
        ist: list[Decimal | None] = []
        anteil: list[int | None] = []
        for nummer in range(1, 13):
            m = diese.get(nummer)
            wert = geld(m.je_kategorie.get(kennung, NULL)) if m is not None else None
            ist.append(wert)
            anteil.append(_quote(wert, budget) if wert is not None and budget else None)
        heatmap.append(
            Heatzeile(kategorie_id=kennung, name=name, budget=budget, ist=ist, anteil=anteil)
        )

    return Jahresstand(
        jahr=jahr,
        monate_mit_buchungen=len(diese),
        einnahmen=geld(einnahmen),
        ausgaben=geld(ausgaben),
        feste=geld(feste),
        sparen=geld(gespart),
        vorjahr_ausgaben=geld(vorjahr) if vorjahr is not None else None,
        veraenderung_ausgaben=veraenderung,
        sparquote=_quote(gespart, einnahmen),
        fixkostenquote=_quote(feste, einnahmen),
        monate=zeilen,
        heatmap=heatmap,
    )


_JAHR_EURO = ("einnahmen", "ausgaben", "feste", "sparen", "vorjahr_ausgaben")
_MONAT_EURO = (
    "einnahmen",
    "ausgaben",
    "feste",
    "alltag",
    "sparen",
    "vorjahr_einnahmen",
    "vorjahr_ausgaben",
)


def jahr_ohne_zahlen(stand: Jahresstand) -> Jahresstand:
    return stand.model_copy(
        update={
            **dict.fromkeys(_JAHR_EURO),
            "zahlen": False,
            "monate": [m.model_copy(update=dict.fromkeys(_MONAT_EURO)) for m in stand.monate],
            "heatmap": [
                z.model_copy(update={"budget": None, "ist": [None] * len(z.ist)})
                for z in stand.heatmap
            ],
        }
    )


# ------------------------------------------------------------- Statistik


def _p90(werte: Sequence[Decimal]) -> Decimal:
    """Nächster Rang: ein Wert, der wirklich vorkam, nicht interpoliert."""
    sortiert = sorted(werte)
    return sortiert[math.ceil(len(sortiert) * 0.9) - 1]


def _schwankung(werte: Sequence[Decimal]) -> int | None:
    if len(werte) < 2:
        return None
    mittel = Decimal(statistics.fmean(werte))
    if mittel <= 0:
        return None
    return _ganzzahl(Decimal(statistics.pstdev(werte)) / mittel * 100)


def statistik(
    heute: dt.date,
    buchungen: Sequence[BuchungSicht],
    budgets: Mapping[uuid.UUID, Decimal],
    kategorien: Sequence[KategorieSicht],
    posten: Sequence[PostenSicht],
) -> Statistik:
    """Verteilungen über die letzten zwölf vollen Monate, Fixkosten über 24.

    Der laufende Monat fehlt in den Verteilungen mit Absicht - ein halber
    Monat drückt jeden Median. Für die Auffälligkeiten zählt er dagegen.
    """
    sparen = {k.id for k in kategorien if k.zaehlt_als_sparen}
    monate = _monate(buchungen, sparen)
    name_von = {k.id: k.name for k in kategorien}

    fenster = [_vorher(heute.year, heute.month, s) for s in range(12, 0, -1)]
    mit_daten = [jm for jm in fenster if jm in monate]
    im_fenster = set(mit_daten)

    alltag = [
        b
        for b in buchungen
        if b.zuordnung is not Art.UMBUCHUNG
        and b.betrag < 0
        and b.posten_id is None
        and (b.tag.year, b.tag.month) in im_fenster
    ]

    kennungen = {k for jm in mit_daten for k in monate[jm].je_kategorie}
    zeilen = []
    for kennung, name in _reihenfolge(kategorien, kennungen):
        werte = [monate[jm].je_kategorie.get(kennung, NULL) for jm in mit_daten]
        zeilen.append(
            KategorieStatistik(
                kategorie_id=kennung,
                name=name,
                monate=len(werte),
                median=geld(Decimal(statistics.median(werte))),
                p90=geld(_p90(werte)),
                maximum=geld(max(werte)),
                schwankung=_schwankung(werte),
            )
        )
    zeilen.sort(key=lambda z: -(z.median or NULL))

    summe_tag: dict[int, Decimal] = defaultdict(lambda: NULL)
    anzahl_tag: Counter[int] = Counter()
    for b in alltag:
        summe_tag[b.tag.weekday()] -= b.betrag
        anzahl_tag[b.tag.weekday()] += 1
    gesamt = sum(summe_tag.values(), NULL)
    wochentage = [
        Wochentag(
            tag=i,
            name=name,
            anzahl=anzahl_tag[i],
            summe=geld(summe_tag[i]),
            anteil=_quote(summe_tag[i], gesamt) or 0,
        )
        for i, name in enumerate(WOCHENTAGE)
    ]

    lang = [_vorher(heute.year, heute.month, s) for s in range(24, 0, -1)]
    fixkosten = [
        Quotenmonat(
            jahr=j, monat=m, fixkostenquote=_quote(monate[(j, m)].feste, monate[(j, m)].einnahmen)
        )
        for j, m in lang
        if (j, m) in monate
    ]

    auffaellig = [
        *_ueber_budget(monate.get((heute.year, heute.month)), budgets, name_von),
        *_trends(monate, fenster, kategorien),
        *_ausreisser(heute, buchungen, alltag, name_von),
        *_abweichende_posten(heute, buchungen, posten),
    ]

    von = dt.date(*mit_daten[0], 1) if mit_daten else None
    bis = None
    if mit_daten:
        j, m = _vorher(*mit_daten[-1], -1)
        bis = dt.date(j, m, 1) - dt.timedelta(days=1)
    return Statistik(
        von=von,
        bis=bis,
        monate=len(mit_daten),
        kategorien=zeilen,
        wochentage=wochentage,
        fixkosten=fixkosten,
        auffaellig=auffaellig,
    )


def _ueber_budget(
    monat: _Monat | None,
    budgets: Mapping[uuid.UUID, Decimal],
    name_von: Mapping[uuid.UUID, str],
) -> list[Auffaelligkeit]:
    if monat is None:
        return []
    ergebnis = []
    for kennung, budget in budgets.items():
        ist = monat.je_kategorie.get(kennung, NULL)
        anteil = _quote(ist, budget)
        if anteil is not None and anteil > BUDGET_GRENZE:
            ergebnis.append(
                Auffaelligkeit(
                    art="budget",
                    titel=f"{name_von.get(kennung, OHNE_KATEGORIE)}: über dem Budget",
                    regel=f"Mehr als {BUDGET_GRENZE} % des Monatsbudgets",
                    kategorie_id=kennung,
                    betrag=geld(ist),
                    wert=anteil,
                )
            )
    return ergebnis


def _trends(
    monate: Mapping[tuple[int, int], _Monat],
    fenster: Sequence[tuple[int, int]],
    kategorien: Sequence[KategorieSicht],
) -> list[Auffaelligkeit]:
    letzte, davor = fenster[-3:], [jm for jm in fenster[-9:-3] if jm in monate]
    if any(jm not in monate for jm in letzte) or len(davor) < 3:
        return []
    ergebnis = []
    for k in kategorien:
        mittel = sum((monate[jm].je_kategorie.get(k.id, NULL) for jm in davor), NULL) / len(davor)
        drei = [monate[jm].je_kategorie.get(k.id, NULL) for jm in letzte]
        if mittel <= 0 or any(w <= mittel * TREND_GRENZE for w in drei):
            continue
        schnitt = sum(drei, NULL) / 3
        ergebnis.append(
            Auffaelligkeit(
                art="trend",
                titel=f"{k.name}: drei Monate in Folge über dem Schnitt",
                regel=(
                    "Drei Monate hintereinander mehr als 8 % über dem Mittel "
                    "des halben Jahres davor"
                ),
                kategorie_id=k.id,
                betrag=geld(schnitt),
                wert=_ganzzahl((schnitt / mittel - 1) * 100),
            )
        )
    return ergebnis


def _ausreisser(
    heute: dt.date,
    buchungen: Sequence[BuchungSicht],
    alltag: Sequence[BuchungSicht],
    name_von: Mapping[uuid.UUID, str],
) -> list[Auffaelligkeit]:
    je_kategorie: dict[uuid.UUID | None, list[Decimal]] = defaultdict(list)
    for b in alltag:
        je_kategorie[b.kategorie_id].append(-b.betrag)
    juengst = {(heute.year, heute.month), _vorher(heute.year, heute.month, 1)}
    ergebnis = []
    for b in buchungen:
        if (
            b.zuordnung is Art.UMBUCHUNG
            or b.betrag >= 0
            or b.posten_id is not None
            or (b.tag.year, b.tag.month) not in juengst
        ):
            continue
        werte = je_kategorie.get(b.kategorie_id, [])
        if len(werte) < 3:
            continue
        median = Decimal(statistics.median(werte))
        if -b.betrag <= median * EINZEL_FAKTOR:
            continue
        kategorie = (
            name_von.get(b.kategorie_id, OHNE_KATEGORIE) if b.kategorie_id else OHNE_KATEGORIE
        )
        ergebnis.append(
            Auffaelligkeit(
                art="einzel",
                titel=f"{b.name.strip() or 'Eine Buchung'} ({kategorie}): ungewöhnlich hoch",
                regel="Einzelbuchung über dem Dreifachen des Medians ihrer Kategorie",
                kategorie_id=b.kategorie_id,
                buchung_id=b.id,
                betrag=geld(-b.betrag),
                wert=_ganzzahl(-b.betrag / median * 100),
            )
        )
    return ergebnis


def _abweichende_posten(
    heute: dt.date, buchungen: Sequence[BuchungSicht], posten: Sequence[PostenSicht]
) -> list[Auffaelligkeit]:
    juengst = {(heute.year, heute.month), _vorher(heute.year, heute.month, 1)}
    ergebnis = []
    for p in posten:
        if not p.aktiv or p.betrag <= 0 or p.anlage_gewicht is not None:
            continue
        eigene = [b for b in buchungen if b.posten_id == p.id]
        if not eigene:
            continue
        letzte = max(eigene, key=lambda b: b.tag)
        if (letzte.tag.year, letzte.tag.month) not in juengst:
            continue
        abweichung = (abs(letzte.betrag) - p.betrag) / p.betrag
        if abs(abweichung) <= TOLERANZ:
            continue
        ergebnis.append(
            Auffaelligkeit(
                art="posten",
                titel=f"{p.name}: anders als geplant",
                regel="Gebuchter Betrag weicht mehr als 3 % vom Posten ab",
                posten_id=p.id,
                betrag=geld(abs(letzte.betrag)),
                wert=_ganzzahl(abweichung * 100),
            )
        )
    return ergebnis


def statistik_ohne_zahlen(stat: Statistik) -> Statistik:
    return stat.model_copy(
        update={
            "zahlen": False,
            "kategorien": [
                k.model_copy(update={"median": None, "p90": None, "maximum": None})
                for k in stat.kategorien
            ],
            "wochentage": [w.model_copy(update={"summe": None}) for w in stat.wochentage],
            "auffaellig": [a.model_copy(update={"betrag": None}) for a in stat.auffaellig],
        }
    )
