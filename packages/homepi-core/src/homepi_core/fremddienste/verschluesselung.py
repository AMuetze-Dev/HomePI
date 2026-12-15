"""Verschluesselt die abgelegten Werte mit einem Schluessel aus der .env.

Ein Datenbankabzug allein ist damit wertlos. Der Schluessel liegt deshalb nie
in der Datenbank und laesst sich auch nicht in der Oberflaeche eintragen.
"""

from __future__ import annotations

from collections.abc import Mapping

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from ..errors import ServiceError
from . import HAUPTSCHLUESSEL


class SchluesselFehlt(ServiceError):
    status = 503
    title = "Der Server kann nichts verschlüsseln"


def _bund(umgebung: Mapping[str, str]) -> MultiFernet:
    schluessel = []
    for name in HAUPTSCHLUESSEL:
        roh = umgebung.get(name, "").strip()
        if not roh:
            continue
        try:
            schluessel.append(Fernet(roh))
        except ValueError:
            raise SchluesselFehlt(
                f"{name} in der .env ist kein gültiger Fernet-Schlüssel."
            ) from None
    if not schluessel:
        raise SchluesselFehlt(
            f"In der .env fehlt {HAUPTSCHLUESSEL[0]}. Ohne ihn wird hier nichts gespeichert."
        )
    return MultiFernet(schluessel)


def hindernis(umgebung: Mapping[str, str]) -> str | None:
    """Warum sich gerade nichts speichern laesst - oder ``None``."""
    try:
        _bund(umgebung)
    except SchluesselFehlt as fehler:
        return fehler.detail
    return None


def verschluessle(klartext: str, umgebung: Mapping[str, str]) -> str:
    return _bund(umgebung).encrypt(klartext.encode()).decode()


def entschluessle(token: str, umgebung: Mapping[str, str]) -> str | None:
    """``None`` statt eines Fehlers: Ein einziger unlesbarer Wert darf keine
    ganze Seite umwerfen. Die Verwaltung zeigt ihn als unlesbar an."""
    try:
        return _bund(umgebung).decrypt(token.encode()).decode()
    except (InvalidToken, SchluesselFehlt):
        return None
