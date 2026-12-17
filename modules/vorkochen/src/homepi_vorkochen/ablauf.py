"""Die Warteschlange fuer neue Rezeptideen - wie bei den Gute-Nacht-Geschichten.

Das Gratis-Kontingent zaehlt Anfragen je Minute und je Tag. Ein Auftrag
wartet deshalb in der Datenbank, bis Gemini wieder Zeit hat; niemand muss
zusehen. Woche, Einkauf und Kochanzeige brauchen keine KI und laufen immer.

Fehlen Ideen zum Probieren, legt das Modul selbst einen Auftrag an - hoechstens
``SELBST_JE_TAG`` am Tag, damit das Kontingent fuer eigene Wuensche bleibt.

Das Gateway hat genau einen Prozess, deshalb genuegen Variablen im Speicher.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from dataclasses import dataclass

from homepi_core import Aufgabe, ServiceError
from homepi_core.service import ServiceContext

from . import dienst, ki, kiauftrag, speicher, werkstatt
from .modelle import AuftragZeile

log = logging.getLogger(__name__)

TAKT = dt.timedelta(minutes=2)
PAUSE = dt.timedelta(minutes=15)
SELBST_JE_TAG = 2


class KeinSchluessel(ServiceError):
    status = 409
    title = "Kein Schlüssel für Gemini"


@dataclass(frozen=True, slots=True)
class _Pause:
    bis: dt.datetime
    grund: str

    @property
    def laeuft(self) -> bool:
        return dt.datetime.now(dt.UTC) < self.bis


@dataclass(slots=True)
class _Werkbank:
    arbeiter: asyncio.Task[None] | None = None
    nochmal: bool = False
    pause: _Pause | None = None
    pause_schluessel: str = ""


_bank = _Werkbank()


def hindernis() -> str | None:
    p = _bank.pause
    return p.grund if p is not None and p.laeuft else None


def wecke(kontext: ServiceContext) -> None:
    """Erst nach dem Commit aufrufen - der Arbeiter liest mit eigener Sitzung."""
    _bank.nochmal = True
    if _bank.arbeiter is None or _bank.arbeiter.done():
        _bank.arbeiter = asyncio.create_task(_arbeite(kontext), name="vorkochen-schlange")


async def warte_auf_alle() -> None:
    """Nur fuer Tests."""
    if _bank.arbeiter is not None:
        await _bank.arbeiter


async def halt_an() -> None:
    """Nur fuer Tests."""
    global _bank
    if _bank.arbeiter is not None:
        _bank.arbeiter.cancel()
        await asyncio.gather(_bank.arbeiter, return_exceptions=True)
    _bank = _Werkbank()


async def _regelmaessig(kontext: ServiceContext) -> None:
    async with kontext.require_db().session() as sitzung:
        schluessel = await speicher.schluessel(sitzung)
        if schluessel != _bank.pause_schluessel:
            _bank.pause = None
        if not schluessel:
            return
        if not await speicher.wartende(sitzung):
            einstellungen = await speicher.einstellungen(sitzung)
            seit = dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
            if (
                einstellungen.ideen_selbst
                and await werkstatt.hat_rezepte_oder_zutaten(sitzung)
                and await speicher.selbst_seit(sitzung, seit) < SELBST_JE_TAG
                and (wuensche := await werkstatt.nachschub(sitzung))
            ):
                sitzung.add(
                    AuftragZeile(
                        wuensche=[{"art": w.art, "anzahl": w.anzahl} for w in wuensche[:3]],
                        freitext="",
                        selbst=True,
                    )
                )
            else:
                return
    wecke(kontext)


REGELMAESSIG = Aufgabe(name="vorkochen-ideen", alle=TAKT, ausfuehren=_regelmaessig)


async def _arbeite(kontext: ServiceContext) -> None:
    while _bank.nochmal:
        _bank.nochmal = False
        while not hindernis():
            async with kontext.require_db().session() as sitzung:
                wartende = await speicher.wartende(sitzung)
            if not wartende:
                break
            await _bearbeite(kontext, wartende[0])


def _pausiere(kontext: ServiceContext, fehler: ServiceError) -> None:
    dauer = PAUSE
    if isinstance(fehler, ki.Pause) and fehler.sekunden is not None:
        dauer = dt.timedelta(seconds=fehler.sekunden + 5)
    bis = dt.datetime.now(dt.UTC) + dauer
    uhrzeit = (bis + TAKT).astimezone(kontext.settings.zone)
    grund = f"Neue Ideen warten. {fehler.detail} Nächster Versuch um {uhrzeit:%H:%M} Uhr."
    _bank.pause = _Pause(bis, grund)


async def _setze(kontext: ServiceContext, auftrag_id: uuid.UUID, **werte: object) -> None:
    async with kontext.require_db().session() as sitzung:
        zeile = await speicher.auftrag(sitzung, auftrag_id)
        if zeile is not None:
            for feld, wert in werte.items():
                setattr(zeile, feld, wert)


async def _bearbeite(kontext: ServiceContext, auftrag_id: uuid.UUID) -> None:
    db = kontext.require_db()
    async with db.session() as sitzung:
        zeile = await speicher.auftrag(sitzung, auftrag_id)
        if zeile is None:
            return
        schluessel = await speicher.schluessel(sitzung)
        zeile.zustand = "arbeitet"
        zeile.fehler = None
        text, arten = await werkstatt.auftragstext(sitzung, zeile)
        geraete = (await speicher.einstellungen(sitzung)).geraete
    try:
        if not schluessel:
            raise KeinSchluessel(
                "Es fehlt ein Gemini-Schlüssel. Er steht in der Verwaltung unter "
                "„Schlüssel & Dienste“."
            )
        # Keine Sitzung offen, solange Gemini nachdenkt.
        async with ki.Dienste(schluessel) as dienste:
            antwort = await dienste.ideen(text)
        neue = kiauftrag.verstehe(antwort, erlaubt=arten, geraete=geraete)
        if not neue:
            raise ki.KiFehler(
                "Gemini hat nichts Brauchbares geliefert. Ein neuer Versuch hilft oft."
            )
        async with db.session() as sitzung:
            anzahl = await werkstatt.uebernimm(sitzung, neue)
            zeile = await speicher.auftrag(sitzung, auftrag_id)
            if zeile is not None:
                zeile.zustand = "fertig"
                zeile.ergebnis = anzahl
                zeile.fertig_am = dt.datetime.now(dt.UTC)
        _bank.pause = None
    except (ki.Pause, KeinSchluessel) as fehler:
        log.warning("Vorkochen: Schlange wartet: %s", fehler.detail)
        _bank.pause_schluessel = schluessel
        _pausiere(kontext, fehler)
        await _setze(kontext, auftrag_id, zustand="wartet")
    except ServiceError as fehler:
        log.warning("Vorkochen: Auftrag gescheitert: %s", fehler)
        await _setze(
            kontext, auftrag_id, zustand="gescheitert", fehler=fehler.detail or fehler.title
        )
    except Exception:
        log.exception("Vorkochen: Auftrag unerwartet abgebrochen")
        await _setze(
            kontext,
            auftrag_id,
            zustand="gescheitert",
            fehler="Unerwarteter Fehler. Er steht im Protokoll.",
        )


__all__ = ["REGELMAESSIG", "dienst", "hindernis", "wecke"]
