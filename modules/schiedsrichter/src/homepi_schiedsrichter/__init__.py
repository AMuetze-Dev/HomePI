"""HomePI-Artefakt: Schiri-Quittung."""

from homepi_core import Modul, Zugang

from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /schiedsrichter einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="schiedsrichter",
    titel="Schiri-Quittung",
    router=router,
    beschreibung="Spesenquittung aus der DFBnet-Ansetzung",
    icon="kachel",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "schiedsrichter" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> schiedsrichter <rolle>
    zugang=Zugang.GESCHUETZT,
)

__all__ = ["__version__", "modul", "router"]
