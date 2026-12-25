"""Kataloge hinein und hinaus.

REIN wie dienst.py: Bytes hinein, Fragen heraus. Keine Datenbank, kein
Netz - ein ZIP im Speicher zu lesen ist keine I/O, die einen Test langsam
macht.

Zwei Formate:

* **Battle.Net** - das, was das alte Projekt tatsaechlich speichert: ein ZIP
  mit ``quiz.json``, Bilder und Ton als Data-URL darin. (Das XML-Format aus
  der Spezifikation hat es nie ueber eine Beispieldatei hinaus geschafft.)
* **Eigenes Paket** - ``katalog.json`` plus ``medien/``, zum Sichern und
  Weitergeben. Was hinausgeht, kommt verlustfrei wieder herein.

Was nicht passt, bricht den Import nicht ab, sondern steht als Hinweis im
Ergebnis: Eine kaputte Frage von dreissig soll nicht die anderen
neunundzwanzig kosten. Was gar kein Paket ist, wird abgelehnt.

Bilder von fremden Adressen werden **nicht** geholt. Der Pi soll nicht auf
Zuruf einer hochgeladenen Datei ins Internet greifen.
"""

from __future__ import annotations

import base64
import binascii
import codecs
import csv
import io
import json
import math
import re
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from homepi_core import ServiceError
from pydantic import ValidationError

from . import dienst
from .schemas import (
    AuswahlDaten,
    BildauswahlDaten,
    BildOption,
    BuzzerDaten,
    FrageDaten,
    FrageEingabe,
    FreitextDaten,
    HotspotDaten,
    Option,
    Paar,
    SchaetzDaten,
    SortierDaten,
    ZahlDaten,
    Ziel,
    ZuordnenDaten,
)

#: Das echte Battle.Net-Quiz des Benutzers hat 7 MB - Bilder als Base64.
MAX_PAKET_BYTES = 64 * 1024 * 1024
#: Entpackt. Darueber ist es kein Quiz mehr, sondern ein Angriff.
MAX_ENTPACKT_BYTES = 256 * 1024 * 1024
MAX_EINTRAEGE = 500
MAX_FRAGEN = 300

FORMAT = "homepi-quiz"
VERSION = 1

ENDUNGEN = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "audio/mpeg": "mp3",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/mp4": "m4a",
    "audio/webm": "webm",
}
_DATA_URL = re.compile(r"^data:([\w.+-]+/[\w.+-]+)(?:;[^,]*)?;base64,(.*)$", re.DOTALL)


class ImportUngueltig(ServiceError):
    status = 422
    title = "Import nicht möglich"


Medien = dict[str, tuple[str, bytes]]


@dataclass(slots=True)
class ImportFrage:
    eingabe: FrageEingabe
    #: ``bild``, ``ton``, ``option-<n>`` -> (MIME-Typ, Inhalt)
    medien: Medien = field(default_factory=dict)


@dataclass(slots=True)
class Paket:
    titel: str
    beschreibung: str
    fragen: list[ImportFrage]
    hinweise: list[str]


# ------------------------------------------------------------- Lesen


def lies_paket(roh: bytes, titel: str | None = None, *, max_entpackt: int | None = None) -> Paket:
    """ZIP (Battle.Net oder eigenes), JSON oder CSV. ``titel`` gilt fuer die
    CSV - eine Tabelle hat keinen eigenen, also nimmt sie den Dateinamen."""
    if len(roh) > MAX_PAKET_BYTES:
        raise ImportUngueltig(f"Die Datei ist größer als {MAX_PAKET_BYTES // (1024 * 1024)} MB.")
    if roh[:2] == b"PK":
        return _lies_zip(roh, max_entpackt)
    # Windows-Editoren setzen gern ein BOM vor die JSON-Datei.
    if roh.removeprefix(codecs.BOM_UTF8).lstrip()[:1] == b"{":
        daten = _json(roh)
        if daten.get("format") == FORMAT:
            return _lies_eigenes(daten, {})
        return _lies_battlenet(daten)
    try:
        tabelle = _lies_csv(roh, titel) if roh.strip() else None
    except csv.Error:
        # Ein Foto statt des Quiz erwischt: fuer den CSV-Leser Zeichensalat.
        tabelle = None
    if tabelle is not None:
        return tabelle
    raise ImportUngueltig(
        "Das ist weder ein ZIP noch eine JSON-Datei noch eine Tabelle (CSV) mit den "
        "Spalten typ und frage."
    )


def _json(roh: bytes) -> dict[str, Any]:
    try:
        daten = json.loads(roh.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as fehler:
        raise ImportUngueltig(f"Die JSON-Datei ist nicht lesbar: {fehler}") from fehler
    if not isinstance(daten, dict):
        raise ImportUngueltig("Die JSON-Datei enthält kein Quiz.")
    return daten


def _lies_zip(roh: bytes, max_entpackt: int | None = None) -> Paket:
    # Zur Laufzeit gelesen, nicht als Vorgabewert: sonst saehe ein Test, der
    # die Konstante umstellt, die alte.
    grenze = MAX_ENTPACKT_BYTES if max_entpackt is None else max_entpackt
    try:
        archiv = zipfile.ZipFile(io.BytesIO(roh))
    except zipfile.BadZipFile as fehler:
        raise ImportUngueltig("Das ZIP ist beschädigt.") from fehler
    with archiv:
        eintraege = archiv.infolist()
        if len(eintraege) > MAX_EINTRAEGE:
            raise ImportUngueltig(f"Das ZIP hat mehr als {MAX_EINTRAEGE} Dateien.")
        # Die Groessen stehen im Verzeichnis des ZIP. Geprueft wird vor dem
        # Entpacken - sonst waere die Pruefung erst nach dem Schaden fertig.
        if sum(e.file_size for e in eintraege) > grenze:
            raise ImportUngueltig(
                f"Das ZIP ist entpackt zu groß - höchstens {grenze // (1024 * 1024)} MB."
            )
        namen = {e.filename for e in eintraege}

        def lies(name: str) -> bytes:
            try:
                return archiv.read(name)
            except (zipfile.BadZipFile, KeyError) as fehler:
                raise ImportUngueltig(f"„{name}“ im ZIP ist nicht lesbar.") from fehler

        if "katalog.json" in namen:
            daten = _json(lies("katalog.json"))
            medien = {n: lies(n) for n in namen if n.startswith("medien/")}
            return _lies_eigenes(daten, medien)
        if "quiz.json" in namen:
            return _lies_battlenet(_json(lies("quiz.json")))
        if any(n.endswith("questions.xml") for n in namen):
            raise ImportUngueltig(
                "XML-Kataloge aus der ersten Battle.Net-Fassung werden nicht übernommen. "
                "Gespeicherte Battle.Net-Quizze (mit quiz.json) gehen."
            )
        raise ImportUngueltig("Im ZIP fehlt quiz.json (Battle.Net) oder katalog.json.")


def _fragenliste(daten: dict[str, Any], schluessel: str) -> list[Any]:
    fragen = daten.get(schluessel)
    if not isinstance(fragen, list):
        raise ImportUngueltig("In der Datei steht keine Liste mit Fragen.")
    if len(fragen) > MAX_FRAGEN:
        raise ImportUngueltig(f"Mehr als {MAX_FRAGEN} Fragen in einem Katalog gehen nicht.")
    return fragen


def _titel(wert: object, ersatz: str) -> str:
    text = " ".join(str(wert or "").split())[:120]
    return text or ersatz


# ------------------------------------------------------------- Battle.Net


def _lies_battlenet(daten: dict[str, Any]) -> Paket:
    fragen = _fragenliste(daten, "questions")
    paket = Paket(
        titel=_titel(daten.get("title"), "Battle.Net-Quiz"),
        beschreibung=" ".join(str(daten.get("description") or "").split())[:500],
        fragen=[],
        hinweise=[],
    )
    for nummer, frage in enumerate(fragen, start=1):
        if not isinstance(frage, dict):
            paket.hinweise.append(f"Frage {nummer}: kein lesbarer Eintrag, übersprungen.")
            continue
        uebersetzt = _battlenet_frage(nummer, frage, paket.hinweise)
        if uebersetzt is not None:
            paket.fragen.append(uebersetzt)
    return paket


def _battlenet_frage(nummer: int, q: dict[str, Any], hinweise: list[str]) -> ImportFrage | None:
    typ = str(q.get("type") or "")
    uebersetzer = _BATTLENET.get(typ)
    if uebersetzer is None:
        hinweise.append(f"Frage {nummer}: Fragetyp „{typ}“ gibt es hier nicht, übersprungen.")
        return None
    try:
        daten = uebersetzer(q)
        eingabe = FrageEingabe(
            text=str(q.get("question") or "")[:500],
            kategorie=str(q.get("category") or "")[:60],
            punkte=_punkte(q.get("points")),
            zeitlimit=None,
            daten=daten,
        )
    except (ValidationError, ValueError, TypeError) as fehler:
        hinweise.append(f"Frage {nummer}: nicht übernommen ({_grund(fehler)}).")
        return None

    medien: Medien = {}
    _medium(nummer, "bild", q.get("imageData"), eingabe.daten, medien, hinweise)
    _fremdes_bild(nummer, q.get("imageUrl"), hinweise)
    _medium(nummer, "ton", q.get("audioData"), eingabe.daten, medien, hinweise)
    if isinstance(eingabe.daten, BildauswahlDaten):
        for index, option in enumerate(q.get("imageOptions") or []):
            if isinstance(option, dict):
                schluessel = f"option-{index}"
                _medium(
                    nummer, schluessel, option.get("imageData"), eingabe.daten, medien, hinweise
                )
                _fremdes_bild(nummer, option.get("imageUrl"), hinweise)
    return ImportFrage(eingabe=eingabe, medien=medien)


def _punkte(wert: object) -> int:
    zahl = _zahl_oder_none(wert)
    if zahl is None or not math.isfinite(zahl):
        return 1
    return min(100, max(1, int(zahl)))


def _grund(fehler: Exception) -> str:
    if isinstance(fehler, ValidationError):
        ersten = fehler.errors()[0]
        return str(ersten.get("msg", "ungültig")).removeprefix("Value error, ")
    return str(fehler)


def _zahl_oder_none(wert: object) -> float | None:
    try:
        return float(str(wert).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def _bn_text(q: dict[str, Any]) -> FrageDaten:
    loesung = str(q.get("correctAnswerText") or "").strip()
    if q.get("textInputType") == "number":
        zahl = _zahl_oder_none(loesung)
        if zahl is not None:
            return ZahlDaten(loesung=zahl)
    return FreitextDaten(loesungen=[loesung] if loesung else [])


def _bn_auswahl(q: dict[str, Any]) -> FrageDaten:
    optionen = [
        Option(text=str(a.get("text") or ""), richtig=bool(a.get("isCorrect")))
        for a in q.get("answers") or []
        if isinstance(a, dict) and str(a.get("text") or "").strip()
    ]
    return AuswahlDaten(optionen=optionen)


def _bn_wahrfalsch(q: dict[str, Any]) -> FrageDaten:
    # Im Battle.Net-Editor ist 1 "Wahr" und 0 "Falsch" (TrueFalseEditor.tsx).
    wahr = q.get("correctAnswer") == 1
    return AuswahlDaten(
        optionen=[Option(text="Wahr", richtig=wahr), Option(text="Falsch", richtig=not wahr)]
    )


def _bn_schaetzung(q: dict[str, Any]) -> FrageDaten:
    return SchaetzDaten(
        minimum=q.get("sliderMin", 0),
        maximum=q.get("sliderMax", 100),
        schritt=q.get("sliderStep") or 1,
        loesung=q.get("sliderCorrectValue", 0),
        einheit=str(q.get("sliderUnit") or "")[:20],
    )


def _bn_hotspot(q: dict[str, Any]) -> FrageDaten:
    # Prozent von Breite und Hoehe wie hier. Battle.Net wertet einen Treffer
    # bis 10 % Abstand (scoring.service.ts), also wird das der Radius.
    x, y = _zahl_oder_none(q.get("hotspotX")), _zahl_oder_none(q.get("hotspotY"))
    if x is None or y is None:
        raise ValueError("keine Stelle im Bild gesetzt")
    return HotspotDaten(ziele=[Ziel(x=x, y=y, radius=_zahl_oder_none(q.get("tolerance")) or 10)])


def _bn_zuordnen(q: dict[str, Any]) -> FrageDaten:
    paare = [
        Paar(links=str(p.get("left") or ""), rechts=str(p.get("right") or ""))
        for p in q.get("matchingPairs") or []
        if isinstance(p, dict) and str(p.get("left") or "").strip()
    ]
    return ZuordnenDaten(paare=paare)


def _bn_bildauswahl(q: dict[str, Any]) -> FrageDaten:
    return BildauswahlDaten(
        optionen=[
            BildOption(text=str(o.get("alt") or "")[:80], richtig=bool(o.get("correct")))
            for o in q.get("imageOptions") or []
            if isinstance(o, dict)
        ]
    )


_BATTLENET: dict[str, Callable[[dict[str, Any]], FrageDaten]] = {
    "buzzer": lambda q: BuzzerDaten(loesung=str(q.get("correctAnswerText") or "")[:200]),
    "text": _bn_text,
    "multiple-choice": _bn_auswahl,
    "true-false": _bn_wahrfalsch,
    "sorting": lambda q: SortierDaten(elemente=[str(e) for e in q.get("sortingItems") or []]),
    "slider": _bn_schaetzung,
    "hotspot": _bn_hotspot,
    "matching": _bn_zuordnen,
    "image-choice": _bn_bildauswahl,
}


def _medium(
    nummer: int,
    schluessel: str,
    data_url: object,
    daten: FrageDaten,
    medien: Medien,
    hinweise: list[str],
) -> None:
    if not data_url:
        return
    art = "Ton" if schluessel == "ton" else "Bild"
    treffer = _DATA_URL.match(str(data_url))
    try:
        if treffer is None:
            raise ValueError("kein eingebettetes Bild")
        inhalt = base64.b64decode(treffer.group(2), validate=True)
        mime = (
            dienst.pruefe_bild(treffer.group(1), len(inhalt))
            if schluessel == "bild"
            else dienst.pruefe_medium(schluessel, daten, treffer.group(1), len(inhalt))
        )
    except (ValueError, binascii.Error, ServiceError) as fehler:
        hinweise.append(f"Frage {nummer}: {art} nicht übernommen ({fehler}).")
        return
    medien[schluessel] = (mime, inhalt)


def _fremdes_bild(nummer: int, adresse: object, hinweise: list[str]) -> None:
    if isinstance(adresse, str) and adresse.startswith(("http://", "https://")):
        try:
            herkunft = urlparse(adresse).hostname or "einer fremden Adresse"
        except ValueError:
            herkunft = "einer fremden Adresse"
        hinweise.append(
            f"Frage {nummer}: Bild von {herkunft} nicht geholt - lade es im Katalog selbst hoch."
        )


# ------------------------------------------------------------- Eigenes Paket


def _lies_eigenes(daten: dict[str, Any], dateien: dict[str, bytes]) -> Paket:
    if daten.get("version") != VERSION:
        raise ImportUngueltig(f"Dieses Paket hat eine unbekannte Version ({daten.get('version')}).")
    paket = Paket(
        titel=_titel(daten.get("titel"), "Quiz"),
        beschreibung=str(daten.get("beschreibung") or "")[:500],
        fragen=[],
        hinweise=[],
    )
    for nummer, eintrag in enumerate(_fragenliste(daten, "fragen"), start=1):
        if not isinstance(eintrag, dict):
            paket.hinweise.append(f"Frage {nummer}: kein lesbarer Eintrag, übersprungen.")
            continue
        verweise = eintrag.pop("medien", {}) or {}
        try:
            eingabe = FrageEingabe.model_validate(eintrag)
        except ValidationError as fehler:
            paket.hinweise.append(f"Frage {nummer}: nicht übernommen ({_grund(fehler)}).")
            continue
        medien: Medien = {}
        if not isinstance(verweise, dict):
            paket.hinweise.append(f"Frage {nummer}: Medien nicht lesbar, ohne übernommen.")
            verweise = {}
        for schluessel, verweis in verweise.items():
            inhalt = dateien.get(str(verweis))
            mime = _mime_aus_name(str(verweis))
            if inhalt is None or mime is None:
                paket.hinweise.append(f"Frage {nummer}: {verweis} fehlt im Paket.")
                continue
            # Dieselben Regeln wie beim Hochladen: ein selbst gebautes Paket
            # ist kein Weg an Groesse, Format und Schluessel vorbei.
            try:
                mime = (
                    dienst.pruefe_bild(mime, len(inhalt))
                    if schluessel == "bild"
                    else dienst.pruefe_medium(str(schluessel), eingabe.daten, mime, len(inhalt))
                )
            except ServiceError as fehler:
                paket.hinweise.append(f"Frage {nummer}: {verweis} nicht übernommen ({fehler}).")
                continue
            medien[str(schluessel)] = (mime, inhalt)
        paket.fragen.append(ImportFrage(eingabe=eingabe, medien=medien))
    return paket


def _mime_aus_name(name: str) -> str | None:
    endung = name.rsplit(".", 1)[-1].lower()
    return next((mime for mime, e in ENDUNGEN.items() if e == endung), None)


def schreibe_paket(titel: str, beschreibung: str, fragen: Sequence[ImportFrage]) -> bytes:
    eintraege: list[dict[str, Any]] = []
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", compression=zipfile.ZIP_DEFLATED) as archiv:
        for nummer, frage in enumerate(fragen, start=1):
            eintrag = frage.eingabe.model_dump(mode="json")
            verweise: dict[str, str] = {}
            for schluessel, (mime, inhalt) in frage.medien.items():
                name = f"medien/{nummer}-{schluessel}.{ENDUNGEN.get(mime, 'bin')}"
                archiv.writestr(name, inhalt)
                verweise[schluessel] = name
            if verweise:
                eintrag["medien"] = verweise
            eintraege.append(eintrag)
        archiv.writestr(
            "katalog.json",
            json.dumps(
                {
                    "format": FORMAT,
                    "version": VERSION,
                    "titel": titel,
                    "beschreibung": beschreibung,
                    "fragen": eintraege,
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
    return puffer.getvalue()


# ------------------------------------------------------------- CSV

#: Die Vorlage zum Herunterladen - sie liest sich selbst wieder fehlerfrei
#: ein (test_die_vorlage_laesst_sich_selbst_wieder_lesen).
CSV_VORLAGE = (
    "typ;frage;loesung;optionen;punkte;kategorie;zeit\n"
    "freitext;Hauptstadt von Frankreich?;Paris|Paris, Frankreich;;2;Erdkunde;30\n"
    "zahl;Wie viele Beine hat eine Spinne?;8;0|Beine;1;Natur;\n"
    "auswahl;Welche Farbe hat ein klarer Himmel?;Blau;Rot|Blau|Grün;1;;20\n"
    "auswahl;Welche sind Primzahlen?;2|3;2|3|4;2;Mathe;\n"
    "schaetzung;Wie hoch ist der Eiffelturm?;330;100|500|m;3;Bauwerke;\n"
    "sortieren;Ordne vom kleinsten zum größten Tier;;Maus|Hund|Elefant;2;Natur;\n"
    "zuordnen;Ordne die Hauptstädte zu;;Frankreich=Paris|Italien=Rom|Spanien=Madrid;2;"
    "Erdkunde;\n"
    "buzzer;Wer malte die Mona Lisa?;Leonardo da Vinci;;3;Kunst;\n"
)

_CSV_SPALTEN = {
    "typ": "typ",
    "frage": "frage",
    "loesung": "loesung",
    "lösung": "loesung",
    "antwort": "loesung",
    "optionen": "optionen",
    "punkte": "punkte",
    "kategorie": "kategorie",
    "zeit": "zeit",
    "zeitlimit": "zeit",
}

_CSV_TYPEN = {
    "freitext": "freitext",
    "text": "freitext",
    "frei": "freitext",
    "zahl": "zahl",
    "auswahl": "auswahl",
    "wahl": "auswahl",
    "schaetzung": "schaetzung",
    "schätzung": "schaetzung",
    "schaetzfrage": "schaetzung",
    "sortieren": "sortieren",
    "zuordnen": "zuordnen",
    "buzzer": "buzzer",
}

#: Brauchen ein Bild - das steht in keiner Tabelle.
_CSV_MIT_BILD = {"bild", "hotspot", "bildauswahl"}


def _csv_text(roh: bytes) -> str:
    """UTF-8 mit oder ohne BOM; sonst so, wie ein deutsches Excel unter
    Windows speichert ("CSV (Trennzeichen-getrennt)" ist cp1252)."""
    for kodierung in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return roh.decode(kodierung)
        except UnicodeDecodeError:
            continue
    return roh.decode("latin-1")  # pragma: no cover - latin-1 liest jedes Byte


def _csv_liste(text: str) -> list[str]:
    return [teil.strip() for teil in text.split("|") if teil.strip()]


def _csv_daten(typ: str, loesung: str, optionen: list[str]) -> FrageDaten:
    if typ == "freitext":
        return FreitextDaten(loesungen=_csv_liste(loesung))
    if typ == "buzzer":
        return BuzzerDaten(loesung=loesung[:200])
    if typ == "zahl":
        zahl = _zahl_oder_none(loesung)
        if zahl is None or not loesung.strip():
            raise ValueError("die Lösung ist keine Zahl")
        toleranz = _zahl_oder_none(optionen[0]) if optionen else None
        return ZahlDaten(
            loesung=zahl,
            toleranz=toleranz or 0,
            einheit=optionen[1][:20] if len(optionen) > 1 else "",
        )
    if typ == "schaetzung":
        unten = _zahl_oder_none(optionen[0]) if len(optionen) > 1 else None
        oben = _zahl_oder_none(optionen[1]) if len(optionen) > 1 else None
        if unten is None or oben is None:
            raise ValueError("der Bereich fehlt - in optionen als min|max")
        zahl = _zahl_oder_none(loesung)
        if zahl is None:
            raise ValueError("die Lösung ist keine Zahl")
        return SchaetzDaten(
            minimum=unten,
            maximum=oben,
            loesung=zahl,
            einheit=optionen[2][:20] if len(optionen) > 2 else "",
        )
    if typ == "auswahl":
        richtig = {r.casefold() for r in _csv_liste(loesung)}
        return AuswahlDaten(
            optionen=[Option(text=o, richtig=o.casefold() in richtig) for o in optionen]
        )
    if typ == "sortieren":
        return SortierDaten(elemente=optionen)
    paare = []
    for eintrag in optionen:
        links, gleich, rechts = eintrag.partition("=")
        if not gleich:
            raise ValueError("Paare stehen in optionen als links=rechts")
        paare.append(Paar(links=links.strip(), rechts=rechts.strip()))
    return ZuordnenDaten(paare=paare)


def _csv_frage(zeile: dict[str, str]) -> ImportFrage:
    roh_typ = zeile.get("typ", "").strip().casefold()
    if roh_typ in _CSV_MIT_BILD:
        raise ValueError(
            f"„{roh_typ}“ braucht ein Bild - lege diese Frage im Katalog an und lade es dort hoch"
        )
    typ = _CSV_TYPEN.get(roh_typ)
    if typ is None:
        raise ValueError(f"Fragetyp „{roh_typ}“ gibt es nicht")
    zeit = zeile.get("zeit", "").strip()
    zeitlimit = _zahl_oder_none(zeit) if zeit else None
    if zeit and (zeitlimit is None or not math.isfinite(zeitlimit)):
        raise ValueError("die Zeit ist keine Zahl")
    eingabe = FrageEingabe(
        text=zeile.get("frage", "")[:500],
        kategorie=zeile.get("kategorie", "")[:60],
        punkte=_punkte(zeile.get("punkte") or None),
        zeitlimit=int(zeitlimit) if zeitlimit is not None else None,
        daten=_csv_daten(typ, zeile.get("loesung", ""), _csv_liste(zeile.get("optionen", ""))),
    )
    return ImportFrage(eingabe=eingabe, medien={})


def _lies_csv(roh: bytes, titel: str | None) -> Paket | None:
    """Fragen aus einer Tabelle - eine Zeile je Frage, die Spalten wie in
    ``CSV_VORLAGE``. ``None``, wenn es gar keine solche Tabelle ist."""
    text = _csv_text(roh).lstrip("﻿")
    zeilen = text.splitlines()
    kopfzeile = next((z for z in zeilen if z.strip()), "")
    trenner = max((";", ",", "\t"), key=kopfzeile.count)
    leser = csv.reader(io.StringIO(text), delimiter=trenner)
    kopf: list[str] | None = None
    fragen: list[tuple[int, dict[str, str]]] = []
    for nummer, felder in enumerate(leser, start=1):
        if not any(f.strip() for f in felder):
            continue
        if kopf is None:
            kopf = [_CSV_SPALTEN.get(f.strip().casefold(), "") for f in felder]
            if "typ" not in kopf or "frage" not in kopf:
                return None
            continue
        fragen.append((nummer, {s: f.strip() for s, f in zip(kopf, felder, strict=False) if s}))
    if kopf is None:
        return None
    if len(fragen) > MAX_FRAGEN:
        raise ImportUngueltig(f"Mehr als {MAX_FRAGEN} Fragen in einem Katalog gehen nicht.")
    if not fragen:
        raise ImportUngueltig("In der Tabelle steht keine Frage.")
    paket = Paket(
        titel=_titel(titel, "Aus CSV übernommen"), beschreibung="", fragen=[], hinweise=[]
    )
    for nummer, zeile in fragen:
        try:
            paket.fragen.append(_csv_frage(zeile))
        except (ValidationError, ValueError) as fehler:
            paket.hinweise.append(f"Zeile {nummer}: nicht übernommen ({_grund(fehler)}).")
    return paket
