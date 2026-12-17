"""Kontoauszüge lesen - ohne Datenbank.

Die Beispiele bilden die Aufbauten nach, die die Banken heute ausliefern:
Vorspann mit IBAN und Kontostand, Kopfzeile, deutsche Zahlen. Echte Dateien
gehören nicht ins Repo; wer einen neuen Aufbau findet, legt ihn hier als
gekürztes Beispiel mit erfundenen Namen an.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from homepi_haushaltsbuch import einlesen
from homepi_haushaltsbuch.einlesen import DateiUnlesbar

DKB = """﻿"Girokonto";"DE02120300000000202051"
"Kontostand vom 17.12.2026:";"2.345,67 €"
""
"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)";"Gläubiger-ID";"Mandatsreferenz";"Kundenreferenz"
"16.12.26";"16.12.26";"Gebucht";"Muster GmbH";"Erika Beispiel";"Lohn Dezember";"Eingang";"DE89370400440532013000";"3.420,00";"";"";""
"12.12.26";"12.12.26";"Gebucht";"Erika Beispiel";"Telekom Deutschland GmbH";"Festnetz 12/26";"Ausgang";"DE12500105170648489890";"-39,95";"DE98ZZZ09999999999";"MR-4711";""
"17.12.26";"17.12.26";"Vorgemerkt";"Erika Beispiel";"REWE Markt";"Kartenzahlung";"Ausgang";"";"-63,40";"";"";""
"""

CONSORS = """Buchung;Valuta;Sender / Empfänger;IBAN / Konto-Nr.;BIC / BLZ;Buchungstext;Verwendungszweck;Betrag;Währung
02.12.2026;02.12.2026;Hausverwaltung Nord;DE44500105175407324931;INGDDEFFXXX;Dauerauftrag;Miete Dezember;-1.240,00;EUR
05.12.2026;05.12.2026;FitX;DE21300209000106531065;CMCIDEDDXXX;Lastschrift;Beitrag;-29,90;EUR
"""

ENGLISCH = """Date,Type,Description,Amount
2026-12-10,Card,Netflix,-13.99
2026-12-11,Transfer,Sparplan,"-500.00"
"""

CAMT = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
 <BkToCstmrStmt><Stmt>
  <Acct><Id><IBAN>DE02120300000000202051</IBAN></Id></Acct>
  <Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">1500.10</Amt><CdtDbtInd>CRDT</CdtDbtInd><Dt><Dt>2026-12-15</Dt></Dt></Bal>
  <Ntry>
   <Amt Ccy="EUR">96.00</Amt><CdtDbtInd>DBIT</CdtDbtInd><Sts><Cd>BOOK</Cd></Sts>
   <BookgDt><Dt>2026-12-01</Dt></BookgDt><ValDt><Dt>2026-12-01</Dt></ValDt>
   <NtryDtls><TxDtls>
    <Refs><MndtId>STROM-123</MndtId></Refs>
    <RltdPties>
     <Cdtr><Pty><Nm>Stadtwerke</Nm></Pty></Cdtr>
     <CdtrAcct><Id><IBAN>DE75512108001245126199</IBAN></Id></CdtrAcct>
     <CdtrSchmeId><Id><PrvtId><Othr><Id>DE11ZZZ00000012345</Id></Othr></PrvtId></Id></CdtrSchmeId>
    </RltdPties>
    <RmtInf><Ustrd>Abschlag</Ustrd><Ustrd>Dezember</Ustrd></RmtInf>
   </TxDtls></NtryDtls>
  </Ntry>
  <Ntry>
   <Amt Ccy="EUR">50.00</Amt><CdtDbtInd>CRDT</CdtDbtInd><Sts>PDNG</Sts>
   <BookgDt><Dt>2026-12-16</Dt></BookgDt>
  </Ntry>
 </Stmt></BkToCstmrStmt>
</Document>
"""


def lies(text: str, name: str = "auszug.csv", kodierung: str = "utf-8") -> einlesen.Eingelesen:
    return einlesen.lies(text.encode(kodierung), name)


# ------------------------------------------------------------------ Zahlen


@pytest.mark.parametrize(
    ("text", "wert"),
    [
        ("-39,95", "-39.95"),
        ("1.240,00", "1240.00"),
        ("-1.234,56 €", "-1234.56"),
        ("1.234,56-", "-1234.56"),
        ("\u221212,00", "-12.00"),
        ("-13.99", "-13.99"),
        ("1,234.50", "1234.50"),
        ("+3.420,00 EUR", "3420.00"),
        ("1.240", "1240"),
    ],
)
def test_betraege_in_allen_schreibweisen(text: str, wert: str) -> None:
    assert einlesen.betrag(text) == Decimal(wert)


@pytest.mark.parametrize(
    ("text", "tag"),
    [
        ("16.12.26", dt.date(2026, 12, 16)),
        ("02.12.2026", dt.date(2026, 12, 2)),
        ("2026-12-10", dt.date(2026, 12, 10)),
    ],
)
def test_datumsformate(text: str, tag: dt.date) -> None:
    assert einlesen.datum(text) == tag


def test_unsinniger_betrag_ist_ein_lesbarer_fehler() -> None:
    with pytest.raises(DateiUnlesbar, match="Betrag"):
        einlesen.betrag("abc")


# --------------------------------------------------------------------- CSV


def test_dkb_mit_vorspann_iban_und_kontostand() -> None:
    ergebnis = lies(DKB)

    assert ergebnis.iban == "DE02120300000000202051"
    assert ergebnis.saldo == Decimal("2345.67")
    assert ergebnis.saldo_am == dt.date(2026, 12, 17)
    # Vorgemerkte Umsätze können sich noch ändern - sie kommen erst gebucht.
    assert len(ergebnis.buchungen) == 2
    assert ergebnis.uebersprungen == 1


def test_dkb_nimmt_als_gegenseite_wer_nicht_der_kontoinhaber_ist() -> None:
    eingang, telekom = lies(DKB).buchungen

    assert eingang.name == "Muster GmbH"
    assert eingang.betrag == Decimal("3420.00")
    assert telekom.name == "Telekom Deutschland GmbH"
    assert telekom.iban == "DE12500105170648489890"
    assert telekom.glaeubiger_id == "DE98ZZZ09999999999"
    assert telekom.mandat == "MR-4711"
    assert telekom.zweck == "Festnetz 12/26"
    assert telekom.tag == dt.date(2026, 12, 12)


def test_consorsbank_in_windows_kodierung() -> None:
    ergebnis = lies(CONSORS, kodierung="cp1252")

    miete, fitx = ergebnis.buchungen
    assert miete.name == "Hausverwaltung Nord"
    assert miete.betrag == Decimal("-1240.00")
    assert miete.zweck == "Miete Dezember"
    assert fitx.iban == "DE21300209000106531065"
    assert ergebnis.iban is None


def test_englische_spalten_mit_komma_als_trenner() -> None:
    netflix, sparplan = lies(ENGLISCH).buchungen

    assert netflix.name == "Netflix"
    assert netflix.betrag == Decimal("-13.99")
    assert sparplan.betrag == Decimal("-500.00")


def test_ohne_kopfzeile_sagt_die_meldung_was_fehlt() -> None:
    with pytest.raises(DateiUnlesbar, match="Buchungsdatum"):
        lies("a;b;c\n1;2;3\n")


def test_leere_datei() -> None:
    with pytest.raises(DateiUnlesbar):
        lies("")


# -------------------------------------------------------------------- camt


def test_camt053_mit_glaeubiger_mandat_und_schlusssaldo() -> None:
    ergebnis = lies(CAMT, "auszug.xml")

    assert ergebnis.format == "camt.053"
    assert ergebnis.iban == "DE02120300000000202051"
    assert ergebnis.saldo == Decimal("1500.10")
    assert ergebnis.saldo_am == dt.date(2026, 12, 15)
    assert ergebnis.uebersprungen == 1

    (strom,) = ergebnis.buchungen
    assert strom.betrag == Decimal("-96.00")
    assert strom.name == "Stadtwerke"
    assert strom.iban == "DE75512108001245126199"
    assert strom.glaeubiger_id == "DE11ZZZ00000012345"
    assert strom.mandat == "STROM-123"
    assert strom.zweck == "Abschlag Dezember"


def test_xml_mit_entitaeten_wird_abgewiesen() -> None:
    boese = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Document>&a;</Document>'
    with pytest.raises(DateiUnlesbar, match="DOCTYPE"):
        lies(boese, "x.xml")


# ---------------------------------------------------------- Fingerabdruck


def test_gleiche_zeile_zweimal_in_einer_datei_bleibt_zweimal() -> None:
    # Zwei Kaffee am selben Tag zum selben Preis sind zwei Buchungen.
    text = "Datum;Name;Betrag\n01.12.2026;Café;-3,20\n01.12.2026;Café;-3,20\n"
    a, b = lies(text).buchungen

    assert a.fingerabdruck != b.fingerabdruck


def test_dieselbe_datei_zweimal_gibt_dieselben_fingerabdruecke() -> None:
    erst = [b.fingerabdruck for b in lies(DKB).buchungen]
    dann = [b.fingerabdruck for b in lies(DKB).buchungen]

    assert erst == dann
