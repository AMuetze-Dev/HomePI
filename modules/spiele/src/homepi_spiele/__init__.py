"""HomePI-Artefakt: Spiele."""

from homepi_core import Modul, Zugang

from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /spiele einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="spiele",
    titel="Spiele",
    router=router,
    beschreibung="Brettspiele zu zweit: jeder sein Handy, der Fernseher zeigt das Feld",
    icon="kachel",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "spiele" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> spiele <rolle>
    zugang=Zugang.OEFFENTLICH,
)

__all__ = ["__version__", "modul", "router"]
