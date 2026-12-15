"""Das eigene Passwort noch einmal, bevor etwas Heikles geschieht.

Eine offene Sitzung beweist nur, dass sich hier irgendwann jemand angemeldet
hat. Fuer Schluessel zu fremden Diensten genuegt das nicht: Wer sich an ein
entsperrtes Handy setzt, soll sie nicht austauschen koennen.

Gezaehlt wird mit derselben Sperre wie bei der Anmeldung. Sonst waere dies der
Weg, auf dem sich ein Passwort ungebremst durchprobieren laesst.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from . import speicher
from .dienst import PasswortFalsch, ZuVieleVersuche, wartezeit
from .drossel import Anmeldedrossel
from .modelle import Benutzer


def pruefe_drossel(drossel: Anmeldedrossel, name: str, jetzt: datetime) -> None:
    """VOR dem Passwort aufrufen, nicht danach: Sonst verraet die Antwort auf
    das richtige Passwort, dass es das richtige war - und die Sperre waere nur
    eine Verzoegerung."""
    if (warten := wartezeit(drossel.fehlversuche(name), jetzt)) > timedelta(0):
        minuten = max(1, math.ceil(warten.total_seconds() / 60))
        raise ZuVieleVersuche(
            f"Zu viele Fehlversuche mit diesem Namen. Versuch es in {minuten} "
            f"{'Minute' if minuten == 1 else 'Minuten'} noch einmal.",
            warten_sekunden=math.ceil(warten.total_seconds()),
        )


def bestaetige_passwort(
    drossel: Anmeldedrossel, benutzer: Benutzer, passwort: str, jetzt: datetime | None = None
) -> None:
    jetzt = jetzt or datetime.now(UTC)
    pruefe_drossel(drossel, benutzer.name, jetzt)
    if not speicher.passwort_passt(benutzer, passwort):
        drossel.vermerke(benutzer.name, jetzt)
        raise PasswortFalsch("Das Passwort stimmt nicht.")
    drossel.vergiss(benutzer.name)
