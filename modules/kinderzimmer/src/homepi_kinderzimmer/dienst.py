"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await. Alles, was I/O macht, gehoert in
speicher.py.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import random
import secrets
import uuid
import wave
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from homepi_core import ServiceError

from .schemas import (
    FORMAT,
    AufnahmeAusgabe,
    Einstellungen,
    EreignisEingang,
    FigurAusgabe,
    Knopf,
    Manifest,
    ManifestDatei,
    ManifestEinstellungen,
    ManifestFigur,
    ManifestKnopf,
    ManifestSymbol,
    SymbolAusgabe,
)
from .spiele import spiel as finde_spiel
from .uid import UidUngueltig, normalisiere_uid

__all__ = ["UidUngueltig", "normalisiere_uid"]

#: Das Format, das die Firmware ohne Decoder abspielt. Der Browser rechnet
#: jede Aufnahme vor dem Hochladen darauf um.
ABTASTRATE = 22050
HOECHSTDAUER_S = 30

#: Lieder kommen wie die selbst vorgelesenen Geschichten als WAV mit 24 000 Hz
#: herein, und der Pi macht ein MP3 daraus. Als WAV fuellten drei Minuten
#: schon 8 MB Flash, als MP3 sind es 1,4.
LIEDRATE = 24000
HOECHSTDAUER_LIED_MIN = 10


class Unbekannt(ServiceError):
    status = 404
    title = "Nicht gefunden"


class AufnahmeUnbekannt(ServiceError):
    status = 422
    title = "Aufnahme unbekannt"


class NameVergeben(ServiceError):
    status = 409
    title = "Bereits vergeben"


class AufnahmeUngueltig(ServiceError):
    status = 422
    title = "Aufnahme passt nicht"


class AufnahmeInGebrauch(ServiceError):
    status = 409
    title = "Aufnahme wird noch benutzt"


class SymbolUnbekannt(ServiceError):
    status = 422
    title = "Symbol unbekannt"


class SymbolInGebrauch(ServiceError):
    status = 409
    title = "Symbol liegt noch auf einem Knopf"


class MischenNichtMoeglich(ServiceError):
    status = 422
    title = "Nichts zu mischen"


class SpielNichtVerfuegbar(ServiceError):
    status = 422
    title = "Spiel nicht verfügbar"


class AbendNichtMoeglich(ServiceError):
    status = 422
    title = "Nicht als Abendgeschichte möglich"


class GeraetNichtAngemeldet(ServiceError):
    status = 401
    title = "Gerät nicht angemeldet"


# --- Aufnahmen -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WavInfo:
    dauer_ms: int
    bytes: int
    sha256: str


def pruefe_wav(daten: bytes) -> WavInfo:
    """Nimmt nur, was der ESP ohne Umrechnung abspielen kann."""
    try:
        with wave.open(io.BytesIO(daten), "rb") as datei:
            kanaele = datei.getnchannels()
            breite = datei.getsampwidth()
            rate = datei.getframerate()
            frames = datei.getnframes()
    except (wave.Error, EOFError) as fehler:
        raise AufnahmeUngueltig("Das ist keine WAV-Datei.") from fehler

    if rate != ABTASTRATE:
        raise AufnahmeUngueltig(f"Die Aufnahme hat {rate} Hz, erwartet sind {ABTASTRATE} Hz.")
    if kanaele != 1:
        raise AufnahmeUngueltig("Die Aufnahme muss mono sein, sie hat mehrere Kanäle.")
    if breite != 2:
        raise AufnahmeUngueltig(f"Die Aufnahme hat {breite * 8} Bit, erwartet sind 16 Bit.")
    if frames == 0:
        raise AufnahmeUngueltig("Die Aufnahme ist leer.")
    dauer_ms = round(frames * 1000 / rate)
    if dauer_ms > HOECHSTDAUER_S * 1000:
        raise AufnahmeUngueltig(
            f"Die Aufnahme ist {dauer_ms // 1000} Sekunden lang, höchstens "
            f"{HOECHSTDAUER_S} Sekunden passen."
        )
    return WavInfo(dauer_ms=dauer_ms, bytes=len(daten), sha256=hashlib.sha256(daten).hexdigest())


def dateityp(art: str) -> str:
    """Wie die Aufnahme auf dem Geraet liegt: Lieder als MP3, der Rest als WAV."""
    return "mp3" if art == "lied" else "wav"


def vermesse_lied(mp3: bytes, *, pcm_bytes: int) -> WavInfo:
    """Die Laenge kommt aus dem PCM vor dem Umrechnen, Groesse und Pruefsumme
    aus dem MP3, das auf dem Geraet landet."""
    dauer_ms = round(pcm_bytes / 2 * 1000 / LIEDRATE)
    if dauer_ms > HOECHSTDAUER_LIED_MIN * 60_000:
        raise AufnahmeUngueltig(
            f"Das Lied ist {dauer_ms // 60_000} Minuten lang, höchstens "
            f"{HOECHSTDAUER_LIED_MIN} Minuten passen."
        )
    return WavInfo(dauer_ms=dauer_ms, bytes=len(mp3), sha256=hashlib.sha256(mp3).hexdigest())


def pruefe_artwechsel(alt: str, neu: str) -> None:
    """Stimme und Klang tauschen geht. Ein Lied liegt aber als MP3 vor - die
    Art umzuschreiben machte daraus noch kein WAV, und umgekehrt."""
    if (alt == "lied") != (neu == "lied"):
        raise AufnahmeUngueltig(
            "Ein Lied bleibt ein Lied: Es liegt anders vor als Stimmen und Klänge. "
            "Bitte neu hochladen."
        )


def verwendungen(
    aufnahme_id: uuid.UUID,
    figuren: Sequence[FigurAusgabe],
    knoepfe: Sequence[Knopf],
    symbole: Sequence[SymbolAusgabe] = (),
    *,
    lob: uuid.UUID | None = None,
) -> list[str]:
    wo = [f"Figur „{f.name}“" for f in figuren if aufnahme_id in (f.stimme, f.klang)]
    wo += [f"Symbol „{s.name}“" for s in symbole if s.klang == aufnahme_id]
    wo += [f"Knopf {k.nummer}" for k in knoepfe if k.klang == aufnahme_id]
    wo += [f"Knopf {k.nummer} bei „Vertraute Stimmen“" for k in knoepfe if k.stimme == aufnahme_id]
    if lob is not None and lob == aufnahme_id:
        wo.append("dem Lob bei „Hör und finde“")
    return wo


def pruefe_loeschbar(
    aufnahme_id: uuid.UUID,
    figuren: Sequence[FigurAusgabe],
    knoepfe: Sequence[Knopf],
    symbole: Sequence[SymbolAusgabe] = (),
    *,
    lob: uuid.UUID | None = None,
) -> None:
    """Weg waere sie nur hier. Auf dem Geraet fehlte ploetzlich ein Klang,
    und niemand wuesste, warum Omas Figur stumm ist."""
    wo = verwendungen(aufnahme_id, figuren, knoepfe, symbole, lob=lob)
    if wo:
        raise AufnahmeInGebrauch(
            f"Die Aufnahme gehört noch zu {', '.join(wo)}. Erst dort eine andere wählen."
        )


def pruefe_aufnahmen_vorhanden(
    gewaehlt: Iterable[uuid.UUID | None], vorhanden: set[uuid.UUID]
) -> None:
    if any(a is not None and a not in vorhanden for a in gewaehlt):
        raise AufnahmeUnbekannt("Eine gewählte Aufnahme gibt es nicht mehr. Bitte neu wählen.")


# --- Symbole -------------------------------------------------------------------


def pruefe_symbole_vorhanden(
    gewaehlt: Iterable[uuid.UUID | None], vorhanden: set[uuid.UUID]
) -> None:
    if any(s is not None and s not in vorhanden for s in gewaehlt):
        raise SymbolUnbekannt("Ein gewähltes Symbol gibt es nicht mehr. Bitte neu wählen.")


def pruefe_symbol_loeschbar(symbol: SymbolAusgabe, knoepfe: Sequence[Knopf]) -> None:
    auf = [k.nummer for k in knoepfe if k.symbol == symbol.id]
    if auf:
        raise SymbolInGebrauch(
            f"„{symbol.name}“ klebt noch auf Knopf {auf[0]}. "
            "Erst in den Einstellungen vom Knopf nehmen."
        )


def mische_symbole(knoepfe: Sequence[Knopf], zufall: random.Random) -> list[Knopf]:
    """Verteilt die Symbole neu auf die Knoepfe.

    Jedes Symbol landet auf einem anderen Knopf als vorher: Bliebe die Kuh
    auf Knopf 3, lernte das Kind "Knopf 3 muht" statt "die Kuh muht". Die
    Symbole wandern auf alle eingerichteten Knoepfe, auch auf bisher leere.
    Farbe und eigener Klang bleiben am Knopf - die Kappe ist fest pink oder
    blau, nur das Plaettchen wird umgesteckt.
    """
    belegt = {k.nummer: k.symbol for k in knoepfe if k.symbol is not None}
    if not belegt:
        raise MischenNichtMoeglich("Noch kein Knopf hat ein Symbol. Erst eines zuordnen.")
    nummern = [k.nummer for k in knoepfe]
    if len(nummern) < 2:
        raise MischenNichtMoeglich("Zum Mischen braucht es mindestens zwei Knöpfe.")

    symbole = list(belegt.values())
    alt = {s: nr for nr, s in belegt.items()}
    # Zufaellig ziehen, bis jedes Symbol woanders liegt. Bei n Symbolen auf
    # mindestens n Knoepfen klappt das im Schnitt nach weniger als drei
    # Versuchen; die Grenze ist nur ein Fallschirm.
    for _ in range(1000):
        ziele = zufall.sample(nummern, len(symbole))
        if all(ziel != alt[s] for s, ziel in zip(symbole, ziele, strict=True)):
            break
    neu = dict(zip(ziele, symbole, strict=True))
    return [k.model_copy(update={"symbol": neu.get(k.nummer)}) for k in knoepfe]


# --- Einstellungen -------------------------------------------------------------


#: Rituale sind kein Spiel am Pult, sondern laufen in jedem mit.
RITUALE = "rituale"


def pruefe_spielauswahl(einstellungen: Einstellungen) -> None:
    for kennung in einstellungen.spiele_aktiv:
        eintrag = finde_spiel(kennung)
        if eintrag is None:
            raise SpielNichtVerfuegbar(f"Ein Spiel „{kennung}“ gibt es nicht.")
        if not eintrag.bereit:
            raise SpielNichtVerfuegbar(
                f"„{eintrag.titel}“ ist geplant, das Gerät kann es noch nicht."
            )
    if einstellungen.startspiel not in einstellungen.spiele_aktiv:
        raise SpielNichtVerfuegbar("Das Startspiel muss eingeschaltet sein.")
    if einstellungen.startspiel == RITUALE:
        # Am Pult stehen Rituale nicht zur Wahl, die Box startet nie darin.
        raise SpielNichtVerfuegbar(
            "„Rituale“ läuft in jedem Spiel mit und ist kein Startspiel. "
            "Schaltet ein Spiel dazu ein."
        )


# --- Manifest ------------------------------------------------------------------


def _text(kennung: uuid.UUID | None) -> str | None:
    return None if kennung is None else str(kennung)


def baue_manifest(
    einstellungen: Einstellungen,
    figuren: Sequence[FigurAusgabe],
    aufnahmen: Sequence[AufnahmeAusgabe],
    symbole: Sequence[SymbolAusgabe] = (),
    *,
    abend: AbendDatei | None = None,
) -> Manifest:
    """Was das Geraet wissen muss - und eine Pruefsumme darueber.

    Der Stand ist eine Pruefsumme und kein Zaehler: Speichern ohne Aenderung
    laesst ihn stehen, und kein Schreibweg kann vergessen, ihn zu erhoehen.
    """
    # Das Symbol auf dem Knopf bestimmt den Klang. Die Firmware bekommt ihn
    # fertig aufgeloest und muss von Symbolen nichts wissen.
    nach_id = {s.id: s for s in symbole}

    def knopf(k: Knopf) -> ManifestKnopf:
        auf = nach_id.get(k.symbol) if k.symbol is not None else None
        klang = auf.klang if auf is not None else k.klang
        return ManifestKnopf(
            nummer=k.nummer,
            farbe=k.farbe,
            klang=_text(klang),
            stimme=_text(k.stimme),
            symbol=auf.name if auf is not None else None,
            plaettchen=_text(auf.id) if auf is not None else None,
            eigener_klang=_text(k.klang),
        )

    knoepfe = [knopf(k) for k in sorted(einstellungen.knoepfe, key=lambda k: k.nummer)]
    figurliste = [
        ManifestFigur(
            uid=f.uid,
            name=f.name,
            art=f.art,
            farbe=f.farbe,
            form=f.form,
            menge=f.menge,
            stimme=_text(f.stimme),
            klang=_text(f.klang),
        )
        for f in sorted(figuren, key=lambda f: f.uid)
    ]
    # Alle Aufnahmen, nicht nur die benutzten: am Elternpult laesst sich jede
    # auf einen Knopf legen, auch ohne Pi in Reichweite.
    dateien = [
        ManifestDatei(
            id=str(a.id),
            sha256=a.sha256,
            bytes=a.bytes,
            dauer_ms=a.dauer_ms,
            titel=a.titel,
            art=a.art,
            typ=dateityp(a.art),
        )
        for a in sorted(aufnahmen, key=lambda a: str(a.id))
    ]
    # Die Abendgeschichte ist eine Datei wie jede andere: Das Geraet holt sie
    # beim Abgleich und spielt sie, auch wenn danach das WLAN weg ist.
    if abend is not None:
        dateien.append(
            ManifestDatei(
                id=abend.id,
                sha256=abend.sha256,
                bytes=abend.bytes,
                dauer_ms=abend.dauer_ms,
                titel=abend.titel,
                art="geschichte",
                typ="mp3",
            )
        )
    teil = ManifestEinstellungen(
        lautstaerke_max=einstellungen.lautstaerke_max,
        helligkeit_max=einstellungen.helligkeit_max,
        ruhe_nach_min=einstellungen.ruhe_nach_min,
        startspiel=einstellungen.startspiel,
        spiele_aktiv=list(einstellungen.spiele_aktiv),
        knoepfe=knoepfe,
        lob=_text(einstellungen.lob),
    )
    plaettchen = [
        ManifestSymbol(id=str(s.id), name=s.name, klang=_text(s.klang))
        for s in sorted(symbole, key=lambda s: (s.name.casefold(), str(s.id)))
    ]
    inhalt = {
        "format": FORMAT,
        "einstellungen": teil.model_dump(),
        "figuren": [f.model_dump() for f in figurliste],
        "dateien": [d.model_dump() for d in dateien],
        "symbole": [p.model_dump() for p in plaettchen],
        "abend": None if abend is None else abend.id,
    }
    roh = json.dumps(inhalt, sort_keys=True, ensure_ascii=False).encode()
    stand = hashlib.sha256(roh).hexdigest()[:16]
    return Manifest(
        format=FORMAT,
        stand=stand,
        einstellungen=teil,
        figuren=figurliste,
        dateien=dateien,
        symbole=plaettchen,
        abend=None if abend is None else abend.id,
    )


# --- Abendgeschichte -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AbendDatei:
    """Die ausgesuchte Geschichte, so wie sie aufs Geraet geht."""

    id: str
    sha256: str
    bytes: int
    dauer_ms: int
    titel: str


def pruefe_abendwahl(*, hat_ton: bool, lesung_passt: bool | None) -> None:
    """Abends zaehlt nur, was sich anhoeren laesst.

    ``lesung_passt``: None, wenn die KI-Stimme lesen soll; sonst, ob die
    gewaehlte Lesung zu dieser Geschichte gehoert.
    """
    if lesung_passt is False:
        raise AbendNichtMoeglich("Diese Aufnahme gehört zu einer anderen Geschichte.")
    if lesung_passt is None and not hat_ton:
        raise AbendNichtMoeglich(
            "Diese Geschichte ist noch nicht vertont. Lest sie selbst ein oder gebt sie "
            "zum Vorlesen frei."
        )


def stand_unveraendert(kopf: str | None, stand: str) -> bool:
    """``If-None-Match`` vom Geraet: Hat es diesen Stand schon?

    Das Geraet fragt jede Minute nach. Meist ist nichts neu, und dann
    genuegt ein 304 statt des ganzen Manifests.
    """
    if not kopf:
        return False
    for teil in kopf.split(","):
        wert = teil.strip().removeprefix("W/").strip('"')
        if wert == stand:
            return True
    return False


# --- Belegung vom Elternpult ---------------------------------------------------

#: Spiele, die an den Knoepfen haengen, und welches Feld des Knopfs sie belegen.
KNOPFSPIELE: dict[str, str] = {"licht-und-klang": "klang", "stimmen": "stimme"}


@dataclass(frozen=True)
class Belegung:
    """Am Elternpult gewaehlt: bei diesem Spiel liegt das auf diesem Knopf."""

    spiel: str
    knopf: int
    aufnahme: uuid.UUID | None


def belege(
    einstellungen: Einstellungen,
    belegungen: Iterable[Belegung],
    *,
    vorhanden: set[uuid.UUID],
) -> Einstellungen:
    """Die Einstellungen nach den Belegungen vom Pult, in deren Reihenfolge.

    Das Geraet reicht sie unter Umstaenden Stunden spaeter nach. Was dann
    nicht mehr passt - ein Knopf weniger, eine geloeschte Aufnahme -, faellt
    still weg, statt die ganze Sendung abzulehnen. Ein Symbol auf dem Knopf
    haelt dessen Klang fest: das aendert nur, wer das Plaettchen umsteckt.
    """
    knoepfe = {k.nummer: k for k in einstellungen.knoepfe}
    for b in belegungen:
        feld = KNOPFSPIELE.get(b.spiel)
        knopf = knoepfe.get(b.knopf)
        if feld is None or knopf is None:
            continue
        if b.aufnahme is not None and b.aufnahme not in vorhanden:
            continue
        if feld == "klang" and knopf.symbol is not None:
            continue
        knoepfe[b.knopf] = knopf.model_copy(update={feld: b.aufnahme})
    return einstellungen.model_copy(
        update={"knoepfe": [knoepfe[k.nummer] for k in einstellungen.knoepfe]}
    )


@dataclass(frozen=True)
class Umstecken:
    """Am Elternpult: dieses Plaettchen steckt jetzt auf diesem Knopf."""

    knopf: int
    symbol: uuid.UUID | None


def stecke(
    einstellungen: Einstellungen,
    aenderungen: Iterable[Umstecken],
    *,
    vorhanden: set[uuid.UUID],
) -> Einstellungen:
    """Die Einstellungen nach dem Umstecken am Pult.

    Ein Plaettchen gibt es nur einmal: steckt es auf einem neuen Knopf, ist es
    vom alten weg. Was nicht mehr passt, faellt still weg wie bei `belege`.
    """
    knoepfe = {k.nummer: k for k in einstellungen.knoepfe}
    for a in aenderungen:
        if a.knopf not in knoepfe:
            continue
        if a.symbol is not None and a.symbol not in vorhanden:
            continue
        if a.symbol is not None:
            for nummer, k in knoepfe.items():
                if k.symbol == a.symbol and nummer != a.knopf:
                    knoepfe[nummer] = k.model_copy(update={"symbol": None})
        knoepfe[a.knopf] = knoepfe[a.knopf].model_copy(update={"symbol": a.symbol})
    return einstellungen.model_copy(
        update={"knoepfe": [knoepfe[k.nummer] for k in einstellungen.knoepfe]}
    )


# --- Ereignisse ----------------------------------------------------------------


def zeitpunkt(
    ereignis: EreignisEingang,
    *,
    start: int,
    jetzt_ms: int,
    empfangen: dt.datetime,
) -> dt.datetime | None:
    """Wann es geschah.

    Ohne Uhrzeit vom Geraet laesst es sich nur aus der Laufzeit des
    *laufenden* Starts zurueckrechnen. Ein frueherer Start hat eine eigene
    Laufzeit, die mit heute nichts zu tun hat.
    """
    if ereignis.zeit is not None:
        return ereignis.zeit
    ereignis_start = start if ereignis.start is None else ereignis.start
    if ereignis_start != start or ereignis.ms > jetzt_ms:
        return None
    return empfangen - dt.timedelta(milliseconds=jetzt_ms - ereignis.ms)


def beschreibe(
    art: str,
    *,
    knopf: int | None,
    uid: str | None,
    spiel: str | None,
    figurennamen: Mapping[str, str],
    aufnahme: str | None = None,
    aufnahmetitel: Mapping[str, str] | None = None,
    symbol: str | None = None,
    symbolnamen: Mapping[str, str] | None = None,
) -> str:
    """Ein Satz fuers Protokoll. Die Eltern lesen ihn, keine Entwickler."""

    def figur() -> str:
        if uid is not None and uid in figurennamen:
            return f"„{figurennamen[uid]}“"
        return f"Unbekannte Figur {uid}"

    match art:
        case "knopf":
            return f"Knopf {knopf} gedrückt"
        case "figur_auf":
            return f"{figur()} aufgelegt"
        case "figur_ab":
            return f"{figur()} weggenommen"
        case "spiel":
            eintrag = finde_spiel(spiel) if spiel else None
            return f"Spiel „{eintrag.titel if eintrag else spiel}“ gewählt"
        case "belegung":
            eintrag = finde_spiel(spiel) if spiel else None
            wo = f"Knopf {knopf} bei „{eintrag.titel if eintrag else spiel}“"
            if aufnahme is None:
                return f"{wo} geleert"
            titel = (aufnahmetitel or {}).get(aufnahme)
            return f"{wo} belegt: " + (f"„{titel}“" if titel else "eine gelöschte Aufnahme")
        case "plaettchen":
            if symbol is None:
                return f"Plättchen von Knopf {knopf} genommen"
            name = (symbolnamen or {}).get(symbol)
            if name is None:
                return f"Ein gelöschtes Plättchen auf Knopf {knopf}"
            return f"Plättchen „{name}“ auf Knopf {knopf} gesteckt"
        case "frage":
            name = (symbolnamen or {}).get(symbol) if symbol is not None else None
            return f"Gefragt: Wo ist „{name}“?" if name else f"Gefragt nach Knopf {knopf}"
        case "start":
            return "Gerät eingeschaltet"
        case "ruhe":
            return "Still geworden – niemand hat mehr gespielt"
        case _:
            return "Neuen Stand übernommen"


def unbekannte_figuren(
    gesehen: Iterable[tuple[str, dt.datetime | None]],
    bekannte: set[str],
    hoechstens: int = 10,
) -> list[tuple[str, dt.datetime | None]]:
    """Aufgelegte Tags, die noch keine Figur sind - der Weg zum Anlernen.

    Auflegen am Geraet, dann in der Liste anklicken: so muss niemand eine UID
    abtippen.
    """
    juengste: dict[str, dt.datetime | None] = {}
    for uid, wann in gesehen:
        if uid in bekannte:
            continue
        bisher = juengste.get(uid)
        if uid not in juengste or (wann is not None and (bisher is None or wann > bisher)):
            juengste[uid] = wann

    def schluessel(eintrag: tuple[str, dt.datetime | None]) -> tuple[int, float]:
        wann = eintrag[1]
        return (0, -wann.timestamp()) if wann is not None else (1, 0.0)

    return sorted(juengste.items(), key=schluessel)[:hoechstens]


# --- Geraete -------------------------------------------------------------------


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def neues_token() -> tuple[str, str]:
    """256 Zufallsbit. Gespeichert wird nur der Hash - wie beim Sitzungstoken.

    SHA-256 und nicht Argon2: ein Token aus Zufallsbits ist nicht ratbar, und
    das Geraet meldet sich bei jedem Ereignis an.
    """
    klartext = secrets.token_urlsafe(32)
    return klartext, token_hash(klartext)


def stand_aktuell(geraet: str | None, aktuell: str) -> bool | None:
    return None if geraet is None else geraet == aktuell


def token_aus_kopf(kopf: str | None) -> str | None:
    """``Authorization: Bearer <token>`` - alles andere ist keine Anmeldung."""
    if not kopf:
        return None
    teile = kopf.split()
    if len(teile) != 2 or teile[0].lower() != "bearer":
        return None
    return teile[1]


# --- Konflikte -----------------------------------------------------------------


def konfliktmeldung(datenbanktext: str, allgemein: str) -> str:
    """Sagt, welcher eindeutige Wert schon vergeben ist.

    Postgres nennt den verletzten Schluessel im Text, etwa
    ``kinderzimmer_figuren_uid_key``. Den Menschen interessiert nur, ob es der
    Name oder die UID war.
    """
    if "_uid_key" in datenbanktext:
        return "Diese UID gehört schon zu einer anderen Figur."
    if "_name_key" in datenbanktext or "_titel_key" in datenbanktext:
        return "Diesen Namen gibt es schon. Bitte einen anderen wählen."
    return allgemein
