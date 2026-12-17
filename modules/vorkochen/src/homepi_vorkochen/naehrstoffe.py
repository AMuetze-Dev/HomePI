"""Naehrwerte: woher sie kommen und welche zu einer Zutat gehoeren. Rein.

Grundlebensmittel kommen aus dem Bundeslebensmittelschluessel 4.0 des Max
Rubner-Instituts, der dem Modul beiliegt (``daten/bls.csv.gz``, erzeugt von
``scripts/bls_umwandeln.py``). Markenprodukte kommen ueber ihre EAN aus Open
Food Facts, alles andere von der Packung abgetippt.

Die Zuordnung "Zutat -> Lebensmittel" ist eine Schaetzung nach Woertern. Sie
steht sichtbar an jeder Zutat und laesst sich dort aendern.
"""

from __future__ import annotations

import csv
import gzip
import io
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any

from .dienst import Naehrwerte

QUELLE_BLS = (
    "Bundeslebensmittelschlüssel 4.0, Max Rubner-Institut (2025), "
    "DOI 10.25826/Data20251217-134202-0"
)
#: Ohne diese Woerter ist meist das Rohe gemeint.
_ZUBEREITET = {
    "gebraten",
    "gekocht",
    "gegart",
    "gegrillt",
    "gebacken",
    "geschmort",
    "frittiert",
    "gedünstet",
    "paniert",
    "konserve",
    "getrocknet",
    "mariniert",
    "überbacken",
    "geröstet",
}
_FUELLWOERTER = {"roh", "und", "mit", "ohne", "in", "vom", "von", "aus", "frisch"}
#: So heisst es im Laden, so im BLS. Schluessel wie ``schluessel()`` sie bildet.
_UMSCHREIBEN = {
    "wasser": "Trinkwasser",
    "leitungswasser": "Trinkwasser",
    "rote linsen": "Linse rot reif",
    "linsen rot": "Linse rot reif",
    "linsen": "Linse reif",
    "haehnchenschenkel": "Hähnchen Oberschenkel mit Haut roh",
    "haehnchenoberschenkel": "Hähnchen Oberschenkel mit Haut roh",
    "haehnchen oberschenkel": "Hähnchen Oberschenkel mit Haut roh",
    "haehnchenunterschenkel": "Hähnchen Unterschenkel mit Haut roh",
    "nudeln": "Teigwaren eifrei roh",
    "pasta": "Teigwaren eifrei roh",
    "spaghetti": "Teigwaren eifrei roh",
    "penne": "Teigwaren eifrei roh",
    "fusilli": "Teigwaren eifrei roh",
    "makkaroni": "Teigwaren eifrei roh",
    "lasagneplatten": "Teigwaren eifrei roh",
    "vollkornnudeln": "Vollkornteigwaren eifrei roh",
}
#: Darunter ist es eher Zufall als Treffer. Lieber keine Zuordnung als eine
#: falsche: Eine fehlende faellt in der Zutatenliste auf, eine falsche nicht.
MINDEST = 2.5
#: Kennzeichnen ein Gericht, nicht eine Zutat.
_GERICHT = {
    "carne",
    "forno",
    "geschichtet",
    "eintopf",
    "suppe",
    "salat",
    "auflauf",
    "brei",
    "kuchen",
    "gebaeck",
    "bratlinge",
    "plaetzchen",
    "brot",
    "teig",
    "caprese",
    "aufstrich",
    "pudding",
    "einlauf",
    "torte",
    "biskuit",
    "suppeneinlage",
}
#: Ohne Gewicht beim Vergleich: "45 % Fett i. Tr."
_ANGABEN = {"fett", "tr", "mind", "i", "fettstufe", "magerstufe"}
#: Wie man es sagt -> wie es im BLS steht.
_GLEICH = {"brokkoli": "broccoli", "zucchino": "zucchini", "ei": "huehnerei", "eier": "huehnerei"}
_EAN = re.compile(r"^\d{13}$|^\d{12}$")


@dataclass(frozen=True, slots=True)
class Lebensmittel:
    code: str
    name: str
    naehrwerte: Naehrwerte | None
    packung_g: int | None = None


def _zahl(text: str) -> float | None:
    return float(text) if text.strip() else None


def lies_bls(roh: bytes) -> Iterator[Lebensmittel]:
    with gzip.open(io.BytesIO(roh), "rt", encoding="utf-8", newline="") as datei:
        for zeile in csv.DictReader(datei):
            werte = [_zahl(zeile[k]) for k in ("kcal", "eiweiss", "fett", "kh")]
            naehrwerte = (
                None
                if any(w is None for w in werte)
                else Naehrwerte(*(w for w in werte if w is not None))
            )
            yield Lebensmittel(zeile["code"], zeile["name"], naehrwerte)


def bls_datei() -> bytes:
    return (resources.files(__package__) / "daten" / "bls.csv.gz").read_bytes()


@cache
def bls() -> dict[str, Lebensmittel]:
    """Einmal je Prozess, rund 7000 Eintraege - das ist schneller als jede Abfrage."""
    return {lm.code: lm for lm in lies_bls(bls_datei())}


# --- Zuordnen ------------------------------------------------------------------------


def _einfach(wort: str) -> str:
    return (
        wort.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    )


def _woerter(text: str, *, gleich: bool = True) -> list[str]:
    woerter = re.findall(r"[a-z0-9]+", _einfach(text))
    return [_GLEICH.get(w, w) for w in woerter] if gleich else woerter


def _stamm(wort: str) -> str:
    """Grob ohne Mehrzahl: "kichererbsen" -> "kichererbs", "kichererbse" -> "kichererbs"."""
    for endung in ("en", "n", "e", "s"):
        if wort.endswith(endung) and len(wort) - len(endung) >= 4:
            return wort[: -len(endung)]
    return wort


def schluessel(name: str) -> str:
    """Damit "Hähnchen-Brust" und "hähnchen brust" dieselbe Zutat sind."""
    return " ".join(_woerter(name))


def suchwoerter(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.casefold()) if w not in _FUELLWOERTER]


def _teil(frage: str, wort: str) -> bool:
    """Steckt das eine im anderen, vorn oder hinten? "speisezwiebel" ~ "zwiebel"."""
    kurz, lang = sorted((frage, wort), key=len)
    return len(kurz) >= 4 and (lang.startswith(kurz) or lang.endswith(kurz))


def _passung(frage: str, woerter: Sequence[str]) -> float:
    beste = 0.0
    for wort in woerter:
        if frage == wort or _stamm(frage) == _stamm(wort):
            wert = 3.5
        elif _teil(frage, wort):
            wert = 2.0
            if frage.startswith(wort):
                # Zusammengesetzt: "rinderhackfleisch" = "rind" + "...hackfleisch"
                rest = frage[len(wort) :]
                wert += 2.0 * any(
                    w != wort and len(w) >= 3 and (w.startswith(rest) or frage.endswith(w))
                    for w in woerter
                )
        else:
            continue
        beste = max(beste, wert)
    return beste


def bewerte(suche: str, name: str) -> float:
    fragen = [w for w in _woerter(suche) if w not in _FUELLWOERTER]
    woerter = _woerter(name, gleich=False)
    treffer = [_passung(f, woerter) for f in fragen]
    if not any(treffer):
        return 0.0
    wert = sum(treffer)
    zubereitet = {_einfach(z) for z in _ZUBEREITET}
    roh_gemeint = not (set(_woerter(suche)) & zubereitet)
    if roh_gemeint and "roh" in woerter:
        wert += 0.5
    if roh_gemeint and set(woerter) & zubereitet:
        wert -= 1.5

    def gefragt(w: str) -> bool:
        return any(f == w or _stamm(f) == _stamm(w) or _teil(f, w) for f in fragen)

    # Im BLS steht das Lebensmittel vorn: "Rind Hackfleisch", "Lachs roh".
    if woerter and any(
        f == woerter[0] or _stamm(f) == _stamm(woerter[0]) or _teil(f, woerter[0]) for f in fragen
    ):
        wert += 1.0
    uebrig = [
        w
        for w in woerter
        if w not in _FUELLWOERTER | _ANGABEN and not w.isdigit() and not gefragt(w)
    ]
    wert -= sum(1.0 if w in _GERICHT else 0.15 for w in uebrig)
    return wert


def _anfrage(suche: str) -> str:
    return _UMSCHREIBEN.get(" ".join(_woerter(suche, gleich=False)), suche)


def bester_treffer(suche: str, kandidaten: Sequence[tuple[str, str]]) -> str | None:
    """Der Code des am besten passenden Namens, sonst ``None``."""
    frage = _anfrage(suche)
    besten = max(kandidaten, key=lambda k: bewerte(frage, k[1]), default=None)
    if besten is None or bewerte(frage, besten[1]) < MINDEST:
        return None
    return besten[0]


def treffer(suche: str, kandidaten: Sequence[tuple[str, str]], anzahl: int = 12) -> list[str]:
    """Fuer die Suche von Hand: auch Schwaches, das beste zuerst."""
    frage = _anfrage(suche)
    bewertet = [(bewerte(frage, name), code) for code, name in kandidaten]
    return [code for wert, code in sorted(bewertet, key=lambda t: -t[0]) if wert > 0][:anzahl]


# --- Open Food Facts -----------------------------------------------------------------


def ist_ean(text: str) -> bool:
    return bool(_EAN.match(text))


def packung_g(menge: str) -> int | None:
    """ "450 g" -> 450, "1,5 kg" -> 1500. Mehrfachpackungen bleiben offen."""
    fund = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml)\s*", menge.casefold())
    if fund is None:
        return None
    zahl = float(fund.group(1).replace(",", "."))
    return round(zahl * (1000 if fund.group(2) in ("kg", "l") else 1))


def aus_open_food_facts(ean: str, antwort: dict[str, Any]) -> Lebensmittel | None:
    produkt = antwort.get("product") if antwort.get("status") == 1 else None
    if not isinstance(produkt, dict):
        return None
    werte = produkt.get("nutriments") or {}

    def wert(name: str) -> float:
        roh = werte.get(name)
        return float(roh) if isinstance(roh, int | float) else 0.0

    kcal = wert("energy-kcal_100g") or wert("energy_100g") / 4.184
    name = str(produkt.get("product_name") or "").strip() or f"Produkt {ean}"
    marke = str(produkt.get("brands") or "").split(",")[0].strip()
    return Lebensmittel(
        code=f"off:{ean}",
        name=f"{name} ({marke})" if marke else name,
        naehrwerte=Naehrwerte(
            kcal, wert("proteins_100g"), wert("fat_100g"), wert("carbohydrates_100g")
        )
        if kcal
        else None,
        packung_g=packung_g(str(produkt.get("quantity") or "")),
    )
