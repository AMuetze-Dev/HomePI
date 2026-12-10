"""Die Einsatzübersicht als Seite, im Stil des Stadtverbands Fußball Dresden.

Aus einer `Uebersicht` wird HTML; daraus macht `druck` ein PDF. Vorlage ist das
Blatt, das am 06.12.2026 von Hand für ein Sportgerichtsverfahren entstand.

**Neutral.** Der Staffelleiter legt Daten vor. Es steht kein Wort darauf, das
eine Seite bezieht — auch kein „Einspruch": das Blatt geht ebenso an eine
Mannschaft, die nur nachfragt.
"""

from __future__ import annotations

import datetime as dt
import html
from collections.abc import Sequence
from pathlib import Path

from .einsatzbild import (
    U23_ALTER,
    WARTEFRIST_TAGE,
    Einsatz,
    Spieler,
    Uebersicht,
    kalenderwochen,
    montag_von,
)
from .regelwerk.mannschaftsnamen import club_name_and_suffix

VORDRUCK = Path(__file__).parent / "vordrucke" / "einsatzuebersicht.html"

#: Von oben nach unten; die eigene Mannschaft bekommt immer den hellsten Ton.
_HOEHERE = (("#2f6a1f", "#ffffff"), ("#5b9b47", "#ffffff"), ("#8fc17c", "#1a1a1a"))
_EIGENE = ("#cfe3c6", "#1a1a1a")

#: Mehr Wochen werden in der Saisongrafik unleserlich.
WOCHEN_JE_SEITE = 18

_WOCHENTAGE = ("Mo.", "Di.", "Mi.", "Do.", "Fr.", "Sa.", "So.")
_SCHRIFT = "Jost, Segoe UI, Liberation Sans, Arial, sans-serif"


def _t(text: object) -> str:
    return html.escape(str(text), quote=True)


def _css(text: str) -> str:
    """Für eine CSS-Zeichenkette in einem `<style>`.

    Was nicht Buchstabe oder Ziffer ist, wird maskiert: Vereinsnamen kommen
    von außen.
    """
    return "".join(z if z.isalnum() or z == " " else f"\\{ord(z):x} " for z in text)


def _tag(tag: dt.date) -> str:
    return f"{tag:%d.%m.%Y}"


def _prozent(anteil: float) -> int:
    return round(100 * anteil)


def _anzahl(zahl: int) -> str:
    return {0: "keiner", 1: "einer"}.get(zahl, str(zahl))


class _Blatt:
    """Eine Seite nach der anderen.

    Als Klasse, damit Farben und Kürzel der Spalten nicht durch acht
    Funktionen gereicht werden.
    """

    def __init__(self, blatt: Uebersicht) -> None:
        self.b = blatt
        self.am = _tag(blatt.spiel.datum)
        self.farben = [
            _HOEHERE[min(i, len(_HOEHERE) - 1)] if m.hoeher else _EIGENE
            for i, m in enumerate(blatt.mannschaften)
        ]
        self.kuerzel = self._kuerzel()

    def _kuerzel(self) -> list[str]:
        """Die Nummer der Mannschaft — oder Buchstaben, wenn sich zwei
        Mannschaften eine teilen (Spielgemeinschaften ohne Zahl im Namen)."""
        nummern = [str(club_name_and_suffix(m.name)[1] or 1) for m in self.b.mannschaften]
        if len(set(nummern)) == len(nummern):
            return nummern
        return [chr(ord("A") + i) for i in range(len(nummern))]

    # ── Bausteine ─────────────────────────────────────────────────────────

    @staticmethod
    def _seite(*teile: str) -> str:
        return '<section class="seite">\n' + "\n".join(t for t in teile if t) + "\n</section>"

    @staticmethod
    def _band(text: str) -> str:
        return f'<span class="band">{_t(text)}</span><div class="bandlinie"></div>'

    @staticmethod
    def _punkte(punkte: Sequence[str]) -> str:
        """Schon entschärftes HTML."""
        return '<ul class="punkte">' + "".join(f"<li>{p}</li>" for p in punkte if p) + "</ul>"

    def _legende(self, *zusatz: str, mit_kuerzel: bool = False) -> str:
        teile = []
        for m, (farbe, _), k in zip(self.b.mannschaften, self.farben, self.kuerzel, strict=True):
            vorweg = f"{k} = " if mit_kuerzel else ""
            teile.append(f'<span><i style="background:{farbe}"></i>{vorweg}{_t(m.name)}</span>')
        return '<div class="legende">' + "".join([*teile, *zusatz]) + "</div>"

    # ── Die Seiten ────────────────────────────────────────────────────────

    def seiten(self) -> str:
        start = [s for s in self.b.spieler if s.startelf]
        ersatz = [s for s in self.b.spieler if not s.startelf]
        return "\n".join(
            [
                self._deckblatt(),
                self._grundlagen(),
                self._tabelle("Startelf", start) if start else "",
                self._tabelle("Ersatz", ersatz) if ersatz else "",
                self._balken(),
                *self._verlauf(),
                self._pruefung() if self.b.hoehere else "",
            ]
        )

    def _deckblatt(self) -> str:
        s, b = self.b.spiel, self.b
        oben = [
            f"Staffel {s.staffel}" if s.staffel else "",
            f"Saison {s.saison}" if s.saison else "",
        ]
        wann = f"{_WOCHENTAGE[s.datum.weekday()].rstrip('.')}., {self.am}"
        felder = [
            ("Datum", f"{wann}, {s.anstoss}" if s.anstoss else wann),
            (
                "Spieltag",
                f"{s.spieltag} von {s.spieltage}" if s.spieltag and s.spieltage else s.spieltag,
            ),
            ("Spielnummer", s.spielnummer),
            ("Ergebnis", s.ergebnis),
        ]
        karte = "".join(
            f"<div><dt>{_t(name)}</dt><dd>{_t(wert)}</dd></div>" for name, wert in felder if wert
        )
        return self._seite(
            '<div class="titelband">'
            f'<p class="oberzeile">{_t(" · ".join(k for k in oben if k))}</p>'
            f"<h1>Einsatzübersicht {_t(b.mannschaft)}</h1>"
            '<p class="unterzeile">Einsätze der Spieler in den Mannschaften des Vereins</p></div>',
            '<dl class="spielkarte"><div class="paarung"><dt>Spiel</dt>'
            f"<dd>{_t(s.heim)} – {_t(s.gast)}</dd></div>{karte}</dl>",
            '<p class="hinweis">Diese Übersicht gibt die Einsatzdaten aller Spieler wieder, die '
            f"auf dem Spielbericht der Mannschaft {_t(b.mannschaft)} stehen – in der Reihenfolge "
            "des Spielberichts (Startelf, Ersatz; jeweils nach Rückennummer). Sie enthält keine "
            "sportrechtliche Bewertung; diese obliegt dem Sportgericht.</p>",
            self._termine(),
        )

    def _termine(self) -> str:
        wochen = self.b.wochen
        kopf = "".join(f'<th class="z">Woche {_t(w.ueberschrift)}</th>' for w in wochen)
        zeilen = []
        for i, m in enumerate(self.b.mannschaften):
            # Ohne ein einziges Spiel ist die Mannschaft nicht spielfrei,
            # sondern unbekannt: niemand aus dem Kader gehört zu ihr.
            wort = "kein Spiel" if m.kennungen else "nicht bekannt"
            leer = f'<span class="leise">{wort}</span>'
            zellen = "".join(
                '<td class="z">'
                + ("<br>".join(_t(x) for x in w.spiele_je_mannschaft[i]) or leer)
                + "</td>"
                for w in wochen
            )
            zeilen.append(
                f'<tr><td class="name">{_t(m.name)}</td>'
                f"<td>{_t(m.spielklasse or '–')}</td>{zellen}</tr>"
            )
        return (
            self._band("Spieltermine der Mannschaften")
            + f"<table><thead><tr><th>Mannschaft</th><th>Spielklasse</th>{kopf}</tr></thead>"
            + f"<tbody>{''.join(zeilen)}</tbody></table>"
            + '<p class="klein leise" style="margin-top:6px">Meisterschafts- und Pokalspiele.</p>'
        )

    def _grundlagen(self) -> str:
        b = self.b
        zeilen = "".join(
            f'<tr><td class="name">{_t(m.name)}</td><td>{_t(m.spielklasse or "–")}</td>'
            + (
                f'<td class="z">{m.meisterschaft}</td><td class="z">{m.pokal}</td>'
                f'<td class="z"><strong>{m.pflichtspiele}</strong></td>'
                if m.kennungen
                else '<td class="z leise" colspan="3">nicht bekannt</td>'
            )
            + "</tr>"
            for m in b.mannschaften
        )
        namen = [_t(m.name) for m in b.mannschaften]
        aufzaehlung = f"{', '.join(namen[:-1])} und {namen[-1]}" if len(namen) > 1 else namen[0]
        vorabend = _tag(b.spiel.datum - dt.timedelta(days=1))
        punkte = [
            "<strong>Pflichtspiele:</strong> Meisterschafts- und Pokalspiele der laufenden "
            "Saison. Freundschaftsspiele zählen nicht.",
            "<strong>Einsatz:</strong> mindestens eine Spielminute für die jeweilige Mannschaft. "
            "Auf dem Spielbericht zu stehen ohne Spielzeit ist kein Einsatz.",
            f"<strong>Berücksichtigt:</strong> {aufzaehlung}. Einsätze in anderen Mannschaften "
            "sind nur vermerkt.",
            f"<strong>Zeitraum:</strong> Einsätze vor dem {self.am}; spätere sind gesondert "
            "ausgewiesen.",
            f"<strong>U23:</strong> am 01.07. der Saison das {U23_ALTER}. Lebensjahr noch nicht "
            f"vollendet (geboren ab {_tag(b.u23_ab)}).",
            ""
            if b.hoehere
            else f"Für {_t(b.mannschaft)} sind keine höherklassigen Mannschaften hinterlegt.",
            f"Zu diesen Spielern lagen keine Einsatzdaten vor: {_t('; '.join(b.unbekannte))}."
            if b.unbekannte
            else "",
        ]
        return self._seite(
            self._band("Grundlagen der Zählung"),
            '<div class="zwei"><div>'
            f'<h3 class="zwischen">Pflichtspiele der Mannschaften bis zum {vorabend}</h3>'
            "<table><thead><tr><th>Mannschaft</th><th>Spielklasse</th>"
            '<th class="z">Meisterschaft</th><th class="z">Pokal</th><th class="z">zusammen</th>'
            f"</tr></thead><tbody>{zeilen}</tbody></table></div>"
            f'<div class="kasten oben"><h3>Zählweise</h3>{self._punkte(punkte)}</div></div>',
        )

    def _tabelle(self, gruppe: str, spieler: list[Spieler]) -> str:
        b = self.b
        kopf = "".join(
            f'<th class="z">{_t(m.name)}<br><span class="klein">Einsätze / Min.'
            + (f" · Anteil an {m.pflichtspiele} PS" if m.hoeher and m.pflichtspiele else "")
            + "</span></th>"
            for m in b.mannschaften
        )
        danach = "<th>Einsätze danach</th>" if b.hat_danach else ""
        zeilen = "".join(self._zeile(s) for s in spieler)
        eng = ' class="eng"' if len(b.mannschaften) + bool(danach) > 4 else ""
        ps = " Dazu der Anteil an den bis dahin ausgetragenen Pflichtspielen (PS) der Mannschaft."
        return self._seite(
            self._band(f"Einsätze der Spieler · {gruppe}"),
            f'<p class="erklaerung">Einsätze und Spielminuten vor dem {self.am}.'
            + (ps if b.hoehere else "")
            + (" Rechts die Einsätze in der Woche danach." if danach else "")
            + "</p>",
            f'<table{eng}><thead><tr><th class="z">Nr.</th><th>Spieler</th><th class="z">geb.</th>'
            f'<th class="z">U23</th><th class="z">Minuten<br>{b.spiel.datum:%d.%m.}</th>'
            f"{kopf}{danach}</tr></thead><tbody>{zeilen}</tbody></table>",
        )

    def _zeile(self, s: Spieler) -> str:
        b = self.b
        if s.unbekannt:
            zellen = f'<td class="z leise" colspan="{len(b.mannschaften)}">keine Einsatzdaten</td>'
        else:
            zellen = "".join(
                f'<td class="z">{self._einsatzzelle(s, i)}</td>' for i in range(len(b.mannschaften))
            )
        vermerk = f'<br><span class="klein leise">{_t(s.sonstige)}</span>' if s.sonstige else ""
        danach = ""
        if b.hat_danach:
            spaeter = "<br>".join(_t(x) for x in s.danach(b.spiel.datum))
            danach = f'<td class="name">{spaeter or "–"}</td>'
        minuten = "–" if s.minuten is None else f"{s.minuten}'"
        return (
            f'<tr><td class="z">{s.nummer or ""}</td><td class="name">{_t(s.name)}{vermerk}</td>'
            f'<td class="z">{_tag(s.geboren) if s.geboren else "–"}</td>'
            f'<td class="z">{"ja" if s.u23 else "nein"}</td><td class="z">{minuten}</td>'
            f"{zellen}{danach}</tr>"
        )

    def _einsatzzelle(self, s: Spieler, spalte: int) -> str:
        anzahl, minuten = s.vorher(spalte)
        if not anzahl:
            return "–"
        text = f"{anzahl} / {minuten}'"
        m = self.b.mannschaften[spalte]
        if m.hoeher and m.pflichtspiele:
            text += f' <span class="leise">· {_prozent(anzahl / m.pflichtspiele)} %</span>'
        return text

    def _balken(self) -> str:
        b = self.b
        spalten = range(len(b.mannschaften))
        hoechste = max((sum(s.vorher(i)[0] for i in spalten) for s in b.spieler), default=0)
        zh, links = 30, 265
        skala = max(hoechste, 8)
        einheit = min(46.0, 700 / skala)
        schritt = 2 if skala <= 20 else 5
        hoehe = len(b.spieler) * zh + 60
        t = [
            f'<svg viewBox="0 0 1000 {hoehe}" role="img" '
            f'aria-label="Pflichtspiel-Einsätze je Spieler und Mannschaft" '
            f'xmlns="http://www.w3.org/2000/svg" font-family="{_SCHRIFT}" font-size="12">'
        ]
        for k in range(0, skala + 1, schritt):
            x = links + k * einheit
            t.append(f'<line x1="{x:.1f}" y1="6" x2="{x:.1f}" y2="{hoehe - 40}" stroke="#e6e6e6"/>')
            t.append(
                f'<text x="{x:.1f}" y="{hoehe - 26}" text-anchor="middle" fill="#666" '
                f'font-size="10">{k}</text>'
            )
        t.append(
            f'<text x="{links + skala * einheit / 2:.1f}" y="{hoehe - 8}" text-anchor="middle" '
            f'fill="#666" font-size="10.5">Anzahl der Pflichtspiel-Einsätze vor dem '
            f"{self.am}</text>"
        )
        y = 8
        for n, s in enumerate(b.spieler):
            if n and b.spieler[n - 1].startelf != s.startelf:
                t.append(f'<line x1="6" y1="{y - 2}" x2="994" y2="{y - 2}" stroke="#bbb"/>')
            t.append(
                f'<text x="8" y="{y + 15}" fill="#1a1a1a">{s.nummer or ""} {_t(s.name)}'
                f'<tspan fill="#777" font-size="10.5"> ({"Startelf" if s.startelf else "Ersatz"})'
                "</tspan></text>"
            )
            x = float(links)
            for i in spalten:
                anzahl, _ = s.vorher(i)
                if not anzahl:
                    continue
                farbe, schrift = self.farben[i]
                breite = anzahl * einheit
                t.append(
                    f'<rect x="{x:.1f}" y="{y + 2}" width="{breite:.1f}" height="{zh - 7}" '
                    f'fill="{farbe}" rx="2"/><text x="{x + breite / 2:.1f}" y="{y + 18}" '
                    f'text-anchor="middle" fill="{schrift}" font-size="11" font-weight="600">'
                    f"{anzahl}</text>"
                )
                x += breite
            if x == links:
                wort = "keine Einsatzdaten" if s.unbekannt else "keine"
                t.append(
                    f'<text x="{links + 4}" y="{y + 15}" fill="#777" font-size="11">{wort}</text>'
                )
            y += zh
        t.append("</svg>")
        return self._seite(
            self._band(f"Einsätze vor dem {self.am} je Spieler und Mannschaft"),
            self._legende('<span class="leise">Anzahl der Pflichtspiel-Einsätze</span>'),
            f"<figure>{''.join(t)}</figure>",
        )

    def _verlauf(self) -> list[str]:
        wochen = kalenderwochen(self.b)
        teile = [wochen[i : i + WOCHEN_JE_SEITE] for i in range(0, len(wochen), WOCHEN_JE_SEITE)]
        seiten = []
        for nummer, teil in enumerate(teile, 1):
            zusatz = f" ({nummer} von {len(teile)})" if len(teile) > 1 else ""
            seiten.append(
                self._seite(
                    self._band(f"Einsätze im Saisonverlauf, je Kalenderwoche{zusatz}"),
                    self._legende(
                        "<span>P = Pokalspiel</span>",
                        '<span class="leise">Spalten nach dem Sonntag der Woche benannt; '
                        "umrahmt: Woche des Spiels</span>",
                        mit_kuerzel=True,
                    ),
                    f"<figure>{self._verlaufsbild(teil)}</figure>",
                )
            )
        return seiten

    def _verlaufsbild(self, wochen: Sequence[dt.date]) -> str:
        b = self.b
        links, zh = 190, 33
        # Wenige Wochen füllen die Breite, statt in der Ecke zu stehen.
        spalte = max(52, 884 // len(wochen))
        breite = links + len(wochen) * spalte + 6
        hoehe = len(b.spieler) * zh + 56
        t = [
            f'<svg viewBox="0 0 {breite} {hoehe}" role="img" '
            f'aria-label="Einsätze je Kalenderwoche" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{_SCHRIFT}" font-size="11.5">'
        ]
        for i, montag in enumerate(wochen):
            x = links + i * spalte
            if montag == montag_von(b.spiel.datum):
                t.append(
                    f'<rect x="{x}" y="16" width="{spalte}" height="{hoehe - 40}" fill="none" '
                    f'stroke="#555" stroke-width="1.2"/><text x="{x + spalte / 2}" y="11" '
                    f'text-anchor="middle" fill="#333" font-size="10">Spiel '
                    f"{b.spiel.datum:%d.%m.}</text>"
                )
            t.append(f'<line x1="{x}" y1="16" x2="{x}" y2="{hoehe - 24}" stroke="#ececec"/>')
            t.append(
                f'<text x="{x + spalte / 2}" y="{hoehe - 10}" text-anchor="middle" fill="#666" '
                f'font-size="9.5">{montag + dt.timedelta(days=6):%d.%m.}</text>'
            )
        y = 18
        for n, s in enumerate(b.spieler):
            if n and b.spieler[n - 1].startelf != s.startelf:
                t.append(
                    f'<line x1="6" y1="{y - 1}" x2="{breite - 4}" y2="{y - 1}" stroke="#bbb"/>'
                )
            t.append(
                f'<text x="8" y="{y + 20}" fill="#1a1a1a">{s.nummer or ""} {_t(s.name)}</text>'
            )
            for j, montag in enumerate(wochen):
                drin: list[tuple[int, Einsatz]] = sorted(
                    (
                        (i, e)
                        for i, liste in enumerate(s.einsaetze)
                        for e in liste
                        if montag_von(e.tag) == montag
                    ),
                    key=lambda paar: (paar[1].tag, paar[1].uhrzeit),
                )
                for k, (i, e) in enumerate(drin):
                    anteil = (spalte - 6) / len(drin)
                    bw, bx = anteil - 2, links + j * spalte + 3 + k * anteil
                    farbe, schrift = self.farben[i]
                    t.append(
                        f'<rect x="{bx:.1f}" y="{y + 3}" width="{bw:.1f}" height="{zh - 7}" '
                        f'rx="3" fill="{farbe}"/><text x="{bx + bw / 2:.1f}" y="{y + 20}" '
                        f'text-anchor="middle" fill="{schrift}" font-size="9.5" '
                        f'font-weight="600">{self.kuerzel[i]}{"P" if e.pokal else ""}</text>'
                    )
            y += zh
        t.append("</svg>")
        return "".join(t)

    def _pruefung(self) -> str:
        b = self.b
        zeilen = "".join(
            f'<tr><td class="z">{z.spieler.nummer or ""}</td>'
            f'<td class="name">{_t(z.spieler.name)}</td>'
            f'<td class="z">{"ja" if z.spieler.u23 else "nein"}</td><td>{_t(z.mannschaft)}</td>'
            f'<td class="z">{z.einsaetze} von {z.spiele} ({_prozent(z.anteil)} %)</td>'
            f'<td>{_t(z.stammspieler)}</td><td class="z">{z.letzter:%d.%m.} ({z.tage} '
            f"{'Tag' if z.tage == 1 else 'Tage'})</td><td>{_t(z.wartefrist)}</td></tr>"
            for z in b.pruefung()
        )
        if not zeilen:
            tabelle = (
                '<p class="erklaerung">Kein eingesetzter Spieler hatte zuvor einen Einsatz in '
                "einer höherklassigen Mannschaft.</p>"
            )
        else:
            tabelle = (
                '<p class="erklaerung">Eingesetzte Spieler mit Einsätzen in einer höherklassigen '
                "Mannschaft, gezählt je Mannschaft; aufgeführt ist die Mannschaft mit dem "
                'höchsten Anteil.</p><table><thead><tr><th class="z">Nr.</th><th>Spieler</th>'
                '<th class="z">U23</th><th>Höherklassige Mannschaft</th><th class="z">Einsätze</th>'
                '<th>Stammspieler (§ 68 (2) b)</th><th class="z">Letzter Einsatz oben</th>'
                f"<th>Wartefrist (§ 68 (2) a)</th></tr></thead><tbody>{zeilen}</tbody></table>"
            )
        s = b.spiel
        spieltag = (
            f"; das Spiel war Spieltag {_t(s.spieltag)} von {s.spieltage}"
            if s.spieltag and s.spieltage
            else ""
        )
        ohne = b.stammspieler_ohne_ausnahme
        massstab = [
            "<strong>Stammspieler:</strong> in mindestens 50 % der bisherigen "
            "Pflichtspiele der höherklassigen Mannschaft eingesetzt, ab deren fünftem "
            "Pflichtspiel.",
            "<strong>Obergrenze:</strong> höchstens zwei Stammspieler einer "
            f"höherklassigen Mannschaft; nach dieser Zählung wurde{'n' if ohne > 1 else ''} "
            f"{_anzahl(ohne)} ohne U23-Ausnahme eingesetzt.",
            "<strong>U23-Ausnahme</strong> (§ 68 (2) c): gilt nicht an den letzten vier "
            f"Spieltagen{spieltag}.",
            f"<strong>Wartefrist:</strong> {WARTEFRIST_TAGE} Tage nach einem Einsatz in "
            "der höherklassigen Mannschaft; der dem Einsatz folgende Tag ist der erste "
            "Tag der Frist.",
            "Zählt man nur Meisterschaftsspiele (ohne Pokal), ändert sich keine Einstufung."
            if b.ohne_pokal_gleich
            else "Zählt man nur Meisterschaftsspiele (ohne Pokal), ändert sich die "
            "Einstufung mindestens eines Spielers.",
        ]
        return self._seite(
            self._band("Prüfung nach § 68 (2) SpO SFV"),
            tabelle,
            f'<div class="kasten"><h3>Maßstab</h3>{self._punkte(massstab)}</div>',
        )


def als_html(blatt: Uebersicht) -> str:
    """Die ganze Seite, fertig zum Drucken."""
    titel = f"Einsatzübersicht {blatt.mannschaft}"
    fuss = [titel]
    if blatt.spiel.spielnummer:
        fuss.append(f"Spiel {blatt.spiel.spielnummer}")
    fuss.append(_tag(blatt.spiel.datum))
    seite = VORDRUCK.read_text(encoding="utf-8")
    # Der Inhalt zuletzt: stünde in einem Namen ein Platzhalter, würde er sonst
    # noch ersetzt.
    for platz, wert in (
        ("{{TITEL}}", _t(titel)),
        ("{{FUSSZEILE}}", _css(" · ".join(fuss))),
        ("{{SEITEN}}", _Blatt(blatt).seiten()),
    ):
        seite = seite.replace(platz, wert)
    return seite
