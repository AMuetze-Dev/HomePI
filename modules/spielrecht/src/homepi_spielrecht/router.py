"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Zwei Arten von Aufrufern:

- **der Trainer** (Recht `nutzer`): sieht nur sein Konto - Zugang,
  Mannschaften, Spiele, Pruefungen. Auch ein Verwalter sieht hier nur sein
  Eigenes; einen Blick auf die Zugaenge anderer gibt es nicht.
- **der Pruefdienst** (Konto aus `SPIELRECHT_DIENSTKONTO`, sonst das des
  StaffelPilot): holt Auftraege ab, liest mit `?konto=` den Zugang dessen,
  fuer den er arbeitet, und spielt Spiele und Ergebnisse ein.

Was ein Trainer **nicht** kann: Regeln aendern oder Code hochladen. Die
Regeln gehoeren dem StaffelPilot und werden dort nur von Betreibern
geschrieben; hier stehen sie zum Lesen.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import time
import uuid
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from homepi_core.auth import AktuellerBenutzer, Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.auth.dienst import darf
from homepi_core.deps import DbSitzung

from . import dienst, speicher
from .modelle import (
    SpielrechtAuftrag,
    SpielrechtGegner,
    SpielrechtKader,
    SpielrechtMannschaft,
    SpielrechtSpiel,
)
from .schemas import (
    Abschluss,
    AltersklasseAusgabe,
    AuftragAusgabe,
    ErgebnisEinspielen,
    Fortschritt,
    GegnerAusgabe,
    GegnerEinspielen,
    KaderAusgabe,
    KaderEinspielen,
    MannschaftAendern,
    MannschaftAnlegen,
    MannschaftAusgabe,
    Planer,
    PlanerMannschaft,
    PlanerSpiel,
    PlanerSpieler,
    PruefungAusgabe,
    SimulationAngaben,
    SimulationAusgabe,
    SimulationEinspielen,
    SimulationStarten,
    SpielAusgabe,
    SpieleEinspielen,
    SpielHinzufuegen,
    Ueberblick,
    ZugangGeheim,
    ZugangSetzen,
)

router = APIRouter()


# ── Wer fragt ─────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Sicht:
    dienst: bool
    #: Wessen Daten. Fuer den Pruefdienst `?konto=`, sonst das eigene.
    konto: uuid.UUID | None


async def _sicht(
    benutzer: AktuellerBenutzer,
    konto: Annotated[
        uuid.UUID | None, Query(description="Für welches Konto. Nur für den Prüfdienst.")
    ] = None,
) -> Sicht:
    verwalter = darf(auth_speicher.rechte_von(benutzer), "spielrecht", Rolle.VERWALTER)
    if dienst.ist_dienstkonto(
        benutzer.name, verwalter=verwalter, dienstkonto=speicher.dienstkonto()
    ):
        speicher.pruefdienst_gesehen()
        return Sicht(dienst=True, konto=konto)
    return Sicht(dienst=False, konto=benutzer.id)


HierSicht = Annotated[Sicht, Depends(_sicht)]


def _konto(sicht: Sicht) -> uuid.UUID:
    if sicht.konto is None:
        raise dienst.NurPruefdienst("Für wen? Der Prüfdienst nennt das Konto mit ?konto=.")
    return sicht.konto


async def _nur_pruefdienst(sicht: HierSicht) -> None:
    if not sicht.dienst:
        raise dienst.NurPruefdienst("Das darf nur das Konto des Prüfdienstes.")


NUR_PRUEFDIENST = [Depends(_nur_pruefdienst)]


def _pruefdienst() -> str:
    return dienst.pruefdienst_zustand(
        dt.datetime.now(dt.UTC),
        speicher.PRUEFDIENST.zuletzt,
        speicher.PRUEFDIENST.wartet > 0,
        bool(speicher.dienstkonto()),
    )


# ── Ausgaben ──────────────────────────────────────────────────────────────


def _pruefung(spiel: SpielrechtSpiel) -> PruefungAusgabe | None:
    if spiel.ergebnis is None or spiel.geprueft is None:
        return None
    roh = spiel.ergebnis
    return PruefungAusgabe.model_validate(
        {
            **dienst.auswerten(roh),
            "hoehere": roh.get("hoehere") or [],
            "regeln": roh.get("regeln") or [],
            "geprueft": spiel.geprueft,
        }
    )


def _gegner(g: SpielrechtGegner | None) -> GegnerAusgabe | None:
    if g is None:
        return None
    return GegnerAusgabe.model_validate(
        {**dienst.auswerten_gegner(g.ergebnis), "geprueft": g.geprueft}
    )


def _spiel(s: SpielrechtSpiel, gegner: SpielrechtGegner | None = None) -> SpielAusgabe:
    return SpielAusgabe.model_validate(
        {
            **s.daten,
            "kennung": s.kennung,
            "id": s.id,
            "mannschaft_id": s.mannschaft_id,
            "pruefung": _pruefung(s),
            "gegner": _gegner(gegner),
        }
    )


async def _ueberblick(sitzung: DbSitzung, konto: uuid.UUID) -> Ueberblick:
    zugang = await speicher.zugang(sitzung, konto)
    mannschaften = await speicher.mannschaften(sitzung, konto)
    gegner = await speicher.gegner(sitzung, konto)
    spiele = [_spiel(s, gegner.get(s.id)) for s in await speicher.spiele(sitzung, konto)]
    heute = dt.date.today()
    reihenfolge = dienst.sortiert([s.model_dump(mode="json") for s in spiele], heute)
    nach_id = {str(s.id): s for s in spiele}

    naechste: dict[str, uuid.UUID] = {}
    for m in mannschaften:
        eigene = [s.model_dump(mode="json") for s in spiele if s.mannschaft_id == m.id]
        gefunden = dienst.naechstes(eigene, heute)
        if gefunden:
            naechste[str(m.id)] = uuid.UUID(gefunden)

    auftraege: list[SpielrechtAuftrag] = []
    letzter = await speicher.letzter_auftrag(sitzung, konto)
    offen = await speicher.offener_auftrag(sitzung, konto)
    for a in (offen, letzter):
        if a is not None and a not in auftraege:
            auftraege.append(a)

    return Ueberblick(
        zugang=zugang.benutzer if zugang else None,
        mannschaften=[MannschaftAusgabe.model_validate(m) for m in mannschaften],
        spiele=[nach_id[str(s["id"])] for s in reihenfolge],
        naechste=naechste,
        auftraege=[AuftragAusgabe.model_validate(a) for a in auftraege],
        pruefdienst=_pruefdienst(),  # type: ignore[arg-type]
        altersklassen=[
            AltersklasseAusgabe(
                schluessel=k.schluessel,
                name=k.name,
                bereich=k.bereich,
                freigegeben=k.freigegeben,
                hinweis=k.hinweis,
            )
            for k in dienst.ALTERSKLASSEN
        ],
    )


def _mannschaft_als_dict(m: SpielrechtMannschaft) -> dict[str, Any]:
    return {
        "name": m.name,
        "altersklasse": m.altersklasse,
        "spieltage": m.spieltage,
        "hoehere": m.hoehere,
        "hoehere_bestaetigt": m.hoehere_bestaetigt,
    }


async def _anfordern(
    sitzung: DbSitzung,
    konto: uuid.UUID,
    art: str,
    mannschaft: SpielrechtMannschaft,
    spiel: SpielrechtSpiel | None,
) -> SpielrechtAuftrag:
    """Laeuft fuer dasselbe schon einer, ist das die Antwort."""
    if await speicher.zugang(sitzung, konto) is None:
        raise dienst.ZugangFehlt("Zuerst den DFBnet-Zugang hinterlegen.")
    offen = await speicher.offener_auftrag(sitzung, konto)
    if (
        offen is not None
        and offen.art == art
        and offen.mannschaft_id == mannschaft.id
        and offen.spiel_id == (spiel.id if spiel else None)
    ):
        return offen
    return await _auftrag_anlegen(sitzung, konto, art, mannschaft, spiel)


async def _auftrag_anlegen(
    sitzung: DbSitzung,
    konto: uuid.UUID,
    art: str,
    mannschaft: SpielrechtMannschaft,
    spiel: SpielrechtSpiel | None,
) -> SpielrechtAuftrag:
    spieldaten = {**spiel.daten, "kennung": spiel.kennung} if spiel else {}
    angaben = dienst.angaben_fuer_pruefung(_mannschaft_als_dict(mannschaft), spieldaten)
    auftrag = await speicher.auftrag_anlegen(
        sitzung, konto, art, mannschaft.id, spiel.id if spiel else None, angaben
    )
    speicher.arbeit_da()
    return auftrag


# ── Fuer den Trainer ──────────────────────────────────────────────────────


@router.get("/", summary="Zugang, Mannschaften, Spiele und laufende Aufträge")
async def ueberblick(sitzung: DbSitzung, sicht: HierSicht) -> Ueberblick:
    return await _ueberblick(sitzung, _konto(sicht))


@router.put("/zugang", summary="DFBnet-Zugang hinterlegen")
async def zugang_setzen(daten: ZugangSetzen, sitzung: DbSitzung, sicht: HierSicht) -> Ueberblick:
    """Das Passwort geht nur verschluesselt in die Datenbank und kommt nie
    zurueck - nur der Pruefdienst holt es, fuer genau diesen Trainer."""
    konto = _konto(sicht)
    geheim = dienst.verschluesseln(daten.passwort, speicher.schluessel())
    await speicher.zugang_setzen(sitzung, konto, daten.benutzer, geheim)
    return await _ueberblick(sitzung, konto)


@router.delete("/zugang", status_code=status.HTTP_204_NO_CONTENT, summary="Zugang löschen")
async def zugang_loeschen(sitzung: DbSitzung, sicht: HierSicht) -> None:
    await speicher.zugang_loeschen(sitzung, _konto(sicht))


@router.post("/mannschaften", status_code=status.HTTP_201_CREATED, summary="Mannschaft anlegen")
async def mannschaft_anlegen(
    daten: MannschaftAnlegen, sitzung: DbSitzung, sicht: HierSicht
) -> MannschaftAusgabe:
    dienst.altersklasse_waehlbar(daten.altersklasse)
    neu = await speicher.mannschaft_anlegen(sitzung, _konto(sicht), daten.model_dump())
    return MannschaftAusgabe.model_validate(neu)


@router.patch("/mannschaften/{mannschaft_id}", summary="Mannschaft ändern, höhere bestätigen")
async def mannschaft_aendern(
    mannschaft_id: uuid.UUID, daten: MannschaftAendern, sitzung: DbSitzung, sicht: HierSicht
) -> MannschaftAusgabe:
    gefunden = await speicher.mannschaft(sitzung, _konto(sicht), mannschaft_id)
    felder = daten.model_dump(exclude_unset=True)
    if "altersklasse" in felder:
        dienst.altersklasse_waehlbar(str(felder["altersklasse"]))
    name = str(felder.get("name") or gefunden.name)
    if "hoehere" in felder:
        felder["hoehere"] = dienst.hoehere_bereinigen(felder["hoehere"] or [], name)
        # Eine geaenderte Liste ist erst bestaetigt, wenn das mitgesagt wird.
        felder["hoehere_bestaetigt"] = bool(felder.get("hoehere_bestaetigt"))
    geaendert = await speicher.mannschaft_aendern(sitzung, gefunden, felder)
    return MannschaftAusgabe.model_validate(geaendert)


@router.delete(
    "/mannschaften/{mannschaft_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Mannschaft samt ihrer Spiele löschen",
)
async def mannschaft_loeschen(
    mannschaft_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht
) -> None:
    gefunden = await speicher.mannschaft(sitzung, _konto(sicht), mannschaft_id)
    await speicher.mannschaft_loeschen(sitzung, gefunden)


@router.post(
    "/mannschaften/{mannschaft_id}/spiele",
    status_code=status.HTTP_201_CREATED,
    summary="Spiel über seinen Link hinzufügen",
)
async def spiel_hinzufuegen(
    mannschaft_id: uuid.UUID, daten: SpielHinzufuegen, sitzung: DbSitzung, sicht: HierSicht
) -> SpielAusgabe:
    konto = _konto(sicht)
    mannschaft = await speicher.mannschaft(sitzung, konto, mannschaft_id)
    kennung = dienst.spielkennung_aus(daten.link)
    if await speicher.spiel_nach_kennung(sitzung, mannschaft.id, kennung) is not None:
        raise dienst.SpielDoppelt(f"Dieses Spiel steht bei {mannschaft.name} schon in der Liste.")
    neu = await speicher.spiel_anlegen(sitzung, konto, mannschaft.id, kennung, {})
    return _spiel(neu)


@router.post(
    "/mannschaften/{mannschaft_id}/abrufen",
    status_code=status.HTTP_201_CREATED,
    summary="Spiele der Mannschaft aus DFBnet holen",
)
async def spiele_abrufen(
    mannschaft_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht
) -> AuftragAusgabe:
    konto = _konto(sicht)
    mannschaft = await speicher.mannschaft(sitzung, konto, mannschaft_id)
    return AuftragAusgabe.model_validate(
        await _anfordern(sitzung, konto, "spiele", mannschaft, None)
    )


@router.post(
    "/spiele/{spiel_id}/pruefen",
    status_code=status.HTTP_201_CREATED,
    summary="Aufstellung aus DFBnet holen und prüfen",
)
async def pruefen(spiel_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> AuftragAusgabe:
    konto = _konto(sicht)
    spiel = await speicher.spiel(sitzung, konto, spiel_id)
    mannschaft = await speicher.mannschaft(sitzung, konto, spiel.mannschaft_id)
    return AuftragAusgabe.model_validate(
        await _anfordern(sitzung, konto, "pruefung", mannschaft, spiel)
    )


@router.post(
    "/spiele/{spiel_id}/gegner",
    status_code=status.HTTP_201_CREATED,
    summary="Aufstellung des Gegners nach dem Spiel prüfen",
)
async def gegner_pruefen(
    spiel_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht
) -> AuftragAusgabe:
    konto = _konto(sicht)
    spiel = await speicher.spiel(sitzung, konto, spiel_id)
    dienst.gegner_pruefbar(spiel.daten, dt.date.today())
    mannschaft = await speicher.mannschaft(sitzung, konto, spiel.mannschaft_id)
    return AuftragAusgabe.model_validate(
        await _anfordern(sitzung, konto, "gegner", mannschaft, spiel)
    )


@router.delete(
    "/spiele/{spiel_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Spiel entfernen"
)
async def spiel_loeschen(spiel_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> None:
    await speicher.spiel_loeschen(sitzung, await speicher.spiel(sitzung, _konto(sicht), spiel_id))


# ── Kaderplaner ───────────────────────────────────────────────────────────


def _planspiel(s: SpielrechtSpiel) -> dict[str, Any]:
    return {
        **s.daten,
        "kennung": s.kennung,
        "id": str(s.id),
        "mannschaft_id": str(s.mannschaft_id),
    }


def _kader(
    k: SpielrechtKader | None, spiele: list[dict[str, Any]], jetzt: dt.datetime
) -> KaderAusgabe | None:
    if k is None:
        return None
    ortszeit = k.geholt.astimezone().replace(tzinfo=None)
    return KaderAusgabe(
        anzahl=len(k.daten.get("spieler") or []),
        geholt=k.geholt,
        veraltet=dienst.kader_veraltet(ortszeit, spiele, jetzt),
    )


async def _planer(sitzung: DbSitzung, konto: uuid.UUID) -> Planer:
    jetzt = dt.datetime.now()
    mannschaften = await speicher.mannschaften(sitzung, konto)
    kader = await speicher.kader(sitzung, konto)
    auftraege = await speicher.kader_auftraege(sitzung, konto)
    spiele = [_planspiel(s) for s in await speicher.spiele(sitzung, konto)]
    return Planer(
        zugang=await speicher.zugang(sitzung, konto) is not None,
        mannschaften=[
            PlanerMannschaft(
                id=m.id,
                name=m.name,
                kader=_kader(
                    kader.get(m.id), [s for s in spiele if s["mannschaft_id"] == str(m.id)], jetzt
                ),
                auftrag=(
                    AuftragAusgabe.model_validate(auftraege[m.id]) if m.id in auftraege else None
                ),
            )
            for m in mannschaften
        ],
        spieler=[
            PlanerSpieler.model_validate(s)
            for s in dienst.spielerliste({i: k.daten for i, k in kader.items()})
        ],
        spiele=[PlanerSpiel.model_validate(s) for s in dienst.kommende(spiele, jetzt)],
        hinweise=dienst.planer_hinweise([_mannschaft_als_dict(m) for m in mannschaften]),
        pruefdienst=_pruefdienst(),  # type: ignore[arg-type]
    )


@router.get("/planer", summary="Spieler, kommende Spiele und Stand der Spielerlisten")
async def planer(sitzung: DbSitzung, sicht: HierSicht) -> Planer:
    return await _planer(sitzung, _konto(sicht))


@router.post(
    "/planer/kader",
    status_code=status.HTTP_201_CREATED,
    summary="Spielerlisten aller Mannschaften aus DFBnet holen",
)
async def planer_kader(sitzung: DbSitzung, sicht: HierSicht) -> Planer:
    konto = _konto(sicht)
    if await speicher.zugang(sitzung, konto) is None:
        raise dienst.ZugangFehlt("Zuerst den DFBnet-Zugang hinterlegen.")
    spiele = await speicher.spiele(sitzung, konto)
    auftraege = await speicher.kader_auftraege(sitzung, konto)
    geholt = False
    for m in await speicher.mannschaften(sitzung, konto):
        eigene = {str(s.id): s for s in spiele if s.mannschaft_id == m.id}
        ueber = dienst.spiel_fuer_kader([_planspiel(s) for s in eigene.values()], dt.date.today())
        if ueber is None:
            continue
        geholt = True
        laufend = auftraege.get(m.id)
        if laufend is None or not dienst.ist_offen(laufend.zustand):
            await _auftrag_anlegen(sitzung, konto, "kader", m, eigene[ueber])
    if not geholt:
        raise dienst.SpieleFehlen(
            "Die Spielerliste kommt über ein Spiel. Bitte zuerst die Spiele holen."
        )
    return await _planer(sitzung, konto)


@router.post(
    "/planer/simulation",
    status_code=status.HTTP_201_CREATED,
    summary="Vorausrechnen, was geplante Einsätze auslösen",
)
async def simulation_starten(
    daten: SimulationStarten, sitzung: DbSitzung, sicht: HierSicht
) -> AuftragAusgabe:
    konto = _konto(sicht)
    kader = await speicher.kader(sitzung, konto)
    spieler = dienst.spielerliste({i: k.daten for i, k in kader.items()})
    gefunden = next((s for s in spieler if s["pass_nr"] == daten.pass_nr), None)
    if gefunden is None:
        raise dienst.SpielerUnbekannt("Diesen Spieler gibt es in keiner Spielerliste.")
    # Gezeigt wird immer nur die letzte.
    await speicher.simulationen_loeschen(sitzung, konto)
    auftrag = await speicher.auftrag_anlegen(
        sitzung,
        konto,
        "simulation",
        gefunden["mannschaften"][0],
        None,
        {"pass_nr": daten.pass_nr, "spiele": [str(s) for s in daten.spiele]},
    )
    speicher.arbeit_da()
    return AuftragAusgabe.model_validate(auftrag)


@router.get("/planer/simulation/{auftrag_id}", summary="Was beim Vorausrechnen herauskam")
async def simulation(
    auftrag_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht
) -> SimulationAusgabe:
    gefunden = await speicher.auftrag(sitzung, _konto(sicht), auftrag_id)
    roh = speicher.SIMULATIONEN.get(gefunden.id)
    if roh is None:
        raise dienst.SimulationFehlt("Das Ergebnis ist noch nicht da.")
    return SimulationAusgabe.model_validate(dienst.auswerten_simulation(roh))


@router.delete(
    "/planer/simulation/{auftrag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Simulation verwerfen",
)
async def simulation_loeschen(auftrag_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> None:
    konto = _konto(sicht)
    await speicher.auftrag(sitzung, konto, auftrag_id)
    await speicher.simulationen_loeschen(sitzung, konto, auftrag_id)


# ── Fuer den Pruefdienst (feste Pfade vor /{auftrag_id}) ──────────────────


#: So oft sieht ein wartender Pruefdienst ohne Weckruf in der Datenbank nach.
NACHSEHEN_S = 1.0


@router.get("/auftraege/offen", summary="Der nächste offene Auftrag")
async def auftrag_offen(
    sitzung: DbSitzung,
    sicht: HierSicht,
    warten: Annotated[int, Query(ge=0, le=25, description="Sekunden auf Arbeit warten")] = 0,
) -> AuftragAusgabe | None:
    """Fuer den Pruefdienst ohne `?konto=` der aelteste aller Konten, sonst
    der eigene. Mit `warten` haelt die Anfrage, bis ein Auftrag kommt."""
    if not (sicht.dienst and sicht.konto is None):
        offen = await speicher.offener_auftrag(sitzung, _konto(sicht))
        return AuftragAusgabe.model_validate(offen) if offen else None

    # Der Weckruf (`arbeit_da`) kommt, bevor der Auftrag committet ist. Wer
    # ihn zu frueh abholt, sieht nichts - deshalb wird zusaetzlich jede
    # Sekunde nachgesehen, statt bis zum Ende der Wartezeit zu schlafen.
    zustand = speicher.PRUEFDIENST
    zustand.wartet += 1
    offen = None
    try:
        ende = time.monotonic() + warten
        naechste = 0.0
        while True:
            jetzt = time.monotonic()
            if zustand.vielleicht_arbeit or jetzt >= naechste or jetzt >= ende:
                zustand.vielleicht_arbeit = False
                offen = await speicher.offener_auftrag(sitzung, None)
                naechste = time.monotonic() + NACHSEHEN_S
                if offen is not None or jetzt >= ende:
                    break
            await asyncio.sleep(0.25)
    finally:
        zustand.wartet -= 1
        speicher.pruefdienst_gesehen()
    if offen is not None:
        zustand.vielleicht_arbeit = True
    return AuftragAusgabe.model_validate(offen) if offen else None


@router.post(
    "/zugang/abholen", summary="Zugangsdaten für den Prüfdienst", dependencies=NUR_PRUEFDIENST
)
async def zugang_abholen(sitzung: DbSitzung, sicht: HierSicht) -> ZugangGeheim:
    zugang = await speicher.zugang(sitzung, _konto(sicht))
    if zugang is None:
        raise dienst.ZugangFehlt("Für dieses Konto ist kein DFBnet-Zugang hinterlegt.")
    return ZugangGeheim(
        benutzer=zugang.benutzer,
        passwort=dienst.entschluesseln(zugang.passwort, speicher.schluessel()),
    )


@router.get("/auftraege/{auftrag_id}", summary="Stand eines Auftrags")
async def auftrag(auftrag_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> AuftragAusgabe:
    konto = None if sicht.dienst and sicht.konto is None else _konto(sicht)
    return AuftragAusgabe.model_validate(await speicher.auftrag(sitzung, konto, auftrag_id))


async def _offener_fuer_dienst(sitzung: DbSitzung, auftrag_id: uuid.UUID) -> SpielrechtAuftrag:
    gefunden = await speicher.auftrag(sitzung, None, auftrag_id)
    dienst.darf_abschliessen(gefunden.zustand)
    return gefunden


@router.post(
    "/auftraege/{auftrag_id}/fortschritt",
    summary="Fortschritt melden",
    dependencies=NUR_PRUEFDIENST,
)
async def auftrag_fortschritt(
    auftrag_id: uuid.UUID, daten: Fortschritt, sitzung: DbSitzung
) -> AuftragAusgabe:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    gefunden.zustand = "laeuft"
    gefunden.schritt = daten.schritt or gefunden.schritt
    gefunden.fortschritt = max(gefunden.fortschritt, daten.fortschritt)
    await speicher.speichern(sitzung, gefunden)
    return AuftragAusgabe.model_validate(gefunden)


@router.post(
    "/auftraege/{auftrag_id}/abschluss",
    summary="Auftrag abschließen",
    dependencies=NUR_PRUEFDIENST,
)
async def auftrag_abschluss(
    auftrag_id: uuid.UUID, daten: Abschluss, sitzung: DbSitzung
) -> AuftragAusgabe:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    gefunden.zustand = daten.zustand
    gefunden.meldung = daten.meldung
    if daten.zustand == "fertig":
        gefunden.fortschritt = 100
    await speicher.speichern(sitzung, gefunden)
    return AuftragAusgabe.model_validate(gefunden)


@router.put(
    "/auftraege/{auftrag_id}/spiele",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Spiele einer Mannschaft einspielen",
    dependencies=NUR_PRUEFDIENST,
)
async def spiele_einspielen(
    auftrag_id: uuid.UUID, daten: SpieleEinspielen, sitzung: DbSitzung
) -> None:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    if gefunden.art != "spiele":
        raise dienst.AuftragAbgeschlossen("Dieser Auftrag holt keine Spiele.")
    await speicher.spiele_zusammenfuehren(
        sitzung,
        gefunden.konto,
        gefunden.mannschaft_id,
        [s.model_dump(mode="json") for s in daten.spiele],
    )


@router.put(
    "/auftraege/{auftrag_id}/ergebnis",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ergebnis einer Prüfung einspielen",
    dependencies=NUR_PRUEFDIENST,
)
async def ergebnis_einspielen(
    auftrag_id: uuid.UUID, daten: ErgebnisEinspielen, sitzung: DbSitzung
) -> None:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    if gefunden.art != "pruefung" or gefunden.spiel_id is None:
        raise dienst.AuftragAbgeschlossen("Dieser Auftrag prüft keine Aufstellung.")
    spiel = await speicher.spiel(sitzung, gefunden.konto, gefunden.spiel_id)
    mannschaft = await speicher.mannschaft(sitzung, gefunden.konto, gefunden.mannschaft_id)
    bestaetigt = gefunden.angaben.get("mannschaft", {}).get("hoehere") is not None
    roh = {
        "spieler": [s.model_dump() for s in daten.spieler],
        "befunde": [b.model_dump() for b in daten.befunde],
        "regeln": [r.model_dump() for r in daten.regeln],
        "hoehere": list(daten.hoehere),
        "hoehere_bestaetigt": bestaetigt,
        "entwurf": daten.entwurf,
    }
    spieldaten = daten.spiel.model_dump(mode="json", exclude={"kennung"})
    await speicher.ergebnis_speichern(sitzung, spiel, spieldaten, roh)
    if daten.vorschlag_hoehere:
        await speicher.mannschaft_aendern(
            sitzung,
            mannschaft,
            {"vorschlag": dienst.hoehere_bereinigen(daten.vorschlag_hoehere, mannschaft.name)},
        )


@router.put(
    "/auftraege/{auftrag_id}/gegner",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ergebnis einer Gegenprüfung einspielen",
    dependencies=NUR_PRUEFDIENST,
)
async def gegner_einspielen(
    auftrag_id: uuid.UUID, daten: GegnerEinspielen, sitzung: DbSitzung
) -> None:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    if gefunden.art != "gegner" or gefunden.spiel_id is None:
        raise dienst.AuftragAbgeschlossen("Dieser Auftrag prüft keinen Gegner.")
    spiel = await speicher.spiel(sitzung, gefunden.konto, gefunden.spiel_id)
    roh = daten.model_dump()
    for befund in roh["befunde"]:
        del befund["pass_nr"]
    await speicher.gegner_speichern(sitzung, spiel, roh)


@router.put(
    "/auftraege/{auftrag_id}/kader",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Spielerliste einer Mannschaft einspielen",
    dependencies=NUR_PRUEFDIENST,
)
async def kader_einspielen(
    auftrag_id: uuid.UUID, daten: KaderEinspielen, sitzung: DbSitzung
) -> None:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    if gefunden.art != "kader":
        raise dienst.AuftragAbgeschlossen("Dieser Auftrag holt keine Spielerliste.")
    mannschaft = await speicher.mannschaft(sitzung, gefunden.konto, gefunden.mannschaft_id)
    await speicher.kader_speichern(sitzung, mannschaft, daten.model_dump(mode="json"))


async def _simulation_fuer_dienst(sitzung: DbSitzung, auftrag_id: uuid.UUID) -> SpielrechtAuftrag:
    gefunden = await _offener_fuer_dienst(sitzung, auftrag_id)
    if gefunden.art != "simulation":
        raise dienst.AuftragAbgeschlossen("Dieser Auftrag rechnet nichts voraus.")
    return gefunden


@router.get(
    "/auftraege/{auftrag_id}/simulation",
    summary="Angaben zum Vorausrechnen",
    dependencies=NUR_PRUEFDIENST,
)
async def simulation_angaben(auftrag_id: uuid.UUID, sitzung: DbSitzung) -> SimulationAngaben:
    gefunden = await _simulation_fuer_dienst(sitzung, auftrag_id)
    jetzt = dt.datetime.now()
    pass_nr = str(gefunden.angaben["pass_nr"])
    kader = await speicher.kader(sitzung, gefunden.konto)
    spiele = [_planspiel(s) for s in await speicher.spiele(sitzung, gefunden.konto)]
    return SimulationAngaben(
        heute=jetzt.date(),
        pass_nr=pass_nr,
        gewaehlt=list(gefunden.angaben["spiele"]),
        mannschaften=[
            {
                **dienst.angaben_fuer_pruefung(_mannschaft_als_dict(m), {})["mannschaft"],
                "id": str(m.id),
                "kader": dienst.kader_eines(kader[m.id].daten, pass_nr) if m.id in kader else None,
            }
            for m in await speicher.mannschaften(sitzung, gefunden.konto)
        ],
        spiele=[dict(s) for s in dienst.kommende(spiele, jetzt)],
    )


@router.put(
    "/auftraege/{auftrag_id}/simulation",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ergebnis des Vorausrechnens einspielen",
    dependencies=NUR_PRUEFDIENST,
)
async def simulation_einspielen(
    auftrag_id: uuid.UUID, daten: SimulationEinspielen, sitzung: DbSitzung
) -> None:
    gefunden = await _simulation_fuer_dienst(sitzung, auftrag_id)
    speicher.SIMULATIONEN[gefunden.id] = daten.model_dump(mode="json")
