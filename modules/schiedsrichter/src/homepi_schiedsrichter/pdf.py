"""Die Spesenquittung des SVFD ausfuellen.

Der Vordruck ist ein AcroForm mit 35 Feldern, deren Namen zufaellig sind
("Text-iRxJdhaFTe"). Welches Feld wofuer steht, ist hier einmal anhand ihrer
Lage auf der Seite festgehalten. Fehlt eines, bricht das Ausfuellen laut ab,
statt einen Wert stillschweigend fallen zu lassen.

Die zweite Zeile unter "Fahrtkosten mit" hat im Vordruck kein Feld. Dort
stehen die Mitfahrer-Kilometer bzw. der Fahrschein, deshalb legen wir je
Person ein Feld an derselben Stelle an.
"""

from __future__ import annotations

import datetime as dt
import io
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    TextStringObject,
)

from . import dienst

VORDRUCK = Path(__file__).resolve().parent / "vordrucke" / "SR-Quittung.pdf"

KOPF = {
    "tag": "Text-iRxJdhaFTe",
    "monat": "Text-7vH2D8aTfq",
    "jahr": "Text-3ByAXY1Qt4",
    "spielort": "Text-4gq6owOoNz",
    "heim": "Text-LxvNjib5B7",
    "gast": "Text-z-H3ALV6bx",
    "gesamt": "Text-maYCP-Hla8",
    "ort_und_datum": "Text-fPBdZvbDIT",
}

#: Je Rolle: Name, Strasse, Wohnort, Fahrt (Mittel, Menge, Satz),
#: Fahrtkosten, Spesen, Gesamt.
PERSON = {
    "SR": (
        "Text-LD5EH3S1RY", "Text-GHPYiNI6kk", "Text-M51Fr4hXj-",
        "Text-t4HE-v-Ycn", "Text-yrb998lXiy", "Text-RoJfgayCda",
        "Text-J_b_r6ZAxf", "Text-ugcdZnHPYh", "Text-FNcWBiGsUY",
    ),
    "SRA1": (
        "Text-1ZsjvZqMKx", "Text-oY9Q0hk2CX", "Text-JodVGrXK_k",
        "Text-OP7RYmDCO9", "Text-W6b9gVlRzb", "Text-RLhIatHFRn",
        "Text-e_l1zWOZBr", "Text-IX2_XPQN23", "Text-YT4ku-siq5",
    ),
    "SRA2": (
        "Text-QOdkqIH0m0", "Text-wj45EK3And", "Text--9aNKCQUF-",
        "Text-13osL4ygEj", "Text-cVv1PB-GSJ", "Text-h_xtoeEkMz",
        "Text-GbaecZYbXe", "Text-U2E_p40qFG", "Text-vD0R2yzJPr",
    ),
}  # fmt: skip

#: Die zweite Zeile "Fahrtkosten mit", die der Vordruck nicht als Feld hat.
#: Lage in Punkten (links, unten, rechts, oben), abgelesen an den Linien.
ZWEITE_ZEILE = {
    "SR": ("Homepi-Zeile2-SR", (248.0, 576.0, 422.0, 588.0)),
    "SRA1": ("Homepi-Zeile2-SRA1", (248.0, 382.0, 422.0, 394.0)),
    "SRA2": ("Homepi-Zeile2-SRA2", (248.0, 182.0, 422.0, 194.0)),
}


def felder(
    kopf: Mapping[str, str],
    datum: dt.date,
    personen: Mapping[str, Mapping[str, str]],
    abrechnung: dienst.Abrechnung,
) -> dict[str, str]:
    """Feldname -> Text. `kopf`: spielort, heim, gast, ort_und_datum;
    `personen`: je Rolle name, strasse, wohnort."""
    werte = {
        KOPF["tag"]: f"{datum.day:02d}",
        KOPF["monat"]: f"{datum.month:02d}",
        KOPF["jahr"]: f"{datum.year}",
        KOPF["spielort"]: kopf.get("spielort", ""),
        KOPF["heim"]: kopf.get("heim", ""),
        KOPF["gast"]: kopf.get("gast", ""),
        KOPF["ort_und_datum"]: kopf.get("ort_und_datum", ""),
        KOPF["gesamt"]: dienst.euro_text(abrechnung.gesamt),
    }
    for posten in abrechnung.personen:
        person = personen.get(posten.rolle, {})
        name, strasse, wohnort, mittel, menge, satz, fahrt, spesen, gesamt = PERSON[posten.rolle]
        werte |= {
            name: person.get("name", ""),
            strasse: person.get("strasse", ""),
            wohnort: person.get("wohnort", ""),
            mittel: posten.zeile[0],
            menge: posten.zeile[1],
            satz: posten.zeile[2],
            ZWEITE_ZEILE[posten.rolle][0]: posten.zeile[3],
            fahrt: dienst.euro_text(posten.fahrtkosten),
            spesen: dienst.euro_text(posten.spesen),
            gesamt: dienst.euro_text(posten.gesamt),
        }
    return werte


def _felderliste(wurzel: Any) -> ArrayObject:
    return cast(ArrayObject, wurzel["/AcroForm"].get_object()["/Fields"].get_object())


def _zweite_zeilen_anlegen(schreiber: PdfWriter) -> None:
    seite = schreiber.pages[0]
    anmerkungen = cast(ArrayObject, seite[NameObject("/Annots")].get_object())
    felderliste = _felderliste(schreiber._root_object)
    for name, (links, unten, rechts, oben) in ZWEITE_ZEILE.values():
        feld = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Tx"),
                NameObject("/T"): TextStringObject(name),
                NameObject("/Rect"): ArrayObject(
                    [FloatObject(links), FloatObject(unten), FloatObject(rechts), FloatObject(oben)]
                ),
                NameObject("/F"): NumberObject(4),
                NameObject("/DA"): TextStringObject("/TiRo 9 Tf 0 g"),
                NameObject("/P"): seite.indirect_reference,
            }
        )
        verweis = schreiber._add_object(feld)
        anmerkungen.append(verweis)
        felderliste.append(verweis)


def als_pdf(werte: Mapping[str, str], vordruck: Path | None = None) -> bytes:
    quelle = vordruck or VORDRUCK
    leser = PdfReader(str(quelle))
    vorhanden = {str(f.get_object().get("/T")) for f in _felderliste(leser.trailer["/Root"])}
    erwartet = set(KOPF.values()) | {f for t in PERSON.values() for f in t}
    fehlt = sorted(erwartet - vorhanden)
    if fehlt:
        raise ValueError(
            "Der Vordruck hat diese Felder nicht (mehr): "
            + ", ".join(fehlt)
            + ". Vermutlich eine neue Fassung des Verbands."
        )

    schreiber = PdfWriter(clone_from=leser)
    # Der Vordruck traegt je Feld einen zweiten, zufaelligen Namen (/TM).
    # pypdf fuehrt die Felder dann unter diesem - und das Ausfuellen nach /T
    # liefe ins Leere.
    for feld in _felderliste(schreiber._root_object):
        feld.get_object().pop("/TM", None)
    _zweite_zeilen_anlegen(schreiber)
    schreiber.set_need_appearances_writer(True)
    schreiber.update_page_form_field_values(schreiber.pages[0], dict(werte), auto_regenerate=False)
    # Titel und Autor der Vorlage nennen den, der sie angelegt hat.
    schreiber.metadata = None
    schreiber.add_metadata({"/Title": "Spesenquittung Schiedsrichter", "/Producer": "HomePI"})

    puffer = io.BytesIO()
    schreiber.write(puffer)
    return puffer.getvalue()
