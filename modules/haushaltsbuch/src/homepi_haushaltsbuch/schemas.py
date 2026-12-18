"""Der Vertrag nach aussen.

Pydantic-Fehler werden vom Gateway zu 422 mit Feldnamen - die Oberflaeche
zeigt sie unveraendert an. Deshalb steht jede Bedingung hier und nicht als
stille Annahme im Dienst.
"""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

#: Wozu ein Konto da ist. Nicht, wem es gehoert - das steht im Inhaber.
#:
#:   verteiler  Hier kommt Geld an und wird weiterverteilt (Gehaltskonto,
#:              Gemeinschaftskonto). Genau eines je Inhaber.
#:   verbrauch  Woraus der Alltag bezahlt wird.
#:   sparen     Was waechst und liegen bleibt.
#:   ruecklage  Woher die unregelmaessigen Abbuchungen kommen.
Kontoart = Literal["verteiler", "verbrauch", "sparen", "ruecklage"]

Postenart = Literal["einnahme", "ausgabe"]

#: Alles, was sich gleichmaessig auf Monate verteilen laesst. Woechentlich
#: fehlt mit Absicht: eine Ruecklage rechnet in Monaten, und ein
#: woechentlicher Posten ist in diesem Buch ein monatlicher mit anderem Betrag.
Intervall = Literal[1, 3, 6, 12]

NameFeld = Annotated[str, Field(min_length=1, max_length=80)]
#: Nicht negativ: ein Posten hat eine Richtung (Einnahme oder Ausgabe), der
#: Betrag traegt sie nicht noch einmal.
BetragFeld = Annotated[Decimal, Field(ge=0, le=Decimal("9999999.99"), decimal_places=2)]
MonatFeld = Annotated[int, Field(ge=1, le=12)]
#: Ein Gewicht - fuer die Aufteilung zwischen Personen wie fuer die
#: Gewichtung der Anlage. Dieselbe Spanne, damit beides sich gleich anfuehlt.
GewichtFeld = Annotated[int, Field(ge=1, le=1000)]
TagFeld = Annotated[int, Field(ge=1, le=31)]


def _getrimmt(wert: object) -> object:
    return wert.strip() if isinstance(wert, str) else wert


# --------------------------------------------------------------- Person


#: Der Puffer, der auf dem Konto liegen bleibt, bevor angelegt wird.
SockelFeld = Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=2)]


class PersonAnlegen(BaseModel):
    name: NameFeld
    reihenfolge: int = 0
    sockel: SockelFeld = Decimal("0.00")

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class PersonAendern(BaseModel):
    name: NameFeld | None = None
    reihenfolge: int | None = None
    sockel: SockelFeld | None = None

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class PersonAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    reihenfolge: int
    sockel: Decimal


# ---------------------------------------------------------------- Konto


class KontoAnlegen(BaseModel):
    name: NameFeld
    art: Kontoart = "verbrauch"
    #: Leer heisst gemeinschaftlich. Das ist kein Sonderfall, sondern der
    #: Grund, warum es dieses Artefakt gibt.
    inhaber_id: uuid.UUID | None = None
    notiz: str = Field(default="", max_length=200)
    reihenfolge: int = 0

    _trimmen = field_validator("name", "notiz", mode="before")(_getrimmt)


class KontoAendern(BaseModel):
    name: NameFeld | None = None
    art: Kontoart | None = None
    inhaber_id: uuid.UUID | None = None
    #: Ohne dieses Feld liesse sich ein Konto nicht von "gehoert Aaron" auf
    #: "gemeinschaftlich" zuruecksetzen: None heisst beim Aendern sonst
    #: "nicht angefasst".
    gemeinschaftlich: bool | None = None
    notiz: str | None = Field(default=None, max_length=200)
    reihenfolge: int | None = None

    _trimmen = field_validator("name", "notiz", mode="before")(_getrimmt)


class KontoAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    art: Kontoart
    inhaber_id: uuid.UUID | None
    notiz: str
    reihenfolge: int


# ------------------------------------------------------------ Kategorie


class KategorieAnlegen(BaseModel):
    name: NameFeld
    #: Was hierhin fliesst, ist kein Verbrauch, sondern Ruecklage oder
    #: Anlage - es geht in die Sparquote statt in die festen Kosten.
    zaehlt_als_sparen: bool = False
    reihenfolge: int = 0

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class KategorieAendern(BaseModel):
    name: NameFeld | None = None
    zaehlt_als_sparen: bool | None = None
    reihenfolge: int | None = None

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class KategorieAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    zaehlt_als_sparen: bool
    reihenfolge: int


# ---------------------------------------------------------------- Posten


class Anteil(BaseModel):
    """Ein Teil eines gemeinsamen Postens.

    Gewichte statt Prozent: 1:2 bleibt beim Aendern des Betrags richtig,
    33,3 % zu 66,7 % nicht. Und die Summe muss nirgends 100 ergeben.
    """

    model_config = ConfigDict(from_attributes=True)

    person_id: uuid.UUID
    gewicht: GewichtFeld


class PostenBasis(BaseModel):
    name: NameFeld
    art: Postenart
    #: Was die Bank abbucht - nicht, was monatlich zurueckgelegt wird. Das
    #: rechnet der Dienst aus, damit beides nicht auseinanderlaeuft.
    betrag: BetragFeld
    intervall_monate: Intervall = 1
    faelligkeitsmonat: MonatFeld = 1
    abbuchungstag: TagFeld | None = None
    konto_id: uuid.UUID
    kategorie_id: uuid.UUID | None = None
    #: Ein Puffer, kein fester Posten: Variabel ist das, was uebrig bleiben
    #: darf. Es zaehlt nicht zu den festen Kosten und drueckt damit nicht die
    #: moegliche Sparquote.
    variabel: bool = False
    aktiv: bool = True
    anteile: list[Anteil] = Field(default_factory=list)
    #: Gesetzt heisst: kein fester Betrag, sondern dieser Anteil an dem, was
    #: der Person uebrig bleibt. 10/50/30/10 sind vier Posten mit diesen vier
    #: Gewichten; die Summe muss nicht 100 ergeben.
    anlage_gewicht: GewichtFeld | None = None

    _trimmen = field_validator("name", mode="before")(_getrimmt)

    @model_validator(mode="after")
    def _faelligkeit_vereinheitlichen(self) -> PostenBasis:
        """Monat 8 bei Quartal meint dieselben vier Monate wie Monat 2.

        Ohne diese Normalisierung haetten zwei Posten mit gleichem Rhythmus
        verschiedene Zahlen in der Datenbank, und jeder Vergleich muesste sie
        erst wieder zusammenrechnen.
        """
        self.faelligkeitsmonat = ((self.faelligkeitsmonat - 1) % self.intervall_monate) + 1
        return self

    @field_validator("anteile")
    @classmethod
    def _jede_person_hoechstens_einmal(cls, anteile: list[Anteil]) -> list[Anteil]:
        kennungen = [a.person_id for a in anteile]
        if len(set(kennungen)) != len(kennungen):
            raise ValueError("Jede Person darf in einem Posten nur einmal stehen")
        return anteile


class PostenAnlegen(PostenBasis):
    pass


class PostenAendern(BaseModel):
    """Alles optional: was fehlt, bleibt stehen.

    ``anteile`` ist die Ausnahme - eine leere Liste loescht die Aufteilung,
    denn anders liesse sich ein geteilter Posten nie wieder zu einem ganzen
    machen.
    """

    name: NameFeld | None = None
    #: Auch die Richtung: wer beim Anlegen "Einnahme" statt "Ausgabe" erwischt
    #: hat, soll das aendern koennen und nicht loeschen muessen.
    art: Postenart | None = None
    betrag: BetragFeld | None = None
    intervall_monate: Intervall | None = None
    faelligkeitsmonat: MonatFeld | None = None
    abbuchungstag: TagFeld | None = None
    tag_loeschen: bool = False
    konto_id: uuid.UUID | None = None
    kategorie_id: uuid.UUID | None = None
    kategorie_loeschen: bool = False
    variabel: bool | None = None
    aktiv: bool | None = None
    anteile: list[Anteil] | None = None
    anlage_gewicht: GewichtFeld | None = None
    #: Zurueck zum festen Betrag. Ohne diesen Schalter waere die Entscheidung
    #: endgueltig - `anlage_gewicht: null` heisst "nicht angegeben".
    anlage_loeschen: bool = False

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class PostenAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    art: Postenart
    betrag: Decimal
    intervall_monate: int
    faelligkeitsmonat: int
    abbuchungstag: int | None
    konto_id: uuid.UUID
    kategorie_id: uuid.UUID | None
    variabel: bool
    aktiv: bool
    anteile: list[Anteil]
    anlage_gewicht: int | None


# ------------------------------------------------------------- Auswertung


class PostenZeile(BaseModel):
    """Ein Posten, wie ihn der Monatsplan zeigt - mit allem Gerechneten."""

    id: uuid.UUID
    name: str
    art: Postenart
    konto: str
    kategorie: str
    betrag: Decimal
    #: betrag / intervall_monate. Der Betrag, der jeden Monat zurueckgelegt
    #: werden muss, damit die Abbuchung gedeckt ist.
    monatsrate: Decimal
    intervall_monate: int
    faelligkeitsmonat: int
    abbuchungstag: int | None
    #: In welchen Monaten die Bank zugreift - ausgeschrieben, damit niemand
    #: alle drei Monate ab Februar im Kopf aufloesen muss.
    faellige_monate: list[int]
    faellig_im_monat: bool
    #: Was bis jetzt zurueckgelegt sein muesste. Null im Faelligkeitsmonat,
    #: denn dann ist das Geld gerade abgeflossen.
    ruecklagenstand: Decimal
    #: Person -> monatlicher Anteil. Leer, wenn der Posten nicht geteilt ist.
    anteile: dict[str, Decimal]


class Kategoriesumme(BaseModel):
    kategorie: str
    betrag: Decimal
    zaehlt_als_sparen: bool


class PersonBilanz(BaseModel):
    person_id: uuid.UUID
    name: str
    einnahmen: Decimal
    #: Ausgaben auf den eigenen Konten.
    eigene_ausgaben: Decimal
    #: Was in die gemeinsamen Konten fliesst - die Summe aller Anteile.
    einzahlung_gemeinschaft: Decimal
    #: Anteil an den gemeinsamen Einnahmen (Kindergeld und dergleichen).
    gutschrift_gemeinschaft: Decimal
    ausgaben_gesamt: Decimal
    #: Ausgaben ohne Spar-Kategorien und ohne variable Posten.
    feste_kosten: Decimal
    #: Was tatsaechlich in Spar-Kategorien geht.
    sparen: Decimal
    variabel: Decimal
    #: einnahmen - feste_kosten. Die Obergrenze dessen, was sparbar waere.
    moeglich: Decimal
    #: Was nach allem uebrig bleibt. Negativ heisst: die Rechnung geht nicht auf.
    rest: Decimal
    #: Davon aus dem Ueberschuss angelegt - die Summe der Anlageposten.
    anlage: Decimal = Decimal("0.00")
    #: Der Puffer, der dabei liegen bleibt. Steht hier, damit die Oberflaeche
    #: den Rest erklaeren kann, statt ihn nur zu zeigen.
    sockel: Decimal = Decimal("0.00")
    sparquote: Decimal
    moegliche_sparquote: Decimal
    nach_kategorie: list[Kategoriesumme]


class Gemeinschaftsbilanz(BaseModel):
    einnahmen: Decimal
    ausgaben: Decimal
    #: Was die Personen zusammen einzahlen muessen: Ausgaben minus eigene
    #: Einnahmen der gemeinsamen Konten.
    bedarf: Decimal
    #: Posten auf gemeinsamen Konten ohne Aufteilung. Die zahlt niemand -
    #: deshalb stehen sie namentlich da und nicht nur als Zahl.
    ohne_aufteilung: list[str]


class Umbuchung(BaseModel):
    """Eine Ueberweisung im Monat, damit jedes Konto seine Abbuchungen deckt."""

    person_id: uuid.UUID
    person: str
    #: Leer, wenn die Person kein eigenes Konto hat - dann kommt das Geld von
    #: irgendwoher, und genau das soll dastehen statt eines erfundenen Kontos.
    von_konto: str | None
    nach_konto: str
    betrag: Decimal


class Uebersicht(BaseModel):
    jahr: int
    monat: int
    personen: list[PersonBilanz]
    gemeinschaft: Gemeinschaftsbilanz
    #: Was die Bank in diesem Monat abbucht.
    faellig: list[PostenZeile]
    #: Alles, was seltener als monatlich kommt - mit dem Stand der Ruecklage.
    ruecklagen: list[PostenZeile]
    ruecklagen_summe: Decimal
    alle: list[PostenZeile]
    #: Wer von welchem Konto auf welches ueberweist. Gemeinsame Posten ohne
    #: Aufteilung fehlen hier; sie stehen unter gemeinschaft.ohne_aufteilung.
    umbuchungen: list[Umbuchung] = Field(default_factory=list)


class Zusammenfassung(BaseModel):
    """Die Zahlen fuer die Kachel."""

    konten: int
    posten: int
    einnahmen: Decimal
    ausgaben: Decimal
    rest: Decimal
    ruecklagen_summe: Decimal
    faellig_im_monat: int


# ---------------------------------------------------------------- Flussbild

Knotenart = Literal["einnahme", "fehlbetrag", "summe", "kategorie", "rest", "posten"]


class Knoten(BaseModel):
    id: str
    beschriftung: str
    art: Knotenart
    #: Spalte von links: 0 Einnahmen, 1 Summe, 2 Kategorien, 3 Posten. Jeder
    #: Fluss geht genau eine Spalte weiter.
    ebene: int
    betrag: Decimal


class Fluss(BaseModel):
    von: str
    nach: str
    betrag: Decimal


class Flussbild(BaseModel):
    #: Spalte fuer Spalte und darin von oben nach unten.
    knoten: list[Knoten]
    fluesse: list[Fluss]
    ebenen: int


# ============================================================ Buchungen
#
# Die echten Umsätze neben dem Plan. Alles hier ist neu und berührt keine
# bestehende Tabelle: ein Haushaltsbuch ohne Bankdaten rechnet wie vorher.


class Art(StrEnum):
    """Warum eine Buchung dort steht, wo sie steht.

    Steht in der Detailansicht neben jeder Buchung. Eine Zuordnung, deren
    Grund man nicht sieht, glaubt niemand - und korrigiert sie auch nicht.
    """

    GLAEUBIGER = "glaeubiger"
    REGEL = "regel"
    UMBUCHUNG = "umbuchung"
    VERMUTLICH = "vermutlich"
    HAENDLER = "haendler"
    HAND = "hand"
    OFFEN = "offen"


Regelfeld = Literal["glaeubiger", "iban", "text"]
IbanFeld = Annotated[str, Field(max_length=34, pattern=r"^([A-Z]{2}\d{2}[A-Z0-9]{11,30})?$")]


class BankkontoAnlegen(BaseModel):
    name: NameFeld
    bank: Annotated[str, Field(max_length=40)] = ""
    iban: IbanFeld = ""
    #: Welches Konto des Plans das ist. Leer heisst: noch nicht zugeordnet.
    konto_id: uuid.UUID | None = None

    _trimmen = field_validator("name", "bank", "iban", mode="before")(_getrimmt)


class BankkontoAendern(BaseModel):
    name: NameFeld | None = None
    bank: Annotated[str, Field(max_length=40)] | None = None
    iban: IbanFeld | None = None
    konto_id: uuid.UUID | None = None
    #: Von Hand nachgetragen, solange kein Abruf den Stand liefert.
    saldo: Annotated[Decimal, Field(ge=-10_000_000, le=100_000_000, decimal_places=2)] | None = None
    saldo_am: dt.date | None = None

    _trimmen = field_validator("name", "bank", "iban", mode="before")(_getrimmt)


class BankkontoAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    bank: str
    iban: str
    konto_id: uuid.UUID | None
    saldo: Decimal | None
    saldo_am: dt.date | None
    buchungen: int = 0
    letzte_buchung: dt.date | None = None


class Einlesen(BaseModel):
    """Eine Datei als Base64 - ohne Multipart, das das Gateway nicht kennt."""

    dateiname: Annotated[str, Field(max_length=200)]
    #: 5 MB Datei sind als Base64 rund 6,7 Millionen Zeichen.
    inhalt: Annotated[str, Field(min_length=1, max_length=7_000_000)]
    #: Leer heisst: das Konto an der IBAN in der Datei erkennen.
    bankkonto_id: uuid.UUID | None = None


class Einleseergebnis(BaseModel):
    bankkonto_id: uuid.UUID
    bankkonto: str
    format: str
    neu: int
    doppelt: int
    uebersprungen: int
    zugeordnet: int
    offen: int
    von: dt.date | None
    bis: dt.date | None


class BuchungAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bankkonto_id: uuid.UUID
    tag: dt.date
    #: Leer bei "Zahlen ausblenden".
    betrag: Decimal | None
    name: str
    iban: str
    zweck: str
    glaeubiger_id: str
    mandat: str
    kategorie_id: uuid.UUID | None
    posten_id: uuid.UUID | None
    zuordnung: Art


class BuchungZuordnen(BaseModel):
    """Von Hand zuordnen - und auf Wunsch eine Regel daraus machen."""

    kategorie_id: uuid.UUID | None = None
    posten_id: uuid.UUID | None = None
    #: Gilt künftig für jede Buchung mit derselben Gläubiger-ID, IBAN oder
    #: demselben Namen. Ohne Angabe bleibt es bei dieser einen Buchung.
    merken: Regelfeld | None = None


class RegelAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    feld: Regelfeld
    muster: str
    mandat: str
    kategorie_id: uuid.UUID | None
    posten_id: uuid.UUID | None


class BudgetSetzen(BaseModel):
    betrag: Annotated[Decimal, Field(ge=0, le=Decimal("999999.99"), decimal_places=2)]


class BudgetAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kategorie_id: uuid.UUID
    betrag: Decimal


Budgetstatus = Literal["im_rahmen", "zuegig", "drueber", "ohne_budget"]


class KategorieStand(BaseModel):
    kategorie_id: uuid.UUID | None
    name: str
    budget: Decimal | None
    ist: Decimal | None
    #: Prozent des Budgets. Bleibt auch ohne Zahlen stehen - es verrät
    #: nichts über Einkommen oder Vermögen.
    anteil: int | None
    prognose: Decimal | None
    status: Budgetstatus
    buchungen: int


Postenstatus = Literal["gebucht", "offen", "abweichend"]


class FesterPostenStand(BaseModel):
    posten_id: uuid.UUID
    name: str
    plan: Decimal | None
    gebucht: Decimal | None
    tag: int | None
    status: Postenstatus


class Monatsstand(BaseModel):
    jahr: int
    monat: int
    tag: int
    tage: int
    #: Wie viel des Monats vorbei ist, in Prozent.
    fortschritt: int
    hat_buchungen: bool
    zahlen: bool = True
    einnahmen_ist: Decimal | None
    einnahmen_plan: Decimal | None
    feste_plan: Decimal | None
    feste_gebucht: Decimal | None
    alltag_budget: Decimal | None
    alltag_ist: Decimal | None
    alltag_prognose: Decimal | None
    #: Einnahmen minus feste Posten minus Budgets: was übrig bleibt, wenn
    #: alle Budgets halten.
    frei_plan: Decimal | None
    #: Dasselbe mit der Hochrechnung statt der Budgets.
    frei_prognose: Decimal | None
    #: Anteil der festen Sparposten an den Einnahmen.
    sparquote: Decimal
    #: Prozent des Alltagsbudgets, das schon ausgegeben ist.
    alltag_anteil: int | None
    kategorien: list[KategorieStand]
    feste: list[FesterPostenStand]
    offene_buchungen: int


Ansichtsart = Literal["einfach", "detailliert"]


class AnsichtSetzen(BaseModel):
    ansicht: Ansichtsart | None = None
    zahlen: bool | None = None


class AnsichtAusgabe(BaseModel):
    """Je Benutzer gemerkt: Wer kurz draufschaut, landet in "einfach"."""

    ansicht: Ansichtsart = "einfach"
    zahlen: bool = True


# ------------------------------------------------------------ Vorschläge

Vorschlagsart = Literal["neu", "geaendert", "entfallen"]
Merkmalsfeld = Literal["glaeubiger", "iban", "text"]


class Beleg(BaseModel):
    """Eine Buchung, auf die sich ein Vorschlag stützt."""

    tag: dt.date
    betrag: Decimal | None


class Vorschlag(BaseModel):
    """Ein fester Posten, den die Buchungen nahelegen - mit allen Belegen.

    Erkannt an Rhythmus und Betrag, nie geschätzt. ``begruendung`` sagt in
    Worten, welche Regel gegriffen hat, und enthält keine Beträge, damit sie
    auch ohne Zahlen stehen bleiben darf.
    """

    #: Stabil, solange sich an den Belegen nichts ändert. Ändert sich etwas,
    #: ist es ein neuer Vorschlag - ein ignorierter kommt dann wieder.
    schluessel: str
    art: Vorschlagsart
    name: str
    richtung: Postenart
    intervall_monate: Intervall
    faelligkeitsmonat: int
    abbuchungstag: int | None
    #: Neu: der Median. Geändert: der zuletzt gebuchte Betrag.
    betrag: Decimal | None
    #: Was der Posten bisher sagt (geändert, entfallen).
    bisher: Decimal | None
    #: Bei Quartal, Halbjahr und Jahr: was monatlich zurückzulegen wäre.
    monatsrate: Decimal | None
    #: Prozent Abweichung vom bisherigen Betrag.
    abweichung: int | None
    #: Größte Abweichung eines Belegs vom Median, in Prozent.
    streuung: int
    abstand_tage: int | None
    posten_id: uuid.UUID | None
    kategorie_id: uuid.UUID | None
    bankkonto_id: uuid.UUID | None
    begruendung: str
    belege: list[Beleg]
    # Woran die Buchungen künftig erkannt werden - nur für die Regel beim
    # Annehmen, nicht für die Ausgabe.
    merkmal_feld: Merkmalsfeld = Field(default="text", exclude=True)
    merkmal: str = Field(default="", exclude=True)
    mandat: str = Field(default="", exclude=True)


Schluesselfeld = Annotated[str, Field(min_length=1, max_length=40)]


class VorschlagAnnehmen(BaseModel):
    schluessel: Schluesselfeld
    #: Nur bei "neu": von welchem Konto des Plans es abgeht. Fehlt es, gilt
    #: das Konto, dem das Bankkonto zugeordnet ist.
    konto_id: uuid.UUID | None = None
    kategorie_id: uuid.UUID | None = None
    name: NameFeld | None = None

    _trimmen = field_validator("name", mode="before")(_getrimmt)


class VorschlagIgnorieren(BaseModel):
    schluessel: Schluesselfeld


class VorschlagErgebnis(BaseModel):
    art: Vorschlagsart
    posten_id: uuid.UUID
    #: Wie viele Buchungen danach anders zugeordnet sind.
    neu_zugeordnet: int


# ------------------------------------------------------------------ Jahr


class Jahresmonat(BaseModel):
    monat: int
    hat_buchungen: bool
    einnahmen: Decimal | None
    #: Feste Posten und Alltag zusammen, ohne Umbuchungen.
    ausgaben: Decimal | None
    feste: Decimal | None
    alltag: Decimal | None
    sparen: Decimal | None
    #: Ausgaben in Prozent der Einnahmen - bleibt ohne Zahlen stehen, damit
    #: das Diagramm auch in der Vorführung eine Form hat.
    ausgabenquote: int | None
    vorjahr_einnahmen: Decimal | None
    vorjahr_ausgaben: Decimal | None


class Heatzeile(BaseModel):
    """Eine Kategorie über zwölf Monate. Anteil = Prozent des Budgets."""

    kategorie_id: uuid.UUID | None
    name: str
    budget: Decimal | None
    ist: list[Decimal | None]
    anteil: list[int | None]


class Jahresstand(BaseModel):
    jahr: int
    zahlen: bool = True
    monate_mit_buchungen: int
    einnahmen: Decimal | None
    ausgaben: Decimal | None
    feste: Decimal | None
    sparen: Decimal | None
    #: Dieselben Monate im Vorjahr - nur die, die in beiden Jahren Buchungen
    #: haben, sonst vergliche man ein halbes mit einem ganzen Jahr.
    vorjahr_ausgaben: Decimal | None
    veraenderung_ausgaben: int | None
    sparquote: int | None
    fixkostenquote: int | None
    monate: list[Jahresmonat]
    heatmap: list[Heatzeile]


# ------------------------------------------------------------- Statistik


class KategorieStatistik(BaseModel):
    """Monatssummen des Alltags einer Kategorie über die letzten zwölf Monate."""

    kategorie_id: uuid.UUID | None
    name: str
    monate: int
    median: Decimal | None
    p90: Decimal | None
    maximum: Decimal | None
    #: Variationskoeffizient in Prozent: wie sehr die Monate schwanken.
    schwankung: int | None


class Wochentag(BaseModel):
    tag: int
    name: str
    anzahl: int
    summe: Decimal | None
    anteil: int


class Quotenmonat(BaseModel):
    jahr: int
    monat: int
    fixkostenquote: int | None


Auffaelligkeitsart = Literal["budget", "trend", "einzel", "posten"]


class Auffaelligkeit(BaseModel):
    art: Auffaelligkeitsart
    titel: str
    #: Die feste Schwelle, die gerissen wurde - in Worten.
    regel: str
    kategorie_id: uuid.UUID | None = None
    buchung_id: uuid.UUID | None = None
    posten_id: uuid.UUID | None = None
    betrag: Decimal | None = None
    #: Prozent, wo es eine Quote gibt.
    wert: int | None = None


class Statistik(BaseModel):
    zahlen: bool = True
    von: dt.date | None
    bis: dt.date | None
    monate: int
    kategorien: list[KategorieStatistik]
    wochentage: list[Wochentag]
    fixkosten: list[Quotenmonat]
    auffaellig: list[Auffaelligkeit]


# ============================================================ Bankabruf

Freigabezustand = Literal["wartet", "aktiv", "laeuft_ab", "abgelaufen"]


class BankAppSetzen(BaseModel):
    """Die eigene Enable-Banking-App: ID und Inhalt der heruntergeladenen .pem."""

    app_id: str = Field(min_length=1, max_length=64)
    schluessel: str = Field(min_length=1, max_length=20_000)


class BankAppSicht(BaseModel):
    #: Nur die ID - der Schlüssel verlässt den Pi nicht wieder.
    app_id: str


class BankSicht(BaseModel):
    name: str
    land: str
    beta: bool = False
    #: Längste Freigabe in Sekunden, wie die Bank sie nennt.
    hoechstdauer: int | None = None


class BankVerbinden(BaseModel):
    bank: str = Field(min_length=1, max_length=80)
    land: str = Field(pattern=r"^[A-Z]{2}$")
    #: window.location.origin der Seite, von der aus verbunden wird.
    herkunft: str = Field(max_length=200)
    hoechstdauer: int | None = Field(default=None, ge=0)


class BankAdresse(BaseModel):
    adresse: str


class BankRueckkehr(BaseModel):
    code: str = Field(min_length=1, max_length=4000)
    zustand: str = Field(min_length=1, max_length=200)


class Kontoabruf(BaseModel):
    bank: str
    bankkonto_id: uuid.UUID | None = None
    bankkonto: str = ""
    neu: int = 0
    doppelt: int = 0
    offen: int = 0
    #: Wörtlich, was schiefging - leer, wenn alles geklappt hat.
    fehler: str = ""


class ZugangSicht(BaseModel):
    id: uuid.UUID
    bank: str
    #: Wer freigegeben hat - nur er kann die Freigabe erneuern.
    inhaber: str
    eigen: bool
    freigabe: Freigabezustand
    gueltig_bis: dt.datetime | None
    #: Ganze Tage bis zum Ablauf, ab heute gezählt.
    tage: int | None
    letzter_abruf: dt.datetime | None
    letzter_fehler: str
    konten: list[str]


class Bankstand(BaseModel):
    app: BankAppSicht | None
    #: Warum sich gerade kein Schlüssel speichern lässt - oder None.
    hindernis: str | None
    zugaenge: list[ZugangSicht]


class RueckkehrErgebnis(BaseModel):
    bank: str
    konten: list[str]
    abruf: list[Kontoabruf]
