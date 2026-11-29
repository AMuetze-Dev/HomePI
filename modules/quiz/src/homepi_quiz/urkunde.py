"""Die Urkunde zum Mitnehmen - eine Seite je Spieler, als PDF.

Rein im Sinne der Schichten: Daten hinein, Bytes heraus, keine Datenbank.
Gezeichnet wird mit ReportLab direkt auf die Seite, ohne HTML-Umweg: Medaille,
Rahmen und Punktreihe sind Vektoren und bleiben beim Drucken scharf.

Schrift ist Helvetica aus dem PDF-Grundbestand - jeder Betrachter hat sie,
nichts muss eingebettet werden, und sie traegt eine ruhige, hochwertige
Typografie. Ihr Zeichensatz ist Windows-1252: Umlaute, „deutsche“
Anfuehrungszeichen und Gedankenstriche gehen; was darueber hinausgeht (Ł,
Emoji), macht :func:`druckbar` lesbar, statt Kaestchen zu drucken.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

Verlauf = Literal["richtig", "falsch", "offen"]


@dataclass(frozen=True, slots=True)
class Blockzeile:
    titel: str
    punkte: int
    rang: int
    von: int


@dataclass(frozen=True, slots=True)
class UrkundenDaten:
    quiz: str
    datum: dt.date
    code: str
    name: str
    team: str | None
    platz: int
    von: int
    punkte: int
    richtig: int
    gespielt: int
    serie: int
    beste_kategorie: str | None
    joker: int
    verlauf: Sequence[Verlauf] = field(default_factory=list)
    bloecke: Sequence[Blockzeile] = field(default_factory=list)


# ------------------------------------------------------------------ Worte


def titel(platz: int, von: int) -> str:
    if platz == 1:
        return "Champion des Abends"
    if platz == 2:
        return "Silber"
    if platz == 3:
        return "Bronze"
    if platz == von:
        return "Tapfer bis zur letzten Frage"
    return f"Platz {platz}"


def auszeichnungen(d: UrkundenDaten) -> list[str]:
    """Was an diesem Abend besonders war - hoechstens vier, das Beste zuerst."""
    liste: list[str] = []
    if d.gespielt > 0 and d.richtig == d.gespielt:
        liste.append("Alles richtig!")
    if d.serie >= 3:
        liste.append(f"{d.serie} richtige am Stück")
    liste.extend(f"Block-Sieg: {b.titel}" for b in d.bloecke if b.rang == 1 and b.punkte > 0)
    if d.beste_kategorie:
        liste.append(f"Stark in {d.beste_kategorie}")
    if d.joker >= 2:
        liste.append(f"Joker-Strategie: {d.joker} eingesetzt")
    return liste[:4]


SPRUECHE = (
    "Wissen ist Macht. Raten ist Abenteuer.",
    "Nicht jede Antwort war richtig - aber jede war mutig.",
    "Heute Quiz, morgen Ruhm.",
    "Wer fragt, gewinnt. Wer antwortet, gewinnt mehr.",
    "Ein Abend, viele Fragen, eine Legende.",
    "Das Gehirn hat heute Überstunden gemacht.",
)


def spruch(name: str) -> str:
    """Immer derselbe Spruch je Name - eine neu geladene Urkunde bleibt gleich."""
    zahl = int(hashlib.sha256(name.encode("utf-8")).hexdigest(), 16)
    return SPRUECHE[zahl % len(SPRUECHE)]


_ERSATZ = str.maketrans({"Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "ı": "i"})  # noqa: RUF001 - bewusst: Zeichen, die ersetzt werden


def druckbar(text: str) -> str:
    """Auf das reduzieren, was Helvetica (Windows-1252) drucken kann."""
    aus: list[str] = []
    for zeichen in text.translate(_ERSATZ):
        try:
            zeichen.encode("cp1252")
            aus.append(zeichen)
            continue
        except UnicodeEncodeError:
            pass
        for teil in unicodedata.normalize("NFKD", zeichen):
            try:
                teil.encode("cp1252")
            except UnicodeEncodeError:
                continue
            if not unicodedata.combining(teil):
                aus.append(teil)
    return " ".join("".join(aus).split())


# ------------------------------------------------------------------ Gestaltung

PAPIER = HexColor("#FBFAF6")
TINTE = HexColor("#1C1E2B")
GRAU = HexColor("#6B6F80")
LEISE = HexColor("#B9BCC8")
AKZENT = HexColor("#5B4FC4")
WEISS = HexColor("#FFFFFF")
MEDAILLE = {
    1: (HexColor("#C9A227"), HexColor("#A8841A")),
    2: (HexColor("#A3ACB9"), HexColor("#848D9A")),
    3: (HexColor("#C07F4A"), HexColor("#9C6334")),
}

BREITE, HOEHE = A4
MITTE = BREITE / 2


def _farben(platz: int) -> tuple[Color, Color]:
    return MEDAILLE.get(platz, (AKZENT, HexColor("#463BA6")))


def _zentriert(
    c: Canvas, text: str, y: float, schrift: str, groesse: float, *, abstand: float = 0
) -> None:
    c.setFont(schrift, groesse)
    c.drawCentredString(MITTE, y, text, charSpace=abstand)


def _passend(text: str, schrift: str, groesse: float, breite: float) -> float:
    """Die Schriftgroesse, bei der der Text in die Breite passt."""
    while groesse > 14 and stringWidth(text, schrift, groesse) > breite:
        groesse -= 1
    return groesse


def _rahmen(c: Canvas, farbe: Color) -> None:
    c.setFillColor(PAPIER)
    c.rect(0, 0, BREITE, HOEHE, stroke=0, fill=1)
    c.setStrokeColor(farbe)
    c.setLineWidth(1.2)
    c.rect(28, 28, BREITE - 56, HOEHE - 56, stroke=1, fill=0)
    c.setLineWidth(0.4)
    c.rect(35, 35, BREITE - 70, HOEHE - 70, stroke=1, fill=0)
    # Kleine Rauten in den Ecken - wie auf einer gestochenen Urkunde.
    c.setFillColor(farbe)
    for x, y in ((28, 28), (BREITE - 28, 28), (28, HOEHE - 28), (BREITE - 28, HOEHE - 28)):
        p = c.beginPath()
        p.moveTo(x, y + 6)
        p.lineTo(x + 6, y)
        p.lineTo(x, y - 6)
        p.lineTo(x - 6, y)
        p.close()
        c.drawPath(p, stroke=0, fill=1)


def _medaille(c: Canvas, platz: int, y: float) -> None:
    hell, dunkel = _farben(platz)
    # Band: zwei Streifen, die hinter der Medaille nach oben laufen.
    for richtung, ton in ((-1, dunkel), (1, hell)):
        p = c.beginPath()
        p.moveTo(MITTE + richtung * 6, y + 20)
        p.lineTo(MITTE + richtung * 34, y + 96)
        p.lineTo(MITTE + richtung * 14, y + 96)
        p.lineTo(MITTE - richtung * 10, y + 30)
        p.close()
        c.setFillColor(ton)
        c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(dunkel)
    c.circle(MITTE, y - 2, 47, stroke=0, fill=1)
    c.setFillColor(hell)
    c.circle(MITTE, y, 46, stroke=0, fill=1)
    c.setStrokeColor(WEISS)
    c.setLineWidth(0.9)
    c.circle(MITTE, y, 38, stroke=1, fill=0)
    c.setFillColor(WEISS)
    groesse = 34 if platz < 10 else 28 if platz < 100 else 22
    c.setFont("Helvetica-Bold", groesse)
    c.drawCentredString(MITTE, y - groesse * 0.35, str(platz))


def _kennzahlen(c: Canvas, d: UrkundenDaten, y: float, farbe: Color) -> None:
    quote = f"{round(d.richtig / d.gespielt * 100)} %" if d.gespielt else "–"  # noqa: RUF001
    felder = [
        (str(d.punkte), "PUNKTE"),
        (f"{d.platz}/{d.von}", "PLATZ"),
        (f"{d.richtig}/{d.gespielt}", f"RICHTIG · {quote}"),
        (str(d.serie), "LÄNGSTE SERIE"),
    ]
    breite, luecke = 112.0, 10.0
    links = MITTE - (len(felder) * breite + (len(felder) - 1) * luecke) / 2
    for i, (wert, name) in enumerate(felder):
        x = links + i * (breite + luecke)
        c.setStrokeColor(LEISE)
        c.setLineWidth(0.5)
        c.roundRect(x, y, breite, 58, 8, stroke=1, fill=0)
        c.setFillColor(TINTE if i else farbe)
        c.setFont("Helvetica-Bold", 22)
        c.drawCentredString(x + breite / 2, y + 26, wert)
        c.setFillColor(GRAU)
        c.setFont("Helvetica", 6.8)
        c.drawCentredString(x + breite / 2, y + 12, name, charSpace=0.8)


def _verlauf(c: Canvas, verlauf: Sequence[Verlauf], y: float, farbe: Color) -> float:
    if not verlauf:
        return y
    c.setFillColor(GRAU)
    _zentriert(c, "VERLAUF", y, "Helvetica", 7, abstand=1.2)
    je_zeile, schritt = 25, 15.0
    for start in range(0, len(verlauf), je_zeile):
        zeile = verlauf[start : start + je_zeile]
        y -= 18
        links = MITTE - (len(zeile) - 1) * schritt / 2
        for i, urteil in enumerate(zeile):
            x = links + i * schritt
            if urteil == "richtig":
                c.setFillColor(farbe)
                c.circle(x, y, 5, stroke=0, fill=1)
            elif urteil == "falsch":
                c.setStrokeColor(GRAU)
                c.setLineWidth(0.8)
                c.circle(x, y, 4.5, stroke=1, fill=0)
                c.line(x - 2.2, y - 2.2, x + 2.2, y + 2.2)
            else:
                c.setStrokeColor(LEISE)
                c.setLineWidth(0.8)
                c.setDash(1.2, 1.6)
                c.circle(x, y, 4.5, stroke=1, fill=0)
                c.setDash()
    return y


def _plaketten(c: Canvas, texte: Sequence[str], y: float, farbe: Color) -> float:
    if not texte:
        return y
    c.setFont("Helvetica-Bold", 9.5)
    hoehe, luecke = 22.0, 8.0
    for start in range(0, len(texte), 2):
        paar = texte[start : start + 2]
        breiten = [stringWidth(t, "Helvetica-Bold", 9.5) + 30 for t in paar]
        x = MITTE - (sum(breiten) + luecke * (len(paar) - 1)) / 2
        for text, breite in zip(paar, breiten, strict=True):
            c.setStrokeColor(farbe)
            c.setLineWidth(0.8)
            c.roundRect(x, y, breite, hoehe, hoehe / 2, stroke=1, fill=0)
            c.setFillColor(farbe)
            c.circle(x + 12, y + hoehe / 2, 2.4, stroke=0, fill=1)
            c.setFillColor(TINTE)
            c.drawString(x + 20, y + 7.4, text)
            x += breite + luecke
        y -= hoehe + 8
    return y


def _bloecke(c: Canvas, bloecke: Sequence[Blockzeile], y: float, farbe: Color) -> None:
    if not bloecke:
        return
    c.setFillColor(GRAU)
    _zentriert(c, "DEINE THEMEN", y, "Helvetica", 7, abstand=1.2)
    links, rechts = 110.0, BREITE - 110.0
    hoechst = max(1, *(b.punkte for b in bloecke))
    for b in list(bloecke)[:6]:
        y -= 20
        c.setFillColor(TINTE)
        c.setFont("Helvetica", 10)
        c.drawString(links, y, druckbar(b.titel)[:28])
        balken_x, balken_b = links + 150, 112.0
        c.setFillColor(HexColor("#ECEBE6"))
        c.roundRect(balken_x, y - 1, balken_b, 6, 3, stroke=0, fill=1)
        if b.punkte > 0:
            c.setFillColor(farbe)
            c.roundRect(
                balken_x, y - 1, max(6.0, balken_b * b.punkte / hoechst), 6, 3, stroke=0, fill=1
            )
        c.setFillColor(TINTE)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(rechts - 64, y, f"{b.punkte} P.")
        c.setFillColor(GRAU)
        c.setFont("Helvetica", 9)
        c.drawRightString(rechts, y, f"Platz {b.rang}/{b.von}")


MONATE = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)  # fmt: skip


def _seite(c: Canvas, d: UrkundenDaten) -> None:
    hell, _ = _farben(d.platz)
    _rahmen(c, hell)

    c.setFillColor(GRAU)
    _zentriert(c, "HOMEPI · QUIZ", HOEHE - 78, "Helvetica", 8, abstand=2.4)
    c.setFillColor(TINTE)
    quiz = druckbar(d.quiz)
    _zentriert(c, quiz, HOEHE - 98, "Helvetica", _passend(quiz, "Helvetica", 14, 420))

    _medaille(c, d.platz, HOEHE - 210)

    c.setFillColor(hell)
    _zentriert(c, titel(d.platz, d.von), HOEHE - 300, "Helvetica-Oblique", 16)
    name = druckbar(d.name) or "?"
    c.setFillColor(TINTE)
    _zentriert(c, name, HOEHE - 342, "Helvetica-Bold", _passend(name, "Helvetica-Bold", 40, 440))
    y = HOEHE - 364
    if d.team:
        c.setFillColor(GRAU)
        _zentriert(c, f"Team {druckbar(d.team)}", y, "Helvetica", 11)
        y -= 18
    c.setStrokeColor(hell)
    c.setLineWidth(0.8)
    c.line(MITTE - 24, y, MITTE + 24, y)

    _kennzahlen(c, d, y - 80, hell)
    y = _verlauf(c, d.verlauf, y - 106, hell)
    y = _plaketten(c, [druckbar(t) for t in auszeichnungen(d)], y - 46, hell)
    _bloecke(c, d.bloecke, y - 18, hell)

    c.setFillColor(TINTE)
    _zentriert(c, f"„{spruch(d.name)}“", 82, "Helvetica-Oblique", 11)
    c.setFillColor(GRAU)
    datum = f"{d.datum.day}. {MONATE[d.datum.month - 1]} {d.datum.year}"
    _zentriert(c, f"{datum} · Runde {d.code}", 62, "Helvetica", 8, abstand=0.6)


def urkunden(seiten: Sequence[UrkundenDaten], *, komprimiert: bool = True) -> bytes:
    """Ein PDF, eine Seite je Eintrag. ``komprimiert=False`` fuer Tests -
    dann steht der Text lesbar in den Seiten."""
    if not seiten:
        raise ValueError("Ohne Spieler gibt es keine Urkunde.")
    puffer = io.BytesIO()
    c = Canvas(puffer, pagesize=A4, pageCompression=1 if komprimiert else 0, invariant=1)
    c.setTitle(druckbar(f"Urkunde · {seiten[0].quiz}"))
    c.setAuthor("HomePI Quiz")
    for d in seiten:
        _seite(c, d)
        c.showPage()
    c.save()
    return puffer.getvalue()
