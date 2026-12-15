"""Die Entscheidungen: was eingetragen werden darf, was gilt, was man sieht."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from urllib.parse import urlsplit

from ..errors import ServiceError
from . import Einstellwert, Fremddienst

#: Erst ab dieser Laenge zeigt die Oberflaeche die letzten vier Zeichen. Von
#: einem kuerzeren Geheimnis waere das zu viel.
ENDE_AB = 16


class WertUngueltig(ServiceError):
    status = 422
    title = "So lässt sich das nicht speichern"


class PruefungGescheitert(ServiceError):
    """Der Dienst nimmt die Werte nicht an - die Meldung sieht der Verwalter."""

    status = 502
    title = "Der Dienst antwortet nicht wie erwartet"


class Quelle(StrEnum):
    OBERFLAECHE = "oberflaeche"
    UMGEBUNG = "umgebung"
    FEHLT = "fehlt"
    #: Mit einem Hauptschluessel abgelegt, den es hier nicht mehr gibt.
    UNLESBAR = "unlesbar"


@dataclass(frozen=True, slots=True)
class Gespeichert:
    """Eine Zeile aus der Datenbank. ``wert=None`` heisst: unlesbar."""

    wert: str | None = field(repr=False)
    geaendert: datetime | None = None
    geaendert_von: str = ""


@dataclass(frozen=True, slots=True)
class Stand:
    wert: str = field(repr=False)
    quelle: Quelle
    #: Was die Oberflaeche davon zeigen darf.
    anzeige: str


def stand(wert: Einstellwert, gespeichert: Gespeichert | None, umgebung: str) -> Stand:
    if gespeichert is not None and gespeichert.wert is None:
        # Nicht auf die .env zurueckfallen: Dann gaelte still ein anderer Wert
        # als der, den jemand eingetragen hat.
        return Stand("", Quelle.UNLESBAR, "")
    if gespeichert is not None:
        gilt, quelle = gespeichert.wert or "", Quelle.OBERFLAECHE
    else:
        gilt = umgebung.strip()
        quelle = Quelle.UMGEBUNG if gilt else Quelle.FEHLT
    if not wert.geheim:
        return Stand(gilt, quelle, gilt)
    return Stand(gilt, quelle, f"…{gilt[-4:]}" if len(gilt) >= ENDE_AB else "")


def _pruefe_wert(wert: Einstellwert, eingabe: str) -> str:
    """Die Meldungen nennen den Wert nie - sie landen auf dem Schirm."""
    sauber = eingabe.strip()
    if not sauber:
        raise WertUngueltig(f"{wert.titel}: Da steht nichts.")
    if wert.geheim and not all("!" <= z <= "~" for z in sauber):
        raise WertUngueltig(
            f"{wert.titel}: Darin sind Leerzeichen, Umbrüche oder Zeichen, die in keinem "
            "Schlüssel vorkommen. Kopiere ihn noch einmal."
        )
    if not sauber.isprintable():
        raise WertUngueltig(f"{wert.titel}: Darin sind Umbrüche oder Steuerzeichen.")
    if wert.adresse:
        try:
            teile = urlsplit(sauber)
            gueltig = teile.scheme in ("http", "https") and bool(teile.hostname)
        except ValueError:
            gueltig = False
        if not gueltig:
            raise WertUngueltig(f"{wert.titel}: Sie muss mit http:// oder https:// beginnen.")
    return sauber


def pruefe_aenderung(
    dienst: Fremddienst, eingaben: Mapping[str, str | None], bisher: Mapping[str, str]
) -> dict[str, str | None]:
    """Was gespeichert wird. ``None`` entfernt den Eintrag, dann gilt die .env."""
    unbekannt = sorted(set(eingaben) - set(dienst.namen))
    if unbekannt:
        raise WertUngueltig(f"{dienst.titel} kennt {', '.join(unbekannt)} nicht.")
    if not eingaben:
        raise WertUngueltig("Es wurde nichts geändert.")
    neu = {
        w.name: None if (roh := eingaben[w.name]) is None else _pruefe_wert(w, roh)
        for w in dienst.werte
        if w.name in eingaben
    }

    umgezogen = any(
        w.adresse and neu.get(w.name) and neu[w.name] != bisher.get(w.name, "")
        for w in dienst.werte
    )
    if umgezogen:
        bliebe = [
            w.titel
            for w in dienst.werte
            if w.geheim and bisher.get(w.name) and neu.get(w.name) is None
        ]
        if bliebe:
            raise WertUngueltig(
                f"Zu einer neuen Adresse gehört {' und '.join(bliebe)} neu eingegeben. "
                "Sonst ginge der bisherige Wert an die neue Adresse."
            )
    return neu
