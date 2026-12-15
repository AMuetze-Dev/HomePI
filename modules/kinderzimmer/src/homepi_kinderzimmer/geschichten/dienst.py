"""Die Entscheidungen rund um die Gute-Nacht-Geschichten.

REIN: keine Datenbank, kein Netz, kein await. Hier steht, was paedagogisch
gelten soll, was den KIs aufgetragen wird und welcher Schritt als naechster
kommt.

Der Weg einer Geschichte: Claude schreibt, Gemini liest gegen, Claude
ueberarbeitet (hoechstens zweimal), ihr lest und gebt frei, erst dann wird
vertont. ``naechster_schritt`` leitet das allein aus dem gespeicherten Stand
ab - ein Lauf, den ein Neustart abreisst, geht deshalb dort weiter, wo er war.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from homepi_core import ServiceError

from .schemas import Art, Bericht, Gutachten, Kriterium, KriteriumId, Zustand

# --- Fehler ------------------------------------------------------------------------


class GeburtsdatumUngueltig(ServiceError):
    status = 422
    title = "Geburtsdatum passt nicht"


class GeburtsdatumFehlt(ServiceError):
    status = 409
    title = "Geburtsdatum fehlt"


class ZugangFehlt(ServiceError):
    status = 503
    title = "Zugang fehlt"


class NichtFreigebbar(ServiceError):
    status = 409
    title = "Noch nicht freigebbar"


class NichtAenderbar(ServiceError):
    status = 409
    title = "Noch nicht änderbar"


class LaeuftSchon(ServiceError):
    status = 409
    title = "Daran wird gerade gearbeitet"


class TonUngueltig(ServiceError):
    status = 502
    title = "Ton passt nicht"


class BereichUngueltig(ServiceError):
    status = 416
    title = "Bereich gibt es nicht"


# --- Alter -------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Stufe:
    ab_monat: int
    #: Voreinstellung und Empfehlung; laenger bleibt waehlbar.
    laenge_min: int
    sprache: str
    inhalt: str
    empfehlung: str


STUFEN: tuple[Stufe, ...] = (
    Stufe(
        0,
        1,
        "Sehr kurze Sätze mit höchstens sechs Wörtern. Klang, Rhythmus und Wiederholung "
        "tragen den Text, nicht die Handlung. Lautmalerei ist willkommen.",
        "Keine Handlung mit Anfang und Ende, sondern ein ruhiges Bild: Dinge, Tiere und "
        "Menschen, die das Kind täglich sieht, hört und fühlt.",
        "Jetzt zählen eure Stimme und eure Nähe mehr als der Inhalt. Kurze Texte mit viel "
        "Wiederholung, am besten von euch selbst vorgelesen.",
    ),
    Stufe(
        12,
        2,
        "Kurze Hauptsätze mit höchstens acht Wörtern. Bekannte Wörter, ein Satz kehrt "
        "mehrmals gleich wieder.",
        "Eine Figur, ein Ort, eine einfache Abfolge aus dem Alltag.",
        "Kurze Abläufe aus dem Alltag mit einem Satz, der immer wiederkehrt.",
    ),
    Stufe(
        24,
        3,
        "Einfache Sätze mit höchstens zehn Wörtern. Neue Wörter sind erlaubt, wenn der Satz "
        "sie erklärt.",
        "Eine kleine Geschichte mit Anfang, einem einfachen Problem und einer freundlichen "
        "Lösung. Höchstens drei Figuren.",
        "Kleine Geschichten mit einem einfachen Problem, das gut ausgeht.",
    ),
    Stufe(
        36,
        5,
        "Sätze mit höchstens vierzehn Wörtern, auch einfache Nebensätze. Wörtliche Rede "
        "macht die Figuren lebendig.",
        "Gefühle werden benannt, die Figuren lösen ihr Problem selbst oder gemeinsam. Es "
        "darf gestaunt und gefragt werden.",
        "Geschichten, in denen Figuren etwas selbst herausfinden und Gefühle Namen haben.",
    ),
    Stufe(
        60,
        8,
        "Abwechslungsreiche Sätze, auch mit Nebensätzen, immer gut vorlesbar.",
        "Ein Spannungsbogen ohne Bedrohung, Ursache und Wirkung, Beweggründe der Figuren.",
        "Längere Geschichten mit Ursache und Wirkung und mehreren Figuren.",
    ),
)


def alter_in_monaten(geburt: dt.date, heute: dt.date) -> int:
    monate = (heute.year - geburt.year) * 12 + heute.month - geburt.month
    return monate - (1 if heute.day < geburt.day else 0)


def pruefe_geburtsdatum(geburt: dt.date | None, heute: dt.date) -> None:
    if geburt is not None and geburt > heute:
        raise GeburtsdatumUngueltig("Das Geburtsdatum liegt in der Zukunft.")


def stufe_fuer(monate: int) -> Stufe:
    return next(s for s in reversed(STUFEN) if s.ab_monat <= max(monate, 0))


def _menge(zahl: int, einzahl: str, mehrzahl: str) -> str:
    return f"{zahl} {einzahl if zahl == 1 else mehrzahl}"


def alter_in_worten(monate: int) -> str:
    if monate < 24:
        return _menge(monate, "Monat", "Monate")
    jahre, rest = divmod(monate, 12)
    wort = f"{jahre} Jahre"
    return f"{wort} und {_menge(rest, 'Monat', 'Monate')}" if rest else wort


# --- Arten --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ArtInfo:
    titel: str
    beschreibung: str
    anweisung: str


ARTEN: dict[Art, ArtInfo] = {
    "fachwissen": ArtInfo(
        "Fachwissen",
        "Erklärt echte Dinge in einfachen Worten, ohne etwas dazuzuerfinden.",
        "Erkläre das Thema sachlich richtig und kindgerecht. Jede Aussage über die Welt muss "
        "gesichert sein. Lass weg, was du nicht sicher weißt. Eine Figur darf durch den Text "
        "führen, aber Tiere und Dinge tun nur, was sie wirklich tun.",
    ),
    "fantasie": ArtInfo(
        "Fantasie",
        "Eine erfundene Geschichte mit Figuren und gutem Ende.",
        "Erfinde eine eigene Geschichte mit eigenen Figuren. Übernimm keine Figuren, Namen "
        "oder Handlungen aus bekannten Büchern, Filmen oder Serien. Meide abgenutzte "
        "Rollenbilder: Mädchen und Jungen können alles sein.",
    ),
    "alltag": ArtInfo(
        "Alltag",
        "Etwas, das Kinder selbst erleben: Zähneputzen, Regen, ein Besuch.",
        "Erzähle von einer Situation, die das Kind aus seinem Tag kennt. Zeige, wie sie gut "
        "gelingt, ohne zu belehren.",
    ),
    "reim": ArtInfo(
        "Reim",
        "Ein ruhiger gereimter Text mit viel Wiederholung.",
        "Schreibe einen gereimten Text mit gleichmäßigem, wiegendem Rhythmus. Die Reime sind "
        "sauber und klingen beim Vorlesen natürlich. Ein kurzer Kehrvers kehrt wieder.",
    ),
}


# --- Auftraege an die KIs ------------------------------------------------------------

#: Ruhiges Vorlesen mit Pausen. Geschaetzt - die echte Dauer steht nachher im MP3.
WOERTER_JE_MINUTE = 120
#: So weit darf die Wortzahl danebenliegen.
SPIELRAUM = 0.25

GRUNDSAETZE = """\
- Das Kind soll danach einschlafen können: ruhiger Ton, keine Aufregung, die letzten Sätze \
werden langsamer und führen in Ruhe und Geborgenheit.
- Nichts Bedrohliches: keine Gewalt, kein Verlassenwerden, kein Verlorengehen, kein Tod, \
keine Monster, keine Strafe.
- Fehler dürfen passieren und werden freundlich aufgefangen. Niemand wird beschämt oder ausgelacht.
- Keine Moral am Ende. Was das Kind mitnehmen kann, zeigt sich in dem, was die Figuren tun.
- Nichts, was ein Kind gefährlich nachmachen könnte, zum Beispiel allein ans Wasser gehen.
- Sprich das Kind nicht mit Namen an."""

SCHREIBROLLE = f"""\
Du schreibst Gute-Nacht-Geschichten auf Deutsch für ein bestimmtes Kind. Eltern lesen sie \
vorher und geben sie frei, danach werden sie vorgelesen oder vertont.

Das gilt immer:
{GRUNDSAETZE}

Der Text wird gehört, nicht gelesen: keine Überschriften, Aufzählungen, Klammern, Emojis oder \
Regieanweisungen. Schreibe Zahlen aus. Trenne Absätze durch eine Leerzeile.

Nenne in „tatsachen“ jede Aussage über die wirkliche Welt, die im Text steht, einzeln und \
überprüfbar. Enthält der Text keine, bleibt die Liste leer. „botschaft“ ist ein Satz für die \
Eltern: Was kann das Kind mitnehmen?"""

PRUEFROLLE = f"""\
Du bist Fachlektorin für Kinderliteratur mit Erfahrung in früher Bildung. Du liest eine \
Gute-Nacht-Geschichte gegen, die jemand anderes geschrieben hat. Die Eltern verlassen sich \
auf dein Urteil. Sei genau und ehrlich: Lob hilft ihnen nicht, ein übersehener Fehler schadet.

Maßstab für jede Geschichte:
{GRUNDSAETZE}

Beurteile jeden Punkt einzeln:
- alter: Passen Thema, Handlung und Menge an Neuem zum Alter?
- sprache: Passen Wortwahl und Satzlänge zum Alter? Ist das Deutsch richtig und gut vorlesbar?
- geborgenheit: Gibt es nichts, was das Kind ängstigen, beschämen oder zu Gefährlichem verleiten \
könnte?
- fakten: Stimmt jede Aussage über die wirkliche Welt? Prüfe auch Aussagen, die nicht in der \
Liste stehen. Bei einer Fantasiegeschichte zählt nur, was als wahr gemeint ist.
- wert: Nimmt das Kind etwas mit, ohne belehrt zu werden? Ist der Text frei von abgenutzten \
Rollenbildern?
- ausklang: Wird der Text zum Ende hin ruhiger und endet geborgen?

Setze „ok“ auf false, sobald etwas geändert werden sollte, und sage in „anmerkung“, welche \
Stelle und warum. Ist ein Punkt in Ordnung, genügt dort ein kurzer Satz. „aenderungen“ enthält \
konkrete Änderungen, jede für sich umsetzbar; ist nichts zu ändern, bleibt die Liste leer. \
„fazit“ sind ein bis zwei Sätze für die Eltern. Die Länge zählt jemand anderes, beurteile sie \
nicht."""


@dataclass(frozen=True, slots=True)
class Auftrag:
    thema: str
    art: Art
    laenge_min: int
    alter_monate: int


def zielwoerter(laenge_min: int) -> int:
    return laenge_min * WOERTER_JE_MINUTE


def _rahmen(auftrag: Auftrag) -> str:
    stufe = stufe_fuer(auftrag.alter_monate)
    art = ARTEN[auftrag.art]
    return f"""\
Alter des Kindes: {alter_in_worten(auftrag.alter_monate)}
Thema, als Stichwort der Eltern: {auftrag.thema}
Art: {art.titel}. {art.anweisung}
Sprache in diesem Alter: {stufe.sprache}
Inhalt in diesem Alter: {stufe.inhalt}"""


def schreibauftrag(auftrag: Auftrag) -> str:
    return f"""\
Schreibe eine Gute-Nacht-Geschichte.

{_rahmen(auftrag)}
Länge: etwa {zielwoerter(auftrag.laenge_min)} Wörter"""


def _vorlage(titel: str, text: str) -> str:
    return f"<titel>{titel}</titel>\n<geschichte>\n{text}\n</geschichte>"


def pruefauftrag(auftrag: Auftrag, titel: str, text: str, tatsachen: Sequence[str]) -> str:
    liste = "\n".join(f"- {t}" for t in tatsachen) or "keine genannt"
    return f"""\
Lies diese Geschichte gegen.

{_rahmen(auftrag)}

{_vorlage(titel, text)}

Tatsachen, die der Text nach eigener Angabe behauptet:
{liste}"""


def ueberarbeitungsauftrag(auftrag: Auftrag, titel: str, text: str, bericht: Bericht) -> str:
    offen = [f"- {k.titel}: {k.anmerkung}" for k in bericht.kriterien if not k.ok]
    wuensche = [f"- {a}" for a in bericht.aenderungen]
    return f"""\
Überarbeite diese Gute-Nacht-Geschichte. Eine zweite Person hat sie gegengelesen.

{_rahmen(auftrag)}
Länge: etwa {zielwoerter(auftrag.laenge_min)} Wörter

{_vorlage(titel, text)}

Was nicht passt:
{chr(10).join(offen)}

Vorgeschlagene Änderungen:
{chr(10).join(wuensche) or "keine"}

Behebe, was nicht passt, und lass den Rest, wie er ist. Ist ein Einwand sachlich falsch, \
folge ihm nicht. Gib die ganze Geschichte zurück."""


# --- Pruefbericht ----------------------------------------------------------------------

KRITERIEN: dict[KriteriumId, str] = {
    "alter": "Passt zum Alter",
    "sprache": "Sprache",
    "geborgenheit": "Nichts Beängstigendes",
    "fakten": "Fakten",
    "wert": "Was das Kind mitnimmt",
    "ausklang": "Ruhiges Ende",
    "laenge": "Länge",
}


def wortzahl(text: str) -> int:
    return len(re.findall(r"\w+(?:[-'\u2019]\w+)*", text))


def _laenge(text: str, laenge_min: int) -> Kriterium:
    """Zaehlen kann der Code besser als eine KI."""
    woerter, ziel = wortzahl(text), zielwoerter(laenge_min)
    ok = abs(woerter - ziel) <= ziel * SPIELRAUM
    satz = f"{_menge(woerter, 'Wort', 'Wörter')}, gewünscht sind etwa {ziel}."
    return Kriterium(id="laenge", titel=KRITERIEN["laenge"], ok=ok, anmerkung=satz)


def baue_bericht(
    gutachten: Gutachten, *, text: str, laenge_min: int, pruefer: str, zeit: dt.datetime
) -> Bericht:
    urteile = {
        "alter": gutachten.alter,
        "sprache": gutachten.sprache,
        "geborgenheit": gutachten.geborgenheit,
        "fakten": gutachten.fakten,
        "wert": gutachten.wert,
        "ausklang": gutachten.ausklang,
    }
    kriterien = [
        Kriterium(id=i, titel=titel, ok=urteile[i].ok, anmerkung=urteile[i].anmerkung)
        for i, titel in KRITERIEN.items()
        if i in urteile
    ] + [_laenge(text, laenge_min)]
    return Bericht(
        pruefer=pruefer,
        zeit=zeit,
        kriterien=kriterien,
        aenderungen=gutachten.aenderungen,
        fazit=gutachten.fazit,
        bestanden=all(k.ok for k in kriterien),
    )


# --- Ablauf -----------------------------------------------------------------------------


class Schritt(StrEnum):
    SCHREIBEN = "schreiben"
    PRUEFEN = "pruefen"
    UEBERARBEITEN = "ueberarbeiten"
    VERTONEN = "vertonen"


#: Danach seid ihr dran. Was dann noch offen ist, steht im Bericht.
HOECHSTENS_UEBERARBEITEN = 2


@dataclass(frozen=True, slots=True)
class Stand:
    hat_text: bool
    #: Der Text, der dasteht, wurde gegengelesen.
    geprueft: bool
    bestanden: bool
    ueberarbeitungen: int
    von_hand: bool
    freigegeben: bool
    hat_audio: bool


def naechster_schritt(stand: Stand) -> Schritt | None:
    """None heisst: Jetzt sind die Eltern dran - oder es ist fertig."""
    if not stand.hat_text:
        return Schritt.SCHREIBEN
    if stand.freigegeben:
        return None if stand.hat_audio else Schritt.VERTONEN
    if not stand.geprueft:
        return Schritt.PRUEFEN
    # Was ihr selbst geschrieben habt, schreibt keine KI um.
    if stand.bestanden or stand.von_hand:
        return None
    if stand.ueberarbeitungen < HOECHSTENS_UEBERARBEITEN:
        return Schritt.UEBERARBEITEN
    return None


def sichtbarer_zustand(zustand: str, *, laeuft: bool) -> Zustand:
    """Steht ein Arbeitsschritt in der Datenbank, aber niemand arbeitet daran,
    hat ein Neustart ihn abgerissen."""
    if zustand in set(Schritt) and not laeuft:
        return "unterbrochen"
    return zustand  # type: ignore[return-value]


def pruefe_freigabe(*, hat_text: bool, berichte: int) -> None:
    if not hat_text:
        raise NichtFreigebbar("Es gibt noch keinen Text.")
    if berichte == 0:
        raise NichtFreigebbar("Die Geschichte wurde noch nicht gegengelesen.")


# --- Vertonen ------------------------------------------------------------------------------

#: Google nimmt hoechstens 5000 Byte je Anfrage. Umlaute zaehlen doppelt.
HOECHSTENS_BYTES = 4500
SPRECHTEMPO = 0.9
PAUSE = " [pause long] "


def _stuecke(text: str) -> list[str]:
    """Absaetze; ein zu langer wird an Satzenden geteilt, notfalls an Woertern."""
    ergebnis: list[str] = []
    for absatz in re.split(r"\n\s*\n", text):
        sauber = " ".join(absatz.split())
        if not sauber:
            continue
        if len(sauber.encode()) <= HOECHSTENS_BYTES:
            ergebnis.append(sauber)
            continue
        saetze = re.split(r"(?<=[.!?…“])\s+", sauber)
        for satz in saetze:
            ergebnis.extend([satz] if len(satz.encode()) <= HOECHSTENS_BYTES else satz.split())
    return ergebnis


def sprechstuecke(titel: str, text: str) -> list[str]:
    """Der Text in Happen, die Google annimmt, mit Pausen zwischen den Absaetzen.

    Eckige Klammern sind bei Google Regieanweisungen und fallen deshalb aus
    dem Text heraus.
    """
    ohne_klammern = re.sub(r"[\[\]]", "", f"{titel}\n\n{text}")
    happen: list[str] = []
    for stueck in _stuecke(ohne_klammern):
        if happen and len((happen[-1] + PAUSE + stueck).encode()) <= HOECHSTENS_BYTES:
            happen[-1] += PAUSE + stueck
        else:
            happen.append(stueck)
    return happen


_BITRATEN_V1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_BITRATEN_V2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)


def mp3_dauer_ms(daten: bytes) -> int:
    """Aus dem Kopf des ersten Blocks. Google liefert feste 32 kbit/s, deshalb
    genuegt die Dateigroesse."""
    start = 0
    if daten[:3] == b"ID3" and len(daten) > 10:
        a, b, c, d = daten[6:10]
        start = 10 + (a << 21 | b << 14 | c << 7 | d)
    kopf = daten[start : start + 4]
    ist_layer3 = len(kopf) == 4 and kopf[0] == 0xFF and kopf[1] & 0xE6 == 0xE2
    stelle = kopf[2] >> 4 if ist_layer3 else 0
    if not 0 < stelle < 15:
        raise TonUngueltig("Google hat keinen abspielbaren Ton geliefert.")
    bitraten = _BITRATEN_V1 if kopf[1] & 0x18 == 0x18 else _BITRATEN_V2
    return (len(daten) - start) * 8 // bitraten[stelle]


def teilbereich(kopf: str | None, laenge: int) -> tuple[int, int] | None:
    """``Range: bytes=…`` als erstes und letztes Byte. None: alles ausliefern.

    Safari auf dem iPhone spielt Ton nur ab, wenn er ihn in Teilen holen darf.
    Mehrere Bereiche auf einmal darf ein Server uebergehen, also tun wir das.
    """
    treffer = re.fullmatch(r"bytes=(\d*)-(\d*)", kopf or "")
    if treffer is None or treffer.group(0) == "bytes=-":
        return None
    von, bis = treffer.groups()
    if not von:
        return max(laenge - int(bis), 0), laenge - 1
    erstes = int(von)
    if erstes >= laenge:
        raise BereichUngueltig("So lang ist die Aufnahme nicht.")
    return erstes, min(int(bis), laenge - 1) if bis else laenge - 1


# --- Zugaenge -------------------------------------------------------------------------------

CLAUDE = "KINDERZIMMER_CLAUDE_SCHLUESSEL"
GEMINI = "KINDERZIMMER_GEMINI_SCHLUESSEL"
STIMMEN = "KINDERZIMMER_STIMMEN_SCHLUESSEL"

#: Wie sie auf der Seite heissen.
WORT = {CLAUDE: "Claude", GEMINI: "Gemini", STIMMEN: "die Google-Stimmen"}


@dataclass(frozen=True, slots=True)
class Zugaenge:
    claude: str = field(repr=False)
    gemini: str = field(repr=False)
    stimmen: str = field(repr=False)

    def fehlende(self) -> list[str]:
        paare = ((CLAUDE, self.claude), (GEMINI, self.gemini), (STIMMEN, self.stimmen))
        return [name for name, wert in paare if not wert]


def zugaenge_aus(umgebung: Mapping[str, str]) -> Zugaenge:
    return Zugaenge(*(umgebung.get(n, "").strip() for n in (CLAUDE, GEMINI, STIMMEN)))


def _verlange(zugaenge: Zugaenge, namen: Sequence[str]) -> None:
    fehlt = [n for n in zugaenge.fehlende() if n in namen]
    if fehlt:
        raise ZugangFehlt(
            f"Es fehlt der Schlüssel für {' und '.join(WORT[n] for n in fehlt)}. "
            "Eintragen lässt er sich in der Verwaltung unter „Schlüssel & Dienste“."
        )


def pruefe_schreibzugang(zugaenge: Zugaenge) -> None:
    """Ohne Gegenlesen wird gar nicht erst geschrieben."""
    _verlange(zugaenge, (CLAUDE, GEMINI))


def pruefe_stimmzugang(zugaenge: Zugaenge) -> None:
    _verlange(zugaenge, (STIMMEN,))
