"""Buchungen zuordnen und den Monat gegen den Plan stellen. Rein - keine DB.

Alles hier sind feste Regeln, keine Schätzung und kein Modell: Wer wissen
will, warum eine Buchung unter "Essen" steht, liest die Regel in ``Art`` und
kann sie ändern. Die Reihenfolge in ``zuordnen`` ist die Rangfolge - was
früher greift, ist sicherer.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from homepi_core import ServiceError

from .dienst import (
    NULL,
    OHNE_KATEGORIE,
    KategorieSicht,
    KategorieUnbekannt,
    PostenSicht,
    PostenUnbekannt,
    geld,
    ist_faellig,
    prozent,
)
from .einlesen import RoheBuchung
from .schemas import Art, FesterPostenStand, KategorieStand, Monatsstand

__all__ = [
    "Art",
    "BuchungSicht",
    "Monatsstand",
    "RegelSicht",
    "Zuordnung",
    "monatsstand",
    "zuordnen",
]

#: So weit darf ein Betrag vom Posten abweichen und trotzdem "vermutlich"
#: dazugehören. Drei Prozent fangen einen erhöhten Abschlag nicht ab - mit
#: Absicht: der soll als Abweichung auffallen, nicht still durchrutschen.
TOLERANZ = Decimal("0.03")
#: Wochenenden und Feiertage schieben eine Lastschrift um bis zu vier Tage.
TAGE_SPIELRAUM = 4


class Buchungsdaten(Protocol):
    @property
    def tag(self) -> dt.date: ...
    @property
    def betrag(self) -> Decimal: ...
    @property
    def name(self) -> str: ...
    @property
    def iban(self) -> str: ...
    @property
    def zweck(self) -> str: ...
    @property
    def glaeubiger_id(self) -> str: ...
    @property
    def mandat(self) -> str: ...


@dataclass(frozen=True, slots=True)
class RegelSicht:
    id: uuid.UUID
    feld: str
    muster: str
    #: Nur bei Gläubiger-Regeln: leer heisst jedes Mandat dieses Gläubigers.
    mandat: str = ""
    kategorie_id: uuid.UUID | None = None
    posten_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class BuchungSicht:
    id: uuid.UUID
    bankkonto_id: uuid.UUID
    tag: dt.date
    betrag: Decimal
    name: str
    zuordnung: Art
    kategorie_id: uuid.UUID | None = None
    posten_id: uuid.UUID | None = None
    iban: str = ""
    zweck: str = ""
    glaeubiger_id: str = ""
    mandat: str = ""


@dataclass(frozen=True, slots=True)
class Zuordnung:
    art: Art
    kategorie_id: uuid.UUID | None
    posten_id: uuid.UUID | None


OFFEN = Zuordnung(Art.OFFEN, None, None)


class KontoNichtErkannt(ServiceError):
    status = 422
    title = "Konto nicht erkannt"


class RegelOhneMerkmal(ServiceError):
    status = 422
    title = "Regel ohne Merkmal"


class BuchungUnbekannt(ServiceError):
    status = 404
    title = "Buchung nicht gefunden"


class BankkontoUnbekannt(ServiceError):
    status = 404
    title = "Bankkonto nicht gefunden"


class RegelUnbekannt(ServiceError):
    status = 404
    title = "Regel nicht gefunden"


# -------------------------------------------------------------- Einlesen


def kontowahl(
    gewaehlt: uuid.UUID | None,
    iban: str | None,
    vorhanden: Sequence[tuple[uuid.UUID, str]],
) -> uuid.UUID | None:
    """Zu welchem Bankkonto eine Datei gehört. None heisst: neu anlegen.

    Die Wahl im Formular gewinnt - wer eine Datei bewusst einem Konto gibt,
    meint das so. Sonst entscheidet die IBAN im Vorspann der Datei.
    """
    if gewaehlt is not None:
        if all(kennung != gewaehlt for kennung, _ in vorhanden):
            raise KontoNichtErkannt(f"Es gibt kein Bankkonto mit der Kennung {gewaehlt}")
        return gewaehlt
    if not iban:
        raise KontoNichtErkannt("Die Datei nennt keine IBAN. Wähle das Konto, zu dem sie gehört.")
    return next((kennung for kennung, eigene in vorhanden if eigene == iban), None)


def saldo_uebernehmen(bisher_am: dt.date | None, neu_am: dt.date | None) -> bool:
    """Ein älterer Auszug überschreibt keinen neueren Kontostand."""
    return neu_am is not None and (bisher_am is None or neu_am >= bisher_am)


def regel_aus(buchung: BuchungSicht, feld: str) -> RegelSicht:
    """Aus einer von Hand zugeordneten Buchung eine Regel für alle künftigen."""
    if feld == "glaeubiger":
        if not buchung.glaeubiger_id:
            raise RegelOhneMerkmal("Diese Buchung hat keine Gläubiger-ID")
        return RegelSicht(
            uuid.uuid4(),
            "glaeubiger",
            buchung.glaeubiger_id,
            buchung.mandat,
            buchung.kategorie_id,
            buchung.posten_id,
        )
    if feld == "iban":
        if not buchung.iban:
            raise RegelOhneMerkmal("Diese Buchung hat keine IBAN der Gegenseite")
        return RegelSicht(
            uuid.uuid4(), "iban", buchung.iban, "", buchung.kategorie_id, buchung.posten_id
        )
    muster = buchung.name.strip()
    if not muster:
        raise RegelOhneMerkmal("Diese Buchung hat keinen Namen, an dem man sie erkennt")
    return RegelSicht(uuid.uuid4(), "text", muster, "", buchung.kategorie_id, buchung.posten_id)


# ----------------------------------------------------------- Händlerliste

#: Kategorienamen, unter denen ein Haushalt so etwas üblicherweise führt,
#: und die Händler dazu. Greift nur, wenn es eine Kategorie mit einem dieser
#: Namen gibt - sonst bleibt die Buchung offen, statt eine zu erfinden.
HAENDLER: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("essen", "lebensmittel", "einkauf", "supermarkt"),
        (
            "rewe",
            "edeka",
            "aldi",
            "lidl",
            "penny",
            "netto",
            "kaufland",
            "norma",
            "globus",
            "tegut",
            "selgros",
            "metro",
            "marktkauf",
            "denns",
            "alnatura",
        ),
    ),
    (
        ("mobilität", "mobilitaet", "auto", "tanken", "verkehr"),
        (
            "aral",
            "shell",
            "esso",
            "totalenergies",
            "agip",
            "jet tankstelle",
            "star tankstelle",
            "db vertrieb",
            "deutsche bahn",
            "flixbus",
            "bvg",
            "mvg",
            "dvb",
        ),
    ),
    (
        ("konsum", "drogerie", "haushalt", "einkaufen"),
        ("dm-drogerie", "dm drogerie", "rossmann", "müller", "amazon", "zalando", "ikea", "otto"),
    ),
    (
        ("versicherungen", "versicherung"),
        ("huk-coburg", "huk24", "allianz", "ergo", "axa", "debeka", "devk", "signal iduna"),
    ),
)


def _wortweise(text: str, wort: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(wort)}(?![a-z0-9])", text) is not None


def haendler_kategorie(text: str, kategorie_namen: Iterable[str]) -> str | None:
    """Der Name der Kategorie, unter die dieser Händler gehört - falls es sie gibt."""
    klein = text.lower()
    vorhanden = {name.lower(): name for name in kategorie_namen}
    for namen, haendler in HAENDLER:
        ziel = next((vorhanden[n] for n in namen if n in vorhanden), None)
        if ziel and any(_wortweise(klein, h) for h in haendler):
            return ziel
    return None


# -------------------------------------------------------------- Zuordnung


def _passt_auf_posten(buchung: Buchungsdaten, posten: PostenSicht) -> bool:
    if not posten.aktiv or posten.anlage_gewicht is not None or posten.betrag <= 0:
        return False
    if (buchung.betrag > 0) != (posten.art == "einnahme"):
        return False
    if abs(abs(buchung.betrag) - posten.betrag) > posten.betrag * TOLERANZ:
        return False
    if not ist_faellig(posten.intervall_monate, posten.faelligkeitsmonat, buchung.tag.month):
        return False
    if posten.abbuchungstag is None:
        return True
    abstand = abs(buchung.tag.day - posten.abbuchungstag)
    return min(abstand, 31 - abstand) <= TAGE_SPIELRAUM


def zuordnen(
    buchung: Buchungsdaten,
    regeln: Sequence[RegelSicht],
    posten: Sequence[PostenSicht],
    kategorien: Sequence[KategorieSicht],
    eigene_ibans: frozenset[str],
) -> Zuordnung:
    """Die erste Regel, die passt, gewinnt.

    1. Gläubiger-ID (und Mandat): eine Lastschrift sagt selbst, von wem sie ist.
    2. Eigene Regeln über IBAN oder Text.
    3. Geld zwischen eigenen Konten ist eine Umbuchung, keine Ausgabe.
    4. Betrag und Tag eines Postens - aber nur, wenn genau einer passt.
    5. Die Händlerliste.
    """
    kategorie_von = {p.id: p.kategorie_id for p in posten}

    def aus_regel(art: Art, regel: RegelSicht) -> Zuordnung:
        kategorie = regel.kategorie_id
        if regel.posten_id is not None:
            kategorie = kategorie_von.get(regel.posten_id, kategorie)
        return Zuordnung(art, kategorie, regel.posten_id)

    if buchung.glaeubiger_id:
        for regel in regeln:
            if (
                regel.feld == "glaeubiger"
                and regel.muster == buchung.glaeubiger_id
                and regel.mandat in ("", buchung.mandat)
            ):
                return aus_regel(Art.GLAEUBIGER, regel)

    text = f"{buchung.name} {buchung.zweck}".lower()
    for regel in regeln:
        if (regel.feld == "iban" and buchung.iban and regel.muster == buchung.iban) or (
            regel.feld == "text" and regel.muster and regel.muster.lower() in text
        ):
            return aus_regel(Art.REGEL, regel)

    if buchung.iban and buchung.iban in eigene_ibans:
        return Zuordnung(Art.UMBUCHUNG, None, None)

    treffer = [p for p in posten if _passt_auf_posten(buchung, p)]
    if len(treffer) == 1:
        return Zuordnung(Art.VERMUTLICH, treffer[0].kategorie_id, treffer[0].id)

    if buchung.betrag < 0:
        name = haendler_kategorie(text, (k.name for k in kategorien))
        if name is not None:
            kategorie = next(k for k in kategorien if k.name == name)
            return Zuordnung(Art.HAENDLER, kategorie.id, None)

    return OFFEN


# ------------------------------------------------------------------ Monat


def _fortschritt(jahr: int, monat: int, heute: dt.date) -> tuple[int, int]:
    tage = calendar.monthrange(jahr, monat)[1]
    if (jahr, monat) == (heute.year, heute.month):
        return heute.day, tage
    return (tage if (jahr, monat) < (heute.year, heute.month) else 0), tage


def _ganzzahl(wert: Decimal) -> int:
    return int(wert.to_integral_value(rounding=ROUND_HALF_UP))


def _status(ist: Decimal, budget: Decimal | None, fortschritt: int) -> str:
    if budget is None:
        return "ohne_budget"
    if ist > budget:
        return "drueber"
    if budget > 0 and ist / budget * 100 > fortschritt + 5:
        return "zuegig"
    return "im_rahmen"


def monatsstand(
    jahr: int,
    monat: int,
    heute: dt.date,
    buchungen: Sequence[BuchungSicht],
    budgets: Mapping[uuid.UUID, Decimal],
    kategorien: Sequence[KategorieSicht],
    posten: Sequence[PostenSicht],
) -> Monatsstand:
    """Ein Monat Ist gegen Plan.

    Drei Töpfe, die sich nicht überschneiden: feste Posten (einer Buchung
    zugeordnet), Alltag (alles andere, was abgeht) und Umbuchungen (zählen
    gar nicht). So taucht die Miete nie zugleich als Posten und als Ausgabe
    unter "Wohnen" auf.
    """
    tag, tage = _fortschritt(jahr, monat, heute)
    fortschritt = round(tag / tage * 100)
    zaehlend = [b for b in buchungen if b.zuordnung is not Art.UMBUCHUNG]

    faellig = [
        p
        for p in posten
        if p.aktiv
        and p.anlage_gewicht is None
        and ist_faellig(p.intervall_monate, p.faelligkeitsmonat, monat)
    ]
    ausgaben = [p for p in faellig if p.art == "ausgabe"]
    einnahmen_plan = geld(sum((p.betrag for p in faellig if p.art == "einnahme"), NULL))
    feste_plan = geld(sum((p.betrag for p in ausgaben), NULL))

    je_posten: dict[uuid.UUID, Decimal] = defaultdict(lambda: NULL)
    alltag: dict[uuid.UUID | None, list[Decimal]] = defaultdict(list)
    for b in zaehlend:
        if b.posten_id is not None:
            je_posten[b.posten_id] += b.betrag
        elif b.betrag < 0:
            alltag[b.kategorie_id].append(-b.betrag)

    feste = []
    for p in ausgaben:
        gebucht = -je_posten[p.id] if p.id in je_posten else None
        if gebucht is None:
            status = "offen"
        elif abs(gebucht - p.betrag) > p.betrag * TOLERANZ:
            status = "abweichend"
        else:
            status = "gebucht"
        feste.append(
            FesterPostenStand(
                posten_id=p.id,
                name=p.name,
                plan=geld(p.betrag),
                gebucht=geld(gebucht) if gebucht is not None else None,
                tag=p.abbuchungstag,
                status=status,  # type: ignore[arg-type]
            )
        )
    feste.sort(key=lambda f: (f.status != "offen", f.tag or 32, f.name))

    def hochrechnen(ist: Decimal) -> Decimal:
        if tag == 0:
            return NULL
        return geld(ist / tag * tage)

    staende = []
    for k in kategorien:
        if k.id not in budgets and k.id not in alltag:
            continue
        ist = geld(sum(alltag.get(k.id, []), NULL))
        budget = budgets.get(k.id)
        staende.append(
            KategorieStand(
                kategorie_id=k.id,
                name=k.name,
                budget=budget,
                ist=ist,
                anteil=_ganzzahl(ist / budget * 100) if budget else None,
                prognose=hochrechnen(ist),
                status=_status(ist, budget, fortschritt),  # type: ignore[arg-type]
                buchungen=len(alltag.get(k.id, [])),
            )
        )
    if None in alltag:
        ist = geld(sum(alltag[None], NULL))
        staende.append(
            KategorieStand(
                kategorie_id=None,
                name=OHNE_KATEGORIE,
                budget=None,
                ist=ist,
                anteil=None,
                prognose=hochrechnen(ist),
                status="ohne_budget",
                buchungen=len(alltag[None]),
            )
        )

    einnahmen_ist = geld(sum((b.betrag for b in zaehlend if b.betrag > 0), NULL))
    alltag_ist = geld(sum((v for werte in alltag.values() for v in werte), NULL))
    alltag_budget = sum(budgets.values(), NULL)
    basis = max(einnahmen_ist, einnahmen_plan)
    sparen = {k.id for k in kategorien if k.zaehlt_als_sparen}
    spar_plan = sum((p.betrag for p in ausgaben if p.kategorie_id in sparen), NULL)
    alltag_prognose = hochrechnen(alltag_ist)

    return Monatsstand(
        jahr=jahr,
        monat=monat,
        tag=tag,
        tage=tage,
        fortschritt=fortschritt,
        hat_buchungen=bool(buchungen),
        einnahmen_ist=einnahmen_ist,
        einnahmen_plan=einnahmen_plan,
        feste_plan=feste_plan,
        feste_gebucht=geld(-sum((v for v in je_posten.values() if v < 0), NULL)),
        alltag_budget=alltag_budget,
        alltag_ist=alltag_ist,
        alltag_prognose=alltag_prognose,
        frei_plan=geld(basis - feste_plan - alltag_budget),
        frei_prognose=geld(basis - feste_plan - max(alltag_prognose, alltag_ist)),
        sparquote=prozent(spar_plan, basis),
        alltag_anteil=_ganzzahl(alltag_ist / alltag_budget * 100) if alltag_budget else None,
        kategorien=staende,
        feste=feste,
        offene_buchungen=sum(1 for b in zaehlend if b.zuordnung is Art.OFFEN),
    )


_EUROFELDER = (
    "einnahmen_ist",
    "einnahmen_plan",
    "feste_plan",
    "feste_gebucht",
    "alltag_budget",
    "alltag_ist",
    "alltag_prognose",
    "frei_plan",
    "frei_prognose",
)


def ohne_zahlen(stand: Monatsstand) -> Monatsstand:
    """Für die Demo: kein Eurobetrag verlässt den Server, Anteile bleiben.

    Hier und nicht in der Oberfläche, damit auch im Netzwerk-Mitschnitt des
    Browsers nichts steht, was man nicht zeigen will.
    """
    return stand.model_copy(
        update={
            **dict.fromkeys(_EUROFELDER),
            "zahlen": False,
            "kategorien": [
                k.model_copy(update={"budget": None, "ist": None, "prognose": None})
                for k in stand.kategorien
            ],
            "feste": [f.model_copy(update={"plan": None, "gebucht": None}) for f in stand.feste],
        }
    )


def kontoname(iban: str, vergeben: Iterable[str]) -> str:
    """Ein Name für ein Konto, das erst mit seiner ersten Datei bekannt wird."""
    belegt = set(vergeben)
    basis = f"Konto …{iban[-4:]}"
    name, nummer = basis, 2
    while name in belegt:
        name, nummer = f"{basis} ({nummer})", nummer + 1
    return name


def neue(buchungen: Sequence[RoheBuchung], bekannt: set[str]) -> list[RoheBuchung]:
    return [b for b in buchungen if b.fingerabdruck not in bekannt]


def von_hand(
    kategorie_id: uuid.UUID | None,
    posten_id: uuid.UUID | None,
    kategorien: Sequence[KategorieSicht],
    posten: Sequence[PostenSicht],
) -> Zuordnung | None:
    """Was jemand von Hand wählt. None heisst: zurück zur Automatik.

    Ein Posten bringt seine Kategorie mit - wer die Miete wählt, muss nicht
    zusätzlich "Wohnen" anklicken.
    """
    if posten_id is not None:
        gewaehlt = next((p for p in posten if p.id == posten_id), None)
        if gewaehlt is None:
            raise PostenUnbekannt(f"Es gibt keinen Posten mit der Kennung {posten_id}")
        kategorie_id = kategorie_id or gewaehlt.kategorie_id
    if kategorie_id is not None and all(k.id != kategorie_id for k in kategorien):
        raise KategorieUnbekannt(f"Es gibt keine Kategorie mit der Kennung {kategorie_id}")
    if kategorie_id is None and posten_id is None:
        return None
    return Zuordnung(Art.HAND, kategorie_id, posten_id)
