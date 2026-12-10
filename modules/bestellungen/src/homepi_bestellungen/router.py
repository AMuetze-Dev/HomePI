"""HTTP-Schicht. Uebersetzt zwischen Anfrage und Fachlichkeit, sonst nichts.

Wer das Recht hat, arbeitet auf demselben Bestand: eine Liste fuer alle,
nicht eine je Konto. Nur die Einfuehrung merkt sich jedes Konto fuer sich.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Query, Request, Response, status
from homepi_core.auth import AktuellerBenutzer
from homepi_core.deps import DbSitzung
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst, einlesen, speicher
from .dienst import Plan, Ware
from .modelle import Bestellung, BestellVerkaeufer
from .schemas import (
    BestellungAusgabe,
    BestellungKurz,
    ImportBlatt,
    ImportVorschau,
    Mengenstand,
    MengeSetzen,
    PostenAusgabe,
    ProduktAusgabe,
    ProduktEingabe,
    Ueberblick,
    VerkaeuferAendern,
    VerkaeuferAnlegen,
    VerkaeuferAusgabe,
    WareAusgabe,
    Zugangsdaten,
)
from .zettel import Posten, Zettel, pdf_aus

router = APIRouter()

OHNE_INHALT = status.HTTP_204_NO_CONTENT


# ── Hilfen ────────────────────────────────────────────────────────────────


def _angaben(v: BestellVerkaeufer) -> tuple[dict[str, str], str]:
    """Kundennummer und Co. - und warum sie fehlen. Bestellen muss auch gehen,
    wenn der Schluessel fehlt; nur die Nummer steht dann nicht da."""
    if v.geheim is None:
        return {}, ""
    try:
        return dienst.entschluesseln(v.geheim, speicher.schluessel()), ""
    except (dienst.SchluesselFehlt, dienst.SchluesselPasstNicht) as fehler:
        return {}, str(fehler.detail)


def _geheim(angaben: dict[str, str]) -> str | None:
    gefuellt = {k: w for k, w in angaben.items() if w}
    return dienst.verschluesseln(gefuellt, speicher.schluessel()) if gefuellt else None


def _verkaeufer(v: BestellVerkaeufer, angaben: dict[str, str]) -> VerkaeuferAusgabe:
    return VerkaeuferAusgabe(
        id=v.id,
        name=v.name,
        kundennummer=angaben.get("kundennummer", ""),
        telefon=angaben.get("telefon", ""),
        produkte=[ProduktAusgabe.model_validate(p) for p in v.produkte if p.entfernt_am is None],
    )


async def _bestellung(sitzung: AsyncSession, b: Bestellung) -> BestellungAusgabe:
    v = await speicher.verkaeufer(sitzung, b.verkaeufer_id)
    return BestellungAusgabe(
        id=b.id,
        verkaeufer_id=b.verkaeufer_id,
        verkaeufer=b.verkaeufer_name,
        datum=b.datum,
        anzahl=len(b.positionen),
        posten=[PostenAusgabe.model_validate(p) for p in b.positionen],
        offen=b.offen,
        verkaeufer_aktiv=v.entfernt_am is None,
    )


def _stand(v: BestellVerkaeufer, bestellung_id: uuid.UUID | None = None) -> Mengenstand:
    return Mengenstand(mengen={p.id: p.menge for p in v.produkte}, bestellung_id=bestellung_id)


def _pdf(zettel: Zettel) -> Response:
    name = dienst.dateiname(zettel.verkaeufer, zettel.datum)
    # filename* fuer Umlaute (RFC 6266), filename als ASCII-Rueckfall.
    ascii_name = name.encode("ascii", "replace").decode().replace("?", "_")
    return Response(
        content=pdf_aus(zettel),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{ascii_name}"; '
            f"filename*=UTF-8''{quote(name)}",
            # Darin steht die Kundennummer.
            "Cache-Control": "no-store",
        },
    )


# ── Ueberblick ────────────────────────────────────────────────────────────


@router.get("/", summary="Alle Verkäufer mit ihren Produkten")
async def ueberblick(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> Ueberblick:
    ausgaben: list[VerkaeuferAusgabe] = []
    warum = ""
    for v in await speicher.alle_verkaeufer(sitzung):
        angaben, fehler = _angaben(v)
        warum = warum or fehler
        ausgaben.append(_verkaeufer(v, angaben))
    return Ueberblick(
        verkaeufer=ausgaben,
        zugang_fehler=warum,
        eingefuehrt=await speicher.ist_eingefuehrt(sitzung, benutzer.id),
    )


# ── Einfuehrung ───────────────────────────────────────────────────────────


@router.put("/einfuehrung", status_code=OHNE_INHALT, summary="Einführung abgeschlossen")
async def einfuehrung_abschliessen(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> None:
    await speicher.eingefuehrt_merken(sitzung, benutzer.id)


@router.get("/einfuehrung/zettel", summary="Beispiel-PDF für die Einführung")
async def einfuehrung_zettel() -> Response:
    return _pdf(
        Zettel(
            verkaeufer="Beispiel-Verkäufer",
            datum=dt.date.today(),
            kundennummer="12345",
            telefon="",
            posten=(Posten(1, "Kiste", "Äpfel"), Posten(10, "Kilo", "Kartoffeln")),
        )
    )


# ── Excel einlesen ────────────────────────────────────────────────────────


async def _plaene(sitzung: AsyncSession, anfrage: Request) -> list[Plan]:
    daten = bytearray()
    async for stueck in anfrage.stream():
        daten += stueck
        if len(daten) > einlesen.MAX_BYTES:
            break
    # Im Thread: das Gateway hat einen Prozess fuer alle Artefakte.
    blaetter = await asyncio.to_thread(einlesen.blaetter_aus, bytes(daten))
    bestand = [
        dienst.Bestand(
            id=v.id,
            name=v.name,
            kundennummer=_angaben(v)[0].get("kundennummer", ""),
            geloescht=v.entfernt_am is not None,
            waren=tuple(
                dienst.BestandWare(p.id, Ware(p.name, p.packung), p.entfernt_am is not None)
                for p in v.produkte
            ),
        )
        for v in await speicher.alle_verkaeufer(sitzung, auch_entfernte=True)
    ]
    return dienst.abgleich([dienst.deute(b) for b in blaetter], bestand)


def _blatt(p: Plan, hinweise: list[str]) -> ImportBlatt:
    return ImportBlatt(
        blatt=p.blatt,
        verkaeufer=p.verkaeufer,
        neu=p.verkaeufer_id is None,
        kundennummer=bool(p.kundennummer),
        produkte_neu=[WareAusgabe.model_validate(w) for w in p.neu],
        produkte_wieder=len(p.wieder),
        produkte_vorhanden=p.vorhanden,
        hinweise=hinweise,
    )


@router.post("/import/vorschau", summary="Excel-Liste ansehen, ohne etwas zu ändern")
async def import_vorschau(anfrage: Request, sitzung: DbSitzung) -> ImportVorschau:
    plaene = await _plaene(sitzung, anfrage)
    return ImportVorschau(blaetter=[_blatt(p, list(p.hinweise)) for p in plaene])


async def _kundennummer_uebernehmen(
    sitzung: AsyncSession, v: BestellVerkaeufer, nummer: str
) -> list[str]:
    """Setzt die Nummer - oder sagt, warum das nicht ging. Der Rest der Liste
    soll daran nicht scheitern."""
    vorhanden, fehler = _angaben(v)
    if fehler:
        return [f"Kundennummer nicht übernommen. {fehler}"]
    try:
        neu = _geheim({**vorhanden, "kundennummer": nummer})
    except dienst.SchluesselFehlt as e:
        return [f"Kundennummer nicht übernommen. {e.detail}"]
    await speicher.geheim_setzen(sitzung, v, neu)
    return []


@router.post("/import", summary="Excel-Liste übernehmen")
async def import_uebernehmen(
    anfrage: Request,
    sitzung: DbSitzung,
    blatt: Annotated[
        list[str] | None, Query(description="Welche Blätter. Ohne Angabe alle.")
    ] = None,
) -> ImportVorschau:
    ergebnis: list[ImportBlatt] = []
    for p in await _plaene(sitzung, anfrage):
        if blatt and p.blatt not in blatt:
            continue
        hinweise = list(p.hinweise)
        if p.verkaeufer_id is None:
            v = await speicher.verkaeufer_anlegen(sitzung, p.verkaeufer, None)
        else:
            v = await speicher.verkaeufer(sitzung, p.verkaeufer_id)
            await speicher.verkaeufer_zurueckholen(sitzung, v)
        if p.kundennummer:
            hinweise += await _kundennummer_uebernehmen(sitzung, v, p.kundennummer)
        await speicher.produkte_anlegen(sitzung, v.id, p.neu)
        await speicher.produkte_wieder_aufnehmen(sitzung, p.wieder)
        ergebnis.append(_blatt(p, hinweise))
    return ImportVorschau(blaetter=ergebnis)


# ── Verkaeufer ────────────────────────────────────────────────────────────


@router.post("/verkaeufer", status_code=status.HTTP_201_CREATED, summary="Verkäufer anlegen")
async def verkaeufer_anlegen(daten: VerkaeuferAnlegen, sitzung: DbSitzung) -> VerkaeuferAusgabe:
    angaben = {"kundennummer": daten.kundennummer}
    v = await speicher.verkaeufer_anlegen(sitzung, daten.name, _geheim(angaben))
    return _verkaeufer(v, angaben)


@router.patch(
    "/verkaeufer/{verkaeufer_id}", status_code=OHNE_INHALT, summary="Verkäufer umbenennen"
)
async def verkaeufer_umbenennen(
    verkaeufer_id: uuid.UUID, daten: VerkaeuferAendern, sitzung: DbSitzung
) -> None:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    await speicher.verkaeufer_umbenennen(sitzung, v, daten.name)


@router.delete(
    "/verkaeufer/{verkaeufer_id}", status_code=OHNE_INHALT, summary="Verkäufer entfernen"
)
async def verkaeufer_entfernen(verkaeufer_id: uuid.UUID, sitzung: DbSitzung) -> None:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    await speicher.verkaeufer_entfernen(sitzung, v)


@router.post(
    "/verkaeufer/{verkaeufer_id}/zurueckholen",
    status_code=OHNE_INHALT,
    summary="Entfernten Verkäufer zurückholen",
)
async def verkaeufer_zurueckholen(verkaeufer_id: uuid.UUID, sitzung: DbSitzung) -> None:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    await speicher.verkaeufer_zurueckholen(sitzung, v)


@router.get("/verkaeufer/{verkaeufer_id}/zugang", summary="Zugangsdaten lesen")
async def zugang_lesen(
    verkaeufer_id: uuid.UUID, sitzung: DbSitzung, antwort: Response
) -> Zugangsdaten:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    antwort.headers["Cache-Control"] = "no-store"
    # Auch ohne gespeicherte Daten: fehlt der Schluessel, soll das da stehen,
    # bevor jemand sechs Felder ausfuellt.
    schluessel = speicher.schluessel()
    if v.geheim is None:
        return Zugangsdaten()
    return Zugangsdaten.model_validate(dienst.entschluesseln(v.geheim, schluessel))


@router.put(
    "/verkaeufer/{verkaeufer_id}/zugang", status_code=OHNE_INHALT, summary="Zugangsdaten speichern"
)
async def zugang_setzen(verkaeufer_id: uuid.UUID, daten: Zugangsdaten, sitzung: DbSitzung) -> None:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    await speicher.geheim_setzen(sitzung, v, _geheim(daten.model_dump()))


# ── Produkte ──────────────────────────────────────────────────────────────


def _andere_waren(v: BestellVerkaeufer, ausser: uuid.UUID | None = None) -> list[Ware]:
    return [Ware(p.name, p.packung) for p in v.produkte if p.entfernt_am is None and p.id != ausser]


@router.post(
    "/verkaeufer/{verkaeufer_id}/produkte",
    status_code=status.HTTP_201_CREATED,
    summary="Produkt hinzufügen",
)
async def produkt_anlegen(
    verkaeufer_id: uuid.UUID, daten: ProduktEingabe, sitzung: DbSitzung
) -> ProduktAusgabe:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    ware = Ware(daten.name, daten.packung)
    dienst.pruefe_neu(ware, _andere_waren(v))
    (neu,) = await speicher.produkte_anlegen(sitzung, v.id, [ware])
    return ProduktAusgabe.model_validate(neu)


@router.patch("/produkte/{produkt_id}", status_code=OHNE_INHALT, summary="Produkt ändern")
async def produkt_aendern(produkt_id: uuid.UUID, daten: ProduktEingabe, sitzung: DbSitzung) -> None:
    p = await speicher.produkt(sitzung, produkt_id)
    v = await speicher.verkaeufer(sitzung, p.verkaeufer_id)
    ware = Ware(daten.name, daten.packung)
    dienst.pruefe_neu(ware, _andere_waren(v, ausser=p.id))
    await speicher.produkt_aendern(sitzung, p, ware)


@router.delete("/produkte/{produkt_id}", status_code=OHNE_INHALT, summary="Produkt entfernen")
async def produkt_entfernen(produkt_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.produkt_entfernen(sitzung, await speicher.produkt(sitzung, produkt_id))


@router.post(
    "/produkte/{produkt_id}/zurueckholen",
    status_code=OHNE_INHALT,
    summary="Entferntes Produkt zurückholen",
)
async def produkt_zurueckholen(produkt_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await speicher.produkt_zurueckholen(sitzung, await speicher.produkt(sitzung, produkt_id))


@router.put("/produkte/{produkt_id}/menge", status_code=OHNE_INHALT, summary="Menge setzen")
async def menge_setzen(produkt_id: uuid.UUID, daten: MengeSetzen, sitzung: DbSitzung) -> None:
    p = await speicher.produkt(sitzung, produkt_id)
    await speicher.menge_setzen(sitzung, p, daten.menge)


# ── Bestellen ─────────────────────────────────────────────────────────────


@router.post(
    "/verkaeufer/{verkaeufer_id}/bestellung", summary="Bestellung festhalten - für das PDF"
)
async def bestellung_festhalten(verkaeufer_id: uuid.UUID, sitzung: DbSitzung) -> BestellungAusgabe:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    produkte = [p for p in v.produkte if p.entfernt_am is None and p.menge > 0]
    dienst.pruefe_auswahl(p.menge for p in produkte)

    heute = dt.date.today()
    letzte = await speicher.bestellungen(sitzung, v.id, hoechstens=1)
    if letzte and dienst.ist_dieselbe_bestellung(
        letzte[0].datum, offen=letzte[0].offen, heute=heute
    ):
        b = letzte[0]
    else:
        await speicher.offene_schliessen(sitzung, v.id)
        b = await speicher.bestellung_anlegen(sitzung, v, heute)
    await speicher.positionen_setzen(sitzung, b, produkte)
    return await _bestellung(sitzung, b)


@router.post("/verkaeufer/{verkaeufer_id}/zuruecksetzen", summary="Alle Mengen auf 0 setzen")
async def zuruecksetzen(verkaeufer_id: uuid.UUID, sitzung: DbSitzung) -> Mengenstand:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    letzte = await speicher.bestellungen(sitzung, v.id, hoechstens=1)
    vorher = _stand(v, letzte[0].id if letzte and letzte[0].offen else None)
    await speicher.mengen_setzen(sitzung, v, dict.fromkeys(vorher.mengen, 0.0))
    await speicher.offene_schliessen(sitzung, v.id)
    return vorher


@router.put(
    "/verkaeufer/{verkaeufer_id}/mengen", status_code=OHNE_INHALT, summary="Mengen wiederherstellen"
)
async def mengen_wiederherstellen(
    verkaeufer_id: uuid.UUID, daten: Mengenstand, sitzung: DbSitzung
) -> None:
    v = await speicher.verkaeufer(sitzung, verkaeufer_id)
    await speicher.mengen_setzen(sitzung, v, daten.mengen)
    if daten.bestellung_id is not None:
        b = await speicher.bestellung(sitzung, daten.bestellung_id)
        dienst.pruefe_zugehoerig(b.verkaeufer_id, v.id)
        await speicher.wieder_oeffnen(sitzung, b)


# ── Letzte Bestellungen ───────────────────────────────────────────────────


@router.get("/archiv", summary="Letzte Bestellungen")
async def archiv(
    sitzung: DbSitzung, verkaeufer_id: uuid.UUID | None = None
) -> list[BestellungKurz]:
    return [
        BestellungKurz(
            id=b.id,
            verkaeufer_id=b.verkaeufer_id,
            verkaeufer=b.verkaeufer_name,
            datum=b.datum,
            anzahl=len(b.positionen),
        )
        for b in await speicher.bestellungen(sitzung, verkaeufer_id)
    ]


@router.get("/archiv/{bestellung_id}", summary="Eine Bestellung")
async def bestellung_lesen(bestellung_id: uuid.UUID, sitzung: DbSitzung) -> BestellungAusgabe:
    return await _bestellung(sitzung, await speicher.bestellung(sitzung, bestellung_id))


@router.get("/archiv/{bestellung_id}/pdf", summary="Bestellung als PDF")
async def bestellung_pdf(bestellung_id: uuid.UUID, sitzung: DbSitzung) -> Response:
    b = await speicher.bestellung(sitzung, bestellung_id)
    angaben, _ = _angaben(await speicher.verkaeufer(sitzung, b.verkaeufer_id))
    return _pdf(
        Zettel(
            verkaeufer=b.verkaeufer_name,
            datum=b.datum,
            kundennummer=angaben.get("kundennummer", ""),
            telefon=angaben.get("telefon", ""),
            posten=tuple(Posten(p.menge, p.packung, p.name) for p in b.positionen),
        )
    )


@router.post("/archiv/{bestellung_id}/uebernehmen", summary="Mengen dieser Bestellung übernehmen")
async def bestellung_uebernehmen(bestellung_id: uuid.UUID, sitzung: DbSitzung) -> Mengenstand:
    b = await speicher.bestellung(sitzung, bestellung_id)
    v = await speicher.verkaeufer(sitzung, b.verkaeufer_id)
    vorher = _stand(v)
    bestellt = {p.produkt_id: p.menge for p in b.positionen}
    await speicher.mengen_setzen(sitzung, v, {pid: bestellt.get(pid, 0.0) for pid in vorher.mengen})
    return vorher
