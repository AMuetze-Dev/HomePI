"""Kreuzwort zu zweit.

Ein kleines Kreuzwortgitter, das beide gemeinsam fuellen. Der Haken: Jeder
sieht nur die Haelfte der Hinweise - die andere Haelfte steht beim anderen.
Also muss man reden: "Was ist bei dir 4 senkrecht?"

Das Gitter entsteht beim Start aus einer festen Wortliste: Woerter werden
so lange quer ueber schon liegende gelegt, wie sie in ein kleines Feld
passen und nach den ueblichen Regeln niemanden beruehren, den sie nicht
kreuzen. Umlaute schreibt die Liste aus (AE, OE, UE) - so tippt es sich auf
jedem Handy gleich.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug

#: Hoechstens so breit und hoch - damit es auf ein Handy passt.
GRENZE = 11
ZIEL = 10
MINDESTENS = 8

WOERTER: tuple[tuple[str, str], ...] = (
    ("APFEL", "Fällt nicht weit vom Stamm"),
    ("BANANE", "Krumme gelbe Frucht"),
    ("BIRNE", "Obst und Leuchtmittel"),
    ("KIRSCHE", "Rote Steinfrucht am Stiel"),
    ("ZITRONE", "Saure gelbe Frucht"),
    ("TOMATE", "Rotes Gemüse, eigentlich eine Beere"),
    ("GURKE", "Grün, auch sauer eingelegt"),
    ("KAROTTE", "Orangefarbene Wurzel"),
    ("ZWIEBEL", "Bringt beim Schneiden zum Weinen"),
    ("KARTOFFEL", "Knolle für Pommes"),
    ("BROT", "Kommt frisch vom Bäcker"),
    ("BUTTER", "Streichfett aus Sahne"),
    ("HONIG", "Süßes von der Biene"),
    ("SUPPE", "Wird mit dem Löffel gegessen"),
    ("NUDEL", "Spaghetti ist eine"),
    ("PIZZA", "Italienischer Fladen mit Belag"),
    ("KUCHEN", "Gibt es nachmittags zum Kaffee"),
    ("TORTE", "Kuchen in mehreren Stockwerken"),
    ("KAFFEE", "Schwarzer Wachmacher"),
    ("TEE", "Aufgegossene Blätter"),
    ("MILCH", "Weißes Getränk von der Kuh"),
    ("WASSER", "H2O"),
    ("SALZ", "Würzt und kommt aus dem Meer"),
    ("PFEFFER", "Scharfes Gewürz, schwarz oder weiß"),
    ("ZUCKER", "Süßt den Kaffee"),
    ("HUND", "Bellender Freund"),
    ("KATZE", "Schnurrt und miaut"),
    ("MAUS", "Nagetier und Computerzubehör"),
    ("PFERD", "Reittier"),
    ("ESEL", "Grauer Lastenträger"),
    ("SCHAF", "Liefert Wolle"),
    ("ZIEGE", "Meckert und klettert gern"),
    ("ELEFANT", "Großes Tier mit Rüssel"),
    ("GIRAFFE", "Hat einen sehr langen Hals"),
    ("TIGER", "Gestreifte Großkatze"),
    ("ZEBRA", "Gestreiftes Pferd"),
    ("AFFE", "Turnt im Dschungel"),
    ("PINGUIN", "Frackträger im Eis"),
    ("DELFIN", "Kluger Meeressäuger"),
    ("WAL", "Größtes Tier der Welt"),
    ("HAI", "Raubfisch mit Rückenflosse"),
    ("ADLER", "Greifvogel und Wappentier"),
    ("EULE", "Vogel der Nacht"),
    ("SPATZ", "Kleiner frecher Vogel"),
    ("TAUBE", "Friedensvogel"),
    ("SCHWAN", "Weißer Wasservogel mit langem Hals"),
    ("ENTE", "Quakt auf dem Teich"),
    ("FROSCH", "Wird im Märchen zum Prinzen"),
    ("SCHNECKE", "Trägt ihr Haus auf dem Rücken"),
    ("BIENE", "Fleißige Honigsammlerin"),
    ("AMEISE", "Krabbelt in Scharen zum Haufen"),
    ("IGEL", "Stacheliger Gartenbesucher"),
    ("HASE", "Langohr zu Ostern"),
    ("FUCHS", "Schlau und rot"),
    ("WOLF", "Heult den Mond an"),
    ("DACHS", "Gräbt sich einen Bau im Wald"),
    ("OTTER", "Schwimmt gern auf dem Rücken"),
    ("KROKODIL", "Reptil mit großem Maul"),
    ("SCHLANGE", "Kriecht ohne Beine; auch an der Kasse"),
    ("HAUS", "Darin wohnt man"),
    ("DACH", "Oben auf dem Haus"),
    ("FENSTER", "Glas in der Wand"),
    ("TREPPE", "Führt nach oben"),
    ("KELLER", "Raum unter dem Haus"),
    ("GARTEN", "Beete und Rasen hinterm Haus"),
    ("BETT", "Darin schläft man"),
    ("SOFA", "Couch"),
    ("LAMPE", "Spendet Licht"),
    ("SPIEGEL", "Zeigt dein Bild"),
    ("KISSEN", "Weich unter dem Kopf"),
    ("DECKE", "Wärmt im Bett"),
    ("TISCH", "Daran wird gegessen"),
    ("STUHL", "Sitzmöbel mit Lehne"),
    ("REGAL", "Darauf stehen Bücher"),
    ("UHR", "Zeigt die Zeit"),
    ("SCHERE", "Schneidet Papier"),
    ("NADEL", "Zum Nähen"),
    ("FADEN", "Rot und leicht zu verlieren"),
    ("BUCH", "Hat Seiten zum Lesen"),
    ("BRIEF", "Kommt im Umschlag"),
    ("KARTE", "Zum Spielen oder zum Wandern"),
    ("STIFT", "Zum Schreiben"),
    ("PAPIER", "Darauf schreibt man"),
    ("SONNE", "Unser Stern am Tag"),
    ("MOND", "Leuchtet nachts"),
    ("STERN", "Funkelt am Himmel"),
    ("REGEN", "Fällt aus Wolken"),
    ("SCHNEE", "Weiß und kalt im Winter"),
    ("WOLKE", "Schwebt am Himmel"),
    ("WIND", "Bläst und weht"),
    ("GEWITTER", "Blitz und Donner"),
    ("NEBEL", "Trübt die Sicht"),
    ("EIS", "Gefrorenes Wasser, auch Nachtisch"),
    ("MEER", "Großes Salzwasser"),
    ("INSEL", "Rundherum Wasser"),
    ("STRAND", "Sand am Meer"),
    ("BERG", "Hat einen Gipfel"),
    ("TAL", "Liegt zwischen zwei Bergen"),
    ("FLUSS", "Fließt ins Meer"),
    ("WALD", "Viele Bäume"),
    ("WIESE", "Grün mit Blumen"),
    ("BLUME", "Blüht im Garten"),
    ("ROSE", "Blume mit Dornen"),
    ("TULPE", "Blume aus Holland"),
    ("BAUM", "Hat Stamm und Krone"),
    ("BLATT", "Grün am Ast oder weiß im Drucker"),
    ("WURZEL", "Hält die Pflanze im Boden"),
    ("STADT", "Größer als ein Dorf"),
    ("DORF", "Kleine Siedlung auf dem Land"),
    ("STRASSE", "Darauf fahren Autos"),
    ("BAHNHOF", "Hier halten Züge"),
    ("AUTO", "Fahrzeug mit vier Rädern"),
    ("BUS", "Fährt nach Fahrplan"),
    ("ZUG", "Fährt auf Schienen"),
    ("FAHRRAD", "Zwei Räder und Pedale"),
    ("SCHIFF", "Fährt übers Meer"),
    ("FLUGZEUG", "Hebt am Flughafen ab"),
    ("RAKETE", "Fliegt ins All"),
    ("BALLON", "Mit Luft gefüllt"),
    ("KOFFER", "Kommt mit auf die Reise"),
    ("URLAUB", "Freie Tage zum Verreisen"),
    ("ZELT", "Schlafen beim Camping"),
    ("FERIEN", "Schulfreie Zeit"),
    ("MUSIK", "Kommt aus dem Radio"),
    ("GITARRE", "Instrument mit sechs Saiten"),
    ("KLAVIER", "Schwarze und weiße Tasten"),
    ("TROMMEL", "Wird geschlagen"),
    ("GEIGE", "Wird mit dem Bogen gestrichen"),
    ("LIED", "Wird gesungen"),
    ("TANZ", "Bewegung zur Musik"),
    ("FILM", "Läuft im Kino"),
    ("KINO", "Großer Saal mit Leinwand"),
    ("THEATER", "Bühne mit Schauspielern"),
    ("BILD", "Hängt an der Wand"),
    ("FARBE", "Rot, Blau oder Grün"),
    ("ROT", "Farbe der Liebe"),
    ("BLAU", "Farbe des Himmels"),
    ("GELB", "Farbe der Zitrone"),
    ("SCHWARZ", "Farbe der Nacht"),
    ("WEISS", "Farbe des Schnees"),
    ("HERZ", "Schlägt in der Brust"),
    ("HAND", "Hat fünf Finger"),
    ("FUSS", "Steckt im Schuh"),
    ("NASE", "Zum Riechen"),
    ("OHR", "Zum Hören"),
    ("AUGE", "Zum Sehen"),
    ("MUND", "Zum Sprechen"),
    ("ZAHN", "Zum Beißen"),
    ("HAAR", "Wächst auf dem Kopf"),
    ("ARZT", "Hilft bei Krankheit"),
    ("LEHRER", "Unterrichtet in der Schule"),
    ("KOCH", "Arbeitet am Herd"),
    ("BAUER", "Arbeitet auf dem Hof"),
    ("PILOT", "Fliegt das Flugzeug"),
    ("POLIZEI", "Erreicht man unter 110"),
    ("SCHULE", "Dort lernt man lesen"),
    ("FREUND", "Vertrauter Mensch"),
    ("LIEBE", "Das größte Gefühl"),
    ("KUSS", "Zärtlich mit den Lippen"),
    ("HOCHZEIT", "Ja-Wort vor dem Altar"),
    ("FEST", "Feier"),
    ("GESCHENK", "Wird verpackt überreicht"),
    ("KERZE", "Brennt am Docht"),
    ("WINTER", "Kalte Jahreszeit"),
    ("SOMMER", "Heiße Jahreszeit"),
    ("HERBST", "Die Blätter fallen"),
    ("MONTAG", "Erster Tag der Woche"),
    ("SONNTAG", "Ruhetag"),
    ("ABEND", "Nach dem Tag"),
    ("NACHT", "Die dunklen Stunden"),
    ("MORGEN", "Früh am Tag"),
    ("SPIEL", "Macht zu zweit Spaß"),
    ("BALL", "Rund und rollt"),
    ("PUZZLE", "Viele Teile ergeben ein Bild"),
    ("KRIMI", "Spannende Tätersuche"),
    ("DETEKTIV", "Löst Fälle"),
    ("SCHATZ", "Wird gesucht und gefunden; auch ein Kosename"),
    ("KRONE", "Trägt der König"),
    ("RITTER", "Kämpft in Rüstung"),
    ("DRACHE", "Speit Feuer"),
    ("HEXE", "Reitet auf dem Besen"),
    ("ZAUBER", "Magie"),
    ("PIRAT", "Segelt unter der Totenkopfflagge"),
)
_HINWEIS = dict(WOERTER)


class Wort(BaseModel):
    wort: str
    nummer: int
    x: int
    y: int
    richtung: Literal["waagrecht", "senkrecht"]
    #: Wer den Hinweis sieht.
    sitz: int


def zellen(w: Wort, breite: int) -> list[int]:
    dx, dy = (1, 0) if w.richtung == "waagrecht" else (0, 1)
    return [(w.y + i * dy) * breite + w.x + i * dx for i in range(len(w.wort))]


# --------------------------------------------------------------- Erzeugen

_Lage = tuple[int, int, Literal["waagrecht", "senkrecht"]]


def _passt(
    gitter: dict[tuple[int, int], tuple[str, set[str]]], wort: str, lage: _Lage
) -> int | None:
    """Wie viele Kreuzungen - oder ``None``, wenn das Wort dort nicht liegen darf."""
    x, y, r = lage
    dx, dy = (1, 0) if r == "waagrecht" else (0, 1)
    if (x - dx, y - dy) in gitter or (x + len(wort) * dx, y + len(wort) * dy) in gitter:
        return None
    kreuzungen = 0
    for i, b in enumerate(wort):
        p = (x + i * dx, y + i * dy)
        if p in gitter:
            buchstabe, richtungen = gitter[p]
            if buchstabe != b or r in richtungen:
                return None
            kreuzungen += 1
        elif (p[0] + dy, p[1] + dx) in gitter or (p[0] - dy, p[1] - dx) in gitter:
            return None
    if kreuzungen == 0 or kreuzungen == len(wort):
        return None
    xs = [p[0] for p in gitter] + [x, x + (len(wort) - 1) * dx]
    ys = [p[1] for p in gitter] + [y, y + (len(wort) - 1) * dy]
    if max(xs) - min(xs) >= GRENZE or max(ys) - min(ys) >= GRENZE:
        return None
    return kreuzungen


def _lege(gitter: dict[tuple[int, int], tuple[str, set[str]]], wort: str, lage: _Lage) -> None:
    x, y, r = lage
    dx, dy = (1, 0) if r == "waagrecht" else (0, 1)
    for i, b in enumerate(wort):
        p = (x + i * dx, y + i * dy)
        gitter.setdefault(p, (b, set()))[1].add(r)


def _versuch(zufall: random.Random) -> list[tuple[str, _Lage]]:
    vorrat = [w for w, _ in WOERTER]
    zufall.shuffle(vorrat)
    erstes = next(w for w in vorrat if len(w) >= 6)
    vorrat.remove(erstes)
    gitter: dict[tuple[int, int], tuple[str, set[str]]] = {}
    gelegt: list[tuple[str, _Lage]] = [(erstes, (0, 0, "waagrecht"))]
    _lege(gitter, erstes, gelegt[0][1])
    for wort in vorrat:
        if len(gelegt) >= ZIEL:
            break
        moeglich: list[tuple[int, _Lage]] = []
        for (px, py), (b, richtungen) in list(gitter.items()):
            if len(richtungen) != 1:
                continue
            r: Literal["waagrecht", "senkrecht"] = (
                "senkrecht" if "waagrecht" in richtungen else "waagrecht"
            )
            for i, c in enumerate(wort):
                if c != b:
                    continue
                lage: _Lage = (px - i, py, r) if r == "waagrecht" else (px, py - i, r)
                k = _passt(gitter, wort, lage)
                if k is not None:
                    moeglich.append((k, lage))
        if moeglich:
            beste = max(k for k, _ in moeglich)
            lage = zufall.choice([lg for k, lg in moeglich if k == beste])
            _lege(gitter, wort, lage)
            gelegt.append((wort, lage))
    return gelegt


def gitter_erzeugen(zufall: random.Random) -> tuple[int, int, list[Wort]]:
    while True:
        gelegt = _versuch(zufall)
        if len(gelegt) >= MINDESTENS:
            break
    x0 = min(lg[0] for _, lg in gelegt)
    y0 = min(lg[1] for _, lg in gelegt)
    breite = max(lg[0] + (len(w) - 1 if lg[2] == "waagrecht" else 0) for w, lg in gelegt) - x0 + 1
    hoehe = max(lg[1] + (len(w) - 1 if lg[2] == "senkrecht" else 0) for w, lg in gelegt) - y0 + 1
    starts = sorted({(lg[1] - y0, lg[0] - x0) for _, lg in gelegt})
    nummer = {s: i + 1 for i, s in enumerate(starts)}
    woerter = sorted(
        (
            Wort(
                wort=w,
                nummer=nummer[(lg[1] - y0, lg[0] - x0)],
                x=lg[0] - x0,
                y=lg[1] - y0,
                richtung=lg[2],
                sitz=1,
            )
            for w, lg in gelegt
        ),
        key=lambda w: (w.richtung != "waagrecht", w.nummer),
    )
    seiten = [1, 2] * len(woerter)
    zufall.shuffle(reihenfolge := list(range(len(woerter))))
    for k, i in enumerate(reihenfolge):
        woerter[i].sitz = seiten[k]
    return breite, hoehe, woerter


# ------------------------------------------------------------------- Spiel


class KreuzZustand(BaseModel):
    breite: int
    hoehe: int
    woerter: list[Wort]
    felder: list[str]
    von: list[int]
    aufgedeckt: bool = False


class Eintragen(BaseModel):
    art: Literal["wort"]
    wort: int = Field(ge=0)
    text: str = Field(max_length=40)


class Leeren(BaseModel):
    art: Literal["leeren"]
    wort: int = Field(ge=0)


class Buchstabe(BaseModel):
    """Ein Feld direkt im Gitter - so tippt man ein Kreuzworträtsel."""

    art: Literal["buchstabe"]
    feld: int = Field(ge=0)
    #: Leer radiert das Feld aus.
    zeichen: str = Field(max_length=1)


_ZUG: TypeAdapter[Eintragen | Leeren | Buchstabe] = TypeAdapter(Eintragen | Leeren | Buchstabe)


class KreuzWortSicht(BaseModel):
    nummer: int
    x: int
    y: int
    richtung: Literal["waagrecht", "senkrecht"]
    laenge: int
    sitz: int
    #: Nur fuer den, der ihn hat - am Ende fuer alle.
    hinweis: str | None
    richtig: bool


class KreuzSicht(BaseModel):
    spiel: Literal["kreuzwort"] = "kreuzwort"
    breite: int
    hoehe: int
    #: ``None`` ist ein schwarzes Feld, ``""`` ein leeres.
    felder: list[str | None]
    von: list[int]
    woerter: list[KreuzWortSicht]
    #: Erst am Ende.
    loesung: list[str | None] | None


_ERSETZEN = {"Ä": "AE", "Ö": "OE", "Ü": "UE", "ß": "SS", "ẞ": "SS"}


def _normal(text: str) -> str:
    t = text.strip().upper()
    for a, b in _ERSETZEN.items():
        t = t.replace(a, b)
    return t


def _richtig(z: KreuzZustand, w: Wort) -> bool:
    return all(z.felder[i] == b for i, b in zip(zellen(w, z.breite), w.wort, strict=True))


def _buchstabe(zustand: KreuzZustand, sitz: int, z_: Buchstabe) -> KreuzZustand:
    zeichen = z_.zeichen.upper()
    if zeichen and not "A" <= zeichen <= "Z":
        raise Regelverstoss("Nur ein Buchstabe von A bis Z.")
    if not any(z_.feld in zellen(w, zustand.breite) for w in zustand.woerter):
        raise Regelverstoss("Das Feld ist schwarz.")
    if zustand.felder[z_.feld] == zeichen:
        return zustand
    if any(_richtig(zustand, w) and z_.feld in zellen(w, zustand.breite) for w in zustand.woerter):
        raise Regelverstoss("Das Feld gehört zu einem fertigen Wort.")
    z = zustand.model_copy(deep=True)
    z.felder[z_.feld] = zeichen
    z.von[z_.feld] = sitz if zeichen else 0
    return z


class Kreuzwort(Spiel[KreuzZustand]):
    kennung: ClassVar[str] = "kreuzwort"
    titel: ClassVar[str] = "Kreuzwort zu zweit"
    familie = "raten"
    beschreibung: ClassVar[str] = "Jeder sieht nur die Hälfte der Hinweise."
    ziel: ClassVar[str] = "Gemeinsam alle Wörter finden."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder sieht nur die Hälfte der Hinweise - die andere hat der Mitspieler.",
        (
            "Tipp ein Feld an und schreib los - jeder Buchstabe landet sofort im Gitter."
            " Noch ein Tipp auf dasselbe Feld wechselt zwischen waagrecht und senkrecht."
        ),
        "Ä, Ö und Ü werden zu AE, OE und UE. Die Rücktaste radiert.",
        "Sprecht euch ab: Gemeinsame Buchstaben helfen beiden.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = KreuzZustand
    modus = "gemeinsam"

    def neu(self, beginner: int, zufall: random.Random) -> KreuzZustand:
        breite, hoehe, woerter = gitter_erzeugen(zufall)
        return KreuzZustand(
            breite=breite,
            hoehe=hoehe,
            woerter=woerter,
            felder=[""] * (breite * hoehe),
            von=[0] * (breite * hoehe),
        )

    def ergebnis(self, zustand: KreuzZustand) -> Ergebnis | None:
        if all(_richtig(zustand, w) for w in zustand.woerter):
            return Ergebnis(
                gewinner=None, grund="Alle Wörter gefunden", gemeinsam=True, geschafft=True
            )
        if zustand.aufgedeckt:
            return Ergebnis(gewinner=None, grund="Aufgelöst", gemeinsam=True)
        return None

    def am_zug(self, zustand: KreuzZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({1, 2})

    def aufloesen(self, zustand: KreuzZustand) -> KreuzZustand:
        return zustand.model_copy(update={"aufgedeckt": True})

    def ziehen(
        self, zustand: KreuzZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> KreuzZustand:
        z_ = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Das Rätsel ist vorbei.")
        if isinstance(z_, Buchstabe):
            return _buchstabe(zustand, sitz, z_)
        if z_.wort >= len(zustand.woerter):
            raise Regelverstoss("Dieses Wort gibt es nicht.")
        z = zustand.model_copy(deep=True)
        w = z.woerter[z_.wort]
        felder = zellen(w, z.breite)
        if isinstance(z_, Leeren):
            # Was zu einem fertigen Kreuzwort gehoert, bleibt stehen.
            fest = {
                i for v in z.woerter if v is not w and _richtig(z, v) for i in zellen(v, z.breite)
            }
            for i in felder:
                if i not in fest:
                    z.felder[i] = ""
                    z.von[i] = 0
            return z
        text = _normal(z_.text)
        if len(text) != len(w.wort):
            raise Regelverstoss(f"Das Wort hat {len(w.wort)} Buchstaben.")
        if not all(c == "?" or "A" <= c <= "Z" for c in text):
            raise Regelverstoss("Nur Buchstaben - ein ? lässt ein Feld, wie es ist.")
        for i, c in zip(felder, text, strict=True):
            if c != "?" and z.felder[i] != c:
                z.felder[i] = c
                z.von[i] = sitz
        return z

    def sicht(self, zustand: KreuzZustand, sitz: int | None) -> KreuzSicht:
        vorbei = self.ergebnis(zustand) is not None
        belegt: set[int] = set()
        loesung: list[str | None] = [None] * (zustand.breite * zustand.hoehe)
        for w in zustand.woerter:
            for i, b in zip(zellen(w, zustand.breite), w.wort, strict=True):
                belegt.add(i)
                loesung[i] = b
        return KreuzSicht(
            breite=zustand.breite,
            hoehe=zustand.hoehe,
            felder=[f if i in belegt else None for i, f in enumerate(zustand.felder)],
            von=zustand.von,
            woerter=[
                KreuzWortSicht(
                    nummer=w.nummer,
                    x=w.x,
                    y=w.y,
                    richtung=w.richtung,
                    laenge=len(w.wort),
                    sitz=w.sitz,
                    hinweis=_HINWEIS[w.wort] if vorbei or w.sitz == sitz else None,
                    richtig=_richtig(zustand, w),
                )
                for w in zustand.woerter
            ],
            loesung=loesung if vorbei else None,
        )


KREUZWORT = Kreuzwort()
