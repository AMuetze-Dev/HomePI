"""Was Gemini fuer neue Rezepte bekommt und wie seine Antwort zu Rezepten wird. Rein.

Gemini erfindet nur. Rechnen tut das Modul: Naehrwerte kommen aus dem BLS,
Mengen je Box aus ``dienst.portioniere``, die Zeiten aus ``kochablauf``.
Deshalb fragt der Auftrag nach rohen Mengen fuer eine feste Portionenzahl und
nach Schritten mit Geraet und Minuten - nicht nach Kalorien.

An Google geht kein Name: nur "Person mit Baukasten" und "Person mit eigenen
Gerichten", dazu Ziele, Kueche und was schon da ist.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel, Field

from . import dienst
from .dienst import ARTNAME, Art, Geraet, Person, RezeptZutat, Schritt

#: Fuer so viele Boxen sind die Mengen eines Bausteins gedacht.
BAUSTEIN_PORTIONEN = 5
GERAETE_TEXT: dict[Geraet, str] = {
    "ofen": "Backofen",
    "herd": "Herdplatte",
    "schnellkochtopf": "elektrischer Schnellkochtopf",
    "airfryer": "Airfryer",
    "mixer": "Mixer oder Pürierstab",
    "mikrowelle": "Mikrowelle",
    "wasserkocher": "Wasserkocher",
    "hand": "ohne Gerät (schneiden, mischen, marinieren)",
}
KUECHEN = (
    "asiatisch",
    "indisch",
    "mexikanisch",
    "mediterran",
    "orientalisch",
    "deutsch",
    "japanisch",
    "koreanisch",
    "thailändisch",
    "griechisch",
    "italienisch",
    "amerikanisch",
)

ROLLE = """\
Du entwickelst Rezepte zum Vorkochen für eine junge Familie in Deutschland. Es wird
einmal pro Woche gekocht, alles hält 5 Tage im Kühlschrank und wird in der Mikrowelle
aufgewärmt. Zeit ist knapp, Geld auch: Zutaten aus dem Großmarkt in großen Packungen,
keine Spezialitäten, die man nur einmal braucht.

Wichtig:
- Mengen sind ROH und in Gramm, für genau die genannte Portionenzahl. Auch Gewürze,
  Öl und Flüssigkeiten in Gramm (1 EL Öl = 10 g, 1 TL Gewürz = 3 g).
- "lebensmittel" ist die neutrale Bezeichnung wie in einer Nährwerttabelle, z. B.
  "Hähnchen Oberschenkel, ohne Haut, roh", "Reis poliert, roh", "Speisezwiebel roh".
- "ertrag_faktor" ist gekochtes Gewicht durch rohes: Reis etwa 2,5, Hähnchen etwa 0,75,
  Ofengemüse etwa 0,8, Soßen etwa 0,9.
- Jeder Schritt nennt genau ein Gerät aus der Liste, die aktiven Minuten (Hände am
  Topf) und die passiven (läuft von selbst). Temperatur nur beim Ofen und Airfryer.
- Schritte sind kurze Anweisungen im Imperativ, ein Satz, ohne Nummern.
- Geschmack kommt aus Gewürzen, Kräutern, Säure und Soßen, nicht aus viel Fett.
- Nichts, was beim Aufwärmen leidet: keine Pommes, kein knuspriger Salat.
"""


class KiZutat(BaseModel):
    name: str = Field(description="So wie im Laden, z. B. Hähnchenschenkel")
    gramm: float
    lebensmittel: str


class KiSchritt(BaseModel):
    text: str
    geraet: str
    aktiv_min: int
    passiv_min: int
    temperatur_c: int | None = None


class KiRezept(BaseModel):
    name: str
    art: str
    kueche: str
    beschreibung: str
    portionen: int
    ertrag_faktor: float
    zutaten: list[KiZutat]
    schritte: list[KiSchritt]


class KiIdeen(BaseModel):
    rezepte: list[KiRezept]


@dataclass(frozen=True, slots=True)
class Wunsch:
    """Was gebraucht wird: so viele Rezepte dieser Art."""

    art: Art
    anzahl: int


def _art_text(art: Art) -> str:
    if art == "gericht":
        return (
            "gericht: ein vollständiges Gericht nach Geschmack für die Person mit eigenen "
            "Gerichten, 3 Portionen"
        )
    beispiele = {
        "eiweiss": "Eiweißquelle, z. B. mariniertes Fleisch, Fisch, Hülsenfrüchte, Tofu",
        "beilage": "Beilage mit Kohlenhydraten, z. B. Reis, Kartoffeln, Nudeln, Bulgur",
        "gemuese": "Gemüse, z. B. Ofengemüse, gedünstet, Pfannengemüse",
        "sosse": "Soße oder Dip, die den Geschmack der Box bestimmt",
    }[art]
    return f"{art}: {beispiele}, für {BAUSTEIN_PORTIONEN} Portionen"


def auftrag(
    wuensche: Sequence[Wunsch],
    personen: Sequence[Person],
    *,
    geraete: Sequence[Geraet],
    vorhandene_zutaten: Sequence[str],
    bekannte_rezepte: Sequence[str],
    gemocht: Sequence[str],
    nicht_gemocht: Sequence[str],
    kuechen: Sequence[str],
    freitext: str = "",
) -> str:
    teile = ["Entwickle diese Rezepte:"]
    teile += [f"- {w.anzahl} x {_art_text(w.art)}" for w in wuensche if w.anzahl > 0]
    teile.append("")
    teile.append("Wer isst:")
    for p in personen:
        if p.art == "baukasten":
            ziel = (
                f" Ziel je Box etwa {p.kcal:.0f} kcal und {p.eiweiss:.0f} g Eiweiß."
                if p.kcal and p.eiweiss
                else ""
            )
            teile.append(
                f"- Eine Person isst fitnessorientiert {p.portionen} Boxen pro Woche, jede "
                "aus Eiweiß + Beilage + Gemüse + Soße kombiniert. Sie will jede Woche anderen "
                f"Geschmack.{ziel} Die Mengen je Box rechnet das Programm selbst aus."
            )
        else:
            teile.append(
                f"- Eine Person isst {p.portionen} Portionen pro Woche nach Geschmack, "
                "eigene Gerichte."
            )
    teile.append("")
    teile.append("Geräte: " + ", ".join(f"{g} ({GERAETE_TEXT[g]})" for g in geraete))
    teile.append("")
    if kuechen:
        teile.append("Diese Woche bitte eher: " + ", ".join(kuechen) + ".")
    if vorhandene_zutaten:
        teile.append(
            "Diese Zutaten werden ohnehin gekauft, bevorzuge sie: "
            + ", ".join(vorhandene_zutaten[:60])
            + "."
        )
    if bekannte_rezepte:
        teile.append("Gibt es schon, nichts Ähnliches: " + ", ".join(bekannte_rezepte[:80]) + ".")
    if gemocht:
        teile.append("Hat geschmeckt: " + ", ".join(gemocht[:30]) + ".")
    if nicht_gemocht:
        teile.append("Hat nicht geschmeckt: " + ", ".join(nicht_gemocht[:30]) + ".")
    if freitext.strip():
        teile.append(f"Wunsch der Familie: {freitext.strip()[:300]}")
    teile.append("")
    teile.append(
        'Antworte als JSON mit "rezepte". "art" ist genau eines von: '
        + ", ".join(w.art for w in wuensche)
        + '. "geraet" ist genau eines von: '
        + ", ".join(geraete)
        + "."
    )
    return "\n".join(teile)


# --- Antwort -> Rezept ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class NeuesRezept:
    """Ein Vorschlag, dessen Zutaten noch zugeordnet werden muessen."""

    name: str
    art: Art
    kueche: str
    beschreibung: str
    portionen: int
    ertrag_faktor: float
    #: Ladenname, Gramm, Bezeichnung wie im BLS.
    zutaten: list[tuple[str, float, str]]
    schritte: list[Schritt]


def _geraet(text: str, erlaubt: Sequence[Geraet]) -> Geraet:
    wort = text.strip().casefold()
    for g in erlaubt:
        if wort == g or wort == GERAETE_TEXT[g].casefold():
            return g
    if "ofen" in wort and "ofen" in erlaubt:
        return "ofen"
    if any(w in wort for w in ("topf", "pfanne", "herd")) and "herd" in erlaubt:
        return "herd"
    return "hand"


def _minuten(wert: int, bis: int) -> int:
    return min(max(int(wert), 0), bis)


def verstehe(
    antwort: KiIdeen, *, erlaubt: Sequence[Art], geraete: Sequence[Geraet]
) -> list[NeuesRezept]:
    """Was Gemini liefert, so weit es taugt. Unbrauchbares faellt still heraus:
    Es kostet nur einen Vorschlag, nicht den ganzen Auftrag."""
    rezepte = []
    for r in antwort.rezepte:
        art = r.art.strip().casefold()
        zutaten = [
            (z.name.strip()[:80], float(z.gramm), z.lebensmittel.strip()[:160])
            for z in r.zutaten
            if z.name.strip() and 0 < z.gramm <= 10_000
        ]
        schritte = [
            Schritt(
                text=s.text.strip()[:300],
                geraet=(g := _geraet(s.geraet, geraete)),
                aktiv_min=_minuten(s.aktiv_min, 120),
                passiv_min=_minuten(s.passiv_min, 600),
                temperatur=s.temperatur_c if g in ("ofen", "airfryer") else None,
            )
            for s in r.schritte
            if s.text.strip()
        ]
        if art not in erlaubt or not zutaten or not schritte or not r.name.strip():
            continue
        rezepte.append(
            NeuesRezept(
                name=r.name.strip()[:120],
                art=art,  # type: ignore[arg-type]
                kueche=r.kueche.strip().casefold()[:40] or "gemischt",
                beschreibung=r.beschreibung.strip()[:400],
                portionen=min(max(r.portionen, 1), 20),
                ertrag_faktor=min(max(r.ertrag_faktor, 0.2), 4.0),
                zutaten=zutaten,
                schritte=schritte,
            )
        )
    return rezepte


def fehlende_kuechen(zuletzt: Sequence[str], anzahl: int = 3) -> list[str]:
    """Was lange nicht dran war, damit nicht jede Woche Asien kommt."""
    selten = [k for k in KUECHEN if k not in zuletzt]
    return (selten or list(KUECHEN))[:anzahl]


def nachschub(
    bewaehrt: dict[Art, int], ideen: dict[Art, int], arten: Sequence[Art]
) -> list[Wunsch]:
    """Wie viele neue Ideen je Art, damit immer etwas zum Probieren da ist."""
    wuensche = []
    for art in arten:
        ziel = 2 if art != "sosse" else 3
        fehlt = ziel - ideen.get(art, 0)
        if bewaehrt.get(art, 0) < dienst.BAUKASTEN_ANZAHL.get(art, dienst.GERICHTE_ANZAHL):
            fehlt = max(fehlt, 2)
        if fehlt > 0:
            wuensche.append(Wunsch(art, min(fehlt, 3)))
    return wuensche


def zutatenzeilen(zutaten: Sequence[RezeptZutat], namen: dict[str, str]) -> list[str]:
    return [f"{namen.get(z.zutat, z.zutat)} {z.gramm:.0f} g" for z in zutaten]


__all__ = ["ARTNAME", "ROLLE", "KiIdeen", "NeuesRezept", "Wunsch", "auftrag", "verstehe"]
