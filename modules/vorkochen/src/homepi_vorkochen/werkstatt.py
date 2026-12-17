"""Was mehrere Tabellen auf einmal braucht: laden, Woche finden, Neues uebernehmen.

Die Entscheidungen fallen in ``dienst``, ``naehrstoffe`` und ``umwandeln``;
hier wird nur geholt, zusammengesteckt und gespeichert. Router und
Warteschlange teilen sich diese Wege, damit beide dasselbe sehen.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst, kiauftrag, naehrstoffe, speicher, umwandeln
from .dienst import Plan, PlanKopf, Rezept, Zutat
from .kiauftrag import NeuesRezept, Wunsch
from .modelle import AuftragZeile, PlanZeile, RezeptZeile, ZutatZeile
from .naehrstoffe import Lebensmittel
from .schemas import AuftragAusgabe, Bewertbar, Einstellungen, PlanAusgabe, Stand

#: So viele Wochen zurueck zaehlen fuer die Abwechslung.
VERLAUF_WOCHEN = 4
#: So lange darf man eine gekochte Woche noch bewerten.
BEWERTEN_TAGE = 14


@dataclass(slots=True)
class Bestand:
    einstellungen: Einstellungen
    eigene: dict[str, Lebensmittel]
    zutat_zeilen: list[ZutatZeile]
    zutaten: dict[str, Zutat]
    rezept_zeilen: list[RezeptZeile]
    rezepte: dict[str, Rezept]


async def lade(sitzung: AsyncSession) -> Bestand:
    eigene = {z.code: umwandeln.eigenes(z) for z in await speicher.eigene_lebensmittel(sitzung)}
    zutat_zeilen = await speicher.zutaten(sitzung)
    rezept_zeilen = await speicher.rezepte(sitzung)
    return Bestand(
        einstellungen=await speicher.einstellungen(sitzung),
        eigene=eigene,
        zutat_zeilen=zutat_zeilen,
        zutaten={str(z.id): umwandeln.zutat(z, eigene) for z in zutat_zeilen},
        rezept_zeilen=rezept_zeilen,
        rezepte={str(r.id): umwandeln.rezept(r) for r in rezept_zeilen},
    )


@cache
def _bls_kandidaten() -> tuple[tuple[str, str], ...]:
    return tuple((lm.code, lm.name) for lm in naehrstoffe.bls().values())


def kandidaten(eigene: dict[str, Lebensmittel]) -> list[tuple[str, str]]:
    return [*((lm.code, lm.name) for lm in eigene.values()), *_bls_kandidaten()]


# --- Wochen --------------------------------------------------------------------------


def _koepfe(zeilen: Sequence[PlanZeile]) -> list[PlanKopf]:
    return [PlanKopf(z.kochtag, z.status) for z in zeilen]


async def verlauf(sitzung: AsyncSession, kochtag: dt.date) -> list[set[str]]:
    """Die Rezepte der Wochen davor, die juengste zuerst."""
    frueher = await speicher.plaene(sitzung, ab=kochtag - dt.timedelta(weeks=VERLAUF_WOCHEN))
    return [
        dienst.rezepte_im_plan(umwandeln.plan_aus_json(z.inhalt))
        for z in frueher
        if z.kochtag < kochtag and z.inhalt is not None
    ]


async def rechne(sitzung: AsyncSession, zeile: PlanZeile, bestand: Bestand) -> Plan:
    return umwandeln.rechne(
        zeile,
        list(bestand.rezepte.values()),
        bestand.zutaten,
        bestand.einstellungen,
        await verlauf(sitzung, zeile.kochtag),
    )


async def ausgabe(sitzung: AsyncSession, zeile: PlanZeile, bestand: Bestand) -> PlanAusgabe:
    plan = await rechne(sitzung, zeile, bestand)
    return umwandeln.plan_ausgabe(
        zeile, plan, bestand.rezepte, bestand.zutaten, bestand.einstellungen
    )


async def aktueller(sitzung: AsyncSession, heute: dt.date, bestand: Bestand) -> PlanZeile:
    zeilen = await speicher.plaene(sitzung, ab=heute - dt.timedelta(weeks=3))
    naechster = dienst.naechster_kochtag(heute, kochtag=bestand.einstellungen.kochtag)
    # Heute schon gekocht? Dann ist die naechste Woche dran.
    if any(z.kochtag == naechster and z.status == "gekocht" for z in zeilen):
        naechster += dt.timedelta(weeks=1)
    tag = dienst.aktiver_plan(_koepfe(zeilen), naechster=naechster)
    return await speicher.plan_fuer(sitzung, tag)


async def stand(sitzung: AsyncSession, heute: dt.date, *, hindernis: str | None) -> Stand:
    bestand = await lade(sitzung)
    zeile = await aktueller(sitzung, heute, bestand)
    zeilen = await speicher.plaene(sitzung, ab=heute - dt.timedelta(days=BEWERTEN_TAGE))
    gekocht_am = dienst.gekochte_woche(_koepfe(zeilen), heute=heute)
    woche = next((z for z in zeilen if z.kochtag == gekocht_am), None)

    nach_id = {str(r.id): r for r in bestand.rezept_zeilen}
    bewerten: list[Bewertbar] = []
    for z in zeilen:
        if z.status != "gekocht" or z.inhalt is None:
            continue
        plan = umwandeln.plan_aus_json(z.inhalt)
        proben = {i for b in plan.boxen if b.probe for i in b.teile.values()} | {
            g.rezept for g in plan.gerichte if g.probe
        }
        for rid in sorted(dienst.rezepte_im_plan(plan), key=lambda i: i not in proben):
            r = nach_id.get(rid)
            if r is None or any(b.get("plan") == str(z.id) for b in r.bewertungen):
                continue
            bewerten.append(
                Bewertbar(
                    plan_id=z.id,
                    rezept=umwandeln.rezept_ausgabe(r, bestand.zutaten),
                    probe=rid in proben,
                )
            )

    def mit(status: str) -> list[RezeptZeile]:
        return [r for r in bestand.rezept_zeilen if r.status == status]

    bewaehrt: dict[str, int] = {art: 0 for art in dienst.ARTEN}
    for r in mit("bewaehrt"):
        bewaehrt[r.art] = bewaehrt.get(r.art, 0) + 1
    return Stand(
        eingerichtet=bool(bestand.rezept_zeilen),
        schluessel=bool(await speicher.schluessel(sitzung)),
        plan=await ausgabe(sitzung, zeile, bestand),
        woche=await ausgabe(sitzung, woche, bestand) if woche is not None else None,
        bewerten=bewerten,
        ideen=[umwandeln.rezept_ausgabe(r, bestand.zutaten) for r in mit("neu")],
        proben=[umwandeln.rezept_ausgabe(r, bestand.zutaten) for r in mit("probe")],
        auftraege=[a for a in map(_auftrag, await speicher.auftraege(sitzung))],
        hindernis=hindernis,
        bewaehrt=bewaehrt,
        quelle_naehrwerte=naehrstoffe.QUELLE_BLS,
        drucker=bool(bestand.einstellungen.drucker),
    )


def _auftrag(zeile: AuftragZeile) -> AuftragAusgabe:
    return AuftragAusgabe.model_validate(zeile)


# --- Neue Rezepte --------------------------------------------------------------------


async def zutat_fuer(
    sitzung: AsyncSession,
    name: str,
    hinweis: str,
    kandidaten_: Sequence[tuple[str, str]],
) -> ZutatZeile:
    """Die Zutat dieses Namens, sonst eine neue mit geschaetzten Naehrwerten."""
    schluessel = naehrstoffe.schluessel(name)[:80]
    vorhanden = await speicher.zutat_nach_schluessel(sitzung, schluessel)
    if vorhanden is not None:
        return vorhanden
    code = naehrstoffe.bester_treffer(hinweis, kandidaten_) if hinweis else None
    code = code or naehrstoffe.bester_treffer(name, kandidaten_)
    zeile = ZutatZeile(
        name=name[:80],
        schluessel=schluessel,
        lebensmittel=code,
        geprueft=False,
        preis_netto=False,
        vorrat=dienst.ist_vorrat(name),
    )
    sitzung.add(zeile)
    await sitzung.flush()
    return zeile


async def zutaten_json(
    sitzung: AsyncSession,
    zutaten: Sequence[tuple[str, float, str]],
    kandidaten_: Sequence[tuple[str, str]],
) -> list[dict[str, object]]:
    ergebnis: dict[str, float] = {}
    for name, gramm, hinweis in zutaten:
        zeile = await zutat_fuer(sitzung, name, hinweis, kandidaten_)
        ergebnis[str(zeile.id)] = ergebnis.get(str(zeile.id), 0) + gramm
    return [{"zutat": z, "gramm": dienst.neue_zutat_gramm(g)} for z, g in ergebnis.items()]


async def uebernimm(sitzung: AsyncSession, neue: Sequence[NeuesRezept]) -> int:
    eigene = {z.code: umwandeln.eigenes(z) for z in await speicher.eigene_lebensmittel(sitzung)}
    kand = kandidaten(eigene)
    for r in neue:
        sitzung.add(
            RezeptZeile(
                name=r.name,
                art=r.art,
                kueche=r.kueche,
                beschreibung=r.beschreibung,
                status="neu",
                portionen=r.portionen,
                ertrag_faktor=r.ertrag_faktor,
                zutaten=await zutaten_json(sitzung, r.zutaten, kand),
                schritte=[umwandeln.schritt_json(s) for s in r.schritte],
                herkunft="ki",
                bewertungen=[],
            )
        )
    await sitzung.flush()
    return len(neue)


async def auftragstext(
    sitzung: AsyncSession, auftrag: AuftragZeile
) -> tuple[str, list[dienst.Art]]:
    bestand = await lade(sitzung)
    wuensche = [Wunsch(w["art"], int(w["anzahl"])) for w in auftrag.wuensche]
    gut = [r.name for r in bestand.rezept_zeilen if r.status == "bewaehrt"]
    schlecht = [r.name for r in bestand.rezept_zeilen if r.status == "verworfen"]
    kuechen_zuletzt = [r.kueche for r in bestand.rezept_zeilen[-12:]]
    text = kiauftrag.auftrag(
        wuensche,
        umwandeln.personen(bestand.einstellungen),
        geraete=bestand.einstellungen.geraete,
        vorhandene_zutaten=[z.name for z in bestand.zutat_zeilen if not z.vorrat][:60],
        bekannte_rezepte=[r.name for r in bestand.rezept_zeilen if r.status != "verworfen"],
        gemocht=gut,
        nicht_gemocht=schlecht,
        kuechen=kiauftrag.fehlende_kuechen(kuechen_zuletzt),
        freitext=auftrag.freitext,
    )
    return text, [w.art for w in wuensche]


async def nachschub(sitzung: AsyncSession) -> list[Wunsch]:
    bestand = await lade(sitzung)
    arten: list[dienst.Art] = []
    for p in bestand.einstellungen.personen:
        arten += list(dienst.BAUKASTEN) if p.art == "baukasten" else ["gericht"]

    def zaehle(status: str) -> dict[dienst.Art, int]:
        return {
            a: sum(1 for r in bestand.rezept_zeilen if r.art == a and r.status == status)
            for a in dienst.ARTEN
        }

    return kiauftrag.nachschub(zaehle("bewaehrt"), zaehle("neu"), list(dict.fromkeys(arten)))


async def hat_rezepte_oder_zutaten(sitzung: AsyncSession) -> bool:
    """Erst nach der Einrichtung fragt das Modul von selbst - vorher weiss es nicht,
    fuer wen."""
    return await speicher.eingerichtet(sitzung)
