"""Leser der Angebotsseiten - eine Funktion je Kette, Text hinein, Angebote heraus.

REIN wie dienst.py: kein Netz, keine Datenbank. Abgeholt wird in abruf.py.

Gelesen werden nur die oeffentlichen Angebotsseiten, so wie ein Browser sie
bekommt - kein Login, keine umgangene Sperre. Jede Kette liefert ihre Daten
anders:

- Penny: schema.org-Strukturdaten (``application/ld+json``)
- Aldi Nord: die Daten der Next.js-Seite (``__NEXT_DATA__``)
- Kaufland: die eingebetteten Daten der Seite (``window.SSR``), je Filiale
- Netto: nur HTML - Karten mit Name, Menge, Preis und Abschnittsdatum

Aendert eine Kette ihren Aufbau, wirft der Leser ``SeiteUnlesbar`` - der
Abrufstatus zeigt das dann an der Kette, statt still nichts zu finden.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from .dienst import Angebot, Kette, normalisiere

ZONE = ZoneInfo("Europe/Berlin")


class SeiteUnlesbar(Exception):
    """Die Seite hat nicht den Aufbau, den der Leser kennt."""


# --- Preise und Mengen -------------------------------------------------------

_ZAHL = r"\d+(?:[.,](?:\d+|-))?"
_GRUNDPREIS = re.compile(
    rf"(1|100)\s*(kg|g|liter|l|ml)\s*=\s*({_ZAHL})(?:\s*[-–]\s*({_ZAHL}))?",  # noqa: RUF001 - Spannen mit Halbgeviertstrich
    re.IGNORECASE,
)
_PREIS = re.compile(r"(\d+)(?:[.,](\d{1,2}|-))?")
_JE_EINHEIT = re.compile(r"^(?:je|pro)\s+(100\s*g|100\s*ml|kg|1\s*kg|l|1\s*l|liter)\b", re.I)


def _zahl(text: str) -> Decimal:
    text = text.replace(",", ".")
    if text.endswith(".-"):
        text = text[:-2]
    return Decimal(text).quantize(Decimal("0.01"))


def preis(text: str) -> Decimal:
    """ "1.69", "19.-", "Ab 1.49", "0.99*" -> Decimal."""
    treffer = _PREIS.search(text)
    if treffer is None:
        raise ValueError(f"Kein Preis in {text!r}")
    euro, cent = treffer.groups()
    return Decimal(f"{euro}.{'00' if cent in (None, '-') else cent.ljust(2, '0')}")


def grundpreis(text: str) -> tuple[Decimal, str] | None:
    """Der Preis je kg oder Liter, wie die Kette ihn nennt.

    Bei einer Spanne ("1 kg = 7.97 - 6.98", verschiedene Groessen) zaehlt der
    niedrigere Wert. 100 g und 100 ml werden auf kg und Liter umgerechnet.
    """
    treffer = _GRUNDPREIS.search(text)
    if treffer is None:
        return None
    menge, einheit, erster, zweiter = treffer.groups()
    wert = min(_zahl(z) for z in (erster, zweiter) if z)
    einheit = einheit.lower()
    if einheit in ("g", "ml"):
        if menge != "100":
            return None
        wert *= 10
    return wert, "kg" if einheit in ("kg", "g") else "l"


def _aus_einheit(text: str, betrag: Decimal) -> tuple[Decimal, str] | None:
    """ "je kg", "pro kg", "je 100 g": der Preis ist selbst ein Grundpreis."""
    treffer = _JE_EINHEIT.match(text.strip())
    if treffer is None:
        return None
    einheit = treffer.group(1).replace(" ", "").lower()
    if einheit == "100g":
        return betrag * 10, "kg"
    if einheit == "100ml":
        return betrag * 10, "l"
    return betrag, "kg" if einheit.endswith("kg") else "l"


def _grundpreis_oder_einheit(
    texte: tuple[str | None, ...], betrag: Decimal
) -> tuple[Decimal | None, str | None]:
    for text in texte:
        if text and (gefunden := grundpreis(text)):
            return gefunden
    for text in texte:
        if text and (gefunden := _aus_einheit(text, betrag)):
            return gefunden
    return None, None


# --- Penny -------------------------------------------------------------------

_LD_JSON = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def _knoten(daten: Any) -> Iterator[dict[str, Any]]:
    if isinstance(daten, dict):
        yield daten
        for wert in daten.values():
            yield from _knoten(wert)
    elif isinstance(daten, list):
        for wert in daten:
            yield from _knoten(wert)


def penny(seite: str) -> list[Angebot]:
    produkte: dict[str, Angebot] = {}
    for block in _LD_JSON.findall(seite):
        for knoten in _knoten(json.loads(block)):
            if knoten.get("@type") != "Product" or "offers" not in knoten:
                continue
            angebot = _penny_produkt(knoten)
            produkte.setdefault(angebot.kennung, angebot)
    if not produkte:
        raise SeiteUnlesbar("Penny: keine Angebote in den Strukturdaten der Seite")
    return list(produkte.values())


def _penny_produkt(produkt: dict[str, Any]) -> Angebot:
    angebot = produkt["offers"]
    beschreibung = produkt.get("description") or ""
    betrag = preis(str(angebot["price"]))
    grund, einheit = _grundpreis_oder_einheit((beschreibung,), betrag)
    return Angebot(
        kette=Kette.PENNY,
        kennung=produkt.get("url") or produkt.get("@id") or produkt["name"],
        titel=normalisiere(produkt["name"]),
        menge=normalisiere(beschreibung.split("(")[0]),
        preis=betrag,
        streichpreis=None,
        streichpreis_art=None,
        grundpreis=grund,
        grundeinheit=einheit,
        bedingung="Penny App" if "App" in (angebot.get("description") or "") else None,
        gueltig_von=date.fromisoformat(angebot["validFrom"]),
        gueltig_bis=date.fromisoformat(angebot["validThrough"]),
        bild=produkt.get("image"),
        link=produkt.get("url"),
    )


# --- Aldi Nord ---------------------------------------------------------------

_NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)
_ALDI_EINHEIT = {"kg": ("kg", 1), "liter": ("l", 1), "l": ("l", 1), "100 g": ("kg", 10)}


def _aldi_einheit(skala: str) -> tuple[str, int] | None:
    """ "kg", "100 g", "kg (Nettogewicht = ATG)" -> Einheit und Faktor.

    Ein Zusatz in Klammern aendert nichts an der Einheit. Was weder kg noch l
    ergibt, taugt nicht zum Vergleich und faellt weg.
    """
    return _ALDI_EINHEIT.get(skala.split("(")[0].strip().lower())


def aldi_nord(seite: str) -> list[Angebot]:
    gefunden = _NEXT_DATA.search(seite)
    if gefunden is None:
        raise SeiteUnlesbar("Aldi Nord: die Seite enthaelt keine Angebotsdaten")
    angebote: dict[str, Angebot] = {}
    for knoten in _knoten(json.loads(gefunden.group(1))):
        api = knoten.get("apiData")
        if not isinstance(api, str):
            continue
        for _name, antwort in json.loads(api):
            karte = (antwort.get("res") or {}).get("algoliaDataMap") or {}
            for produkt in karte.values():
                angebot = _aldi_produkt(produkt)
                angebote.setdefault(angebot.kennung, angebot)
    if not angebote:
        raise SeiteUnlesbar("Aldi Nord: keine Angebote in den Daten der Seite")
    return list(angebote.values())


def _aldi_tag(wert: Any, lokal: str | None) -> date:
    if lokal:
        return date.fromisoformat(lokal)
    return datetime.fromtimestamp(int(wert), ZONE).date()


def _aldi_produkt(produkt: dict[str, Any]) -> Angebot:
    aktuell = produkt["currentPrice"]
    aktion: dict[str, Any] = next(iter(produkt.get("promotionPrices") or []), {})
    streich = aktuell.get("strikePrice") or {}
    grund: Decimal | None = None
    einheit: str | None = None
    for angabe in aktuell.get("basePrice") or []:
        bekannt = _aldi_einheit(str(angabe.get("basePriceScale", "")))
        if bekannt is None:
            continue
        name, faktor = bekannt
        wert = Decimal(str(angabe["basePriceValue"])) * faktor
        if grund is None or wert < grund:
            grund, einheit = wert, name
    von = _aldi_tag(aktuell.get("validFrom"), aktion.get("validFromLocalDate"))
    marke = produkt.get("brandName")
    slug = produkt.get("productSlug")
    assets = produkt.get("assets") or [{}]
    return Angebot(
        kette=Kette.ALDI_NORD,
        kennung=f"{produkt['objectID']}-{von.isoformat()}",
        titel=normalisiere(f"{marke or ''} {produkt['name']}"),
        menge=normalisiere(produkt.get("salesUnit") or ""),
        preis=Decimal(str(aktuell["priceValue"])),
        streichpreis=(
            Decimal(str(streich["strikePriceValue"])) if "strikePriceValue" in streich else None
        ),
        streichpreis_art=(streich.get("strikePriceLabel") or "statt") if streich else None,
        grundpreis=grund,
        grundeinheit=einheit,
        bedingung=None,
        gueltig_von=von,
        gueltig_bis=_aldi_tag(aktuell.get("validUntil"), aktion.get("validUntilLocalDate")),
        bild=assets[0].get("url"),
        link=f"https://www.aldi-nord.de/produkt/{slug}.html" if slug else None,
        marke=normalisiere(marke) if marke else None,
    )


# --- Kaufland ----------------------------------------------------------------

_KAUFLAND_START = re.compile(r'\{"component"\s*:\s*"OfferTemplate"')


def kaufland(seite: str) -> list[Angebot]:
    gefunden = _KAUFLAND_START.search(seite)
    if gefunden is None:
        raise SeiteUnlesbar("Kaufland: die Seite enthaelt keine Angebotsdaten")
    daten, _ = json.JSONDecoder().raw_decode(seite, gefunden.start())
    angebote: dict[str, Angebot] = {}
    for zyklus in daten["props"]["offerData"]["cycles"]:
        for kategorie in zyklus.get("categories", []):
            for angebot in kategorie.get("offers", []):
                gelesen = _kaufland_angebot(angebot)
                angebote.setdefault(gelesen.kennung, gelesen)
    if not angebote:
        raise SeiteUnlesbar("Kaufland: keine Angebote in den Daten der Seite")
    return list(angebote.values())


def _kaufland_angebot(angebot: dict[str, Any]) -> Angebot:
    mit_karte = bool(angebot.get("loyaltyFormattedPrice"))
    if mit_karte:
        betrag = preis(angebot["loyaltyFormattedPrice"])
        alt = angebot.get("loyaltyFormattedOldPrice") or angebot.get("formattedOldPrice")
        grundtexte: tuple[str | None, ...] = (
            angebot.get("loyaltyFormattedBasePrice"),
            angebot.get("unit"),
        )
    else:
        betrag = preis(angebot.get("formattedPrice") or str(angebot["price"]))
        alt = angebot.get("formattedOldPrice")
        grundtexte = (
            angebot.get("formattedBasePrice") or angebot.get("basePrice"),
            angebot.get("unit"),
        )
    grund, einheit = _grundpreis_oder_einheit(grundtexte, betrag)
    return Angebot(
        kette=Kette.KAUFLAND,
        kennung=angebot["offerId"],
        titel=normalisiere(f"{angebot.get('title') or ''} {angebot.get('subtitle') or ''}"),
        menge=normalisiere(angebot.get("unit") or ""),
        preis=betrag,
        streichpreis=preis(alt) if alt else None,
        streichpreis_art="statt" if alt else None,
        grundpreis=grund,
        grundeinheit=einheit,
        bedingung="Kaufland Card" if mit_karte else None,
        gueltig_von=date.fromisoformat(angebot.get("salesFrom") or angebot["dateFrom"]),
        gueltig_bis=date.fromisoformat(angebot.get("salesTo") or angebot["dateTo"]),
        bild=angebot.get("listImage"),
        link=None,
        marke=normalisiere(angebot["title"])
        if angebot.get("title") and angebot.get("subtitle")
        else None,
    )


# --- Netto -------------------------------------------------------------------

_NETTO_KARTE = re.compile(r'aria-label="product-\d+"')
_NETTO_ZEITRAUM = re.compile(
    r"Angebote vom:(?:\s|<[^>]*>)*(\d{2}-\d{2}-\d{4})(?:\s|<[^>]*>)*bis(?:\s|<[^>]*>)*"
    r"(\d{2}-\d{2}-\d{4})"
)
_NETTO_TAG = re.compile(r"Gilt nur(?:\s|<[^>]*>)*(\d{2}-\d{2}-\d{4})")
_TAG = re.compile(r"<[^>]+>")
_KOMMENTAR = re.compile(r"<!--.*?-->", re.S)


def _netto_datum(text: str) -> date:
    return datetime.strptime(text, "%d-%m-%Y").date()


def _text(stueck: str) -> str:
    return html.unescape(_TAG.sub(" ", stueck))


def _innen(karte: str, tag: str) -> str | None:
    gefunden = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", karte, re.S)
    return None if gefunden is None else _text(gefunden.group(1))


def netto(seite: str) -> list[Angebot]:
    """Liest eine oder mehrere Angebotsseiten (hintereinander gehaengt)."""
    seite = _KOMMENTAR.sub("", seite)
    zeitraeume: list[tuple[int, date, date]] = [
        (z.start(), _netto_datum(z.group(1)), _netto_datum(z.group(2)))
        for z in _NETTO_ZEITRAUM.finditer(seite)
    ]
    zeitraeume += [
        (z.start(), _netto_datum(z.group(1)), _netto_datum(z.group(1)))
        for z in _NETTO_TAG.finditer(seite)
    ]
    zeitraeume.sort()
    grenzen = sorted([k.start() for k in _NETTO_KARTE.finditer(seite)] + [z[0] for z in zeitraeume])
    angebote: dict[str, Angebot] = {}
    for karte in _NETTO_KARTE.finditer(seite):
        zeitraum = [z for z in zeitraeume if z[0] < karte.start()]
        if not zeitraum:
            continue
        ende = next((g for g in grenzen if g > karte.start()), len(seite))
        gelesen = _netto_karte(seite[karte.start() : ende], zeitraum[-1][1], zeitraum[-1][2])
        if gelesen is not None:
            angebote.setdefault(gelesen.kennung, gelesen)
    if not angebote:
        raise SeiteUnlesbar("Netto: keine Angebotskarten auf der Seite")
    return list(angebote.values())


def _netto_karte(karte: str, von: date, bis: date) -> Angebot | None:
    titel = _innen(karte, "h4")
    preistext = _innen(karte, "h3")
    if not titel or not preistext:
        return None
    titel = normalisiere(titel)
    try:
        betrag = preis(re.sub(r"\s+", "", preistext))
    except ValueError:
        return None
    beschreibung = _innen(karte, "p") or ""
    text = normalisiere(_text(karte))
    streich = re.search(r"statt\s+(\d+[.,]\d+)", text)
    uvp = re.search(r"UVP\s*=\s*(\d+[.,]\d+)", text)
    app = "APP-PREIS" in text
    grund, einheit = _grundpreis_oder_einheit(
        (beschreibung, *[z.strip() for z in beschreibung.splitlines()]), betrag
    )
    zeilen = [
        z.strip()
        for z in beschreibung.splitlines()
        if z.strip() and "=" not in z and not z.strip().startswith("*")
    ]
    bild = re.search(r'<img[^>]*\ssrc="([^"]+)"', karte)
    kennung = hashlib.sha1(f"{titel}|{betrag}|{von}|{bis}".encode()).hexdigest()[:20]
    return Angebot(
        kette=Kette.NETTO,
        kennung=f"netto-{kennung}",
        titel=titel,
        menge=", ".join(zeilen),
        preis=betrag,
        streichpreis=_zahl(streich.group(1)) if streich else (_zahl(uvp.group(1)) if uvp else None),
        streichpreis_art="statt" if streich else ("UVP" if uvp else None),
        grundpreis=grund,
        grundeinheit=einheit,
        bedingung="Netto-App" if app else None,
        gueltig_von=von,
        gueltig_bis=bis,
        bild=html.unescape(bild.group(1)) if bild else None,
        link=None,
    )


_NETTO_UNTERSEITE = re.compile(r'href="(/angebote/[a-z0-9-]+/)"')


def netto_unterseiten(seite: str) -> list[str]:
    """Die Abschnitte der Uebersicht - jede Unterseite hat alle ihre Angebote,
    die Uebersicht nur die ersten vier. Nonfood braucht keine Einkaufsliste."""
    pfade = dict.fromkeys(p for p in _NETTO_UNTERSEITE.findall(seite) if "nonfood" not in p)
    return [f"https://netto.de{p}" for p in pfade]
