"""HomePI-Artefakt: Haushaltsbuch."""

import datetime as dt

from homepi_core import Aufgabe, Modul, Zugang

from .bankabruf import nachts
from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /haushaltsbuch einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="haushaltsbuch",
    titel="Haushaltsbuch",
    router=router,
    beschreibung="Konten, Fixkosten und Rücklagen",
    icon="sparschwein",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "haushaltsbuch" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> haushaltsbuch <rolle>
    zugang=Zugang.GESCHUETZT,
    # Einmal nachts alle Bankkonten abrufen. Viele Banken erlauben ohne den
    # Kontoinhaber nur vier Abrufe am Tag - der Knopf hat damit noch drei.
    aufgaben=(Aufgabe(name="haushaltsbuch-bank", uhrzeit=dt.time(5, 30), ausfuehren=nachts),),
)

__all__ = ["__version__", "modul", "router"]
