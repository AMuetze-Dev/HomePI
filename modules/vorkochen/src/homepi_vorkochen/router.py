"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Lesen braucht ``leser``, alles andere ``nutzer`` - auch Einstellungen: In
einer Familie kocht, wer nutzt.
"""

from __future__ import annotations

import datetime as dt
import uuid

from fastapi import APIRouter, Query, Request, Response, status
from homepi_core.auth import Rolle, erfordert
from homepi_core.deps import DbSitzung, Kontext

from . import (
    ablauf,
    dienst,
    etiketten,
    ipp,
    naehrstoffe,
    off,
    raster,
    speicher,
    umwandeln,
    werkstatt,
)
from .dienst import Unbekannt, Unpassend
from .modelle import AuftragZeile, PlanZeile, RezeptZeile
from .naehrstoffe import Lebensmittel
from .schemas import (
    AblaufAusgabe,
    AuftragAusgabe,
    AuftragEingabe,
    BewertungEingabe,
    DruckAusgabe,
    DruckEingabe,
    DruckerAusgabe,
    DruckerEingabe,
    Einstellungen,
    GewogenEingabe,
    LebensmittelAusgabe,
    LebensmittelEingabe,
    PlanAusgabe,
    PlanStatusEingabe,
    RezeptAusgabe,
    RezeptEingabe,
    SchrittEingabe,
    Stand,
    StatusEingabe,
    TauschEingabe,
    ZutatAendern,
    ZutatAusgabe,
)

ID = "vorkochen"
SCHREIBEN = [erfordert(ID, Rolle.NUTZER)]

router = APIRouter(dependencies=[erfordert(ID, Rolle.LESER)])


def _heute(kontext: Kontext) -> dt.date:
    return dt.datetime.now(kontext.settings.zone).date()


# --- Stand und Einstellungen ------------------------------------------------------------


@router.get("/stand", summary="Alles für die erste Seite")
async def stand(sitzung: DbSitzung, kontext: Kontext) -> Stand:
    ergebnis = await werkstatt.stand(sitzung, _heute(kontext), hindernis=ablauf.hindernis())
    await sitzung.commit()  # ein neuer Wochenplan wurde vielleicht gerade angelegt
    return ergebnis


@router.get("/einstellungen", summary="Personen, Kochtag und Küche")
async def einstellungen(sitzung: DbSitzung) -> Einstellungen:
    return await speicher.einstellungen(sitzung)


@router.put("/einstellungen", summary="Einstellungen speichern", dependencies=SCHREIBEN)
async def speichere_einstellungen(
    werte: Einstellungen, sitzung: DbSitzung, kontext: Kontext
) -> Einstellungen:
    neu = not await speicher.eingerichtet(sitzung)
    await speicher.speichere_einstellungen(sitzung, werte)
    await sitzung.commit()
    if neu:
        # Gleich die ersten Ideen holen, nicht erst in ein paar Minuten.
        await ablauf.REGELMAESSIG.ausfuehren(kontext)
    return werte


# --- Plan ---------------------------------------------------------------------------


async def _plan(sitzung: DbSitzung, plan_id: uuid.UUID) -> tuple[PlanZeile, werkstatt.Bestand]:
    return await speicher.plan(sitzung, plan_id), await werkstatt.lade(sitzung)


def _offen(zeile: PlanZeile) -> None:
    if zeile.status != "entwurf":
        raise Unpassend("Diese Woche ist schon eingekauft. Zum Ändern erst „Einkauf zurücknehmen“.")


@router.post("/plaene/{plan_id}/neu", summary="Andere Zusammenstellung", dependencies=SCHREIBEN)
async def wuerfle(plan_id: uuid.UUID, sitzung: DbSitzung) -> PlanAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    _offen(zeile)
    zeile.zufall += 1
    zeile.ohne = []
    ausgabe = await werkstatt.ausgabe(sitzung, zeile, bestand)
    await sitzung.commit()
    return ausgabe


@router.post("/plaene/{plan_id}/tauschen", summary="Ein Rezept austauschen", dependencies=SCHREIBEN)
async def tausche(plan_id: uuid.UUID, werte: TauschEingabe, sitzung: DbSitzung) -> PlanAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    _offen(zeile)
    zeile.ohne = [*zeile.ohne, str(werte.rezept_id)]
    ausgabe = await werkstatt.ausgabe(sitzung, zeile, bestand)
    await sitzung.commit()
    return ausgabe


@router.post("/plaene/{plan_id}/status", summary="Eingekauft, gekocht", dependencies=SCHREIBEN)
async def plan_status(
    plan_id: uuid.UUID, werte: PlanStatusEingabe, sitzung: DbSitzung
) -> PlanAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    if werte.status == "entwurf":
        zeile.inhalt = None
        zeile.schritt = 0
        zeile.gewogen = {}
    elif zeile.inhalt is None:
        plan = await werkstatt.rechne(sitzung, zeile, bestand)
        if not plan.boxen and not plan.gerichte:
            raise Unpassend("Diese Woche ist noch leer. Erst Rezepte probieren oder anlegen.")
        zeile.inhalt = umwandeln.plan_json(plan)
    zeile.status = werte.status
    ausgabe = await werkstatt.ausgabe(sitzung, zeile, bestand)
    await sitzung.commit()
    return ausgabe


@router.get("/plaene/{plan_id}", summary="Eine Woche - für die Adresse einer Box")
async def plan(plan_id: uuid.UUID, sitzung: DbSitzung) -> PlanAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    return await werkstatt.ausgabe(sitzung, zeile, bestand)


# --- Etiketten ---------------------------------------------------------------------------


def _basis(kontext: Kontext, anfrage: Request, gewuenscht: str | None) -> str:
    """Wohin die QR-Codes zeigen.

    Zuerst die oeffentliche Adresse - die funktioniert auch beim Scannen
    unterwegs. Sonst die, unter der die Oberflaeche gerade laeuft.
    """
    if kontext.settings.oeffentliche_url:
        return kontext.settings.oeffentliche_url
    if gewuenscht and gewuenscht.startswith(("http://", "https://")):
        return gewuenscht
    return str(anfrage.base_url)


def _pdf(liste: list[etiketten.Etikett], name: str) -> Response:
    return Response(
        etiketten.pdf(liste),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{name}.pdf"'},
    )


async def _drucke(sitzung: DbSitzung, liste: list[etiketten.Etikett], name: str) -> DruckAusgabe:
    drucker = (await speicher.einstellungen(sitzung)).drucker
    if not drucker:
        raise Unpassend("Kein Drucker eingetragen. Die Adresse steht in den Einstellungen.")
    faehig = await ipp.pruefe(drucker)
    if faehig.format is None:
        raise Unpassend(
            f"{faehig.modell} nimmt weder PDF noch PWG-Raster an. "
            "Das PDF lässt sich laden und vom Telefon oder Rechner drucken."
        )
    dokument = etiketten.pdf(liste) if faehig.format == ipp.PDF else raster.pwg(liste)
    await ipp.drucke(drucker, dokument, faehig.format, name)
    return DruckAusgabe(etiketten=len(liste), blaetter=-(-len(liste) // etiketten.JE_BLATT))


async def _wochen_etiketten(
    sitzung: DbSitzung, plan_id: uuid.UUID, basis: str
) -> tuple[list[etiketten.Etikett], str]:
    zeile, bestand = await _plan(sitzung, plan_id)
    ausgabe = await werkstatt.ausgabe(sitzung, zeile, bestand)
    liste = etiketten.fuer_plan(ausgabe, basis)
    if not liste:
        raise Unpassend("Diese Woche hat keine Boxen.")
    return liste, f"Vorkochen {zeile.kochtag:%d.%m.}"


@router.get(
    "/plaene/{plan_id}/etiketten.pdf", summary="Etiketten der Woche", response_class=Response
)
async def wochen_pdf(
    plan_id: uuid.UUID,
    sitzung: DbSitzung,
    kontext: Kontext,
    anfrage: Request,
    basis: str | None = Query(default=None, max_length=200),
) -> Response:
    liste, name = await _wochen_etiketten(sitzung, plan_id, _basis(kontext, anfrage, basis))
    return _pdf(liste, name)


@router.post(
    "/plaene/{plan_id}/drucken", summary="Etiketten der Woche drucken", dependencies=SCHREIBEN
)
async def wochen_druck(
    plan_id: uuid.UUID, werte: DruckEingabe, sitzung: DbSitzung, kontext: Kontext, anfrage: Request
) -> DruckAusgabe:
    liste, name = await _wochen_etiketten(sitzung, plan_id, _basis(kontext, anfrage, werte.basis))
    return await _drucke(sitzung, liste, name)


async def _rezept_etiketten(
    sitzung: DbSitzung, rezept_id: uuid.UUID, basis: str, anzahl: int
) -> list[etiketten.Etikett]:
    return etiketten.fuer_rezept(await _rezept_lesen(sitzung, rezept_id), basis, anzahl)


@router.get(
    "/rezepte/{rezept_id}/etiketten.pdf", summary="Etiketten eines Rezepts", response_class=Response
)
async def rezept_pdf(
    rezept_id: uuid.UUID,
    sitzung: DbSitzung,
    kontext: Kontext,
    anfrage: Request,
    anzahl: int = Query(default=1, ge=1, le=96),
    basis: str | None = Query(default=None, max_length=200),
) -> Response:
    liste = await _rezept_etiketten(sitzung, rezept_id, _basis(kontext, anfrage, basis), anzahl)
    return _pdf(liste, liste[0].titel)


@router.post(
    "/rezepte/{rezept_id}/drucken",
    summary="Etiketten eines Rezepts drucken",
    dependencies=SCHREIBEN,
)
async def rezept_druck(
    rezept_id: uuid.UUID,
    werte: DruckEingabe,
    sitzung: DbSitzung,
    kontext: Kontext,
    anfrage: Request,
) -> DruckAusgabe:
    liste = await _rezept_etiketten(
        sitzung, rezept_id, _basis(kontext, anfrage, werte.basis), werte.anzahl
    )
    return await _drucke(sitzung, liste, f"Vorkochen {liste[0].titel}")


@router.post("/drucker/pruefen", summary="Drucker ansprechen", dependencies=SCHREIBEN)
async def pruefe_drucker(werte: DruckerEingabe) -> DruckerAusgabe:
    try:
        ipp.adresse(werte.adresse)
    except ValueError as fehler:
        raise Unpassend(str(fehler)) from fehler
    drucker = await ipp.pruefe(werte.adresse)
    return DruckerAusgabe(modell=drucker.modell, format=drucker.format)


@router.get("/plaene/{plan_id}/ablauf", summary="Die Kochanzeige")
async def kochablauf(plan_id: uuid.UUID, sitzung: DbSitzung) -> AblaufAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    plan = await werkstatt.rechne(sitzung, zeile, bestand)
    return umwandeln.ablauf_ausgabe(
        zeile, plan, bestand.rezepte, bestand.zutaten, bestand.einstellungen
    )


@router.put("/plaene/{plan_id}/schritt", summary="Wo die Kochanzeige steht", dependencies=SCHREIBEN)
async def merke_schritt(plan_id: uuid.UUID, werte: SchrittEingabe, sitzung: DbSitzung) -> Response:
    zeile = await speicher.plan(sitzung, plan_id)
    zeile.schritt = werte.schritt
    await sitzung.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/plaene/{plan_id}/gewogen", summary="Gekochte Menge gewogen", dependencies=SCHREIBEN)
async def gewogen(plan_id: uuid.UUID, werte: GewogenEingabe, sitzung: DbSitzung) -> AblaufAusgabe:
    zeile, bestand = await _plan(sitzung, plan_id)
    if zeile.inhalt is None:
        raise Unpassend("Gewogen wird erst nach dem Einkauf.")
    rid = str(werte.rezept_id)
    plan = umwandeln.plan_aus_json(zeile.inhalt)
    menge = next((m for m in dienst.mengen(plan, bestand.rezepte) if m.rezept == rid), None)
    if menge is None:
        raise Unbekannt("Dieses Rezept wird diese Woche nicht gekocht.")
    gewogen_ = dict(zeile.gewogen)
    if werte.gramm is None:
        gewogen_.pop(rid, None)
    else:
        gewogen_[rid] = werte.gramm
        # Daraus lernen: Beim naechsten Mal stimmen die Mengen besser.
        r = await speicher.rezept(sitzung, werte.rezept_id)
        gemessen = dienst.ertrag(
            bestand.rezepte[rid], roh_g=sum(menge.roh.values()), gewogen_g=werte.gramm
        )
        if 0.2 <= gemessen <= 4:
            r.ertrag_faktor = dienst.gelernter_ertrag(r.ertrag_faktor, gemessen)
    zeile.gewogen = gewogen_
    await sitzung.flush()
    ergebnis = umwandeln.ablauf_ausgabe(
        zeile, plan, bestand.rezepte, bestand.zutaten, bestand.einstellungen
    )
    await sitzung.commit()
    return ergebnis


# --- Rezepte -------------------------------------------------------------------------


@router.get("/rezepte", summary="Alle Rezepte")
async def rezepte(sitzung: DbSitzung) -> list[RezeptAusgabe]:
    bestand = await werkstatt.lade(sitzung)
    return [umwandeln.rezept_ausgabe(r, bestand.zutaten) for r in bestand.rezept_zeilen]


async def _rezept_lesen(sitzung: DbSitzung, rezept_id: uuid.UUID) -> RezeptAusgabe:
    bestand = await werkstatt.lade(sitzung)
    zeile = next((r for r in bestand.rezept_zeilen if r.id == rezept_id), None)
    if zeile is None:
        raise Unbekannt("Dieses Rezept gibt es nicht mehr.")
    return umwandeln.rezept_ausgabe(zeile, bestand.zutaten)


@router.get("/rezepte/{rezept_id}", summary="Ein Rezept")
async def rezept(rezept_id: uuid.UUID, sitzung: DbSitzung) -> RezeptAusgabe:
    return await _rezept_lesen(sitzung, rezept_id)


async def _rezept_ausgabe(sitzung: DbSitzung, zeile: RezeptZeile) -> RezeptAusgabe:
    await sitzung.flush()
    bestand = await werkstatt.lade(sitzung)
    return umwandeln.rezept_ausgabe(zeile, bestand.zutaten)


async def _uebernimm_eingabe(sitzung: DbSitzung, zeile: RezeptZeile, werte: RezeptEingabe) -> None:
    eigene = {z.code: umwandeln.eigenes(z) for z in await speicher.eigene_lebensmittel(sitzung)}
    zeile.name = werte.name
    zeile.art = werte.art
    zeile.kueche = werte.kueche
    zeile.beschreibung = werte.beschreibung
    zeile.portionen = werte.portionen
    zeile.ertrag_faktor = werte.ertrag_faktor
    zeile.zutaten = await werkstatt.zutaten_json(
        sitzung, [(z.name, z.gramm, "") for z in werte.zutaten], werkstatt.kandidaten(eigene)
    )
    zeile.schritte = [s.model_dump() for s in werte.schritte]


@router.post(
    "/rezepte",
    summary="Eigenes Rezept anlegen",
    status_code=status.HTTP_201_CREATED,
    dependencies=SCHREIBEN,
)
async def lege_rezept_an(werte: RezeptEingabe, sitzung: DbSitzung) -> RezeptAusgabe:
    # Ein eigenes Rezept kennt man - es darf gleich in die Woche.
    zeile = RezeptZeile(status="bewaehrt", herkunft="hand", bewertungen=[])
    await _uebernimm_eingabe(sitzung, zeile, werte)
    sitzung.add(zeile)
    ausgabe = await _rezept_ausgabe(sitzung, zeile)
    await sitzung.commit()
    return ausgabe


@router.put("/rezepte/{rezept_id}", summary="Rezept ändern", dependencies=SCHREIBEN)
async def aendere_rezept(
    rezept_id: uuid.UUID, werte: RezeptEingabe, sitzung: DbSitzung
) -> RezeptAusgabe:
    zeile = await speicher.rezept(sitzung, rezept_id)
    await _uebernimm_eingabe(sitzung, zeile, werte)
    ausgabe = await _rezept_ausgabe(sitzung, zeile)
    await sitzung.commit()
    return ausgabe


@router.delete("/rezepte/{rezept_id}", summary="Rezept löschen", dependencies=SCHREIBEN)
async def loesche_rezept(rezept_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    await sitzung.delete(await speicher.rezept(sitzung, rezept_id))
    await sitzung.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/rezepte/{rezept_id}/status",
    summary="Probieren, kenne ich, weg",
    dependencies=SCHREIBEN,
)
async def rezept_status(
    rezept_id: uuid.UUID, werte: StatusEingabe, sitzung: DbSitzung
) -> RezeptAusgabe:
    zeile = await speicher.rezept(sitzung, rezept_id)
    zeile.status = werte.status
    ausgabe = await _rezept_ausgabe(sitzung, zeile)
    await sitzung.commit()
    return ausgabe


@router.post(
    "/rezepte/{rezept_id}/bewertung", summary="Daumen hoch oder runter", dependencies=SCHREIBEN
)
async def bewerte(
    rezept_id: uuid.UUID, werte: BewertungEingabe, sitzung: DbSitzung, kontext: Kontext
) -> RezeptAusgabe:
    zeile = await speicher.rezept(sitzung, rezept_id)
    plan = str(werte.plan_id) if werte.plan_id is not None else None
    if plan is not None and any(b.get("plan") == plan for b in zeile.bewertungen):
        raise Unpassend("Für diese Woche ist es schon bewertet.")
    schlechte = sum(1 for b in zeile.bewertungen if not b.get("gut"))
    zeile.status = dienst.nach_bewertung(zeile.status, werte.gut, schlechte_bisher=schlechte)  # type: ignore[arg-type]
    zeile.bewertungen = [
        *zeile.bewertungen,
        {"gut": werte.gut, "plan": plan, "am": _heute(kontext).isoformat()},
    ]
    ausgabe = await _rezept_ausgabe(sitzung, zeile)
    await sitzung.commit()
    return ausgabe


# --- Ideen ---------------------------------------------------------------------------


@router.get("/auftraege", summary="Bestellte Ideen")
async def auftraege(sitzung: DbSitzung) -> list[AuftragAusgabe]:
    return [AuftragAusgabe.model_validate(a) for a in await speicher.auftraege(sitzung)]


@router.post(
    "/auftraege",
    summary="Neue Ideen bestellen",
    status_code=status.HTTP_201_CREATED,
    dependencies=SCHREIBEN,
)
async def bestelle(werte: AuftragEingabe, sitzung: DbSitzung, kontext: Kontext) -> AuftragAusgabe:
    zeile = AuftragZeile(
        wuensche=[w.model_dump() for w in werte.wuensche],
        freitext=werte.freitext.strip(),
        zustand="wartet",
        selbst=False,
        ergebnis=0,
    )
    sitzung.add(zeile)
    await sitzung.flush()
    await sitzung.refresh(zeile)
    ausgabe = AuftragAusgabe.model_validate(zeile)
    await sitzung.commit()
    ablauf.wecke(kontext)
    return ausgabe


@router.post("/auftraege/{auftrag_id}/nochmal", summary="Erneut versuchen", dependencies=SCHREIBEN)
async def nochmal(auftrag_id: uuid.UUID, sitzung: DbSitzung, kontext: Kontext) -> AuftragAusgabe:
    zeile = await speicher.auftrag(sitzung, auftrag_id)
    if zeile is None:
        raise Unbekannt("Diesen Auftrag gibt es nicht mehr.")
    zeile.zustand = "wartet"
    zeile.fehler = None
    ausgabe = AuftragAusgabe.model_validate(zeile)
    await sitzung.commit()
    ablauf.wecke(kontext)
    return ausgabe


# --- Zutaten und Lebensmittel ---------------------------------------------------------


async def _zutaten_ausgabe(sitzung: DbSitzung) -> list[ZutatAusgabe]:
    bestand = await werkstatt.lade(sitzung)
    zaehler: dict[str, int] = {}
    for r in bestand.rezept_zeilen:
        for z in {str(x["zutat"]) for x in r.zutaten}:
            zaehler[z] = zaehler.get(z, 0) + 1
    return [
        umwandeln.zutat_ausgabe(z, bestand.eigene, zaehler.get(str(z.id), 0))
        for z in bestand.zutat_zeilen
    ]


@router.get("/zutaten", summary="Zutaten mit Preis und Nährwerten")
async def zutaten(sitzung: DbSitzung) -> list[ZutatAusgabe]:
    return await _zutaten_ausgabe(sitzung)


@router.patch("/zutaten/{zutat_id}", summary="Preis, Packung, Nährwerte", dependencies=SCHREIBEN)
async def aendere_zutat(
    zutat_id: uuid.UUID, werte: ZutatAendern, sitzung: DbSitzung
) -> ZutatAusgabe:
    zeile = await speicher.zutat(sitzung, zutat_id)
    felder = werte.model_dump(exclude_unset=True)
    if "lebensmittel" in felder:
        code = felder.pop("lebensmittel")
        if code is not None:
            eigene = {
                z.code: umwandeln.eigenes(z) for z in await speicher.eigene_lebensmittel(sitzung)
            }
            if umwandeln.lebensmittel(code, eigene) is None:
                raise Unbekannt("Dieses Lebensmittel gibt es nicht.")
        zeile.lebensmittel = code
        zeile.geprueft = code is not None
    if "name" in felder:
        zeile.name = felder.pop("name")
    for feld, wert in felder.items():
        setattr(zeile, feld, wert)
    await sitzung.flush()
    ausgabe = next(z for z in await _zutaten_ausgabe(sitzung) if z.id == zutat_id)
    await sitzung.commit()
    return ausgabe


@router.get("/lebensmittel", summary="Nährwerte suchen")
async def suche_lebensmittel(
    sitzung: DbSitzung, q: str = Query(min_length=2, max_length=80)
) -> list[LebensmittelAusgabe]:
    eigene = {z.code: umwandeln.eigenes(z) for z in await speicher.eigene_lebensmittel(sitzung)}
    codes = naehrstoffe.treffer(q, werkstatt.kandidaten(eigene))
    gefunden = [umwandeln.lebensmittel(c, eigene) for c in codes]
    return [umwandeln.lebensmittel_ausgabe(lm) for lm in gefunden if lm is not None]


@router.post(
    "/lebensmittel/ean/{ean}",
    summary="Produkt über den Strichcode holen",
    dependencies=SCHREIBEN,
)
async def hole_produkt(ean: str, sitzung: DbSitzung) -> LebensmittelAusgabe:
    if not naehrstoffe.ist_ean(ean):
        raise Unpassend("Ein Strichcode hat 12 oder 13 Ziffern.")
    lm = await off.produkt(ean)
    if lm is None or lm.naehrwerte is None:
        raise Unbekannt(
            "Open Food Facts kennt dieses Produkt nicht oder ohne Nährwerte. "
            "Tippt sie von der Packung ab."
        )
    await speicher.speichere_lebensmittel(sitzung, lm)
    await sitzung.commit()
    return umwandeln.lebensmittel_ausgabe(lm)


@router.post(
    "/lebensmittel",
    summary="Nährwerte von der Packung",
    status_code=status.HTTP_201_CREATED,
    dependencies=SCHREIBEN,
)
async def lege_lebensmittel_an(
    werte: LebensmittelEingabe, sitzung: DbSitzung
) -> LebensmittelAusgabe:
    lm = Lebensmittel(
        f"hand:{uuid.uuid4().hex[:12]}",
        werte.name,
        dienst.Naehrwerte(werte.kcal, werte.eiweiss, werte.fett, werte.kh),
    )
    await speicher.speichere_lebensmittel(sitzung, lm)
    await sitzung.commit()
    return umwandeln.lebensmittel_ausgabe(lm)
