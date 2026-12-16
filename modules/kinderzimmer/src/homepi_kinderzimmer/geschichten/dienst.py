"""Die Entscheidungen rund um die Gute-Nacht-Geschichten.

REIN: keine Datenbank, kein Netz, kein await. Hier steht, was paedagogisch
gelten soll, was den KIs aufgetragen wird und welcher Schritt als naechster
kommt.

Der Weg einer Geschichte: Eine KI schreibt, eine zweite liest gegen, die erste
ueberarbeitet (hoechstens zweimal), ihr lest und gebt frei, erst dann wird
vertont. ``naechster_schritt`` leitet das allein aus dem gespeicherten Stand
ab - ein Lauf, den ein Neustart abreisst, geht deshalb dort weiter, wo er war.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from homepi_core import ServiceError

from .schemas import Art, Bericht, Gutachten, Kriterium, KriteriumId

# --- Fehler ------------------------------------------------------------------------


class GeburtsdatumUngueltig(ServiceError):
    status = 422
    title = "Geburtsdatum passt nicht"


class GeburtsdatumFehlt(ServiceError):
    status = 409
    title = "Geburtsdatum fehlt"


class NichtEingerichtet(ServiceError):
    status = 503
    title = "Schlüssel fehlt"


class NichtFreigebbar(ServiceError):
    status = 409
    title = "Noch nicht freigebbar"


class NichtAenderbar(ServiceError):
    status = 409
    title = "Noch nicht änderbar"


class LaeuftSchon(ServiceError):
    status = 409
    title = "Daran wird gerade gearbeitet"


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
        "Schreibe kurze Strophen aus vier Zeilen mit gleichmäßigem, wiegendem Rhythmus. Je zwei "
        "aufeinanderfolgende Zeilen reimen sich rein, wie Haus und Maus oder Nacht und sacht. "
        "Nimm einfache, häufige Reimwörter, verkürze und verbiege keine Wörter. Passt kein Reim, "
        "schreibe die Zeile um. Nach jeder zweiten Strophe kehrt derselbe Kehrvers wieder.",
    ),
}


# --- Auftraege an die KIs ------------------------------------------------------------

#: Ruhiges Vorlesen mit Pausen. Geschaetzt, die echte Dauer wird nachher gemessen.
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

_SCHREIBREGELN = f"""\
Du schreibst Gute-Nacht-Geschichten auf Deutsch für ein bestimmtes Kind. Eltern lesen sie \
vorher und geben sie frei, danach werden sie vorgelesen oder vertont.

Das gilt immer:
{GRUNDSAETZE}

Der Text wird gehört, nicht gelesen: keine Überschriften, Aufzählungen, Klammern, Emojis oder \
Regieanweisungen. Schreibe Zahlen aus. Trenne Absätze durch eine Leerzeile. Wörtliche Rede steht \
in diesen Zeichen: »Komm mit«, sagt der Igel.

Schreibe einfaches, richtiges Deutsch. Benutze nur Wörter, die es gibt. \
Geräusche klingen deutsch: plitsch, platsch, tropf, schsch, summ."""

SCHREIBROLLE = f"""\
{_SCHREIBREGELN}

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
- sprache: Passt die Wortwahl zum Alter? Ist das Deutsch richtig und gut vorlesbar?
- geborgenheit: Gibt es nichts, was das Kind ängstigen, beschämen oder zu Gefährlichem verleiten \
könnte?
- fakten: Stimmt jede Aussage über die wirkliche Welt? Prüfe auch Aussagen, die nicht in der \
Liste stehen. Bei einer Fantasiegeschichte zählt nur, was als wahr gemeint ist.
- wert: Nimmt das Kind etwas mit, ohne belehrt zu werden? Ist der Text frei von abgenutzten \
Rollenbildern?
- ausklang: Wird der Text zum Ende hin ruhiger und endet geborgen?

Alter, Thema, Art und Umfang haben die Eltern gewählt, auch bei einem Baby. Stelle davon nichts \
infrage und verlange nicht, den Text stark zu kürzen oder anders aufzubauen. Miss ihn an dem, was \
im Auftrag zu Sprache und Inhalt in diesem Alter steht.

Setze „ok“ auf false, sobald etwas geändert werden sollte, und sage in „anmerkung“, welche \
Stelle und warum. Ist ein Punkt in Ordnung, genügt dort ein kurzer Satz. „aenderungen“ enthält \
konkrete Änderungen, jede für sich umsetzbar; ist nichts zu ändern, bleibt die Liste leer. \
Beanstande, was falsch, beängstigend, holprig oder unverständlich ist, nicht, was du nur anders \
formuliert hättest. Verlange nie Bruchstücke statt ganzer Sätze. \
„fazit“ sind ein bis zwei Sätze für die Eltern. Wörter und Sätze zählt jemand \
anderes: Beurteile weder die Länge des Textes noch die der Sätze. Zitiere \
Stellen aus dem Text immer in diesen Zeichen: »so«."""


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


def kopierauftrag(auftrag: Auftrag) -> str:
    """Derselbe Auftrag zum Einfuegen in Copilot oder einen anderen Chat. Dort
    gibt es nur ein Textfeld, also steht alles in einem Stueck."""
    return f"""\
{_SCHREIBREGELN}

{schreibauftrag(auftrag)}

Antworte nur mit der Geschichte: in der ersten Zeile der Titel, dann eine Leerzeile, dann der \
Text. Keine Einleitung, keine Rückfrage, keine Formatierung."""


def lies_eingefuegtes(text: str) -> tuple[str | None, str]:
    """Titel und Text aus dem, was der Chat geantwortet hat.

    Eine kurze erste Zeile mit Leerzeile dahinter ist der Titel. Sonst bleibt
    der Text ganz, und der Titel fehlt: Lieber keiner als ein halber Satz.
    """
    sauber = saeubere(re.sub(r"[*#_]|^\s*-{3,}\s*$", "", text.replace("\r\n", "\n"), flags=re.M))
    erste, _, rest = sauber.partition("\n\n")
    titel = re.sub(r"^Titel:\s*", "", erste).strip('„“" ')
    if rest and "\n" not in erste and len(titel) <= 80 and titel[-1:] not in (".", ",", ":"):
        return titel, rest
    return None, sauber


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

Behebe, was nicht passt, und lass den Rest, wie er ist, auch in der Länge. \
Ist ein Einwand sachlich falsch, folge ihm nicht. Gib die ganze Geschichte zurück."""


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


def saeubere(text: str) -> str:
    """Anfuehrungszeichen wie im Buch und genau eine Leerzeile zwischen Absaetzen.

    Die KI antwortet in JSON, und dort beendet ein gerades Anfuehrungszeichen
    den Text. Deshalb soll sie »so« schreiben, und hier wird „so“ daraus.
    """
    deutsch = text.translate(str.maketrans("»«", "„“"))
    absaetze = (
        re.sub(r"[ \t]+$", "", a, flags=re.M).strip() for a in re.split(r"\n\s*\n", deutsch)
    )
    return "\n\n".join(a for a in absaetze if a)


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
        Kriterium(id=i, titel=titel, ok=urteile[i].ok, anmerkung=saeubere(urteile[i].anmerkung))
        for i, titel in KRITERIEN.items()
        if i in urteile
    ] + [_laenge(text, laenge_min)]
    aenderungen = [a for a in map(saeubere, gutachten.aenderungen) if a]
    return Bericht(
        pruefer=pruefer,
        zeit=zeit,
        kriterien=kriterien,
        aenderungen=aenderungen,
        fazit=saeubere(gutachten.fazit),
        # Manchmal heisst ein Punkt "ok", und die Korrektur dazu steht trotzdem
        # in der Liste. Dann zaehlt die Korrektur.
        bestanden=all(k.ok for k in kriterien) and not aenderungen,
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


#: Steht in der Schlange. Wer gerade dran ist, traegt den Schritt als Zustand.
WARTET = "wartet"
#: Alles, was die Warteschlange noch anfasst. Ein Schritt ohne laufenden
#: Prozess ist ein Rest von vor einem Neustart und kommt zuerst wieder dran.
OFFEN = (WARTET, *Schritt)


def pruefe_ruhend(zustand: str) -> None:
    if zustand == WARTET:
        raise LaeuftSchon("Die Geschichte steht noch in der Warteschlange.")
    if zustand in OFFEN:
        raise LaeuftSchon("Wartet, bis der laufende Schritt fertig ist.")


#: Unter diesem Namen liegt der Schluessel in der Verwaltung oder der .env.
SCHLUESSEL = "KINDERZIMMER_GEMINI_SCHLUESSEL"


def pruefe_eingerichtet(schluessel: str) -> None:
    if not schluessel:
        raise NichtEingerichtet(
            "Es fehlt der Schlüssel für Gemini. Eintragen lässt er sich in der Verwaltung "
            "unter „Schlüssel & Dienste“."
        )


def pruefe_freigabe(*, hat_text: bool, berichte: int) -> None:
    if not hat_text:
        raise NichtFreigebbar("Es gibt noch keinen Text.")
    if berichte == 0:
        raise NichtFreigebbar("Die Geschichte wurde noch nicht gegengelesen.")


# --- Vertonen ------------------------------------------------------------------------------

#: Rund fuenf Minuten. Das Modell schafft doppelt so viel am Stueck, und jede
#: Anfrage zaehlt im Gratis-Kontingent - also lieber wenige lange.
HOECHSTENS_ZEICHEN = 4_000
#: Spitze Klammern versteht das Stimmmodell als Regieanweisung.
PAUSE = " <long pause> "


def _buendel(teile: Sequence[str], dazwischen: str) -> list[str]:
    """Fasst Teile zu Stuecken zusammen, die nicht zu lang sind."""
    ergebnis: list[str] = []
    for teil in teile:
        if ergebnis and len(ergebnis[-1] + dazwischen + teil) <= HOECHSTENS_ZEICHEN:
            ergebnis[-1] += dazwischen + teil
        else:
            ergebnis.append(teil)
    return ergebnis


def _teile(absatz: str) -> list[str]:
    """Ein zu langer Absatz wird an Satzenden geteilt, notfalls an Woertern."""
    if len(absatz) <= HOECHSTENS_ZEICHEN:
        return [absatz]
    saetze = re.split(r"(?<=[.!?…“])\s+(?=\S)", absatz)
    kurz = [t for x in saetze for t in ([x] if len(x) <= HOECHSTENS_ZEICHEN else x.split())]
    return _buendel(kurz, " ")


def sprechstuecke(titel: str, text: str) -> list[str]:
    """Titel und Text zum Vorlesen, mit Pausen zwischen den Absaetzen."""
    titel = titel.strip(" .*#_")
    absaetze = [f"{titel}." if titel[-1:].isalnum() else titel, *re.split(r"\n\s*\n", text)]
    sauber = (" ".join(re.sub(r"[\[\]<>*#_]", "", a).split()) for a in absaetze)
    return _buendel([t for a in sauber if a for t in _teile(a)], PAUSE)


def sprechdauer_s(text: str) -> tuple[float, float]:
    """Zwischen diesen Laengen klingt der Text glaubhaft. Ruhig vorgelesen sind
    es 12 bis 15 Zeichen je Sekunde; kurze Ausrufe brauchen laenger."""
    return len(text) / 25, len(text) / 6 + 3


def klingt_vollstaendig(text: str, sekunden: float) -> bool:
    """Sprachmodelle brechen manchmal ab oder wiederholen sich endlos."""
    kuerzeste, laengste = sprechdauer_s(text)
    return kuerzeste <= sekunden <= laengste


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
