"""HomePI-Artefakt: Vorkochen."""

from homepi_core import Modul, Zugang

from .ablauf import REGELMAESSIG
from .router import router
from .zugang import FREMDDIENSTE

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /vorkochen einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="vorkochen",
    titel="Vorkochen",
    router=router,
    beschreibung="Wochenplan, Einkauf und Kochanzeige fürs Vorkochen",
    icon="vorkochen",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "vorkochen" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> vorkochen <rolle>
    zugang=Zugang.GESCHUETZT,
    aufgaben=(REGELMAESSIG,),
    fremddienste=FREMDDIENSTE,
)

__all__ = ["__version__", "modul", "router"]
