"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Zwei Arten von Aufrufern:

- **der Schiedsrichter**: sieht nur sein Konto - Zugang, Spiele, Quittung;
- **der Pruefdienst** (Konto aus `SCHIEDSRICHTER_DIENSTKONTO`): holt Auftraege
  ab, liest mit `?konto=` den Zugang dessen, fuer den er arbeitet, und spielt
  die Spiele ein.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import time
import uuid
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response, status
from homepi_core.auth import AktuellerBenutzer, Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.auth.dienst import darf
from homepi_core.deps import DbSitzung

from . import dienst, pdf, speicher, strecke
from .modelle import SchiriAuftrag, SchiriSpiel
from .schemas import (
    AbrechnungAusgabe,
    Abschluss,
    AuftragAusgabe,
    Fortschritt,
    Oepnv,
    PostenAusgabe,
    QuittungEingabe,
    SaetzeEingabe,
    Spesenvorgabe,
    SpielAusgabe,
    SpielDaten,
    SpieleEinspielen,
    StreckeAusgabe,
    Ueberblick,
    Vorgaben,
    ZugangGeheim,
    ZugangSetzen,
)

router = APIRouter()


# ── Wer fragt ─────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Sicht:
    ich: uuid.UUID
    dienst: bool
    #: Wessen Daten. Fuer den Pruefdienst `?konto=`, sonst das eigene.
    konto: uuid.UUID | None


async def _sicht(
    benutzer: AktuellerBenutzer,
    konto: Annotated[
        uuid.UUID | None, Query(description="Für welches Konto. Nur für den Prüfdienst.")
    ] = None,
) -> Sicht:
    verwalter = darf(auth_speicher.rechte_von(benutzer), "schiedsrichter", Rolle.VERWALTER)
    ist_dienst = dienst.ist_dienstkonto(
        benutzer.name, verwalter=verwalter, dienstkonto=speicher.dienstkonto()
    )
    if ist_dienst:
        speicher.pruefdienst_gesehen()
        return Sicht(ich=benutzer.id, dienst=True, konto=konto)
    return Sicht(ich=benutzer.id, dienst=False, konto=benutzer.id)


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


def _spiel(s: SchiriSpiel) -> SpielAusgabe:
    return SpielAusgabe.model_validate({**s.daten, "id": s.id})


async def _ueberblick(sitzung: DbSitzung, konto: uuid.UUID) -> Ueberblick:
    zugang = await speicher.zugang(sitzung, konto)
    spiele = [_spiel(s) for s in await speicher.spiele(sitzung, konto)]
    heute = dt.date.today()
    reihenfolge = dienst.sortiert([s.model_dump(mode="json") for s in spiele], heute)
    nach_id = {str(s.id): s for s in spiele}
    auftrag = await speicher.offener_auftrag(sitzung, konto) or await speicher.letzter_auftrag(
        sitzung, konto
    )
    return Ueberblick(
        zugang=zugang.benutzer if zugang else None,
        spiele_geholt=zugang.spiele_geholt if zugang else None,
        spiele=[nach_id[str(s["id"])] for s in reihenfolge],
        auftrag=AuftragAusgabe.model_validate(auftrag) if auftrag else None,
        pruefdienst=_pruefdienst(),  # type: ignore[arg-type]
    )


async def _anfordern(sitzung: DbSitzung, konto: uuid.UUID) -> SchiriAuftrag:
    """Einer je Konto: laeuft schon einer, ist das die Antwort."""
    offen = await speicher.offener_auftrag(sitzung, konto)
    if offen is not None:
        return offen
    auftrag = await speicher.auftrag_anlegen(sitzung, konto, "spiele")
    speicher.arbeit_da()
    return auftrag


# ── Fuer den Schiedsrichter ───────────────────────────────────────────────


@router.get("/", summary="Zugang, Spiele und laufender Abruf")
async def ueberblick(sitzung: DbSitzung, sicht: HierSicht) -> Ueberblick:
    return await _ueberblick(sitzung, _konto(sicht))


@router.put("/zugang", summary="DFBnet-Zugang hinterlegen und Spiele holen")
async def zugang_setzen(daten: ZugangSetzen, sitzung: DbSitzung, sicht: HierSicht) -> Ueberblick:
    """Das Passwort geht nur verschluesselt in die Datenbank. Danach werden
    sofort die Spiele geholt - das ist zugleich die Probe, ob der Zugang
    stimmt."""
    konto = _konto(sicht)
    geheim = dienst.verschluesseln(daten.passwort, speicher.schluessel())
    await speicher.zugang_setzen(sitzung, konto, daten.benutzer, geheim)
    await _anfordern(sitzung, konto)
    return await _ueberblick(sitzung, konto)


@router.delete(
    "/zugang", status_code=status.HTTP_204_NO_CONTENT, summary="Zugang und Spiele löschen"
)
async def zugang_loeschen(sitzung: DbSitzung, sicht: HierSicht) -> None:
    await speicher.zugang_loeschen(sitzung, _konto(sicht))


@router.post("/auftraege", status_code=status.HTTP_201_CREATED, summary="Spiele aus DFBnet holen")
async def auftrag_anfordern(sitzung: DbSitzung, sicht: HierSicht) -> AuftragAusgabe:
    konto = _konto(sicht)
    if await speicher.zugang(sitzung, konto) is None:
        raise dienst.ZugangFehlt("Zuerst den DFBnet-Zugang hinterlegen.")
    return AuftragAusgabe.model_validate(await _anfordern(sitzung, konto))


# ── Fuer den Pruefdienst (feste Pfade vor /{auftrag_id}) ──────────────────


#: Wie oft eine wartende Anfrage selbst nachsieht, falls der Weckruf verpasst wurde.
NACHSEHEN_S = 1.0


@router.get("/auftraege/offen", summary="Der nächste offene Auftrag")
async def auftrag_offen(
    sitzung: DbSitzung,
    sicht: HierSicht,
    warten: Annotated[int, Query(ge=0, le=25, description="Sekunden auf Arbeit warten")] = 0,
) -> AuftragAusgabe | None:
    """Fuer den Pruefdienst ohne `?konto=` der aelteste aller Konten.

    Mit `warten` haelt die Anfrage, bis ein Auftrag kommt. So beginnt der
    Abruf eine Viertelsekunde nach dem Klick, und nicht erst, wenn der Dienst
    das naechste Mal nachsieht.
    """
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


@router.put("/spiele", summary="Spiele aus DFBnet einspielen", dependencies=NUR_PRUEFDIENST)
async def spiele_einspielen(daten: SpieleEinspielen, sitzung: DbSitzung, sicht: HierSicht) -> int:
    konto = _konto(sicht)
    auftrag = await speicher.auftrag(sitzung, konto, daten.auftrag_id)
    dienst.darf_abschliessen(auftrag.zustand)
    await speicher.spiele_ersetzen(
        sitzung, konto, [s.model_dump(mode="json") for s in daten.spiele]
    )
    return len(daten.spiele)


@router.get("/auftraege/{auftrag_id}", summary="Stand eines Abrufs")
async def auftrag(auftrag_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> AuftragAusgabe:
    konto = None if sicht.dienst and sicht.konto is None else _konto(sicht)
    return AuftragAusgabe.model_validate(await speicher.auftrag(sitzung, konto, auftrag_id))


@router.post(
    "/auftraege/{auftrag_id}/fortschritt",
    summary="Fortschritt melden",
    dependencies=NUR_PRUEFDIENST,
)
async def auftrag_fortschritt(
    auftrag_id: uuid.UUID, daten: Fortschritt, sitzung: DbSitzung
) -> AuftragAusgabe:
    auftrag = await speicher.auftrag(sitzung, None, auftrag_id)
    dienst.darf_abschliessen(auftrag.zustand)
    auftrag.zustand = "laeuft"
    auftrag.schritt = daten.schritt or auftrag.schritt
    auftrag.fortschritt = max(auftrag.fortschritt, daten.fortschritt)
    await speicher.speichern(sitzung, auftrag)
    return AuftragAusgabe.model_validate(auftrag)


@router.post(
    "/auftraege/{auftrag_id}/abschluss",
    summary="Auftrag abschließen",
    dependencies=NUR_PRUEFDIENST,
)
async def auftrag_abschluss(
    auftrag_id: uuid.UUID, daten: Abschluss, sitzung: DbSitzung
) -> AuftragAusgabe:
    auftrag = await speicher.auftrag(sitzung, None, auftrag_id)
    dienst.darf_abschliessen(auftrag.zustand)
    auftrag.zustand = daten.zustand
    auftrag.meldung = daten.meldung
    if daten.zustand == "fertig":
        auftrag.fortschritt = 100
    await speicher.speichern(sitzung, auftrag)
    return AuftragAusgabe.model_validate(auftrag)


# ── Quittung ──────────────────────────────────────────────────────────────


@router.get("/spiele/{spiel_id}/vorgaben", summary="Spesen und Abrechnungsart zum Spiel")
async def vorgaben(spiel_id: uuid.UUID, sitzung: DbSitzung, sicht: HierSicht) -> Vorgaben:
    daten = SpielDaten.model_validate(
        (await speicher.spiel(sitzung, _konto(sicht), spiel_id)).daten
    )
    klasse = f"{daten.mannschaftsart} {daten.spielklasse}".strip()
    satz = dienst.spesen_fuer(klasse)
    return Vorgaben(
        km_abrechnung=dienst.km_abrechnung(klasse),
        spesen=Spesenvorgabe(klasse=satz.klasse, sr=satz.sr, sra=satz.sra) if satz else None,
        saetze=SaetzeEingabe(),
        ort_und_datum=dienst.ort_und_datum(
            next((p.ort for p in daten.gespann if p.rolle == "SR"), ""), daten.datum
        ),
    )


@router.get("/spiele/{spiel_id}/strecken", summary="Kilometer und ÖPNV je Person")
async def strecken(
    spiel_id: uuid.UUID,
    sitzung: DbSitzung,
    sicht: HierSicht,
    neu: Annotated[bool, Query(description="Nicht aus dem Gedächtnis, neu rechnen")] = False,
) -> list[StreckeAusgabe]:
    """Gerechnet wird je Strecke nur einmal; danach kommt sie aus der
    Datenbank. Die Tarifstufe wird trotzdem jedes Mal neu bestimmt - ein
    neuer Fahrpreis gilt damit auch fuer alte Strecken."""
    konto = _konto(sicht)
    daten = SpielDaten.model_validate((await speicher.spiel(sitzung, konto, spiel_id)).daten)
    ort = daten.spielstaette
    ziel = dienst.adresse(ort.strasse, ort.plz, ort.ort)
    tag = dienst.fahrplan_tag(daten.datum, dt.date.today())
    ankunft = dienst.ankunft_spaetestens(tag.isoformat(), daten.uhrzeit)

    personen = [(p.rolle, dienst.adresse(p.strasse, p.plz, p.ort)) for p in daten.gespann]
    bekannt: dict[str, strecke.Ergebnis] = {}
    for _, start in personen:
        gemerkt = None if neu else await speicher.strecke(sitzung, konto, start, ziel)
        if gemerkt is not None and strecke.gemerkt_gueltig(gemerkt):
            bekannt[start] = strecke.Ergebnis.aus_dict(gemerkt)
    fehlend = sorted({s for _, s in personen if s and ziel and s not in bekannt})
    if fehlend:
        neue = await strecke.rechnen_alle(fehlend, ziel, ankunft)
        for start, ergebnis in zip(fehlend, neue, strict=True):
            bekannt[start] = ergebnis
            if not ergebnis.hinweis:
                await speicher.strecke_merken(sitzung, konto, start, ziel, ergebnis.als_dict())

    ausgabe = []
    for rolle, start in personen:
        ergebnis = bekannt.get(start) or strecke.Ergebnis(
            None, None, "Adresse fehlt - Strecke bitte von Hand eintragen"
        )
        o = ergebnis.oepnv
        ausgabe.append(
            StreckeAusgabe(
                rolle=rolle,
                start=start,
                ziel=ziel,
                km=ergebnis.km,
                oepnv=Oepnv(
                    betrag=o.betrag,
                    text=o.text,
                    stufe=o.stufe.name,
                    zonen=o.zonen,
                    minuten=o.minuten,
                    grund=o.grund,
                )
                if o
                else None,
                hinweis=ergebnis.hinweis,
                google_kfz=dienst.google_maps_url(start, ziel),
                google_oepnv=dienst.google_maps_url(start, ziel, oepnv=True),
            )
        )
    return ausgabe


def _abrechnen(eingabe: QuittungEingabe) -> dienst.Abrechnung:
    return dienst.abrechnen(
        [
            dienst.Fahrt(
                rolle=p.rolle,
                verkehrsmittel=p.verkehrsmittel,
                oepnv_betrag=p.oepnv_betrag,
                oepnv_text=p.oepnv_text,
                km_selbst=p.km_selbst,
                mitfahrt_bei=p.mitfahrt_bei,
                km_mit=p.km_mit,
                fahrtkosten_von_hand=p.fahrtkosten_von_hand,
                spesen=p.spesen,
            )
            for p in eingabe.personen
        ],
        dienst.Saetze(fahrer_km=eingabe.saetze.fahrer_km, mitfahrer_km=eingabe.saetze.mitfahrer_km),
    )


@router.post("/quittung/berechnen", summary="Quittung rechnen")
async def berechnen(eingabe: QuittungEingabe, sicht: HierSicht) -> AbrechnungAusgabe:
    del sicht
    abrechnung = _abrechnen(eingabe)
    return AbrechnungAusgabe(
        personen=[
            PostenAusgabe(
                rolle=p.rolle,  # type: ignore[arg-type]
                fahrtkosten=p.fahrtkosten,
                berechnet=p.berechnet,
                von_hand=p.von_hand,
                mitfahrer_km=p.mitfahrer_km,
                mitfahrer_betrag=p.mitfahrer_betrag,
                spesen=p.spesen,
                gesamt=p.gesamt,
                zeile=list(p.zeile),
            )
            for p in abrechnung.personen
        ],
        gesamt=abrechnung.gesamt,
    )


@router.post(
    "/quittung/pdf",
    summary="Quittung als PDF",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def quittung_pdf(eingabe: QuittungEingabe, sicht: HierSicht) -> Response:
    """Nichts davon wird gespeichert: die Quittung geht als Datei hinaus."""
    del sicht
    abrechnung = _abrechnen(eingabe)
    kopf = eingabe.kopf
    werte = pdf.felder(
        {
            "spielort": kopf.spielort,
            "heim": kopf.heim,
            "gast": kopf.gast,
            "ort_und_datum": kopf.ort_und_datum,
        },
        kopf.datum,
        {
            p.rolle: {"name": p.name, "strasse": p.strasse, "wohnort": p.wohnort}
            for p in eingabe.personen
        },
        abrechnung,
    )
    inhalt = await asyncio.to_thread(pdf.als_pdf, werte)
    name = dienst.dateiname(kopf.datum, kopf.heim, kopf.gast)
    return Response(
        content=inhalt,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"SR-Quittung.pdf\"; filename*=UTF-8''{quote(name)}"
            ),
            "Cache-Control": "no-store",
        },
    )
