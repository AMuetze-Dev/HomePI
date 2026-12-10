"""Das Blatt selbst: was darauf steht, und was nicht darauf stehen darf."""

from __future__ import annotations

import dataclasses
import re

from einsatzbeispiel import (
    OLE,
    SPIEL,
    TINO,
    W1,
    W2,
    aufstellung,
    bild,
    dieses,
    einsatz,
)
from homepi_pruefdienst.einsatzbild import Uebersicht
from homepi_pruefdienst.einsatzblatt import als_html


def blatt(**abweichend: object) -> Uebersicht:
    return dataclasses.replace(
        bild(
            aufstellung(OLE, bank=(TINO,)),
            {
                "p-ole": [
                    dieses(90),
                    einsatz(W2, "11-22", 90),
                    einsatz(W2, "08-23", 64, art="Pokal"),
                ],
                "p-tino": [dieses(30), einsatz(W1, "11-21", 12)],
            },
        ),
        **abweichend,  # type: ignore[arg-type]
    )


def ohne_auszeichnung(html: str) -> str:
    """Nur was man liest."""
    koerper = html.split("<body>", 1)[1]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", koerper))


def test_kein_platzhalter_bleibt_stehen() -> None:
    assert "{{" not in als_html(blatt())


def test_der_kopf_nennt_mannschaft_und_spiel() -> None:
    text = ohne_auszeichnung(als_html(blatt()))

    assert "Einsatzübersicht SG Weixdorf 3" in text
    assert "SV Dresden-Neustadt – SG Weixdorf 3" in text
    assert "So., 29.11.2026, 11:00" in text
    assert "12 von 26" in text
    assert "633203082" in text
    assert "Staffel Brandible Stadtliga C · Saison 26/27" in text


def test_es_bleibt_neutral() -> None:
    """Der Staffelleiter legt Daten vor. Bewerten soll das Gericht."""
    text = ohne_auszeichnung(als_html(blatt()))

    assert "keine sportrechtliche Bewertung" in text
    for wort in ("Einspruch", "Datengrundlage", "Abgerufen", "Erstellt von"):
        assert wort not in text


def test_was_nicht_bekannt_ist_fehlt_statt_leer_dazustehen() -> None:
    spiel = dataclasses.replace(SPIEL, spielnummer="", spieltag="", ergebnis="", anstoss="")
    text = ohne_auszeichnung(als_html(blatt(spiel=spiel)))

    assert "Spielnummer" not in text
    assert "Ergebnis" not in text
    assert "So., 29.11.2026" in text


def test_startelf_und_ersatz_stehen_getrennt() -> None:
    text = ohne_auszeichnung(als_html(blatt()))

    start, ersatz = text.index("· Startelf"), text.index("· Ersatz")
    assert start < text.index("Lossin, Ole") < ersatz < text.index("Schipp, Tino")


def test_die_zahlen_stehen_in_der_tabelle() -> None:
    text = ohne_auszeichnung(als_html(blatt()))

    assert "2 / 154'" in text  # Lossin bei Weixdorf 2: 90 + 64
    assert "1 / 12'" in text


def test_ohne_hoehere_mannschaften_keine_pruefseite() -> None:
    html = als_html(bild(aufstellung(OLE), {"p-ole": [dieses(90)]}, hoehere=()))

    assert "§ 68 (2)" not in ohne_auszeichnung(html)
    assert "keine höherklassigen Mannschaften" in ohne_auszeichnung(html)


def test_ohne_ersatzspieler_keine_ersatzseite() -> None:
    html = als_html(bild(aufstellung(OLE), {"p-ole": [dieses(90)]}))

    assert "· Ersatz" not in ohne_auszeichnung(html)


def test_fehlende_einsatzdaten_stehen_als_solche_da() -> None:
    html = als_html(bild(aufstellung(OLE, TINO), {"p-ole": [dieses(90)], "p-tino": None}))
    text = ohne_auszeichnung(html)

    assert "keine Einsatzdaten" in text
    assert "lagen keine Einsatzdaten vor: Schipp, Tino" in text


def test_namen_werden_entschaerft() -> None:
    """Vereinsnamen kommen von außen. In der Seite und in der Fußzeile."""
    html = als_html(blatt(mannschaft='<img src=x onerror=1>"; } body { display:none'))

    assert "<img" not in html
    assert 'onerror=1>"' not in html
    fuss = re.search(r"@bottom-left \{ content: \"(.*?)\";", html)
    assert fuss is not None
    assert not set(fuss.group(1)) & set("<>{};")


def test_eine_lange_saison_bekommt_zwei_seiten_verlauf() -> None:
    kurz = als_html(blatt())
    spaet = dataclasses.replace(SPIEL, datum=SPIEL.datum.replace(year=2027, month=5))
    lang = als_html(bild(aufstellung(OLE), {"p-ole": [einsatz(W2, "08-23", 9)]}, spiel=spaet))

    assert kurz.count("Einsätze im Saisonverlauf") == 1
    assert lang.count("Einsätze im Saisonverlauf") == 3


def test_gleiche_nummern_bekommen_buchstaben() -> None:
    """Zwei Mannschaften ohne Zahl im Namen hießen sonst beide "1"."""
    html = als_html(
        bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90)]},
            hoehere=("SpG Nord", "SpG Süd"),
        )
    )

    assert "A = SpG Nord" in ohne_auszeichnung(html)
    assert "B = SpG Süd" in ohne_auszeichnung(html)
