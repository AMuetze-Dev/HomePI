"""HomePI-Artefakt: Einkaufsliste."""

from homepi_core import Modul, Zugang

from .abruf import TAEGLICH
from .alexa import HOME_ASSISTANT, REGELMAESSIG
from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /einkaufsliste einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="einkaufsliste",
    titel="Einkaufsliste",
    router=router,
    beschreibung="Gemeinsame Liste mit den Angeboten der Woche",
    icon="einkauf",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "einkaufsliste" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> einkaufsliste <rolle>
    zugang=Zugang.GESCHUETZT,
    # Taeglich frueh die Angebote holen - der Zeitplaner in homepi-core
    # fuehrt das aus, auch wenn niemand die Seite offen hat. Dazu alle fuenf
    # Minuten der Abgleich mit der Alexa-Liste, sofern eingerichtet.
    aufgaben=(TAEGLICH, REGELMAESSIG),
    fremddienste=(HOME_ASSISTANT,),
)

__all__ = ["__version__", "modul", "router"]
