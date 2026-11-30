"""Die Regeln, die **nur den Spielbericht** brauchen.

Uebernommen aus `D:/DevLibrary/StaffelPilot/src/rules/rules_engine.py`, und
zwar genau der Teil, der ohne Datenbank und ohne Konfiguration auskommt:
Vorkommnisse, Kommentare an Bestaetigungen, Ordnungsdienst, fehlende
Bestaetigungen, Fristen, Dokumente und das Spielrecht aus der Aufstellung.

Was hier **nicht** steht, und warum:

* **Gelbe Karten zaehlen** braucht die Geschichte des Spielers ueber die
  Saison -- also einen Speicher, den dieser Dienst nicht hat.
* **Stammspieler** (§ 68) braucht die Einsaetze in hoeherklassigen
  Mannschaften, dasselbe Problem.
* Die **Regeldateien** des Staffelleiters (`config/regeln/*.py`) sind ein
  eigenes Stueck; sie kommen spaeter.

Alles hier ist rein: Bericht hinein, Befunde heraus. Kein Netz, keine Uhr
ausser der, die uebergeben wird -- deshalb laesst es sich in Millisekunden
pruefen, und deshalb steht es hier und nicht im Browser.

**Nichts wird automatisch beurteilt.** Ein Vorkommnis wird vorgelegt, nicht
bewertet; Stichworte heben nur die Schwere an, damit ein Eintrag ueber Gewalt
nicht zwischen zwanzig Routinenotizen verschwindet. Was er bedeutet,
entscheidet der Staffelleiter.
"""

from __future__ import annotations

import datetime as _dt
import re
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from functools import partial
from typing import Any

from .bericht import CardEvent, Confirmation, MatchReport, Player, TeamSquad


class Severity(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Violation:
    """Ein Befund, wie ihn eine Regel meldet.

    Die Namen sind englisch geblieben, wie im Original -- sie sind die
    Innenseite. Was der Staffelleiter liest, entsteht in `als_befund`.
    """

    rule: str
    severity: Severity
    message: str
    details: dict[str, Any] = field(default_factory=dict)


#: Welche Schwere im Artefakt dazu gehoert.
_SCHWERE = {
    Severity.CRITICAL: "kritisch",
    Severity.WARNING: "warnung",
    Severity.INFO: "hinweis",
}


#: Die Ueberschrift, unter der ein Befund in der Warteschlange steht.
#:
#: Ausgeschrieben und nicht aus der Meldung geschnitten: die faengt mit dem
#: Vereinsnamen an, und "Post SV Dresden 2" ist keine Ueberschrift, sondern
#: eine Mannschaft. In der Liste stehen zwanzig Befunde untereinander -- man
#: liest dort, *was* los ist, nicht *bei wem*.
_TITEL = {
    "confirmation_comment": "Kommentar an der Bestätigung",
    "confirmation_late": "Bestätigung zu spät",
    "confirmation_missing": "Bestätigung fehlt",
    "confirmation_unlesbar": "Bestätigung nicht lesbar",
    "dfbnet_warning": "Hinweis aus DFBnet",
    "documents_present": "Dokumente am Spielbericht",
    "incidents": "Vorkommnisse im Spielverlauf",
    "order_manager_dual_role": "Ordnungsdienst in Doppelrolle",
    "order_manager_is_player": "Ordnungsdienst ist Spieler",
    "order_manager_missing": "Ordnungsdienst nicht benannt",
    "player_eligibility": "Spielrecht fraglich",
    "release_late": "Freigabe des Schiedsrichters zu spät",
    "rule_error": "Eine Regel ist gescheitert",
    "bericht_ungelesen": "Spielbericht nicht gelesen",
    "aufstellung_fehlt": "Aufstellung nicht geholt",
}


def titel_zu(regel: str) -> str:
    """Die Ueberschrift, oder die Kennung -- aber nie nichts.

    Eine unbekannte Regel bekommt ihren technischen Namen. Der ist haesslich
    und genau deshalb richtig: er faellt auf, und jemand traegt die
    Ueberschrift nach.
    """
    return _TITEL.get(regel, regel)


def als_befund(verstoss: Violation, mannschaft: str = "") -> dict[str, object]:
    """Ein Befund in der Sprache des Artefakts.

    `weg` bleibt leer: wohin ein Befund fuehrt, steht in der Spielordnung, und
    die kennt der Regelkatalog des Artefakts -- nicht diese Datei.
    """
    einzelheiten = verstoss.details or {}
    return {
        "regel": verstoss.rule,
        "schwere": _SCHWERE[verstoss.severity],
        # Eine Regel aus dem Katalog des Staffelleiters bringt ihren
        # Anzeigenamen selbst mit; `_TITEL` kennt nur die eingebauten.
        "titel": str(einzelheiten.get("regelname") or titel_zu(verstoss.rule)),
        "text": verstoss.message[:2000],
        "person": str(einzelheiten.get("player") or einzelheiten.get("person") or "")[:120],
        "mannschaft": (mannschaft or str(einzelheiten.get("team") or ""))[:120],
        "einzelheiten": _einzelheiten(einzelheiten),
    }


#: Wie die Textvorlagen einen Wert nennen, den die Regeln anders nennen. Die
#: Vorlagen sind deutsch, weil ein Staffelleiter sie aendert; die Regeln sind
#: aus der alten Anwendung uebernommen und heissen dort englisch.
_ALS_PLATZHALTER = {"roles": "rollen", "name": "person", "team": "verein"}

#: Was nicht in ein Schreiben gehoert: Angaben ueber die Regel selbst.
_NICHT_IM_SCHREIBEN = ("regel", "regelname", "severe")


def _einzelheiten(roh: dict[str, Any]) -> dict[str, str]:
    """Was von den Einzelheiten in ein Schreiben darf.

    Nur Zeichenketten, und begrenzt: dieser Wert geht als JSON in die
    Datenbank und von dort in einen Brief. Eine Regel, die versehentlich einen
    halben Spielbericht in die Einzelheiten legt, soll ihn nicht mitschleppen.

    Leere Werte fliegen raus, statt als "" zu ueberleben: die Vorlage laesst
    einen Satzteil ohne Wert verschwinden, und das kann sie nur, wenn der
    fehlende Wert auch wirklich fehlt.
    """
    aus: dict[str, str] = {}
    for schluessel, wert in roh.items():
        if schluessel in _NICHT_IM_SCHREIBEN or len(aus) >= 12:
            continue
        text = ", ".join(str(e) for e in wert) if isinstance(wert, (list, tuple)) else str(wert)
        text = text.strip()[:200]
        if text:
            aus[_ALS_PLATZHALTER.get(schluessel, schluessel)[:40]] = text
    return aus


def passnummer_zu(report: MatchReport, karte: CardEvent) -> str:
    """Die Passnummer zur Karte -- zuerst in der Mannschaft der Karte.

    Erst dort, dann erst in der anderen: sonst bekommt der Trainer der einen
    Mannschaft die Passnummer eines gleichnamigen Spielers der anderen, und
    die Verwarnung zaehlt beim Falschen.

    Uebernommen aus `_resolve_pass_number` der alten Anwendung.
    """
    if not karte.player:
        return ""
    eigene = report.home_squad if karte.team == "home" else report.away_squad
    andere = report.away_squad if karte.team == "home" else report.home_squad
    reihenfolge = (
        (eigene, andere)
        if karte.team in ("home", "away")
        else (report.home_squad, report.away_squad)
    )
    for squad in reihenfolge:
        for container in (squad.starting_eleven, squad.bench, squad.not_in_squad):
            for spieler in container:
                if spieler.name == karte.player:
                    return spieler.pass_number or ""
        # Nur innerhalb der eigenen Mannschaft weitersuchen, wenn die Karte
        # gar keiner Seite zugeordnet ist.
        if karte.team in ("home", "away"):
            return ""
    return ""


def schluessel_zu(report: MatchReport, karte: CardEvent) -> str:
    """Worauf der Verwarnungszaehler dieser Karte laeuft.

    Die Passnummer, wann immer es eine gibt -- auch wenn die Karte unter
    "Strafen fuer Trainer" steht. Ein Spielertrainer ist eine Person, und
    Paragraf 58 zaehlt Personen. Bis zum 06.09.2026 entschied in der alten
    Anwendung allein das Panel, und die Verwarnung eines Spielertrainers lief
    unter seinem Namen, waehrend der Zaehler des Spielers bei null blieb.

    Wer keine Passnummer hat -- der uebliche Trainer -- wird ueber den Namen
    gezaehlt. Das Praefix haelt ihn aus dem Nummernraum heraus.
    """
    nummer = passnummer_zu(report, karte)
    if nummer:
        return nummer
    if karte.person_kind == "offizieller" and karte.player:
        return f"offizieller:{karte.player}"
    return ""


def mannschaft_zu(report: MatchReport, karte: CardEvent) -> str:
    if karte.team == "home":
        return report.home_squad.team_name or report.meta.home_team
    if karte.team == "away":
        return report.away_squad.team_name or report.meta.away_team
    return karte.team


def karten_aus(report: MatchReport) -> list[dict[str, object]]:
    """Die Karten eines Berichts, wie das Artefakt sie aufhebt.

    Sie sind keine Befunde. Sie sind das Gedaechtnis fuer Paragraf 58: die
    fuenfte Verwarnung sperrt, und ohne die vier davor weiss das niemand.
    """
    return [
        {
            "person": karte.player,
            "pass_nr": schluessel_zu(report, karte),
            "art": karte.card_type,
            "minute": karte.minute,
            "mannschaft": mannschaft_zu(report, karte),
        }
        for karte in report.cards
    ]


def kopfdaten_aus(report: MatchReport) -> dict[str, str]:
    """Was das Mahnungsformular verlangt und sonst nirgends steht.

    Spielnummer, Anstoss, Spielort, Spieltag, Mannschaftsart, Wettkampftyp:
    der Vordruck des Verbandes fragt danach, und ohne diese Felder muesste der
    Staffelleiter sie von Hand nachtragen -- auf einem Schreiben, das an einen
    Verein geht.

    Die **Spielnummer** ist nicht dieselbe Kennung, unter der das Artefakt den
    Bericht fuehrt: die ist die des Verweises ("031DHM04G4..."), die hier ist
    die, die DFBnet auf den Bericht druckt ("633203177").
    """
    meta = report.meta
    return {
        "spielnummer": meta.match_id or "",
        "anstoss": _uhrzeit(meta.kickoff),
        "spielort": meta.venue or "",
        "spieltag": str(meta.match_day or ""),
        "mannschaftsart": meta.match_type or "",
        "wettbewerb": meta.competition or "",
    }


def _uhrzeit(anstoss: str) -> str:
    """DFBnet schreibt "17:00 (17:00 )"; das Formular will eine Zeit."""
    treffer = re.search(r"\d{1,2}:\d{2}", anstoss or "")
    return treffer.group(0) if treffer else ""


def saisonbeginn(match_date: str) -> _dt.date | None:
    """Der 1. Juli der Saison, zu der dieser Spieltag gehoert."""
    iso = _season_start_from_match_date(match_date)
    return _dt.date.fromisoformat(iso) if iso else None


#: Was ein Befund dieser Regel nach sich zieht -- als **Vorschlag**.
#:
#: Der Weg gehoert dem Staffelleiter: in der Regeluebersicht steht er an jeder
#: Regel und laesst sich umstellen. Was hier steht, ist der Stand, mit dem
#: eine frische Installation anfaengt.
#:
#: "kein" heisst nicht "egal", sondern "kein Schreiben an einen Verein": ein
#: Vorkommnis wird gelesen und entschieden, eine verspaetete
#: Schiedsrichterfreigabe geht den Verein nichts an.
_WEG = {
    "aufstellung_fehlt": "kein",
    "bericht_ungelesen": "kein",
    "confirmation_comment": "kein",
    "confirmation_late": "mahnung",
    "confirmation_missing": "mahnung",
    "confirmation_unlesbar": "kein",
    "dfbnet_warning": "kein",
    "documents_present": "kein",
    "incidents": "kein",
    "order_manager_dual_role": "mahnung",
    "order_manager_is_player": "mahnung",
    "order_manager_missing": "mahnung",
    "player_eligibility": "sportgericht",
    "release_late": "kein",
    "rule_error": "kein",
}

#: Die Schwere, mit der eine Regel ueblicherweise meldet. Sie steht im Katalog
#: nur zur Orientierung -- am einzelnen Befund entscheidet die Regel selbst,
#: und eine fehlende Bestaetigung ist vor der Frist eine Warnung und danach
#: kritisch.
_SCHWERE_IM_KATALOG = {
    "aufstellung_fehlt": "warnung",
    "bericht_ungelesen": "warnung",
    "confirmation_comment": "warnung",
    "confirmation_late": "kritisch",
    "confirmation_missing": "kritisch",
    "confirmation_unlesbar": "warnung",
    "dfbnet_warning": "warnung",
    "documents_present": "hinweis",
    "incidents": "warnung",
    "order_manager_dual_role": "warnung",
    "order_manager_is_player": "kritisch",
    "order_manager_missing": "kritisch",
    "player_eligibility": "kritisch",
    "release_late": "warnung",
    "rule_error": "kritisch",
}

#: Was eine Regel tut, in der Sprache dessen, der sie ein- oder ausschaltet.
_BESCHREIBUNG = {
    "aufstellung_fehlt": (
        "Die Aufstellung war im Bericht nicht zu bekommen. Spielrecht, Spielerfoto und "
        "Ordnungsdienst sind für dieses Spiel dann ungeprüft."
    ),
    "bericht_ungelesen": (
        "Der Spielbericht ließ sich nicht öffnen. Das Spiel ist dann ungeprüft und muss von "
        "Hand angesehen werden."
    ),
    "confirmation_comment": (
        "Eine Mannschaft oder der Schiedsrichter hat zur Bestätigung etwas geschrieben. "
        "Der Text wird vorgelegt, nicht bewertet."
    ),
    "confirmation_late": (
        "Eine Mannschaft hat den Spielbericht erst nach Ablauf der Frist bestätigt (§ 59 (17) SpO)."
    ),
    "confirmation_missing": (
        "Eine Mannschaft hat den Spielbericht nicht bestätigt. Gemessen wird an derselben "
        "Frist wie bei „Bestätigung zu spät“."
    ),
    "confirmation_unlesbar": (
        "Der Zeitpunkt einer Bestätigung war nicht zu lesen. Ob sie rechtzeitig war, ist "
        "dann offen."
    ),
    "dfbnet_warning": "DFBnet selbst zeigt am Bericht eine Warnung zu einem Spieler.",
    "documents_present": (
        "Am Spielbericht hängen Dokumente, etwa ein Sonderbericht des Schiedsrichters."
    ),
    "incidents": (
        "Der Schiedsrichter hat Vorkommnisse eingetragen. Sie werden vorgelegt, nicht bewertet."
    ),
    "order_manager_dual_role": (
        "Wer als Ordnungsdienst eingetragen ist, steht zugleich in einer anderen Rolle im Bericht."
    ),
    "order_manager_is_player": "Wer als Ordnungsdienst eingetragen ist, hat zugleich gespielt.",
    "order_manager_missing": "Die Heimmannschaft hat keinen Ordnungsdienst benannt.",
    "player_eligibility": (
        "Ein Spieler ist in der Aufstellung als nicht spielberechtigt oder gesperrt gekennzeichnet."
    ),
    "release_late": (
        "Der Schiedsrichter hat den Spielbericht erst nach Ablauf der Frist freigegeben "
        "(§ 59 (17) SpO)."
    ),
    "rule_error": (
        "Eine Regel ist beim Prüfen abgebrochen. Was sie prüfen sollte, ist für dieses Spiel offen."
    ),
}

#: Woher diese Regeln kommen -- steht in der Uebersicht hinter dem Namen.
HERKUNFT = "eingebaut"


def _parameter_zu(kennung: str) -> list[dict[str, object]]:
    """Was an dieser Regel einstellbar ist -- mit den Zahlen, nach denen geprueft wird."""
    if kennung == "confirmation_late":
        return [
            _p_uhrzeit(CONFIRMATION_DEADLINE_HOUR, "Bis wann am Spieltag bestätigt sein muss."),
            _p_nach_spielende(CONFIRMATION_GRACE_MINUTES),
            {
                "schluessel": "nach_freigabe",
                "name": "Zeit nach der Freigabe",
                "art": "minuten",
                "vorgabe": CONFIRMATION_GRACE_MINUTES,
                "kleinst": 0,
                "groesst": 1440,
                "erklaerung": (
                    "So lange bleibt nach der Freigabe durch den Schiedsrichter. Ohne "
                    "Schiedsrichter zählt die Bestätigung der Heimmannschaft."
                ),
            },
            _p_kulanz(),
        ]
    if kennung == "release_late":
        return [
            _p_uhrzeit(
                REFEREE_RELEASE_DEADLINE_HOUR, "Bis wann am Spieltag freigegeben sein muss."
            ),
            _p_nach_spielende(RELEASE_GRACE_MINUTES),
            _p_kulanz(),
        ]
    return []


def _p_uhrzeit(stunde: int, erklaerung: str) -> dict[str, object]:
    return {
        "schluessel": "frist_uhrzeit",
        "name": "Frist am Spieltag",
        "art": "uhrzeit",
        "vorgabe": f"{stunde:02d}:00",
        "erklaerung": erklaerung,
    }


def _p_nach_spielende(minuten: int) -> dict[str, object]:
    return {
        "schluessel": "nach_spielende",
        "name": "Zeit nach Spielende",
        "art": "minuten",
        "vorgabe": minuten,
        "kleinst": 0,
        "groesst": 1440,
        "erklaerung": "So lange bleibt nach dem Abpfiff mindestens, auch nach Ablauf der Uhrzeit.",
    }


def _p_kulanz() -> dict[str, object]:
    return {
        "schluessel": "kulanz",
        "name": "Kulanz",
        "art": "stunden",
        "vorgabe": 0,
        "kleinst": 0,
        "groesst": 72,
        "erklaerung": (
            "Kommt auf die fertige Frist obendrauf. Mit 6 Stunden wird aus 18:00 Uhr Mitternacht."
        ),
    }


def katalog() -> list[dict[str, object]]:
    """Die eingebauten Regeln, wie der Regelkatalog sie fuehrt.

    Sie stehen neben denen des Staffelleiters in derselben Liste, damit die
    Uebersicht die Frage beantwortet, die man ihr stellt: **was wird
    geprueft?** Eine Liste, die nur die Haelfte zeigt, beantwortet sie
    falsch.
    """
    return [
        {
            "schluessel": kennung,
            "name": f"{titel} ({HERKUNFT})",
            "beschreibung": _BESCHREIBUNG.get(kennung, ""),
            "schwere": _SCHWERE_IM_KATALOG.get(kennung, "warnung"),
            "weg": _WEG.get(kennung, "kein"),
            "parameter": _parameter_zu(kennung),
        }
        for kennung, titel in sorted(_TITEL.items(), key=lambda paar: paar[1])
    ]


def befunde_aus(
    report: MatchReport,
    abgeschaltet: Collection[str] = (),
    werte: Regelwerte | None = None,
) -> list[dict[str, object]]:
    """Alle Regeln ueber einen Bericht, fertig fuer das Artefakt.

    `werte` sind die Einstellungen dessen, der die Staffel leitet. Ohne sie
    gilt die Spielordnung.

    `abgeschaltet` kommt aus der Regeluebersicht. Eine abgeschaltete Regel
    laeuft trotzdem -- nur ihr Befund wird nicht gemeldet. Das ist billiger
    als eine zweite Liste und haelt die Regeln davon frei, ihren eigenen
    Schalter zu kennen.
    """
    aus = set(abgeschaltet)
    return [als_befund(v) for v in pruefe(report, werte) if v.rule not in aus]


def ohne_aufstellung() -> list[dict[str, object]]:
    """Der Bericht ist da, die Aufstellung nicht.

    Dann schweigen alle Regeln, die etwas wert sind: Spielrecht, Spielerfoto,
    Ordnungsdienst, Altersklasse. Ein Spiel, das nur deshalb sauber aussieht,
    ist die gefaehrlichste Zeile in der Warteschlange.
    """
    return [
        {
            "regel": "aufstellung_fehlt",
            "schwere": "warnung",
            "titel": titel_zu("aufstellung_fehlt"),
            "text": (
                "Die Aufstellung liess sich nicht holen. Spielrecht, Spielerfoto und "
                "Ordnungsdienst wurden für dieses Spiel nicht geprüft."
            ),
            "person": "",
            "mannschaft": "",
        }
    ]


def nicht_gelesen(grund: str) -> list[dict[str, object]]:
    """Ein Bericht, den der Dienst nicht aufbekommen hat.

    Das **muss** ein Befund werden. Ein Spiel ohne Befunde sieht in der
    Warteschlange aus wie eines, das geprueft und sauber war -- und dieses
    hier hat niemand angesehen. Lieber eine Warnung, die jemand wegklickt,
    als eine Liste, die Vollstaendigkeit vortaeuscht.
    """
    return [
        {
            "regel": "bericht_ungelesen",
            "schwere": "warnung",
            "titel": titel_zu("bericht_ungelesen"),
            "text": f"Der Spielbericht liess sich nicht lesen: {grund}"[:2000],
            "person": "",
            "mannschaft": "",
        }
    ]


#: Eine Regel: Bericht hinein, Befunde heraus. Mehr braucht sie nicht --
#: weder Datenbank noch Konfiguration, und genau deshalb steht sie hier.
Regel = Callable[[MatchReport], list[Violation]]

#: Was ein Staffelleiter eingestellt hat: Regel -> Parameter -> Wert. Kommt
#: aus dem Artefakt und wird hier nicht geglaubt, sondern gelesen: siehe
#: `_ganzzahl` und `_frist_uhrzeit`.
Regelwerte = Mapping[str, Mapping[str, object]]


#: Die Regeln dieser Datei, in der Reihenfolge, in der sie laufen.
#: Ausdruecklich aufgezaehlt und nicht eingesammelt: eine Regel, die
#: versehentlich mitlaeuft, ist ein Schreiben an einen Verein.
def alle_regeln(werte: Regelwerte | None = None) -> list[Regel]:
    werte = werte or {}
    return [
        _check_incidents,
        _check_confirmation_comments,
        _check_order_manager,
        partial(_check_team_confirmations, fristen=fristen_bestaetigung(werte)),
        partial(_check_release_timeliness, fristen=fristen_freigabe(werte)),
        _check_documents,
        _check_player_eligibility,
    ]


def _name(regel: Regel) -> str:
    """Wie die Regel im Quelltext heisst -- auch, wenn sie schon Werte traegt."""
    funktion = regel.func if isinstance(regel, partial) else regel
    return str(getattr(funktion, "__name__", funktion))


def pruefe(report: MatchReport, werte: Regelwerte | None = None) -> list[Violation]:
    """Alle Regeln ueber einen Bericht.

    Eine Regel, die wirft, nimmt die anderen nicht mit: sie meldet sich als
    `rule_error` und der Lauf geht weiter. Achtzig Berichte duerfen nicht an
    einem ungewoehnlichen stehenbleiben.
    """
    gefunden: list[Violation] = []
    for regel in alle_regeln(werte):
        try:
            gefunden.extend(regel(report))
        except Exception as fehler:
            gefunden.append(
                Violation(
                    rule="rule_error",
                    # Kritisch wie in der alten Anwendung: ein Spiel, dessen
                    # Regeln nicht alle gelaufen sind, laesst sich nicht
                    # abhaken. Ein fehlender Befund saehe aus wie ein
                    # sauberes Spiel.
                    severity=Severity.CRITICAL,
                    message=f"Die Regel {_name(regel)} ist gescheitert: {fehler}",
                    details={"regel": _name(regel)},
                )
            )
    return gefunden


_INCIDENT_KEYWORDS = (
    "gewalt",
    "diskrimin",
    "rassis",
    "beleidig",
    "tätlich",
    "taetlich",
    "handgreif",
    "bedroh",
    "spuck",
    "schlag",
    "abbruch",
    "polizei",
)


def _check_incidents(report: MatchReport) -> list[Violation]:
    """Surface the free text of the 'Vorkommnisse' panel for a human to read.

    The text is never judged automatically — the Staffelleiter decides what it
    means. Keywords only raise the severity so an entry mentioning violence or
    discrimination is not buried among routine notes.
    """
    details = report.incidents_details or {}
    text = (details.get("text") or "").strip()
    checked = list(details.get("checked_labels") or [])
    if not text and not checked:
        return []

    haystack = " ".join([text, *checked]).lower()
    is_severe = any(keyword in haystack for keyword in _INCIDENT_KEYWORDS)

    parts: list[str] = []
    if checked:
        parts.append(f"Angekreuzt: {', '.join(checked)}.")
    if text:
        parts.append(_shorten(text))

    return [
        Violation(
            rule="incidents",
            severity=Severity.CRITICAL if is_severe else Severity.WARNING,
            message="Vorkommnisse im Spielverlauf: " + " ".join(parts),
            details={**details, "severe": is_severe},
        )
    ]


def _check_confirmation_comments(report: MatchReport) -> list[Violation]:
    """Report free text a team or the referee added to their confirmation.

    Per the workflow the Staffelleiter has to read such a comment and decide;
    it is therefore surfaced verbatim rather than interpreted.
    """
    violations: list[Violation] = []
    for conf in report.confirmations:
        comment = (getattr(conf, "comment", "") or "").strip()
        if not comment:
            continue
        violations.append(
            Violation(
                rule="confirmation_comment",
                severity=Severity.WARNING,
                message=f"{conf.party or 'Unbekannt'} hat die Bestätigung kommentiert: "
                + _shorten(comment),
                details={"team": conf.party, "comment": comment},
            )
        )
    return violations


def _shorten(text: str, limit: int = 300) -> str:
    """Collapse whitespace and cut overly long free text for a message."""
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1].rstrip() + "…"


def _check_order_manager(report: MatchReport) -> list[Violation]:
    """The *home* team must field one dedicated 'Leiter Ordnungsdienst'.

    Only the home team does: the Ordnungsdienst belongs to whoever runs the
    ground, and a visiting team has no such duty. Checking both squads produced
    a Mahnung against every guest — findings the Staffelleiter then had to talk
    away one by one.

    The order manager must not hold another team-official role and must not be
    listed as a player.
    """
    return _check_squad_order_manager(report.home_squad)


def aufstellung_bekannt(squad: TeamSquad) -> bool:
    """Ob wir ueber diese Mannschaft ueberhaupt etwas wissen.

    Aus dem HTML des Spielberichts kommt nur der Name; Spieler und Offizielle
    stehen in der Aufstellungsschnittstelle. Fehlt die -- weil sie nicht
    abgerufen wurde oder die Berechtigung fehlt --, ist die Mannschaft leer,
    und eine Regel, die daraus "kein Ordnungsdienst" macht, schickt jedem
    Heimverein eine Mahnung fuer nichts.

    Dasselbe Prinzip wie beim Spielerfoto: Unwissen darf nie wie ein
    Verstoss aussehen.
    """
    return bool(squad.starting_eleven or squad.bench or squad.officials)


def _check_squad_order_manager(squad: TeamSquad) -> list[Violation]:
    if not aufstellung_bekannt(squad):
        return []

    violations = []
    order_managers = [
        o for o in squad.officials if any("Leiter Ordnungsdienst" in r for r in o.roles)
    ]

    if not order_managers:
        violations.append(
            Violation(
                rule="order_manager_missing",
                severity=Severity.CRITICAL,
                message=f"{squad.team_name}: Kein Leiter Ordnungsdienst angegeben.",
                details={"team": squad.team_name},
            )
        )
        return violations

    for om in order_managers:
        other_roles = [r for r in om.roles if r != "Leiter Ordnungsdienst"]
        if other_roles:
            violations.append(
                Violation(
                    rule="order_manager_dual_role",
                    severity=Severity.WARNING,
                    message=(
                        f"{squad.team_name}: {om.name} hat als Leiter Ordnungsdienst "
                        f"zusätzlich die Rolle(n) {', '.join(other_roles)}."
                    ),
                    details={"team": squad.team_name, "name": om.name, "roles": om.roles},
                )
            )

        player_names = {
            p.name
            for container in (squad.starting_eleven, squad.bench, squad.not_in_squad)
            for p in container
        }
        if om.name in player_names:
            violations.append(
                Violation(
                    rule="order_manager_is_player",
                    severity=Severity.CRITICAL,
                    message=(
                        f"{squad.team_name}: {om.name} ist gleichzeitig Spieler und "
                        "Leiter Ordnungsdienst."
                    ),
                    details={"team": squad.team_name, "name": om.name},
                )
            )

    return violations


def canonical_team(report: MatchReport, home: bool) -> str:
    """Return one agreed spelling of a team name.

    Three sources exist for the same team: `squad.team_name` from the squad
    panel, `meta.home_team`/`away_team` from splitting the "Begegnung" line, and
    `spielberichte.heim`/`gast` from the match-list row. When they diverge, a
    finding filtered by one spelling disappears from a view filtered by
    another — and an empty `meta` value produced messages that began with a
    bare colon. The squad panel is the most reliable of the three.
    """
    squad = report.home_squad if home else report.away_squad
    meta_name = report.meta.home_team if home else report.meta.away_team
    for candidate in (getattr(squad, "team_name", ""), meta_name):
        if candidate and candidate.strip():
            return candidate.strip()
    return "Heim" if home else "Gast"


#: Beide Fristen stehen in § 59 (17) SpO SFV:
#:
#:   „Der Spielbericht Online ist unmittelbar nach dem Spiel vom Schiedsrichter
#:    oder den SR-Assistenten vollständig auszufüllen. Die Eintragungen sind
#:    mit den beiden Mannschaftsverantwortlichen abzugleichen und nach der
#:    Schiedsrichterfreigabe durch diese unmittelbar vor Ort bis 18:00 Uhr
#:    spätestens aber 60 Minuten nach Spielende die Kenntnisnahme zu
#:    bestätigen."
#:
#: Die Zahlen standen lange unbelegt hier — die Annahme war richtig, aber
#: niemand konnte sie nachschlagen. „spätestens aber 60 Minuten nach
#: Spielende" ist dabei die spätere der beiden Fristen, nicht die frühere:
#: ein Abendspiel, das um 18:40 endet, kann nicht um 18:00 bestätigt sein.

#: § 59 (17) — Freigabe durch den Schiedsrichter am Spieltag.
REFEREE_RELEASE_DEADLINE_HOUR = 18

#: § 59 (17) — „spätestens aber 60 Minuten nach Spielende".
RELEASE_GRACE_MINUTES = 60

#: § 59 (17) — dieselben Fristen für die Bestätigung durch die Mannschaften.
#: Es gilt die spätere von beiden.
CONFIRMATION_DEADLINE_HOUR = 18
CONFIRMATION_GRACE_MINUTES = 60


@dataclass(frozen=True)
class Fristen:
    """Die Fristen einer Regel, wie sie fuer eine Staffel gelten.

    Ohne Angaben die der Spielordnung. Was ein Staffelleiter davon aendert,
    steht in seinem Regelsatz im Artefakt und kommt je Lauf herein.
    """

    stunde: int = CONFIRMATION_DEADLINE_HOUR
    minute: int = 0
    nach_spielende: int = CONFIRMATION_GRACE_MINUTES
    nach_freigabe: int = CONFIRMATION_GRACE_MINUTES
    #: Stunden, die auf die fertige Frist obendrauf kommen.
    kulanz: int = 0

    def am(self, tag: datetime) -> datetime:
        return tag.replace(hour=self.stunde, minute=self.minute, second=0, microsecond=0)

    def mit_kulanz(self, frist: datetime) -> datetime:
        return frist + timedelta(hours=self.kulanz)


def fristen_bestaetigung(werte: Regelwerte) -> Fristen:
    """Die Frist der Mannschaften. Gilt fuer die fehlende wie fuer die spaete."""
    return _fristen(
        werte.get("confirmation_late", {}), CONFIRMATION_DEADLINE_HOUR, CONFIRMATION_GRACE_MINUTES
    )


def fristen_freigabe(werte: Regelwerte) -> Fristen:
    """Die Frist des Schiedsrichters."""
    return _fristen(
        werte.get("release_late", {}), REFEREE_RELEASE_DEADLINE_HOUR, RELEASE_GRACE_MINUTES
    )


def _fristen(werte: Mapping[str, object], stunde: int, minuten: int) -> Fristen:
    """Aus Einstellungen Fristen -- und aus unbrauchbaren die Vorgabe.

    Das Artefakt prueft beim Speichern. Hier wird trotzdem nichts geglaubt:
    ein Lauf ueber achtzig Berichte soll nicht an einem Feld scheitern.
    """
    uhr_stunde, uhr_minute = _frist_uhrzeit(werte.get("frist_uhrzeit"), (stunde, 0))
    return Fristen(
        stunde=uhr_stunde,
        minute=uhr_minute,
        nach_spielende=_ganzzahl(werte.get("nach_spielende"), minuten),
        nach_freigabe=_ganzzahl(werte.get("nach_freigabe"), minuten),
        kulanz=_ganzzahl(werte.get("kulanz"), 0),
    )


def _frist_uhrzeit(wert: object, vorgabe: tuple[int, int]) -> tuple[int, int]:
    treffer = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", wert) if isinstance(wert, str) else None
    return (int(treffer.group(1)), int(treffer.group(2))) if treffer else vorgabe


def _ganzzahl(wert: object, vorgabe: int) -> int:
    # `True` ist in Python eine 1 -- als Kulanz waere das eine Stunde.
    if isinstance(wert, bool) or not isinstance(wert, int) or wert < 0:
        return vorgabe
    return wert


#: Ohne Einstellungen gilt die Spielordnung.
SPIELORDNUNG = Fristen()


def _check_team_confirmations(
    report: MatchReport, fristen: Fristen = SPIELORDNUNG
) -> list[Violation]:
    """Both teams must confirm the report — step 6.

    Home first, then the guest: without an appointed referee the home team's
    confirmation is what releases the report, and the guest's own window only
    opens after it. See `_confirmation_deadline` for the deadlines themselves.
    """
    violations: list[Violation] = []
    now = datetime.now()

    heim = canonical_team(report, True)
    gast = canonical_team(report, False)
    heim_conf = _find_confirmation(report, heim)
    heim_bestaetigt = (
        _parse_datetime(heim_conf.signed_at)
        if heim_conf is not None and heim_conf.confirmed
        else None
    )

    for team_name, conf, frist in (
        (heim, heim_conf, _confirmation_deadline(report, fristen)),
        (
            gast,
            _find_confirmation(report, gast),
            _confirmation_deadline(report, fristen, gast=True, heim_bestaetigt=heim_bestaetigt),
        ),
    ):
        if conf is None or not conf.confirmed:
            abgelaufen = frist is not None and now > frist
            violations.append(
                Violation(
                    rule="confirmation_missing",
                    severity=Severity.CRITICAL if abgelaufen else Severity.WARNING,
                    message=(
                        f"{team_name}: Spielbericht nicht bestätigt. "
                        f"Frist ({_fmt_dt(frist)}) ist abgelaufen."
                        if abgelaufen
                        else f"{team_name}: Spielbericht noch nicht bestätigt."
                    ),
                    details=(
                        {"team": team_name, "deadline": _fmt_dt(frist)}
                        if abgelaufen
                        else {"team": team_name}
                    ),
                )
            )
            continue

        signed_at = _parse_datetime(conf.signed_at)
        if conf.signed_at and signed_at is None:
            # Confirmed, but the timestamp is unreadable — so the lateness
            # check cannot run. Saying nothing here would look exactly like
            # "confirmed in time".
            violations.append(
                Violation(
                    rule="confirmation_unlesbar",
                    severity=Severity.WARNING,
                    message=(
                        f"{team_name}: Zeitpunkt der Bestätigung "
                        f"({conf.signed_at!r}) ist nicht lesbar — ob sie "
                        "fristgerecht war, konnte nicht geprüft werden."
                    ),
                    details={"team": team_name, "signed_at": conf.signed_at},
                )
            )
            continue
        if frist and signed_at and signed_at > frist:
            violations.append(
                Violation(
                    rule="confirmation_late",
                    severity=Severity.CRITICAL,
                    message=(
                        f"{team_name}: Bestätigung erfolgte erst am "
                        f"{_fmt_dt(signed_at)} (Frist: {_fmt_dt(frist)}, "
                        f"{_verspaetung(signed_at - frist)} zu spät)."
                    ),
                    details={
                        "team": team_name,
                        "signed_at": _fmt_dt(signed_at),
                        "deadline": _fmt_dt(frist),
                    },
                )
            )

    return violations


def _find_confirmation(report: MatchReport, team_name: str) -> Confirmation | None:
    """Find the confirmation entry belonging to a team.

    The party field sometimes contains the team name and sometimes the name of
    the person who signed. We first try a direct name match, then fall back to
    positional assignment (first remaining entry -> home, last remaining -> away).
    """
    # Direct match: party contains the team name.
    for conf in report.confirmations:
        if team_name and team_name in conf.party:
            return conf

    # No direct match: use the remaining non-referee confirmation positionally.
    home_name = report.meta.home_team
    away_name = report.meta.away_team
    other = away_name if team_name == home_name else home_name
    candidates = [
        conf
        for conf in report.confirmations
        if (other not in conf.party) and ("Schiedsrichter" not in conf.party)
    ]
    if not candidates:
        return None
    # First remaining entry is treated as home confirmation, last as away.
    return candidates[0] if team_name == home_name else candidates[-1]


def _verspaetung(delta: timedelta) -> str:
    """How late something was, in the unit that carries the information.

    "0 Std. zu spät" for eleven minutes reads like a rounding artefact and made
    a real finding look like noise.
    """
    minuten = int(delta.total_seconds() // 60)
    if minuten < 60:
        return f"{minuten} Min."
    stunden, rest = divmod(minuten, 60)
    if stunden < 24:
        return f"{stunden} Std. {rest} Min." if rest else f"{stunden} Std."
    tage, rest_std = divmod(stunden, 24)
    einheit = "Tag" if tage == 1 else "Tage"
    return f"{tage} {einheit} {rest_std} Std." if rest_std else f"{tage} {einheit}"


def _uhrzeit_auf(tag: datetime, text: str) -> datetime | None:
    """A "HH:MM" from `text`, placed on `tag`. Rolls over past midnight.

    DFBnet writes "24:00" for a match that ended exactly at midnight, and
    `datetime.replace(hour=24)` raises — which came out of the rules as
    `rule_error` and blocked the match from being ticked off at all.
    """
    treffer = re.search(r"(\d{1,2}):(\d{2})", text or "")
    if not treffer:
        return None
    minuten = int(treffer.group(1)) * 60 + int(treffer.group(2))
    tage, rest = divmod(minuten, 24 * 60)
    stunde, minute = divmod(rest, 60)
    return tag.replace(hour=stunde, minute=minute, second=0, microsecond=0) + timedelta(days=tage)


def _anstoss(report: MatchReport) -> datetime | None:
    """Kickoff, as a full datetime. DFBnet writes "17:00 (17:00 )"."""
    match_date = _parse_date(report.meta.match_date)
    if not match_date:
        return None
    return _uhrzeit_auf(match_date, report.meta.kickoff or "")


def _match_end(report: MatchReport) -> datetime | None:
    """When the match finished, as a full datetime.

    Usually on the match day, but not always: a 22:00 kick-off that ends at
    00:30 ends on the *following* day, and reading that as 00:30 in the morning
    puts the confirmation deadline eighteen hours before the final whistle —
    the same mistake that once flagged every evening match as late, one day
    further along.
    """
    match_date = _parse_date(report.meta.match_date)
    if not match_date:
        return None
    ende = _uhrzeit_auf(match_date, report.meta.end_time or "")
    if ende is None:
        return None

    anstoss = _anstoss(report)
    if anstoss and ende < anstoss:
        ende += timedelta(days=1)
    return ende


def referee_release_deadline(
    report: MatchReport, fristen: Fristen = SPIELORDNUNG
) -> datetime | None:
    """Deadline by which the referee should have released the report.

    18:00 on match day — but never before the match has actually ended. An
    evening kick-off finishing at 18:40 cannot have been released by 18:00, and
    flagging it as late was the single biggest source of false findings.

    The grace period after the final whistle is deliberately explicit rather
    than woven into the comparison; see RELEASE_GRACE_MINUTES.
    """
    match_date = _parse_date(report.meta.match_date)
    if not match_date:
        return None
    frist = fristen.am(match_date)
    ende = _match_end(report)
    if ende is not None:
        frist = max(frist, ende + timedelta(minutes=fristen.nach_spielende))
    return fristen.mit_kulanz(frist)


def _check_release_timeliness(
    report: MatchReport, fristen: Fristen = SPIELORDNUNG
) -> list[Violation]:
    """Report a match whose Spielbericht was released too late — step 8.

    Only fires when the release timestamp is actually known. A missing
    timestamp is reported by `confirmation_missing` instead of being guessed
    into a lateness finding.
    """
    deadline = referee_release_deadline(report, fristen)
    if deadline is None:
        return []
    release = _parse_datetime(report.meta.referee_release_at)
    if release is None:
        return []
    if release <= deadline:
        return []

    hours_late = (release - deadline).total_seconds() / 3600
    return [
        Violation(
            rule="release_late",
            severity=Severity.CRITICAL if hours_late >= 24 else Severity.WARNING,
            message=(
                f"Spielbericht erst am {_fmt_dt(release)} freigegeben; "
                f"Frist war {_fmt_dt(deadline)} ({_verspaetung(release - deadline)} zu spät)."
            ),
            details={
                "released_at": _fmt_dt(release),
                "deadline": _fmt_dt(deadline),
                "hours_late": round(hours_late, 1),
            },
        )
    ]


def _basis_frist(report: MatchReport, fristen: Fristen) -> datetime | None:
    """The earliest a confirmation can reasonably be expected.

    18:00 on match day, but never less than an hour after the final whistle.
    The hour is not a formality: the teams change, shower and only then sit
    down with the report. A match ending 21:45 confirmed at 22:15 is exactly
    the normal case, and calling it late was pure noise.
    """
    match_date = _parse_date(report.meta.match_date)
    if not match_date:
        return None
    frist = fristen.am(match_date)
    ende = _match_end(report)
    if ende is None:
        return frist
    return max(frist, ende + timedelta(minutes=fristen.nach_spielende))


def _confirmation_deadline(
    report: MatchReport,
    fristen: Fristen = SPIELORDNUNG,
    *,
    gast: bool = False,
    heim_bestaetigt: datetime | None = None,
) -> datetime | None:
    """When this team must have confirmed the report.

    The deadline is per team, because the report is passed along rather than
    opened by both at once:

    * base — 18:00 or final whistle + 60 minutes, whichever is later;
    * with a referee — additionally 60 minutes after the referee's release,
      whichever is later;
    * without a referee — the *home* team's confirmation takes the place of
      the release, so the guest gets 60 minutes after that.

    Measuring both teams against one deadline made every unrefereed evening
    match look late for the guest, who by the rule had not even started yet.
    """
    frist = _basis_frist(report, fristen)
    if frist is None:
        return None

    # Ab wann diese Mannschaft bestaetigen konnte. Mit Schiedsrichter ab
    # seiner Freigabe, ohne ihn der Gast ab der Bestaetigung der Heimmannschaft.
    ab = _parse_datetime(report.meta.referee_release_at) or (heim_bestaetigt if gast else None)
    if ab is not None:
        frist = max(frist, ab + timedelta(minutes=fristen.nach_freigabe))
    # Zuletzt, und nur einmal: die Kulanz gilt der fertigen Frist.
    return fristen.mit_kulanz(frist)


def _parse_date(value: str) -> datetime | None:
    """Parse dates like 'Sa., 13.06.26' or '13.06.2026'."""
    if not value:
        return None
    value = value.strip()
    # Remove weekday prefix if present.
    if "," in value:
        value = value.split(",", 1)[1].strip()
    # ISO last: it is what the database stores, and a caller reaching in with
    # a stored date should get an answer rather than a silent None.
    for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _parse_datetime(value: str) -> datetime | None:
    """Parse timestamps like '13.06.2026, 19:25:47' or '13.06.2026, 19:25'."""
    if not value:
        return None
    value = value.strip()
    # The comma is DFBnet's, but a separator is not worth a missed check: a
    # timestamp that fails to parse silently disables the lateness rule for
    # that confirmation.
    for fmt in (
        "%d.%m.%Y, %H:%M:%S",
        "%d.%m.%Y, %H:%M",
        "%d.%m.%y, %H:%M:%S",
        "%d.%m.%y, %H:%M",
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d.%m.%y %H:%M:%S",
        "%d.%m.%y %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return ""
    return dt.strftime("%d.%m.%Y, %H:%M")


def _check_documents(report: MatchReport) -> list[Violation]:
    if not report.documents:
        return []
    return [
        Violation(
            rule="documents_present",
            severity=Severity.INFO,
            message=f"{len(report.documents)} Dokument(e) am Spielbericht hinterlegt.",
            details={"documents": report.documents},
        )
    ]


def _check_player_eligibility(report: MatchReport) -> list[Violation]:
    """Kennzeichen aus DFBnet, die einen Einsatz ausschließen.

    Die Altersklassen sind hier heraus: sie stehen in
    `config/regeln/10_altersklassen.py`. Was bleibt, ist das Ablesen dessen,
    was DFBnet selbst am Spieler vermerkt hat — Datenbeschaffung, kein
    Regelwerk.
    """
    violations: list[Violation] = []

    # Only these badges mean the player must not have played. "Stammspieler"
    # and "U23" are neutral markers: per SPO § 68 (2) b) a Stammspieler of a
    # higher-class team merely counts against a cap of two — that cap is
    # checked by the stammspieler_limit rule — and § 68 (2) c) makes U23 an
    # *exemption* from the cap, not a problem. Reporting those as ineligible
    # produced one warning per such player and drowned the real findings.
    # See docs/spielordnung-regeln.md.
    blocking_badges = {
        "nicht spielberechtigt",
        "gesperrt",
        "keine spielberechtigung",
        "spielrecht fehlt",
    }

    def _blocking_badge(player: Player) -> str:
        for badge in sorted(str(b).lower() for b in player.badges):
            for marker in blocking_badges:
                if marker in badge:
                    return badge
        return ""

    for squad in (report.home_squad, report.away_squad):
        for container in (squad.starting_eleven, squad.bench):
            for player in container:
                badge = _blocking_badge(player)
                if badge:
                    violations.append(
                        Violation(
                            rule="player_eligibility",
                            severity=Severity.CRITICAL,
                            message=(
                                f"{squad.team_name}: {player.name} ({player.pass_number}) "
                                f"war nicht spielberechtigt — Kennzeichnung '{badge}'."
                            ),
                            details={
                                "team": squad.team_name,
                                "player": player.name,
                                "pass_nr": player.pass_number,
                                "badge": badge,
                            },
                        )
                    )
        # Altersklassen stehen jetzt in config/regeln/10_altersklassen.py.

    # Surface raw DFBnet warnings that mention a player name.
    if report.raw_warnings:
        for warning in report.raw_warnings:
            warning_lower = warning.lower()
            for squad in (report.home_squad, report.away_squad):
                for container in (squad.starting_eleven, squad.bench, squad.not_in_squad):
                    for player in container:
                        if player.name and player.name.lower() in warning_lower:
                            violations.append(
                                Violation(
                                    rule="dfbnet_warning",
                                    severity=Severity.WARNING,
                                    message=f"{squad.team_name}: {warning}",
                                    details={
                                        "team": squad.team_name,
                                        "player": player.name,
                                        "warning": warning,
                                    },
                                )
                            )

    return violations


# Die Altersklassenpruefungen stehen in config/regeln/10_altersklassen.py.


def _parse_minute(value: str) -> int | None:
    """Extract a numeric minute from strings like '42 or 42'."""
    if not value:
        return None
    text = str(value).replace("'", "").strip()
    match = re.search(r"\d+", text)
    return int(match.group(0)) if match else None


def _season_start_from_match_date(match_date: str) -> str | None:
    """Return the season start as an ISO date (YYYY-07-01).

    The German football season starts on 1 July; matches before July belong to
    the previous season. ISO on purpose: the value is compared against
    karten.datum_iso, and comparing German DD.MM.YYYY strings made
    '20.10.2024' >= '01.07.2025' true.
    """
    dt = _parse_date(match_date)
    if not dt:
        return None
    season_year = dt.year if dt.month >= 7 else dt.year - 1
    return datetime(season_year, 7, 1).strftime("%Y-%m-%d")
