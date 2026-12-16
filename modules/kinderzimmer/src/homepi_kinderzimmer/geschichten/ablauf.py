"""Die Warteschlange: eine Geschichte nach der anderen.

Das Gratis-Kontingent von Gemini zaehlt Anfragen je Minute und je Tag. Wer
alles auf einmal fragt, bekommt nichts; wer nacheinander fragt und bei leerem
Kontingent wartet, bekommt alles - notfalls morgen. Zusehen muss niemand.

Schreiben und Vorlesen haben getrennte Kontingente und pausieren deshalb
getrennt: Ist das eine leer, geht das andere weiter.

Was ansteht, steht in der Datenbank (``speicher.schlange``), jeder Schritt
wird einzeln gespeichert, und welcher folgt, sagt ``dienst.naechster_schritt``.
Nach einem Neustart geht es deshalb von selbst dort weiter, wo es aufhoerte.

Das Gateway hat genau einen Prozess, deshalb genuegen Variablen im Speicher,
um zu wissen, woran gerade gearbeitet wird.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from dataclasses import dataclass, field
from typing import Literal

from homepi_core import Aufgabe, ServiceError
from homepi_core.service import ServiceContext

from . import dienst, ki, proben, speicher
from .dienst import Schritt
from .modelle import Geschichte
from .schemas import Bericht

log = logging.getLogger(__name__)

#: So oft wird nachgesehen, ob etwas liegen blieb.
TAKT = dt.timedelta(minutes=2)
#: So lange bleibt Google in Ruhe, wenn es abwinkt, ohne zu sagen, bis wann.
PAUSE = dt.timedelta(minutes=15)

Arbeit = Literal["schreiben", "vorlesen"]
WARTET: dict[Arbeit, str] = {
    "schreiben": "Das Schreiben wartet.",
    "vorlesen": "Das Vorlesen wartet.",
}


@dataclass(frozen=True, slots=True)
class _Pause:
    bis: dt.datetime
    grund: str

    @property
    def laeuft(self) -> bool:
        return dt.datetime.now(dt.UTC) < self.bis


@dataclass(slots=True)
class _Werkbank:
    #: asyncio haelt Aufgaben nur schwach; ohne diese Verweise duerfte der
    #: Speicherbereiniger eine laufende einsammeln.
    arbeiter: asyncio.Task[None] | None = None
    schritt: asyncio.Task[bool] | None = None
    geschichte: uuid.UUID | None = None
    #: Kam etwas dazu, waehrend der Arbeiter schon beim Aufraeumen war?
    nochmal: bool = False
    pausen: dict[Arbeit, _Pause] = field(default_factory=dict)
    #: Mit diesem Schluessel hat Google abgewinkt. Ein neuer darf sofort ran.
    pause_schluessel: str = ""


_bank = _Werkbank()


def hindernis() -> str | None:
    """Was gerade wartet und warum, fuer die Eltern."""
    return " ".join(p.grund for p in _bank.pausen.values() if p.laeuft) or None


def hindernis_fuer(g: Geschichte) -> str | None:
    """Worauf genau diese Geschichte wartet."""
    if g.zustand != dienst.WARTET:
        return None
    pause = _bank.pausen.get(_arbeit(g.freigegeben_am is not None))
    return pause.grund if pause is not None and pause.laeuft else None


def _arbeit(freigegeben: bool) -> Arbeit:
    return "vorlesen" if freigegeben else "schreiben"


def wecke(kontext: ServiceContext) -> None:
    """Es gibt etwas zu tun. Erst nach dem Commit aufrufen - der Arbeiter liest
    mit eigener Sitzung."""
    _bank.nochmal = True
    if _bank.arbeiter is None or _bank.arbeiter.done():
        _bank.arbeiter = asyncio.create_task(_arbeite(kontext), name="geschichten-schlange")


def brich_ab(geschichte_id: uuid.UUID) -> None:
    """Wird gerade an dieser Geschichte gearbeitet, hoert das sofort auf."""
    if _bank.geschichte == geschichte_id and _bank.schritt is not None:
        _bank.schritt.cancel()


async def warte_auf_alle() -> None:
    """Nur fuer Tests: bis die Schlange leer ist oder steht."""
    if _bank.arbeiter is not None:
        await _bank.arbeiter


async def halt_an() -> None:
    """Nur fuer Tests: als waere das Gateway beendet worden."""
    global _bank
    aufgaben = [a for a in (_bank.arbeiter, _bank.schritt) if a is not None]
    for aufgabe in aufgaben:
        aufgabe.cancel()
    await asyncio.gather(*aufgaben, return_exceptions=True)
    _bank = _Werkbank()
    proben.vergiss()


async def _regelmaessig(kontext: ServiceContext) -> None:
    """Beim Start und dann alle paar Minuten: Liegt noch etwas an? Wenn nicht,
    ist Zeit fuer eine fehlende Hoerprobe."""
    async with kontext.require_db().session() as sitzung:
        schlange = await speicher.schlange(sitzung)
        schluessel = await speicher.schluessel(sitzung)
    if schluessel != _bank.pause_schluessel:
        _bank.pausen.clear()
    if not schluessel:
        return
    if schlange:
        wecke(kontext)
    else:
        await proben.sammle(kontext)


REGELMAESSIG = Aufgabe(name="geschichten", alle=TAKT, ausfuehren=_regelmaessig)


async def _arbeite(kontext: ServiceContext) -> None:
    while _bank.nochmal:
        _bank.nochmal = False
        while (naechste := await _naechste(kontext)) is not None:
            await _bearbeite(kontext, *naechste)


async def _naechste(kontext: ServiceContext) -> tuple[uuid.UUID, Arbeit] | None:
    """Die erste in der Schlange, deren Arbeit gerade nicht pausiert."""
    async with kontext.require_db().session() as sitzung:
        schlange = await speicher.schlange(sitzung)
    for geschichte_id, freigegeben in schlange:
        arbeit = _arbeit(freigegeben)
        pause = _bank.pausen.get(arbeit)
        if pause is None or not pause.laeuft:
            return geschichte_id, arbeit
    return None


def _pausiere(kontext: ServiceContext, arbeit: Arbeit, fehler: ServiceError) -> None:
    dauer = PAUSE
    if isinstance(fehler, ki.Pause) and fehler.sekunden is not None:
        dauer = dt.timedelta(seconds=fehler.sekunden + 5)
    bis = dt.datetime.now(dt.UTC) + dauer
    # Nachgesehen wird nur im TAKT. Die spaeteste Zeit nennen, damit um die
    # genannte Uhrzeit wirklich etwas geschehen ist.
    uhrzeit = (bis + TAKT).astimezone(kontext.settings.zone)
    grund = f"{WARTET[arbeit]} {fehler.detail} Nächster Versuch um {uhrzeit:%H:%M} Uhr."
    _bank.pausen[arbeit] = _Pause(bis, grund)


async def _bearbeite(kontext: ServiceContext, geschichte_id: uuid.UUID, arbeit: Arbeit) -> None:
    """Alle Schritte einer Geschichte, bis die Eltern dran sind."""
    async with kontext.require_db().session() as sitzung:
        schluessel = await speicher.schluessel(sitzung)
    _bank.geschichte = geschichte_id
    try:
        dienst.pruefe_eingerichtet(schluessel)
        async with ki.Dienste(schluessel) as dienste:
            weiter = True
            while weiter:
                _bank.schritt = asyncio.create_task(_ein_schritt(kontext, geschichte_id, dienste))
                # wait statt await: Ein abgebrochener Schritt soll nur diese
                # Geschichte beenden und nicht den Arbeiter.
                await asyncio.wait({_bank.schritt})
                weiter = not _bank.schritt.cancelled() and _bank.schritt.result()
                _bank.pausen.pop(arbeit, None)
    except (ki.Pause, dienst.NichtEingerichtet) as fehler:
        log.warning("Geschichten: Schlange wartet: %s", fehler.detail)
        _bank.pause_schluessel = schluessel
        _pausiere(kontext, arbeit, fehler)
        await _setze(kontext, geschichte_id, dienst.WARTET, None)
    except ServiceError as fehler:
        log.warning("Geschichten: Lauf gescheitert: %s", fehler)
        await _setze(kontext, geschichte_id, "gescheitert", fehler.detail or fehler.title)
    except Exception:
        log.exception("Geschichten: Lauf unerwartet abgebrochen")
        grund = "Unerwarteter Fehler. Er steht im Protokoll."
        await _setze(kontext, geschichte_id, "gescheitert", grund)
    finally:
        _bank.geschichte = _bank.schritt = None


async def _setze(
    kontext: ServiceContext, geschichte_id: uuid.UUID, zustand: str, fehler: str | None
) -> None:
    async with kontext.require_db().session() as sitzung:
        geschichte = await speicher.finde(sitzung, geschichte_id)
        if geschichte is not None:
            geschichte.zustand = zustand
            geschichte.fehler = fehler


def _stand(g: Geschichte) -> dienst.Stand:
    return dienst.Stand(
        hat_text=g.text is not None,
        geprueft=g.geprueft,
        bestanden=bool(g.berichte) and bool(g.berichte[-1]["bestanden"]),
        ueberarbeitungen=g.ueberarbeitungen,
        von_hand=g.von_hand,
        freigegeben=g.freigegeben_am is not None,
        hat_audio=g.dauer_ms is not None,
    )


async def _ein_schritt(
    kontext: ServiceContext, geschichte_id: uuid.UUID, dienste: ki.Dienste
) -> bool:
    """Ein Schritt. Waehrend die KI arbeitet, ist keine Sitzung offen: Der
    Verbindungsvorrat gehoert allen Artefakten."""
    db = kontext.require_db()
    async with db.session() as sitzung:
        g = await speicher.finde(sitzung, geschichte_id)
        if g is None:  # inzwischen geloescht
            return False
        schritt = dienst.naechster_schritt(_stand(g))
        if schritt is None:
            g.zustand = "entwurf" if g.dauer_ms is None else "fertig"
            return False
        g.zustand = schritt
        g.fehler = None
        einstellungen = await speicher.einstellungen(sitzung)

    auftrag = dienst.Auftrag(g.thema, g.art, g.laenge_min, g.alter_monate)  # type: ignore[arg-type]
    titel, text = g.titel or g.thema, g.text or ""
    neu: dict[str, object]

    if schritt in (Schritt.SCHREIBEN, Schritt.UEBERARBEITEN):
        if schritt is Schritt.SCHREIBEN:
            auftragstext = dienst.schreibauftrag(auftrag)
        else:
            letzter = Bericht.model_validate(g.berichte[-1])
            auftragstext = dienst.ueberarbeitungsauftrag(auftrag, titel, text, letzter)
        fassung = await dienste.schreibe(auftragstext)
        neu = {
            "titel": dienst.saeubere(fassung.titel)[:120],
            "text": dienst.saeubere(fassung.text),
            "botschaft": dienst.saeubere(fassung.botschaft),
            "tatsachen": fassung.tatsachen,
            "geprueft": False,
            "ueberarbeitungen": g.ueberarbeitungen + (schritt is Schritt.UEBERARBEITEN),
        }
    elif schritt is Schritt.PRUEFEN:
        gutachten = await dienste.lies_gegen(dienst.pruefauftrag(auftrag, titel, text, g.tatsachen))
        bericht = dienst.baue_bericht(
            gutachten,
            text=text,
            laenge_min=g.laenge_min,
            pruefer=ki.PRUEFER,
            zeit=dt.datetime.now(dt.UTC),
        )
        neu = {"berichte": [*g.berichte, bericht.model_dump(mode="json")], "geprueft": True}
    else:
        stimme = einstellungen.stimme_a if g.stimme == "a" else einstellungen.stimme_b
        mp3, dauer_ms = await dienste.sprich(dienst.sprechstuecke(titel, text), stimme.google)
        neu = {"ton": mp3, "dauer_ms": dauer_ms}

    async with db.session() as sitzung:
        aktuell = await speicher.finde(sitzung, geschichte_id)
        if aktuell is None:
            return False
        for feld, wert in neu.items():
            setattr(aktuell, feld, wert)
    return True
