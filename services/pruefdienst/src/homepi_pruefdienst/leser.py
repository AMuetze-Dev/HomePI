"""Woher die Spiele kommen — und ein Leser, der dafür kein DFBnet braucht.

Der Prüfdienst kennt nur dieses Protokoll. Das ist kein Selbstzweck: DFBnet
lässt sich von hier aus nicht prüfen (keine Zugangsdaten, und ein Testlauf
gegen das echte System ist eine Handlung, die ein Verband sieht). Mit einem
zweiten Leser lässt sich der **ganze** Weg prüfen — anfordern, anmelden,
lesen, einspielen, abschließen —, und offen bleibt allein, ob die Selektoren
in `dfbnet.py` noch zur Seite passen.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from collections.abc import Callable
from typing import Protocol

from . import einsatz_beispiel, fallanlage
from .bericht import MatchReport
from .dienst import Spielzeile, Staffelkennung
from .einsatzbild import Kader


class Leser(Protocol):
    """Was der Prüfdienst von einer Quelle braucht."""

    def anmelden(self, benutzer: str, passwort: str) -> None: ...

    def spiele(self, staffel: Staffelkennung, von: dt.date, bis: dt.date) -> list[Spielzeile]: ...

    def bericht(self, kennung: str) -> MatchReport | None: ...

    def einsaetze(
        self,
        kennung: str,
        mannschaft: str,
        heim: bool,
        melde: Callable[[int, int], None] | None = None,
    ) -> Kader | None:
        """Aufstellung und Saisoneinsaetze **einer** Mannschaft eines Berichts.

        `None`: der Bericht ging nicht auf. `melde(wievielter, von wievielen)`
        je Spieler -- ein Abruf je Person, das dauert.
        """
        ...

    def mannschaften(
        self, staffel: Staffelkennung, verband: str = ""
    ) -> list[dict[str, object]]: ...

    #: Die Spieltage der zuletzt geholten Meldung. 0 heisst *nicht bekannt*.
    spieltage: int

    #: Ob ein Bericht die Saisoneinsaetze je Spieler mitholt. Aus beim
    #: Nachholen der Karten: sie sind der langsamste Teil eines Berichts.
    mit_einsaetzen: bool

    #: Ob beim naechsten Anmelden zuzusehen sein soll. Der Schalter dafuer
    #: steht in den Einstellungen des Artefakts.
    sichtbar: bool

    def freigeben(self, kennung: str) -> tuple[bool, str]:
        """Die Prueferfreigabe erteilen. (geklappt, was zu sehen war)"""
        ...

    def fall_anlegen(
        self, anlage: fallanlage.Anlage, *, trockenlauf: bool = False
    ) -> fallanlage.Ergebnis:
        """Einen Sportgerichtsfall anlegen und sein Aktenzeichen melden.

        `trockenlauf` geht denselben Weg bis vor das Speichern und legt
        **nichts** an. Ein Aktenzeichen ist dauerhaft -- anders laesst sich die
        Anlage nicht ausprobieren.
        """
        ...

    def eigene_staffeln(self, saison: str, verband: str = "") -> list[dict[str, object]]:
        """Die Staffeln, die diesem Konto gehoeren."""
        ...

    def abbild(self) -> bytes:
        """Die Seite als JPEG, oder leer. Fuers Zusehen, nicht fuers Pruefen."""
        ...

    def schliessen(self) -> None: ...


class DemoLeser:
    """Ein Leser aus dem Gedächtnis, für Tests und den ersten Start.

    Er meldet sich nirgends an und liest nichts — er gibt zurück, was ihm
    mitgegeben wurde. Damit lässt sich der Dienst hochfahren und die ganze
    Kette ansehen, bevor je ein Passwort im Spiel war.
    """

    def __init__(
        self,
        spiele_je_staffel: dict[str, list[Spielzeile]] | None = None,
        mannschaften_je_staffel: dict[str, list[dict[str, object]]] | None = None,
        berichte_je_spiel: dict[str, MatchReport] | None = None,
    ) -> None:
        self._spiele = spiele_je_staffel or {}
        self._mannschaften = mannschaften_je_staffel or {}
        self._berichte = berichte_je_spiel or {}
        #: (Kennung des Berichts, Mannschaft) -> ihr Kader.
        self.kader: dict[tuple[str, str], Kader] = {}
        self.angemeldet_als = ""
        self.geschlossen = False
        self.spieltage = 0
        self.sichtbar = False
        self.mit_einsaetzen = True
        self.freigegeben: list[str] = []
        self.faelle: list[fallanlage.Anlage] = []
        #: Ob der jeweilige Fall ein Trockenlauf war. Dieselbe Laenge wie
        #: `faelle` -- ein Test soll beides nebeneinander lesen koennen.
        self.trockenlaeufe: list[bool] = []
        self._eigene_staffeln: list[dict[str, object]] = []

    def anmelden(self, benutzer: str, passwort: str) -> None:
        # Das Passwort wird bewusst nicht gemerkt: auch ein Demo-Leser soll
        # nicht das Muster vorleben, eines in einem Feld liegen zu lassen.
        self.angemeldet_als = benutzer

    def spiele(self, staffel: Staffelkennung, von: dt.date, bis: dt.date) -> list[Spielzeile]:
        return [
            z
            for z in self._spiele.get(staffel.name, [])
            if z.datum is not None and von <= z.datum <= bis
        ]

    def bericht(self, kennung: str) -> MatchReport | None:
        """Den Bericht, den man ihm mitgegeben hat -- sonst keinen.

        `None` heisst durchgehend: **nicht gelesen**. Einen leeren Bericht
        zurueckzugeben hiesse, einen Spielbericht ohne Karten, ohne
        Bestaetigungen und ohne Vorkommnisse zu behaupten -- und die Regeln
        wuerden ihn pruefen und sauber nennen.
        """
        return self._berichte.get(kennung)

    def einsaetze(
        self,
        kennung: str,
        mannschaft: str,
        heim: bool,
        melde: Callable[[int, int], None] | None = None,
    ) -> Kader | None:
        return self.kader.get((kennung, mannschaft))

    def mannschaften(self, staffel: Staffelkennung, verband: str = "") -> list[dict[str, object]]:
        return self._mannschaften.get(staffel.name, [])

    def abbild(self) -> bytes:
        """Der Demo-Leser hat keine Seite, also auch kein Abbild."""
        return b""

    def eigene_staffeln(self, saison: str, verband: str = "") -> list[dict[str, object]]:
        """Die Staffeln, die ihm mitgegeben wurden -- erfunden wird keine.

        Eine erfundene Staffel waere schlimmer als keine: aus ihr entstuenden
        Spiele, die es nie gab, und aus denen Mahnungen.
        """
        return list(self._eigene_staffeln)

    def freigeben(self, kennung: str) -> tuple[bool, str]:
        """Der Demo-Leser traegt nichts ein und sagt das auch.

        Kein stiller Erfolg: eine Uebertragung, die als erledigt gilt, ohne
        dass jemand bei DFBnet war, ist die schlimmste aller Auskuenfte.
        """
        self.freigegeben.append(kennung)
        return True, "Simuliert — es war kein Browser bei DFBnet"

    def fall_anlegen(
        self, anlage: fallanlage.Anlage, *, trockenlauf: bool = False
    ) -> fallanlage.Ergebnis:
        """Der Demo-Leser eroeffnet kein Verfahren -- und sagt das.

        Auch hier kein stiller Erfolg, und erst recht keiner mit erfundenem
        Aktenzeichen: aus dieser Nummer entstuende die Mail an den
        Sportrichter.
        """
        self.faelle.append(anlage)
        self.trockenlaeufe.append(trockenlauf)
        if trockenlauf:
            return fallanlage.Ergebnis(
                True, "Trockenlauf simuliert — es war kein Browser bei DFBnet"
            )
        return fallanlage.Ergebnis(
            True, "Simuliert — es war kein Browser bei DFBnet", aktenzeichen=""
        )

    def schliessen(self) -> None:
        self.geschlossen = True


# ── Beispieldaten ─────────────────────────────────────────────────────────

#: Vier Vereine, davon eine Spielgemeinschaft und ein Verein mit zweiter
#: Mannschaft -- damit die Oberflaeche zeigen kann, was sie kann: geratene
#: Zuordnung, "pruefen" an der SG, und eine echte Paarung.
_VEREINE = [
    ("SG Gittersee/Coschütz", True),
    ("SV Loschwitz", False),
    ("SV Loschwitz 2", False),
    ("Dresdner SC 1898", False),
]

#: Zwei Befunde, einer davon kritisch und mit Weg -- sonst gibt es in der
#: Oberflaeche nichts zu entscheiden und nichts zu entwerfen.
_BEFUNDE = [
    {
        "regel": "rote_karte",
        "schwere": "kritisch",
        "titel": "Feldverweis auf Dauer",
        "text": "Feldverweis in Minute 71 wegen Tätlichkeit.",
        "person": "Max Müller",
        "weg": "sportgericht",
    },
    {
        "regel": "ordnungsdienst_fehlt",
        "schwere": "warnung",
        "titel": "Ordnungsdienst nicht benannt",
        "text": "Im Spielbericht ist kein Ordnungsdienst eingetragen.",
        "person": "",
        "weg": "mahnung",
    },
]


def _kurz(staffel: str) -> str:
    """Eine kurze, **stabile** Kennung aus dem Staffelnamen.

    Nicht `hash()`: der ist je Prozess anders gesalzen, und derselbe
    Prueflauf haette nach jedem Neustart des Containers andere Kennungen --
    also lauter neue Spiele statt aufgefrischter.
    """
    return hashlib.sha256(staffel.encode()).hexdigest()[:4]


class BeispielLeser(DemoLeser):
    """Ein Leser, der zu jeder Staffel plausible Daten erfindet.

    **Er ist eine Attrappe und sagt das auch:** jedes Spiel traegt eine
    Kennung, die mit ``DEMO-`` anfaengt, und jeder Befund den Hinweis im Text.
    Wer das in der Oberflaeche sieht, weiss, dass niemand bei DFBnet war.

    Wozu er da ist: ohne ihn laesst sich der Weg von "Staffel anlegen" bis
    "freigeben" nirgends durchklicken, ohne einen Verband anzufassen.
    """

    #: So viele Spieltage zurueck. Drei reichen, um eine Liste zu fuellen, und
    #: liegen sicher im voreingestellten Pruefzeitraum von dreissig Tagen.
    SPIELTAGE = 3

    def spiele(self, staffel: Staffelkennung, von: dt.date, bis: dt.date) -> list[Spielzeile]:
        gefunden: list[Spielzeile] = []
        for nummer in range(self.SPIELTAGE):
            # Ein einzelner Tag: jemand sucht ein Spiel wieder (Freigabe,
            # Einsatzuebersicht). Dann stehen dort alle.
            tag = bis if von == bis else bis - dt.timedelta(days=7 * nummer)
            if tag < von:
                break
            heim, gast = _VEREINE[nummer % 2][0], _VEREINE[(nummer % 2) + 2][0]
            gefunden.append(
                Spielzeile(
                    dfbnet_id=f"DEMO-{_kurz(staffel.name)}-{nummer + 1}",
                    datum=tag,
                    heim=heim,
                    gast=gast,
                    ergebnis=f"{nummer + 1} : {nummer}",
                    status="freigegeben",
                )
            )
        return gefunden

    def einsaetze(
        self,
        kennung: str,
        mannschaft: str,
        heim: bool,
        melde: Callable[[int, int], None] | None = None,
    ) -> Kader | None:
        kader = einsatz_beispiel.kader(mannschaft, dt.date.today())
        if melde is not None:
            for i in range(len(kader.spieler)):
                melde(i + 1, len(kader.spieler))
        return kader

    def mannschaften(self, staffel: Staffelkennung, verband: str = "") -> list[dict[str, object]]:
        return [{"name": name, "ist_sg": ist_sg} for name, ist_sg in _VEREINE]

    @staticmethod
    def befunde_zu(zeile: Spielzeile) -> list[dict[str, object]]:
        """Nur am ersten Spiel, und deutlich als Attrappe gekennzeichnet.

        An jedem Spiel waere die Warteschlange voller Arbeit, die es nicht
        gibt -- und der Unterschied zwischen "geprueft und sauber" und
        "geprueft und auffaellig" waere nicht mehr zu sehen.
        """
        if not zeile.dfbnet_id.endswith("-1"):
            return []
        return [
            {**befund, "mannschaft": zeile.heim, "text": f"{befund['text']} (Beispieldaten)"}
            for befund in _BEFUNDE
        ]
