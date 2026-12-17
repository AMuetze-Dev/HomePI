"""QR-Etiketten fuer die Dosen.

Rein: aus einer Woche oder einem Rezept wird eine Liste von Etiketten, aus der
Liste ein PDF auf A4. Gedruckt oder geladen wird anderswo.

Das PDF ist von Hand geschrieben statt mit einer Bibliothek: Es braucht nur
Rechtecke und die Standardschrift Helvetica, die jeder Drucker und jeder
Betrachter kennt. Eine PDF-Bibliothek waere fuer diese hundert Zeilen ein
Vielfaches an Abhaengigkeit auf dem Pi.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import segno

from .schemas import NaehrwerteAusgabe, PlanAusgabe, RezeptAusgabe

#: Wo im Frontend was steht - muss zu ``register.ts`` passen.
PFAD = "/modul/vorkochen"


@dataclass(frozen=True)
class Etikett:
    titel: str
    zeilen: tuple[str, ...]
    adresse: str


def _basis(basis: str) -> str:
    return basis.rstrip("/") + PFAD


def box_adresse(basis: str, plan: uuid.UUID, nummer: int) -> str:
    return f"{_basis(basis)}/woche/box/{plan}/{nummer}"


def rezept_adresse(basis: str, rezept: uuid.UUID) -> str:
    return f"{_basis(basis)}/rezepte/{rezept}"


def _makros(nw: NaehrwerteAusgabe | None, zusatz: str = "") -> tuple[str, ...]:
    if nw is None:
        return ("Nährwerte unvollständig",)
    return (f"{round(nw.kcal)} kcal · {round(nw.eiweiss)} g Eiweiß{zusatz}",)


def _datum(tag: dt.date) -> str:
    return f"gekocht {tag.day:02d}.{tag.month:02d}."


def fuer_plan(plan: PlanAusgabe, basis: str) -> list[Etikett]:
    """Ein Etikett je Box und je Portion - in der Reihenfolge, in der gepackt wird."""
    gekocht = _datum(plan.kochtag)
    liste = [
        Etikett(
            titel=f"{box.person} · Tag {box.tag}" + (" · Probe" if box.probe else ""),
            zeilen=(
                *_makros(box.naehrwerte),
                ", ".join(t.name for t in box.teile),
                gekocht,
            ),
            adresse=box_adresse(basis, plan.id, box.nummer),
        )
        for box in plan.boxen
    ]
    for gericht in plan.gerichte:
        etikett = Etikett(
            titel=gericht.name + (" · Probe" if gericht.probe else ""),
            zeilen=(*_makros(gericht.naehrwerte), f"{gericht.person} · {gekocht}"),
            adresse=rezept_adresse(basis, gericht.rezept_id),
        )
        liste.extend([etikett] * gericht.portionen)
    return liste


def fuer_rezept(rezept: RezeptAusgabe, basis: str, anzahl: int) -> list[Etikett]:
    zusatz = " je Portion" if rezept.art == "gericht" else " je 100 g"
    etikett = Etikett(
        titel=rezept.name,
        zeilen=_makros(rezept.naehrwerte, zusatz),
        adresse=rezept_adresse(basis, rezept.id),
    )
    return [etikett] * anzahl


def qr_feld(text: str) -> list[list[bool]]:
    """Das Muster ohne Ruhezone; die liefert der weisse Rand des Etiketts."""
    code = segno.make(text, error="m", micro=False)
    return [[bool(z) for z in zeile] for zeile in code.matrix_iter(scale=1, border=0)]


# --- Schrift ---------------------------------------------------------------------------

#: Laufweiten von Helvetica in Tausendsteln der Schriftgroesse (aus der AFM-Datei).
_BREITEN = dict(
    zip(
        " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
        "abcdefghijklmnopqrstuvwxyz{|}~",
        (
            278,
            278,
            355,
            556,
            556,
            889,
            667,
            191,
            333,
            333,
            389,
            584,
            278,
            333,
            278,
            278,
            *([556] * 10),
            278,
            278,
            584,
            584,
            584,
            556,
            1015,
            667,
            667,
            722,
            722,
            667,
            611,
            778,
            722,
            278,
            500,
            667,
            556,
            833,
            722,
            778,
            667,
            778,
            722,
            667,
            611,
            722,
            667,
            944,
            667,
            667,
            611,
            278,
            278,
            278,
            469,
            556,
            333,
            556,
            556,
            500,
            556,
            556,
            278,
            556,
            556,
            222,
            222,
            500,
            222,
            833,
            556,
            556,
            556,
            556,
            333,
            500,
            278,
            556,
            500,
            722,
            500,
            500,
            500,
            334,
            260,
            334,
            584,
        ),
        strict=True,
    )
) | {"ä": 556, "ö": 556, "ü": 556, "Ä": 667, "Ö": 778, "Ü": 722, "ß": 611, "·": 278, "…": 1000}


def breite(text: str, groesse: float) -> float:
    return sum(_BREITEN.get(z, 556) for z in text) * groesse / 1000


def umbrechen(
    text: str,
    platz: float,
    groesse: float,
    *,
    hoechstens: int,
    messen: Callable[[str], float] | None = None,
) -> list[str]:
    """Wortweise auf ``platz``; was nicht mehr passt, endet mit "…".

    Ohne ``messen`` in Punkten mit Helvetica - so misst das PDF. Das Rasterbild
    gibt die Breite seiner eigenen Schrift in Bildpunkten mit.
    """
    miss = messen or (lambda t: breite(t, groesse))
    zeilen: list[str] = []
    for wort in text.split():
        if zeilen and miss(f"{zeilen[-1]} {wort}") <= platz:
            zeilen[-1] += f" {wort}"
        else:
            zeilen.append(wort)
    if len(zeilen) > hoechstens:
        zeilen = zeilen[:hoechstens]
        zeilen[-1] += "…"
    return [_kuerzen(z, platz, miss) for z in zeilen]


def _kuerzen(zeile: str, platz: float, miss: Callable[[str], float]) -> str:
    if miss(zeile) <= platz:
        return zeile
    while zeile and miss(zeile + "…") > platz:
        zeile = zeile[:-1]
    return zeile.rstrip(" ,") + "…"


# --- PDF -------------------------------------------------------------------------------

_MM = 72 / 25.4
_A4 = (595.28, 841.89)
SPALTEN, REIHEN = 3, 8
JE_BLATT = SPALTEN * REIHEN
_ZELLE = (70 * _MM, 37 * _MM)
#: Druckt kaum ein Drucker naeher am Papierrand.
_RAND = 5 * _MM
_QR = 24 * _MM
_LUECKE = 3 * _MM


def _text(s: str) -> str:
    roh = s.encode("cp1252", errors="replace").decode("latin-1")
    return roh.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _qr_zeichnen(feld: list[list[bool]], x: float, y: float) -> Iterable[str]:
    """Waagerechte Laeufe dunkler Felder als je ein Rechteck - ein Drittel der Groesse."""
    m = _QR / len(feld)
    for reihe, zeile in enumerate(feld):
        oben = y + _QR - (reihe + 1) * m
        spalte = 0
        while spalte < len(zeile):
            if not zeile[spalte]:
                spalte += 1
                continue
            anfang = spalte
            while spalte < len(zeile) and zeile[spalte]:
                spalte += 1
            yield f"{x + anfang * m:.2f} {oben:.2f} {(spalte - anfang) * m:.2f} {m:.2f} re"
    yield "f"


def _etikett_zeichnen(
    e: Etikett, links: float, unten: float, qr: list[list[bool]]
) -> Iterable[str]:
    yield from _qr_zeichnen(qr, links + _RAND, unten + (_ZELLE[1] - _QR) / 2)
    x = links + _RAND + _QR + _LUECKE
    platz = links + _ZELLE[0] - _RAND - x
    y = unten + _ZELLE[1] - _RAND - 8
    for i, zeile in enumerate(umbrechen(e.titel, platz, 9, hoechstens=2)):
        yield f"BT /F2 9 Tf {x:.2f} {y - i * 10.5:.2f} Td ({_text(zeile)}) Tj ET"
    y -= 10.5 * min(2, len(umbrechen(e.titel, platz, 9, hoechstens=2))) + 2
    for absatz in e.zeilen:
        for zeile in umbrechen(absatz, platz, 7, hoechstens=2):
            if y < unten + _RAND:
                return
            yield f"BT /F1 7 Tf {x:.2f} {y:.2f} Td ({_text(zeile)}) Tj ET"
            y -= 8.5


def _blatt(etiketten: list[Etikett], qr: dict[str, list[list[bool]]]) -> str:
    breite_a4, hoehe_a4 = _A4
    oben = (hoehe_a4 + REIHEN * _ZELLE[1]) / 2
    teile = ["0.8 G 0.4 w [2 3] 0 d"]
    for s in range(1, SPALTEN):
        teile.append(f"{s * _ZELLE[0]:.2f} 0 m {s * _ZELLE[0]:.2f} {hoehe_a4:.2f} l S")
    for r in range(REIHEN + 1):
        teile.append(
            f"0 {oben - r * _ZELLE[1]:.2f} m {breite_a4:.2f} {oben - r * _ZELLE[1]:.2f} l S"
        )
    teile.append("[] 0 d 0 g")
    for i, e in enumerate(etiketten):
        reihe, spalte = divmod(i, SPALTEN)
        teile.extend(
            _etikett_zeichnen(e, spalte * _ZELLE[0], oben - (reihe + 1) * _ZELLE[1], qr[e.adresse])
        )
    return "\n".join(teile)


def pdf(etiketten: list[Etikett]) -> bytes:
    """A4, 3 x 8 Felder zu 70 x 37 mm mit Schnittlinien."""
    if not etiketten:
        raise ValueError("Kein Etikett zum Drucken")
    qr = {e.adresse: qr_feld(e.adresse) for e in etiketten}
    blaetter = [etiketten[i : i + JE_BLATT] for i in range(0, len(etiketten), JE_BLATT)]

    objekte: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # Seitenbaum, sobald die Seiten feststehen
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    seiten: list[int] = []
    for blatt in blaetter:
        inhalt = _blatt(blatt, qr).encode("latin-1")
        objekte.append(b"<< /Length %d >>\nstream\n" % len(inhalt) + inhalt + b"\nendstream")
        objekte.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
            b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>"
            % (_A4[0], _A4[1], len(objekte))
        )
        seiten.append(len(objekte))
    kinder = b" ".join(b"%d 0 R" % n for n in seiten)
    objekte[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kinder, len(seiten))

    aus = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    stellen = []
    for nummer, objekt in enumerate(objekte, start=1):
        stellen.append(len(aus))
        aus += b"%d 0 obj\n" % nummer + objekt + b"\nendobj\n"
    tabelle = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1)
    aus += b"".join(b"%010d 00000 n \n" % s for s in stellen)
    aus += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objekte) + 1,
        tabelle,
    )
    return bytes(aus)
