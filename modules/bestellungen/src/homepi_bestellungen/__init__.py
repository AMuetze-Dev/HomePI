"""HomePI-Artefakt: Bestellungen."""

from homepi_core import Modul, Zugang
from homepi_core.auth import Rolle

from .router import router

__version__ = "0.1.0"

#: Der Entry Point in pyproject.toml zeigt hierauf. Mehr braucht das Gateway
#: nicht, um das Artefakt unter /bestellungen einzuhaengen und auf der
#: Startseite als Kachel anzuzeigen.
modul = Modul(
    id="bestellungen",
    titel="Bestellungen",
    router=router,
    beschreibung="Bestelllisten je Verkäufer, mit PDF zum Vorlesen am Telefon",
    icon="kachel",
    version=__version__,
    # Wer darf das sehen und benutzen?
    #   Zugang.GESCHUETZT  - nur mit Recht "bestellungen" (Voreinstellung)
    #   Zugang.OEFFENTLICH - ohne Anmeldung, fuer jeden sichtbar
    #   Zugang.SELBST      - das Artefakt prueft Endpunkt fuer Endpunkt
    # Rechte vergeben: homepi benutzer recht <name> bestellungen <rolle>
    zugang=Zugang.GESCHUETZT,
    # Wer hineinkommt, liest die Zugangsdaten im Klartext. Nur ansehen gibt es
    # hier deshalb nicht.
    mindestrolle=Rolle.NUTZER,
)

__all__ = ["__version__", "modul", "router"]
