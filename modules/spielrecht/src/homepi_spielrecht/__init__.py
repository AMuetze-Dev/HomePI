"""HomePI-Artefakt: Spielrechtsprüfung."""

from homepi_core import Modul, Zugang
from homepi_core.auth import Rolle

from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /spielrecht einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="spielrecht",
    titel="Spielrechtsprüfung",
    router=router,
    beschreibung="Aufstellung vor dem Spiel gegen die Spielordnung prüfen",
    icon="kachel",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "spielrecht" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> spielrecht <rolle>
    zugang=Zugang.GESCHUETZT,
    # Trainer sind `nutzer`: sie legen einen Zugang ab und starten Pruefungen.
    # Ein Leser koennte hier nichts tun.
    mindestrolle=Rolle.NUTZER,
)

__all__ = ["__version__", "modul", "router"]
