"""Der Lauf im Hintergrund: schreiben, gegenlesen, ueberarbeiten, vertonen.

Ein Durchgang dauert eine bis einige Minuten. So lange wartet keine
Browseranfrage, deshalb laeuft er als Aufgabe im Gateway, und die Seite fragt
nach dem Stand. Jeder Schritt wird einzeln gespeichert; welcher folgt, sagt
``dienst.naechster_schritt`` aus der Datenbank. Reisst ein Neustart den Lauf
ab, steht die Geschichte als "unterbrochen" da und laesst sich fortsetzen.

Das Gateway hat genau einen Prozess, deshalb genuegt eine Menge im Speicher,
um zu wissen, woran gerade gearbeitet wird.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid

from homepi_core import ServiceError
from homepi_core.service import ServiceContext

from . import dienst, ki, speicher
from .dienst import Schritt
from .modelle import Geschichte
from .schemas import Bericht

log = logging.getLogger(__name__)

_reserviert: set[uuid.UUID] = set()
# asyncio haelt Aufgaben nur schwach. Ohne diesen Verweis duerfte der
# Speicherbereiniger eine laufende einsammeln.
_aufgaben: set[asyncio.Task[None]] = set()


def laeuft(geschichte_id: uuid.UUID) -> bool:
    return geschichte_id in _reserviert


def pruefe_frei(geschichte_id: uuid.UUID) -> None:
    if laeuft(geschichte_id):
        raise dienst.LaeuftSchon("Wartet kurz, bis der laufende Schritt fertig ist.")


def reserviere(geschichte_id: uuid.UUID) -> None:
    """Pruefen und belegen ohne await dazwischen: Zwei Klicks, ein Lauf."""
    pruefe_frei(geschichte_id)
    _reserviert.add(geschichte_id)


def gib_frei(geschichte_id: uuid.UUID) -> None:
    _reserviert.discard(geschichte_id)


def starte(kontext: ServiceContext, geschichte_id: uuid.UUID) -> None:
    """Erst nach dem Commit aufrufen - der Lauf liest mit eigener Sitzung."""
    aufgabe = asyncio.create_task(
        _laufe(kontext, geschichte_id), name=f"geschichte-{geschichte_id}"
    )
    _aufgaben.add(aufgabe)
    aufgabe.add_done_callback(_aufgaben.discard)


async def warte_auf_alle() -> None:
    """Nur fuer Tests: bis kein Lauf mehr unterwegs ist."""
    while _aufgaben:
        await asyncio.gather(*_aufgaben)


async def _laufe(kontext: ServiceContext, geschichte_id: uuid.UUID) -> None:
    try:
        async with kontext.require_db().session() as sitzung:
            zugaenge = await speicher.zugaenge(sitzung)
        async with ki.Dienste(zugaenge) as dienste:
            while await _ein_schritt(kontext, geschichte_id, dienste):
                pass
    except ServiceError as fehler:
        log.warning("Geschichten: Lauf gescheitert: %s", fehler)
        await _scheitere(kontext, geschichte_id, fehler.detail or fehler.title)
    except Exception:
        log.exception("Geschichten: Lauf unerwartet abgebrochen")
        await _scheitere(kontext, geschichte_id, "Unerwarteter Fehler. Er steht im Protokoll.")
    finally:
        gib_frei(geschichte_id)


async def _scheitere(kontext: ServiceContext, geschichte_id: uuid.UUID, grund: str) -> None:
    async with kontext.require_db().session() as sitzung:
        geschichte = await speicher.finde(sitzung, geschichte_id)
        if geschichte is not None:
            geschichte.zustand = "gescheitert"
            geschichte.fehler = grund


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
        stimmen = await speicher.einstellungen(sitzung)

    auftrag = dienst.Auftrag(g.thema, g.art, g.laenge_min, g.alter_monate)  # type: ignore[arg-type]
    titel, text = g.titel or "", g.text or ""
    neu: dict[str, object]

    if schritt in (Schritt.SCHREIBEN, Schritt.UEBERARBEITEN):
        if schritt is Schritt.SCHREIBEN:
            auftragstext = dienst.schreibauftrag(auftrag)
        else:
            letzter = Bericht.model_validate(g.berichte[-1])
            auftragstext = dienst.ueberarbeitungsauftrag(auftrag, titel, text, letzter)
        fassung = await dienste.schreibe(auftragstext)
        neu = {
            "titel": fassung.titel.strip()[:120],
            "text": fassung.text.strip(),
            "botschaft": fassung.botschaft.strip(),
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
        stimme = stimmen.stimme_a if g.stimme == "a" else stimmen.stimme_b
        ton = await dienste.sprich(dienst.sprechstuecke(titel, text), stimme.google)
        neu = {"ton": ton, "dauer_ms": dienst.mp3_dauer_ms(ton)}

    async with db.session() as sitzung:
        aktuell = await speicher.finde(sitzung, geschichte_id)
        if aktuell is None:
            return False
        for feld, wert in neu.items():
            setattr(aktuell, feld, wert)
    return True
