"""Schluessel & Dienste. Haengt unter ``/verwaltung/fremddienste``.

Welche Dienste es gibt, sagen die geladenen Artefakte (``Modul.fremddienste``) -
hier steht keine Liste. Was gilt und was erlaubt ist, entscheidet
``homepi_core.fremddienste.dienst``; die Rolle prueft der Router darueber.

Ein Geheimnis verlaesst dieses Modul nicht: weder in einer Antwort noch im
Protokoll. Dort steht nur, wer welchen Namen geaendert hat.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime

from fastapi import APIRouter
from homepi_core import Fremddienst, Modul, ServiceContext, ServiceError
from homepi_core.auth import AktuellerBenutzer
from homepi_core.auth.bestaetigung import bestaetige_passwort
from homepi_core.deps import DbSitzung, Kontext
from homepi_core.fremddienste import dienst as regeln
from homepi_core.fremddienste import speicher, verschluesselung
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger(__name__)

router = APIRouter(prefix="/fremddienste")


class DienstUnbekannt(ServiceError):
    status = 404
    title = "Dienst nicht gefunden"


class WertAusgabe(BaseModel):
    name: str
    titel: str
    hinweis: str
    geheim: bool
    quelle: regeln.Quelle
    #: Bei Geheimem nur das Ende, sonst der ganze Wert.
    anzeige: str
    geaendert: datetime | None
    geaendert_von: str


class DienstAusgabe(BaseModel):
    artefakt: str
    artefakt_titel: str
    id: str
    titel: str
    beschreibung: str
    werte: list[WertAusgabe]


class FremddiensteAusgabe(BaseModel):
    #: Warum sich gerade nichts speichern laesst.
    hindernis: str | None
    dienste: list[DienstAusgabe]


class FremddienstAendern(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passwort: str = Field(min_length=1, max_length=200)
    #: Nur, was sich aendert. ``null`` entfernt den Eintrag.
    werte: dict[str, str | None] = Field(max_length=20)


class PruefAusgabe(BaseModel):
    ok: bool
    meldung: str


def _finde(kontext: ServiceContext, artefakt: str, dienst_id: str) -> tuple[Modul, Fremddienst]:
    for m in kontext.module.module if kontext.module else []:
        for d in m.fremddienste:
            if (m.id, d.id) == (artefakt, dienst_id):
                return m, d
    raise DienstUnbekannt("Diesen Dienst gibt es hier nicht.")


async def _ausgabe(sitzung: AsyncSession, modul: Modul, dienst: Fremddienst) -> DienstAusgabe:
    eingetragen = await speicher.gespeicherte(sitzung, dienst.namen)
    werte = []
    for w in dienst.werte:
        zeile = eingetragen.get(w.name)
        stand = regeln.stand(w, zeile, os.environ.get(w.name, ""))
        werte.append(
            WertAusgabe(
                name=w.name,
                titel=w.titel,
                hinweis=w.hinweis,
                geheim=w.geheim,
                quelle=stand.quelle,
                anzeige=stand.anzeige,
                geaendert=zeile.geaendert if zeile else None,
                geaendert_von=zeile.geaendert_von if zeile else "",
            )
        )
    return DienstAusgabe(
        artefakt=modul.id,
        artefakt_titel=modul.titel,
        id=dienst.id,
        titel=dienst.titel,
        beschreibung=dienst.beschreibung,
        werte=werte,
    )


@router.get("", summary="Fremde Dienste und was für sie eingetragen ist")
async def liste(sitzung: DbSitzung, kontext: Kontext) -> FremddiensteAusgabe:
    module = sorted(kontext.module.module if kontext.module else [], key=lambda m: m.titel)
    return FremddiensteAusgabe(
        hindernis=verschluesselung.hindernis(os.environ),
        dienste=[await _ausgabe(sitzung, m, d) for m in module for d in m.fremddienste],
    )


@router.put("/{artefakt}/{dienst_id}", summary="Schlüssel und Adressen eintragen")
async def aendern(
    artefakt: str,
    dienst_id: str,
    daten: FremddienstAendern,
    sitzung: DbSitzung,
    kontext: Kontext,
    ich: AktuellerBenutzer,
) -> DienstAusgabe:
    modul, dienst = _finde(kontext, artefakt, dienst_id)
    bestaetige_passwort(kontext.drossel, ich, daten.passwort)
    bisher = await speicher.werte(sitzung, dienst.namen)
    for name, wert in regeln.pruefe_aenderung(dienst, daten.werte, bisher).items():
        if wert is None:
            await speicher.entferne(sitzung, name)
        else:
            await speicher.setze(sitzung, name, wert, von=ich.name)
        log.info(
            "Fremddienste: %s von %s %s", name, ich.name, "entfernt" if wert is None else "gesetzt"
        )
    return await _ausgabe(sitzung, modul, dienst)


@router.post("/{artefakt}/{dienst_id}/pruefen", summary="Nimmt der Dienst die Werte an?")
async def pruefen(
    artefakt: str, dienst_id: str, sitzung: DbSitzung, kontext: Kontext
) -> PruefAusgabe:
    """Immer 200: Eine Ablehnung ist hier ein Ergebnis und kein Fehler."""
    _, dienst = _finde(kontext, artefakt, dienst_id)
    werte = await speicher.werte(sitzung, dienst.namen)
    fehlt = [w.titel for w in dienst.werte if not werte[w.name]]
    if fehlt:
        return PruefAusgabe(ok=False, meldung=f"Noch nicht eingetragen: {', '.join(fehlt)}.")
    try:
        return PruefAusgabe(ok=True, meldung=await dienst.pruefen(werte))
    except ServiceError as fehler:
        return PruefAusgabe(ok=False, meldung=fehler.detail or fehler.title)
    except Exception as fehler:
        # Nur die Art: In der Meldung eines fremden Pakets kann alles stehen,
        # auch der Schluessel.
        log.error("Fremddienste: Prüfung von %s: %s", dienst.id, type(fehler).__name__)
        return PruefAusgabe(
            ok=False, meldung=f"Unerwarteter Fehler beim Prüfen ({type(fehler).__name__})."
        )
