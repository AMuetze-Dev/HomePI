"""Zwischen Tabellen, Fachlogik und Ausgabe. Rein: liest nur, was es bekommt."""

from __future__ import annotations

import math
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any, Literal

from . import dienst, kochablauf, naehrstoffe
from .dienst import ARTNAME, Naehrwerte, Person, Plan, Rezept, RezeptZutat, Schritt, Zutat
from .modelle import EigenesLebensmittel, PlanZeile, RezeptZeile, ZutatZeile
from .naehrstoffe import Lebensmittel
from .schemas import (
    AblaufAusgabe,
    BoxAusgabe,
    Einstellungen,
    GerichtAusgabe,
    KochschrittAusgabe,
    LebensmittelAusgabe,
    LueckeAusgabe,
    NaehrwerteAusgabe,
    PackteilAusgabe,
    PlanAusgabe,
    PostenAusgabe,
    RezeptAusgabe,
    SchrittDaten,
    TeilAusgabe,
    ZutatAusgabe,
    ZutatImRezept,
)

Quelle = Literal["bls", "off", "hand"]


# --- Lebensmittel und Zutaten ---------------------------------------------------------


def quelle(code: str) -> Quelle:
    if code.startswith("off:"):
        return "off"
    if code.startswith("hand:"):
        return "hand"
    return "bls"


def eigenes(zeile: EigenesLebensmittel) -> Lebensmittel:
    return Lebensmittel(
        zeile.code, zeile.name, Naehrwerte(zeile.kcal, zeile.eiweiss, zeile.fett, zeile.kh)
    )


def lebensmittel(code: str | None, eigene: Mapping[str, Lebensmittel]) -> Lebensmittel | None:
    if code is None:
        return None
    return eigene.get(code) or naehrstoffe.bls().get(code)


def naehrwerte(werte: Naehrwerte | None) -> NaehrwerteAusgabe | None:
    if werte is None:
        return None
    return NaehrwerteAusgabe(
        kcal=round(werte.kcal, 1),
        eiweiss=round(werte.eiweiss, 1),
        fett=round(werte.fett, 1),
        kh=round(werte.kh, 1),
    )


def lebensmittel_ausgabe(lm: Lebensmittel) -> LebensmittelAusgabe:
    return LebensmittelAusgabe(
        code=lm.code,
        name=lm.name,
        naehrwerte=naehrwerte(lm.naehrwerte),
        quelle=quelle(lm.code),
        packung_g=lm.packung_g,
    )


def zutat(zeile: ZutatZeile, eigene: Mapping[str, Lebensmittel]) -> Zutat:
    lm = lebensmittel(zeile.lebensmittel, eigene)
    return Zutat(
        id=str(zeile.id),
        name=zeile.name,
        naehrwerte=lm.naehrwerte if lm is not None else None,
        packung_g=zeile.packung_g,
        packung_preis=float(zeile.packung_preis) if zeile.packung_preis is not None else None,
        preis_netto=zeile.preis_netto,
        vorrat=zeile.vorrat,
    )


def zutat_ausgabe(
    zeile: ZutatZeile, eigene: Mapping[str, Lebensmittel], in_rezepten: int
) -> ZutatAusgabe:
    lm = lebensmittel(zeile.lebensmittel, eigene)
    preis = dienst.preis_je_g(zutat(zeile, eigene))
    return ZutatAusgabe(
        id=zeile.id,
        name=zeile.name,
        lebensmittel=lebensmittel_ausgabe(lm) if lm is not None else None,
        geprueft=zeile.geprueft,
        packung_g=zeile.packung_g,
        packung_preis=float(zeile.packung_preis) if zeile.packung_preis is not None else None,
        preis_netto=zeile.preis_netto,
        vorrat=zeile.vorrat,
        preis_je_kg=round(preis * 1000, 2) if preis is not None else None,
        rezepte=in_rezepten,
    )


# --- Rezepte -------------------------------------------------------------------------


def schritt(daten: Mapping[str, Any]) -> Schritt:
    return Schritt(
        text=str(daten["text"]),
        geraet=daten["geraet"],
        aktiv_min=int(daten.get("aktiv_min", 0)),
        passiv_min=int(daten.get("passiv_min", 0)),
        temperatur=daten.get("temperatur"),
    )


def schritt_json(s: Schritt) -> dict[str, Any]:
    return {
        "text": s.text,
        "geraet": s.geraet,
        "aktiv_min": s.aktiv_min,
        "passiv_min": s.passiv_min,
        "temperatur": s.temperatur,
    }


def rezept(zeile: RezeptZeile) -> Rezept:
    return Rezept(
        id=str(zeile.id),
        name=zeile.name,
        art=zeile.art,  # type: ignore[arg-type]
        kueche=zeile.kueche,
        status=zeile.status,  # type: ignore[arg-type]
        portionen=zeile.portionen,
        ertrag_faktor=zeile.ertrag_faktor,
        zutaten=[RezeptZutat(str(z["zutat"]), float(z["gramm"])) for z in zeile.zutaten],
        schritte=[schritt(s) for s in zeile.schritte],
    )


def rezept_ausgabe(zeile: RezeptZeile, zutaten: Mapping[str, Zutat]) -> RezeptAusgabe:
    r = rezept(zeile)
    je_g = dienst.naehrwerte_je_g(r, zutaten)
    menge = r.gekocht_g / max(r.portionen, 1) if r.art == "gericht" else 100.0
    kosten, fehlt = dienst.kosten_fuer(r, menge, zutaten)
    gut = sum(1 for b in zeile.bewertungen if b.get("gut"))
    return RezeptAusgabe(
        id=zeile.id,
        name=r.name,
        art=r.art,
        kueche=r.kueche,
        beschreibung=zeile.beschreibung,
        status=r.status,
        portionen=r.portionen,
        ertrag_faktor=round(r.ertrag_faktor, 2),
        herkunft=zeile.herkunft,
        zutaten=[
            ZutatImRezept(
                zutat_id=uuid.UUID(z.zutat),
                name=zutaten[z.zutat].name if z.zutat in zutaten else "?",
                gramm=z.gramm,
                zugeordnet=z.zutat in zutaten
                and (zutaten[z.zutat].naehrwerte is not None or zutaten[z.zutat].vorrat),
            )
            for z in r.zutaten
        ],
        schritte=[SchrittDaten.model_validate(schritt_json(s)) for s in r.schritte],
        naehrwerte=naehrwerte(je_g.mal(menge) if je_g is not None else None),
        kosten=None if fehlt else round(kosten, 2),
        dauer_min=kochablauf.plane(
            [kochablauf.Aufgabe(r.id, r.name, r.schritte)], kochablauf.Kueche()
        ).dauer,
        gut=gut,
        schlecht=len(zeile.bewertungen) - gut,
    )


# --- Einstellungen --------------------------------------------------------------------


def personen(einstellungen: Einstellungen) -> list[Person]:
    return [
        Person(
            name=p.name,
            art=p.art,
            portionen=p.portionen,
            kcal=p.kcal if p.art == "baukasten" else None,
            eiweiss=p.eiweiss if p.art == "baukasten" else None,
        )
        for p in einstellungen.personen
    ]


def kueche(einstellungen: Einstellungen) -> kochablauf.Kueche:
    return kochablauf.Kueche(
        herdplatten=einstellungen.herdplatten,
        bleche=einstellungen.bleche,
        koeche=einstellungen.koeche,
    )


# --- Plan ----------------------------------------------------------------------------


def plan_json(plan: Plan) -> dict[str, Any]:
    return asdict(plan)


def _nw(daten: Mapping[str, Any] | None) -> Naehrwerte | None:
    return Naehrwerte(**daten) if daten is not None else None


def plan_aus_json(daten: Mapping[str, Any]) -> Plan:
    return Plan(
        boxen=[dienst.Box(**{**b, "naehrwerte": _nw(b["naehrwerte"])}) for b in daten["boxen"]],
        gerichte=[
            dienst.Gericht(**{**g, "naehrwerte": _nw(g["naehrwerte"])}) for g in daten["gerichte"]
        ],
        luecken=[dienst.Luecke(**lu) for lu in daten["luecken"]],
        auswahl=daten["auswahl"],
    )


def rechne(
    zeile: PlanZeile,
    rezepte: Sequence[Rezept],
    zutaten: Mapping[str, Zutat],
    einstellungen: Einstellungen,
    verlauf: Sequence[set[str]],
) -> Plan:
    if zeile.inhalt is not None:
        return plan_aus_json(zeile.inhalt)
    return dienst.plane(
        [r for r in rezepte if r.status in ("bewaehrt", "probe")],
        zutaten,
        personen(einstellungen),
        verlauf=verlauf,
        zufall=zeile.zufall,
        ohne=zeile.ohne,
    )


def _luecke_text(luecke: dienst.Luecke) -> str:
    was = (
        "bewährtes Gericht"
        if luecke.art == "gericht"
        else f"bewährter Baustein „{ARTNAME[luecke.art]}“"
    )
    return (
        f"Für {luecke.person} fehlt ein {was}. Probiert eine Idee aus "
        "oder tippt bei einem Rezept, das ihr kennt, auf „Kenne ich“."
    )


def _name(rezepte: Mapping[str, Rezept], rid: str) -> str:
    r = rezepte.get(rid)
    return r.name if r is not None else "Gelöschtes Rezept"


def ablauf(plan: Plan, rezepte: Mapping[str, Rezept]) -> list[kochablauf.Aufgabe]:
    return [
        kochablauf.Aufgabe(m.rezept, rezepte[m.rezept].name, rezepte[m.rezept].schritte)
        for m in dienst.mengen(plan, rezepte)
    ]


def plan_ausgabe(
    zeile: PlanZeile,
    plan: Plan,
    rezepte: Mapping[str, Rezept],
    zutaten: Mapping[str, Zutat],
    einstellungen: Einstellungen,
) -> PlanAusgabe:
    vorhanden = {rid for rid in dienst.rezepte_im_plan(plan) if rid in rezepte}
    gueltig = Plan(
        boxen=[b for b in plan.boxen if set(b.teile.values()) <= vorhanden],
        gerichte=[g for g in plan.gerichte if g.rezept in vorhanden],
        luecken=plan.luecken,
        auswahl=plan.auswahl,
    )
    boxen: list[BoxAusgabe] = []
    zaehler: dict[str, int] = {}
    for box in gueltig.boxen:
        nummer = zaehler.get(box.person, 0)
        zaehler[box.person] = nummer + 1
        boxen.append(
            BoxAusgabe(
                nummer=nummer + 1,
                tag=nummer // 2 + 1,
                person=box.person,
                probe=box.probe,
                teile=[
                    TeilAusgabe(
                        art=art,
                        rezept_id=uuid.UUID(rid),
                        name=_name(rezepte, rid),
                        gramm=box.gramm[art],
                    )
                    for art, rid in box.teile.items()
                ],
                naehrwerte=naehrwerte(box.naehrwerte),
                kosten=round(box.kosten, 2),
                preise_fehlen=box.preise_fehlen,
            )
        )
    gerichte = [
        GerichtAusgabe(
            person=g.person,
            rezept_id=uuid.UUID(g.rezept),
            name=_name(rezepte, g.rezept),
            portionen=g.portionen,
            probe=g.probe,
            naehrwerte=naehrwerte(g.naehrwerte),
            kosten=round(g.kosten, 2),
            preise_fehlen=g.preise_fehlen,
        )
        for g in gueltig.gerichte
    ]
    posten = dienst.einkauf(dienst.bedarf(dienst.mengen(gueltig, rezepte)), zutaten)
    kosten = [p.kosten for p in posten if not p.vorrat]
    return PlanAusgabe(
        id=zeile.id,
        kochtag=zeile.kochtag,
        status=zeile.status,  # type: ignore[arg-type]
        boxen=boxen,
        gerichte=gerichte,
        luecken=[
            LueckeAusgabe(person=lu.person, art=lu.art, text=_luecke_text(lu))
            for lu in plan.luecken
        ],
        einkauf=[
            PostenAusgabe(
                zutat_id=uuid.UUID(p.zutat),
                name=p.name,
                gramm=round(p.gramm),
                packungen=p.packungen,
                text=p.text,
                kosten=round(p.kosten, 2) if p.kosten is not None else None,
                vorrat=p.vorrat,
            )
            for p in posten
        ],
        kosten_einkauf=round(sum(k for k in kosten if k is not None), 2),
        preise_fehlen=any(k is None for k in kosten),
        budget_woche=round(dienst.wochenbudget(einstellungen.budget_monat), 2),
        dauer_min=kochablauf.plane(ablauf(gueltig, rezepte), kueche(einstellungen)).dauer,
        zeit_max_min=einstellungen.zeit_max_min,
        schritt=zeile.schritt,
    )


def menge_kochen(gramm: float) -> str:
    """Zum Abwiegen: kleine Mengen genau, grosse gerundet."""
    if gramm < 100:
        return f"{max(1, round(gramm))} g"
    if gramm < 1000:
        return f"{round(gramm / 5) * 5} g"
    return (
        f"{math.floor(gramm / 10 + 0.5) / 100:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        + " kg"
    )


def ablauf_ausgabe(
    zeile: PlanZeile,
    plan: Plan,
    rezepte: Mapping[str, Rezept],
    zutaten: Mapping[str, Zutat],
    einstellungen: Einstellungen,
) -> AblaufAusgabe:
    mengen = [m for m in dienst.mengen(plan, rezepte) if m.rezept in rezepte]
    nach_rezept = {m.rezept: m for m in mengen}
    geplant = kochablauf.plane(
        [
            kochablauf.Aufgabe(m.rezept, rezepte[m.rezept].name, rezepte[m.rezept].schritte)
            for m in mengen
        ],
        kueche(einstellungen),
    )
    erste: set[str] = set()
    schritte = []
    for s in geplant.schritte:
        zeilen: list[str] = []
        if s.rezept not in erste:
            erste.add(s.rezept)
            zeilen = [
                f"{zutaten[zid].name if zid in zutaten else '?'} {menge_kochen(g)}"
                for zid, g in nach_rezept[s.rezept].roh.items()
            ]
        schritte.append(
            KochschrittAusgabe(
                nummer=s.nummer,
                start=s.start,
                uhr=kochablauf.uhr(s.start),
                rezept_id=s.rezept,
                rezept=s.name,
                text=s.text,
                geraet=s.geraet,
                temperatur=s.temperatur,
                aktiv_min=s.aktiv_min,
                passiv_min=s.passiv_min,
                timer_min=s.timer_min,
                zutaten=zeilen,
            )
        )
    packen = []
    for m in mengen:
        portionen: list[float] = []
        for box in plan.boxen:
            for art, rid in box.teile.items():
                if rid == m.rezept:
                    portionen.append(box.gramm[art])
        for g in plan.gerichte:
            if g.rezept == m.rezept:
                portionen += [
                    m.gramm_gekocht
                    / max(sum(x.portionen for x in plan.gerichte if x.rezept == m.rezept), 1)
                ] * g.portionen
        gewogen = zeile.gewogen.get(m.rezept)
        faktor = gewogen / m.gramm_gekocht if gewogen and m.gramm_gekocht > 0 else 1.0
        packen.append(
            PackteilAusgabe(
                rezept_id=uuid.UUID(m.rezept),
                name=rezepte[m.rezept].name,
                art=m.art,
                geplant_g=round(m.gramm_gekocht),
                gewogen_g=gewogen,
                portionen=[float(round(p * faktor / 5) * 5) for p in portionen],
            )
        )
    return AblaufAusgabe(
        schritte=schritte, dauer_min=geplant.dauer, packen=packen, schritt=zeile.schritt
    )
