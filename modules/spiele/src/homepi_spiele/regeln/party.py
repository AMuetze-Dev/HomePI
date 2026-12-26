"""Begriffe und Zeichnen - die Partyspiele.

Einer erklärt (oder malt) gegen die Uhr, sein Partner rät. Das Wort steht
nur auf dem Handy dessen, der erklärt, und bei den Gegnern, die aufpassen,
dass nicht geschummelt wird - nie auf der Tafel, die der Ratende sieht.
Ob richtig geraten ist, tippt der Erklärer; er kann auch passen.

Zu viert: 1 und 3 gegen 2 und 4, reihum erklärt jeder zweimal. Zu zweit:
abwechselnd, die Punkte zählen gemeinsam.

Die Uhr kommt vom Server (``zeitgebunden``). Was nach Ablauf noch getippt
wird, zählt nicht mehr - es beendet die Runde.
"""

from __future__ import annotations

import datetime as dt
import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Modus, Regelverstoss, Spiel, lies_zug

WOERTER: tuple[str, ...] = (
    # Zuhause
    "Kühlschrank",
    "Bügeleisen",
    "Staubsauger",
    "Badewanne",
    "Wecker",
    "Treppe",
    "Briefkasten",
    "Kissen",
    "Fernbedienung",
    "Spülmaschine",
    "Gießkanne",
    "Teppich",
    "Kerze",
    "Toaster",
    "Schlüssel",
    "Regenschirm",
    "Waschmaschine",
    "Hausschuh",
    "Bilderrahmen",
    "Steckdose",
    "Dachboden",
    "Keller",
    "Kleiderbügel",
    "Zahnbürste",
    # Draußen und unterwegs
    "Leuchtturm",
    "Spielplatz",
    "Bahnhof",
    "Tankstelle",
    "Ampel",
    "Zebrastreifen",
    "Kreisverkehr",
    "Wohnmobil",
    "Fahrradhelm",
    "Schlitten",
    "Rutsche",
    "Karussell",
    "Hängematte",
    "Lagerfeuer",
    "Zelt",
    "Wanderweg",
    "Sandburg",
    "Strandkorb",
    "Seilbahn",
    "Flughafen",
    "Koffer",
    "Reisepass",
    "Stau",
    "Parkhaus",
    # Tiere
    "Giraffe",
    "Pinguin",
    "Krokodil",
    "Igel",
    "Eichhörnchen",
    "Fledermaus",
    "Schnecke",
    "Delfin",
    "Känguru",
    "Papagei",
    "Marienkäfer",
    "Regenwurm",
    "Eisbär",
    "Kamel",
    "Qualle",
    "Hamster",
    "Elefant",
    "Spinne",
    "Storch",
    "Biene",
    # Essen und Trinken
    "Pfannkuchen",
    "Spaghetti",
    "Brezel",
    "Popcorn",
    "Zuckerwatte",
    "Wassermelone",
    "Knoblauch",
    "Lebkuchen",
    "Pommes",
    "Kaugummi",
    "Müsli",
    "Sauerkraut",
    "Schokolade",
    "Honig",
    "Zitrone",
    "Raclette",
    "Weihnachtsplätzchen",
    "Kakao",
    # Berufe und Menschen
    "Feuerwehr",
    "Bäcker",
    "Zahnarzt",
    "Pilot",
    "Briefträger",
    "Schornsteinfeger",
    "Gärtner",
    "Zauberer",
    "Astronaut",
    "Schiedsrichter",
    "Friseur",
    "Kellner",
    "Polizist",
    "Lehrerin",
    "Hebamme",
    "Detektiv",
    "Clown",
    "Ritter",
    # Freizeit
    "Fußball",
    "Trampolin",
    "Schwimmbad",
    "Kino",
    "Zirkus",
    "Achterbahn",
    "Puzzle",
    "Schach",
    "Karaoke",
    "Gitarre",
    "Schlagzeug",
    "Geburtstag",
    "Picknick",
    "Flohmarkt",
    "Schneemann",
    "Drachen",
    "Seifenblase",
    "Kreide",
    "Bowling",
    "Minigolf",
    "Ostereier",
    "Adventskalender",
    "Silvester",
    "Hochzeit",
    # Dinge und Technik
    "Handy",
    "Kopfhörer",
    "Taschenlampe",
    "Fernglas",
    "Kompass",
    "Lupe",
    "Batterie",
    "Drucker",
    "Fotoapparat",
    "Roboter",
    "Rakete",
    "Hubschrauber",
    "U-Boot",
    "Traktor",
    "Bagger",
    "Kran",
    "Windrad",
    "Solarzelle",
    # Natur und Wetter
    "Regenbogen",
    "Gewitter",
    "Vulkan",
    "Wasserfall",
    "Wüste",
    "Gletscher",
    "Sonnenfinsternis",
    "Nebel",
    "Hagel",
    "Ebbe",
    "Mond",
    "Sternschnuppe",
    "Kaktus",
    "Sonnenblume",
    "Pilz",
    "Tannenzapfen",
    "Herbstlaub",
    "Pfütze",
    # Abstraktes und Gefühle
    "Langeweile",
    "Heimweh",
    "Schluckauf",
    "Muskelkater",
    "Gänsehaut",
    "Lampenfieber",
    "Ohrwurm",
    "Déjà-vu",
    "Mittagsschlaf",
    "Vorfreude",
    "Eifersucht",
    "Geduld",
    "Freundschaft",
    "Geheimnis",
    "Ausrede",
    "Überraschung",
    "Zufall",
    "Wettervorhersage",
)

MALBAR: tuple[str, ...] = (
    "Haus",
    "Baum",
    "Sonne",
    "Mond",
    "Stern",
    "Wolke",
    "Regenbogen",
    "Blume",
    "Katze",
    "Hund",
    "Fisch",
    "Vogel",
    "Schnecke",
    "Schlange",
    "Maus",
    "Elefant",
    "Giraffe",
    "Igel",
    "Spinne",
    "Biene",
    "Schmetterling",
    "Ente",
    "Schwein",
    "Kuh",
    "Auto",
    "Fahrrad",
    "Zug",
    "Schiff",
    "Flugzeug",
    "Rakete",
    "Ballon",
    "Traktor",
    "Apfel",
    "Banane",
    "Birne",
    "Kirsche",
    "Karotte",
    "Eis",
    "Torte",
    "Pizza",
    "Brezel",
    "Ei",
    "Tasse",
    "Gabel",
    "Löffel",
    "Topf",
    "Flasche",
    "Glas",
    "Brille",
    "Hut",
    "Krone",
    "Schuh",
    "Socke",
    "Handschuh",
    "Schal",
    "Regenschirm",
    "Uhr",
    "Schlüssel",
    "Schere",
    "Stift",
    "Buch",
    "Brief",
    "Geschenk",
    "Kerze",
    "Lampe",
    "Stuhl",
    "Tisch",
    "Bett",
    "Tür",
    "Fenster",
    "Leiter",
    "Zaun",
    "Ball",
    "Drachen",
    "Schaukel",
    "Rutsche",
    "Burg",
    "Zelt",
    "Leuchtturm",
    "Brücke",
    "Herz",
    "Blitz",
    "Schneemann",
    "Tannenbaum",
    "Pilz",
    "Kaktus",
    "Berg",
    "Insel",
    "Gitarre",
    "Trommel",
    "Glocke",
    "Anker",
    "Pfeil",
    "Schwert",
    "Roboter",
    "Gespenst",
    "Zahnbürste",
    "Telefon",
    "Fernseher",
    "Kamera",
    "Wal",
    "Krake",
    "Schildkröte",
    "Pinguin",
)

KOORD = Annotated[int, Field(ge=0, le=1000)]
#: Ein Strich: Punkte von 0 bis 1000 in beiden Richtungen, damit Handy und
#: Fernseher dasselbe Bild in ihrer eigenen Größe zeichnen.
Strich = list[tuple[KOORD, KOORD]]
MAX_STRICHE = 300


class RateZustand(BaseModel):
    begriffe: list[str]
    pos: int = 0
    erklaerer: int
    phase: Literal["bereit", "laeuft"] = "bereit"
    frist: dt.datetime | None = None
    #: Teams: Punkte je Team. Zu zweit zählt nur das erste Feld.
    punkte: list[int] = [0, 0]
    #: Abgeschlossene Runden - jede Runde erklärt einer, bis die Uhr abläuft.
    runde: int = 0
    diese_runde: list[tuple[str, bool]] = []
    zuletzt: list[tuple[str, bool]] = []
    striche: list[Strich] = []
    beginner: int


class _MitZeit(BaseModel):
    jetzt: dt.datetime


class StartZug(_MitZeit):
    art: Literal["start"]


class WertungZug(_MitZeit):
    art: Literal["richtig", "passe"]


class ZeitZug(_MitZeit):
    art: Literal["zeit"]


class StrichZug(_MitZeit):
    art: Literal["strich"]
    punkte: Annotated[Strich, Field(min_length=2, max_length=400)]


class LoeschenZug(_MitZeit):
    art: Literal["loeschen"]


_Zug = StartZug | WertungZug | ZeitZug | StrichZug | LoeschenZug
_ZUG: TypeAdapter[_Zug] = TypeAdapter(_Zug)


class RateSicht(BaseModel):
    spiel: Literal["begriffe", "zeichnen"]
    rolle: Literal["erklaeren", "raten", "zuschauen"] | None
    erklaerer: int
    partner: int
    #: Das Wort - nur für den Erklärer und die, die aufpassen.
    begriff: str | None
    phase: Literal["bereit", "laeuft"]
    frist: dt.datetime | None
    sekunden: int
    punkte: list[int]
    runde: int
    runden: int
    diese_runde: list[tuple[str, bool]]
    zuletzt: list[tuple[str, bool]]
    striche: list[Strich]
    team: int | None
    gemeinsam: bool


class _Raten(Spiel[RateZustand]):
    familie = "raten"
    zeitgebunden: ClassVar[bool] = True
    zustand_typ: ClassVar[type[BaseModel]] = RateZustand
    art: ClassVar[Literal["begriffe", "zeichnen"]]
    #: Wie es im Satz heißt: „Die Uhr startet, wer erklärt."
    verb: ClassVar[str]
    woerter: ClassVar[tuple[str, ...]]
    plaetze: ClassVar[int]
    sekunden: ClassVar[int] = 60

    @property
    def runden(self) -> int:
        """Jeder ist zweimal dran - zu zweit dreimal."""
        return 8 if self.plaetze == 4 else 6

    def _partner(self, sitz: int) -> int:
        return (sitz + 1) % 4 + 1 if self.plaetze == 4 else 3 - sitz

    def _team(self, sitz: int) -> int:
        return 1 if self.plaetze == 2 or sitz % 2 else 2

    def neu(self, beginner: int, zufall: random.Random) -> RateZustand:
        begriffe = list(self.woerter)
        zufall.shuffle(begriffe)
        return RateZustand(begriffe=begriffe, erklaerer=beginner, beginner=beginner)

    def ergebnis(self, zustand: RateZustand) -> Ergebnis | None:
        if zustand.runde < self.runden:
            return None
        if self.plaetze == 2:
            n = zustand.punkte[0]
            return Ergebnis(
                gewinner=None,
                grund=f"{n} {'Begriff' if n == 1 else 'Begriffe'} erraten",
                gemeinsam=True,
                geschafft=True,
            )
        a, b = zustand.punkte
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Unentschieden, {a} zu {b}")
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)} Begriffe")

    def am_zug(self, zustand: RateZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.erklaerer})

    def _wort(self, z: RateZustand) -> str:
        return z.begriffe[z.pos % len(z.begriffe)]

    def _weiter(self, z: RateZustand) -> None:
        z.pos += 1
        z.striche = []

    def _runde_aus(self, z: RateZustand) -> None:
        z.zuletzt = [*z.diese_runde, (self._wort(z), False)]
        self._weiter(z)
        z.diese_runde = []
        z.phase, z.frist = "bereit", None
        z.erklaerer = z.erklaerer % self.plaetze + 1
        z.runde += 1

    def ziehen(
        self, zustand: RateZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> RateZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, ZeitZug):
            if z.phase != "laeuft" or z.frist is None or gelesen.jetzt < z.frist:
                raise Regelverstoss("Die Runde läuft noch.")
            self._runde_aus(z)
            return z
        if sitz != z.erklaerer:
            raise Regelverstoss(
                f"Die Uhr startet, wer {self.verb}."
                if isinstance(gelesen, StartZug)
                else f"Nur wer {self.verb}, kann das."
            )
        if isinstance(gelesen, StartZug):
            if z.phase == "laeuft":
                raise Regelverstoss("Die Uhr läuft schon.")
            z.phase = "laeuft"
            z.frist = gelesen.jetzt + dt.timedelta(seconds=self.sekunden)
            return z
        if z.phase != "laeuft" or z.frist is None:
            raise Regelverstoss("Erst die Uhr starten.")
        if gelesen.jetzt >= z.frist:
            # Zu spät - das zählt nicht mehr, die Runde ist vorbei.
            self._runde_aus(z)
            return z
        if isinstance(gelesen, WertungZug):
            richtig = gelesen.art == "richtig"
            z.diese_runde.append((self._wort(z), richtig))
            if richtig:
                z.punkte[self._team(sitz) - 1] += 1
            self._weiter(z)
        elif isinstance(gelesen, StrichZug):
            if self.art != "zeichnen":
                raise Regelverstoss("Bei Begriffe wird erklärt, nicht gemalt.")
            if len(z.striche) >= MAX_STRICHE:
                raise Regelverstoss("Das Blatt ist voll - erst wegwischen.")
            z.striche.append(gelesen.punkte)
        else:
            z.striche = []
        return z

    def sicht(self, zustand: RateZustand, sitz: int | None) -> RateSicht:
        e = zustand.erklaerer
        partner = self._partner(e)
        rolle: Literal["erklaeren", "raten", "zuschauen"] | None
        if sitz is None:
            rolle = None
        elif sitz == e:
            rolle = "erklaeren"
        elif sitz == partner or self.plaetze == 2:
            rolle = "raten"
        else:
            rolle = "zuschauen"
        zeigen = zustand.phase == "laeuft" and rolle in ("erklaeren", "zuschauen")
        return RateSicht(
            spiel=self.art,
            rolle=rolle,
            erklaerer=e,
            partner=partner,
            begriff=self._wort(zustand) if zeigen else None,
            phase=zustand.phase,
            frist=zustand.frist,
            sekunden=self.sekunden,
            punkte=zustand.punkte,
            runde=zustand.runde,
            runden=self.runden,
            diese_runde=zustand.diese_runde,
            zuletzt=zustand.zuletzt,
            striche=zustand.striche,
            team=self._team(sitz) if sitz and self.plaetze == 4 else None,
            gemeinsam=self.plaetze == 2,
        )


_ABLAUF_GEMEINSAM = (
    "Wer dran ist, startet die Uhr: eine Minute.",
    "Auf seinem Handy steht ein Wort - der andere rät.",
    "Geraten? Auf „Richtig“ tippen, und das nächste Wort kommt. Zu schwer? Passen.",
    "Dann ist der andere dran. Jeder Begriff zählt für euch beide.",
)
_ABLAUF_TEAMS = (
    "1 und 3 spielen gegen 2 und 4. Wer dran ist, startet die Uhr: eine Minute.",
    "Das Wort sehen der Erklärer und die Gegner - die passen auf. Der Partner rät.",
    "Geraten? Auf „Richtig“ tippen, und das nächste Wort kommt. Zu schwer? Passen.",
    "Reihum ist jeder zweimal dran. Mehr erratene Begriffe gewinnen.",
)


class Begriffe(_Raten):
    kennung: ClassVar[str] = "begriffe"
    titel: ClassVar[str] = "Begriffe"
    modus: ClassVar[Modus] = "teams"
    art = "begriffe"
    verb = "erklärt"
    woerter = WOERTER
    plaetze = 4
    beschreibung: ClassVar[str] = "Umschreiben, ohne das Wort zu sagen - eine Minute lang."
    ziel: ClassVar[str] = "Mit deinem Team die meisten Begriffe erraten."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF_TEAMS,
        "Verboten: das Wort selbst, Teile davon, Zeigen und Geräusche.",
    )


class BegriffeZuZweit(Begriffe):
    kennung: ClassVar[str] = "begriffezwei"
    titel: ClassVar[str] = "Begriffe zu zweit"
    modus: ClassVar[Modus] = "gemeinsam"
    plaetze = 2
    ziel: ClassVar[str] = "Zusammen so viele Begriffe erraten wie möglich."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF_GEMEINSAM,
        "Verboten: das Wort selbst, Teile davon, Zeigen und Geräusche.",
    )


class Zeichnen(_Raten):
    kennung: ClassVar[str] = "zeichnen"
    titel: ClassVar[str] = "Zeichnen und raten"
    modus: ClassVar[Modus] = "teams"
    art = "zeichnen"
    verb = "malt"
    woerter = MALBAR
    plaetze = 4
    sekunden = 75
    beschreibung: ClassVar[str] = "Auf dem Handy malen, auf dem Fernseher raten."
    ziel: ClassVar[str] = "Mit deinem Team die meisten Bilder erraten."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF_TEAMS,
        "Gemalt wird mit dem Finger, das Bild erscheint sofort auf dem Fernseher.",
        "Keine Buchstaben und keine Zahlen malen.",
    )


class ZeichnenZuZweit(Zeichnen):
    kennung: ClassVar[str] = "zeichnenzwei"
    titel: ClassVar[str] = "Zeichnen zu zweit"
    modus: ClassVar[Modus] = "gemeinsam"
    plaetze = 2
    ziel: ClassVar[str] = "Zusammen so viele Bilder erraten wie möglich."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF_GEMEINSAM,
        "Gemalt wird mit dem Finger, das Bild erscheint sofort auf dem Fernseher.",
        "Keine Buchstaben und keine Zahlen malen.",
    )


BEGRIFFE = Begriffe()
BEGRIFFE_ZU_ZWEIT = BegriffeZuZweit()
ZEICHNEN = Zeichnen()
ZEICHNEN_ZU_ZWEIT = ZeichnenZuZweit()
