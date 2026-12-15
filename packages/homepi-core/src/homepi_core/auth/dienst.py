"""Die Entscheidungen der Anmeldung.

Rein: keine Datenbank, kein await. Passwort-Hashing steht in ``passwoerter``,
Datenbankzugriff in ``speicher``.

Sicherheitsrelevante Regeln gehören hierher und nirgends sonst - so lassen sie
sich vollständig durchtesten, ohne dass ein Test eine Datenbank braucht.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from homepi_core import ServiceError

#: Das Artefakt, ueber das Konten verwaltet werden.
#:
#: Wer dafuer VERWALTER ist, kann Benutzer anlegen, sperren, loeschen und
#: Rechte vergeben - das, was man sonst "Administrator" nennt. Der Unterschied
#: zu einem globalen Administrator bleibt bestehen und ist der Punkt: die Macht
#: haengt an einem Artefakt wie jede andere auch. Wer die Verwaltung darf, darf
#: damit **nicht** die Geraete im Haus - er kann sich das Recht allerdings
#: selbst geben. Genau das steht dann auch im Log.
VERWALTUNG = "verwaltung"


class Rolle(StrEnum):
    """Rechte je Artefakt. Absichtlich nur drei - jede weitere Stufe macht die
    Frage 'darf der das?' schwerer zu beantworten, nicht leichter."""

    LESER = "leser"
    NUTZER = "nutzer"
    VERWALTER = "verwalter"

    @property
    def rang(self) -> int:
        return {"leser": 1, "nutzer": 2, "verwalter": 3}[self.value]

    @property
    def wort(self) -> str:
        """Was ein Mensch liest: was man mit dem Recht tun kann."""
        return {"leser": "Ansehen", "nutzer": "Benutzen", "verwalter": "Verwalten"}[self.value]

    def deckt(self, benoetigt: Rolle) -> bool:
        """Verwalter darf alles, was ein Nutzer darf; Nutzer alles, was ein
        Leser darf."""
        return self.rang >= benoetigt.rang


def fehlendes_recht(benoetigt: Rolle) -> str:
    """Der Satz, wenn ein Recht fehlt - fuer Menschen, nicht fuer Entwickler.

    Vorher stand dort "Für 'haushaltsbuch' fehlt die Rolle 'verwalter'": eine
    Kennung, ein Datenbankwort und keine Antwort auf die eine Frage, die man
    dann hat - wer kann das aendern?
    """
    return (
        f"Dafür brauchst du hier das Recht „{benoetigt.wort}“. "
        "Geben kann es dir, wer die Verwaltung bedient."
    )


# --- Fehler ----------------------------------------------------------------


#: Wie viele Fehlversuche je Benutzername, bevor gewartet werden muss.
#:
#: Fuenf und nicht drei: Wer sein Passwort sucht, vertippt sich auch mal
#: dreimal hintereinander. Ein Skript, das raten will, kommt mit fuenf
#: Versuchen je Viertelstunde auf 480 am Tag - gegen ein Passwort aus vier
#: Woertern ist das nichts.
FEHLVERSUCHE_ERLAUBT = 5
FEHLVERSUCH_FENSTER = timedelta(minutes=15)


def wartezeit(fehlversuche: Sequence[datetime], jetzt: datetime) -> timedelta:
    """Wie lange ein Name noch warten muss - null heisst: er darf.

    Frei wird er, sobald der aelteste der letzten erlaubten Fehlversuche aus
    dem Fenster faellt. Nicht pauschal eine Viertelstunde ab dem letzten
    Versuch: Wer seit zehn Minuten nichts mehr probiert hat, wartet nur noch
    die restlichen fuenf.

    Die Sperre haengt am NAMEN und nicht an der Adresse. Ein Skript, das von
    vielen Adressen aus raet, kaeme sonst ungebremst durch - die Bremse je
    Adresse sitzt eine Ebene davor im Reverse Proxy. Der Preis: Wer einen
    Namen kennt, kann ihn eine Viertelstunde lang aussperren. Das ist
    aergerlich und kein Einbruch.
    """
    im_fenster = sorted(z for z in fehlversuche if jetzt - z < FEHLVERSUCH_FENSTER)
    if len(im_fenster) < FEHLVERSUCHE_ERLAUBT:
        return timedelta(0)
    massgeblich = im_fenster[-FEHLVERSUCHE_ERLAUBT]
    return massgeblich + FEHLVERSUCH_FENSTER - jetzt


class ZuVieleVersuche(ServiceError):
    status = 429
    title = "Zu viele Anmeldeversuche"


class AnmeldungFehlgeschlagen(ServiceError):
    status = 401
    title = "Anmeldung fehlgeschlagen"


class PasswortFalsch(ServiceError):
    """Angemeldet, aber die Bestaetigung stimmt nicht - siehe bestaetigung.py."""

    status = 403
    title = "Passwort stimmt nicht"


class NichtAngemeldet(ServiceError):
    status = 401
    title = "Nicht angemeldet"


class ZugriffVerweigert(ServiceError):
    status = 403
    title = "Zugriff verweigert"


class PasswortUngeeignet(ServiceError):
    status = 422
    title = "Passwort ungeeignet"


class BenutzerVergeben(ServiceError):
    status = 409
    title = "Benutzername bereits vergeben"


class EinrichtungNichtNoetig(ServiceError):
    """Es gibt bereits einen Verwalter - die Einrichtung ist vorbei.

    409 und nicht 404: die Frage 'ist hier schon jemand?' beantwortet
    ``GET /auth/einrichtung`` ohnehin oeffentlich, verheimlicht wird also
    nichts. Ein klarer Status ist hier mehr wert als ein verschleierter.
    """

    status = 409
    title = "Einrichtung ist bereits abgeschlossen"


class EinrichtungTokenFalsch(ServiceError):
    status = 401
    title = "Einrichtungstoken stimmt nicht"


class PasswortWechselNoetig(ServiceError):
    """Dieses Konto muss erst ein eigenes Passwort setzen.

    403 und nicht 401: die Anmeldung hat geklappt, es fehlt nur ein Schritt.
    Ein 401 wuerde die Oberflaeche zurueck auf die Anmeldeseite schicken - in
    eine Schleife, denn das Anmelden funktioniert ja.
    """

    status = 403
    title = "Passwortwechsel nötig"


class LetzterVerwalter(ServiceError):
    """Der letzte Verwalter darf sich nicht selbst aussperren.

    Ohne diese Regel waere der Dienst nach einem Fehlgriff nur noch ueber die
    Kommandozeile zu retten - und auf einem Pi, an dem gerade niemand sitzt,
    heisst das: gar nicht.
    """

    status = 409
    title = "Letzter Verwalter"


# --- Sitzungen -------------------------------------------------------------

#: 32 Byte aus secrets: 256 Bit Entropie. Kurzer als 16 Byte waere ratbar,
#: laenger bringt nichts.
TOKEN_BYTES = 32

SITZUNGSDAUER = timedelta(days=14)

#: Ab wann eine Sitzung beim Zugriff verlaengert wird. Ohne diese Schwelle
#: schriebe jede einzelne Anfrage in die Datenbank.
VERLAENGERN_AB = timedelta(days=1)


def neues_token() -> str:
    """Das Token, das der Benutzer als Cookie bekommt. Nur dieser eine Wert
    ist geheim - in der Datenbank liegt ausschliesslich sein Hash."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def laeuft_ab_am(jetzt: datetime | None = None) -> datetime:
    return (jetzt or datetime.now(UTC)) + SITZUNGSDAUER


@dataclass(frozen=True, slots=True)
class Sitzungspruefung:
    gueltig: bool
    verlaengern: bool = False
    grund: str = ""


def pruefe_sitzung(laeuft_ab: datetime, jetzt: datetime | None = None) -> Sitzungspruefung:
    """Gueltig? Und lohnt sich eine Verlaengerung?

    Die Verlaengerung passiert nicht bei jedem Zugriff, sondern erst, wenn
    weniger als VERLAENGERN_AB uebrig ist - sonst schreibt jede Anfrage.
    """
    jetzt = jetzt or datetime.now(UTC)
    if laeuft_ab.tzinfo is None:
        # Aus der Datenbank kann ein naiver Zeitstempel kommen; ohne Zone
        # waere der Vergleich unten schlicht falsch.
        laeuft_ab = laeuft_ab.replace(tzinfo=UTC)

    if laeuft_ab <= jetzt:
        return Sitzungspruefung(False, grund="Sitzung abgelaufen")

    return Sitzungspruefung(True, verlaengern=(laeuft_ab - jetzt) < VERLAENGERN_AB)


# --- Passwortregeln --------------------------------------------------------

MIN_LAENGE = 12
MAX_LAENGE = 200

#: Die Klassiker. Keine vollstaendige Liste - sie faengt nur ab, was sonst
#: als erstes probiert wird.
VERBOTEN = frozenset(
    {
        "passwort1234",
        "password1234",
        "123456789012",
        "qwertzuiopas",
        "administrator",
    }
)


def pruefe_passwort(passwort: str, benutzername: str = "") -> None:
    """Wirft, wenn das Passwort untauglich ist.

    Laenge statt Zeichenklassen: eine erzwungene Sonderzeichenregel erzeugt
    'Passwort1!' und macht das Passwort nicht besser. Zwoelf Zeichen sind die
    untere Grenze, ab der eine Passphrase sinnvoll wird.
    """
    if len(passwort) < MIN_LAENGE:
        raise PasswortUngeeignet(f"Mindestens {MIN_LAENGE} Zeichen nötig")
    if len(passwort) > MAX_LAENGE:
        # Nicht aus Strenge, sondern weil Argon2 sonst beliebig lange rechnet.
        raise PasswortUngeeignet(f"Höchstens {MAX_LAENGE} Zeichen erlaubt")
    if passwort.lower() in VERBOTEN:
        raise PasswortUngeeignet("Dieses Passwort ist zu verbreitet")
    if benutzername and benutzername.lower() in passwort.lower():
        raise PasswortUngeeignet("Das Passwort darf den Benutzernamen nicht enthalten")


BENUTZERNAME_MUSTER = re.compile(r"^[a-z0-9]([a-z0-9._-]{1,30})[a-z0-9]$")


def pruefe_benutzername(name: str) -> str:
    """Normalisiert und prueft. Gibt den zu speichernden Namen zurueck."""
    normalisiert = name.strip().lower()
    if not BENUTZERNAME_MUSTER.match(normalisiert):
        raise PasswortUngeeignet(
            "Benutzername: 3 bis 32 Zeichen, Kleinbuchstaben, Ziffern, Punkt, "
            "Bindestrich, Unterstrich; nicht am Rand"
        )
    return normalisiert


# --- Rechte ----------------------------------------------------------------


def darf(rechte: Mapping[str, Rolle], artefakt: str, benoetigt: Rolle) -> bool:
    """Hat der Benutzer für dieses Artefakt mindestens diese Rolle?

    Rechte sind ausdrücklich **je Artefakt**. Es gibt bewusst keinen globalen
    Administrator: wer StaffelPilot verwaltet, hat damit keinerlei Zugriff auf
    die Geräte im Haus.
    """
    vorhanden = rechte.get(artefakt)
    return vorhanden is not None and vorhanden.deckt(benoetigt)


def darf_verwalten(rechte: Mapping[str, Rolle]) -> bool:
    """Darf dieser Benutzer Konten verwalten?

    Das ist die einzige Stelle, an der 'Administrator' definiert wird - und sie
    ist absichtlich nichts Besonderes: VERWALTER fuer das Artefakt
    ``verwaltung``, geprueft mit derselben Funktion wie jedes andere Recht.
    """
    return darf(rechte, VERWALTUNG, Rolle.VERWALTER)


def pruefe_letzter_verwalter(
    anzahl_verwalter: int, betrifft_verwalter: bool, was: str = "Diese Änderung"
) -> None:
    """Wirft, wenn dem Dienst dabei der letzte Verwalter abhanden kaeme.

    ``anzahl_verwalter`` ist die Zahl **vor** der Aenderung. Der Aufrufer sagt
    mit ``betrifft_verwalter``, ob das Ziel ueberhaupt einer ist - sonst ist
    die Frage gegenstandslos.
    """
    if betrifft_verwalter and anzahl_verwalter <= 1:
        raise LetzterVerwalter(
            f"{was} würde den letzten Verwalter entfernen. Lege zuerst einen "
            "zweiten an - sonst kann diese Installation niemand mehr verwalten."
        )


# --- Startpasswoerter ------------------------------------------------------

#: Ohne 0/O und 1/l/I: das Startpasswort wird vorgelesen oder abgetippt, und
#: genau dort entstehen die Verwechslungen.
STARTALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"

#: Vier Gruppen zu vier Zeichen: 16 Zeichen plus Bindestriche, damit es die
#: Mindestlaenge sicher erreicht und sich trotzdem diktieren laesst.
STARTGRUPPEN = 4
STARTGRUPPENLAENGE = 4


def neues_startpasswort() -> str:
    """Ein Passwort, das jemand anders setzt und der Benutzer gleich ersetzt.

    Bewusst zufaellig und nicht "start1234" fuer alle: ein festes Standard-
    passwort ist nach dem ersten Aushang kein Passwort mehr. Bis zum ersten
    Wechsel ist dieses hier die einzige Huerde vor dem Konto - es soll also
    auch dann taugen, wenn der Wechsel zwei Wochen dauert.

    Rund 78 Bit Entropie bei 16 Zeichen aus 31 - genug, und es laesst sich
    am Telefon durchgeben.
    """
    gruppen = (
        "".join(secrets.choice(STARTALPHABET) for _ in range(STARTGRUPPENLAENGE))
        for _ in range(STARTGRUPPEN)
    )
    return "-".join(gruppen)


def startpasswort_form(eingabe: str) -> str | None:
    """Die Eingabe in der Form eines Startpassworts - oder None.

    Ein Startpasswort wird abgetippt, vom Zettel oder am Telefon buchstabiert.
    Leerzeichen statt Bindestriche, Grossbuchstaben, ein Gedankenstrich aus
    der Autokorrektur: dasselbe Passwort, nur anders geschrieben. Gilt NUR
    fuer Konten, die noch ein Startpasswort haben - ein eigenes Passwort
    bleibt genau so, wie es gewaehlt wurde.
    """
    zeichen = "".join(z for z in eingabe.lower() if z not in " -\u2013\u2014\t")
    laenge = STARTGRUPPEN * STARTGRUPPENLAENGE
    if len(zeichen) != laenge or any(z not in STARTALPHABET for z in zeichen):
        return None
    return "-".join(
        zeichen[i : i + STARTGRUPPENLAENGE] for i in range(0, laenge, STARTGRUPPENLAENGE)
    )


# --- Einrichtung -----------------------------------------------------------

#: Wie das Sitzungstoken: 256 Bit aus secrets, in der Datenbank nur der Hash.
EINRICHTUNG_TOKEN_BYTES = 32


def neues_einrichtungstoken() -> str:
    """Das Token, mit dem sich der erste Verwalter anlegen laesst.

    Warum ueberhaupt eines: 'es gibt noch keinen Verwalter' allein genuegt
    nicht. Wer als Erster an die frisch ausgerollte Adresse kommt, wuerde sonst
    die Installation uebernehmen. Das Token steht im Log des Dienstes - lesen
    kann es also nur, wer ohnehin Zugriff auf die Maschine hat. Damit gilt
    dieselbe Bedingung wie vorher fuer die Kommandozeile, nur bequemer.
    """
    return secrets.token_urlsafe(EINRICHTUNG_TOKEN_BYTES)
