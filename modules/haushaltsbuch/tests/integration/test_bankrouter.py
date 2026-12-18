"""Bank verbinden und abrufen - echte Datenbank, nachgebautes Enable Banking."""

from __future__ import annotations

import asyncio
import base64
import datetime as dt
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import AsyncClient

from homepi_haushaltsbuch import bankabruf
from homepi_haushaltsbuch.enablebanking import EnableBanking

pytestmark = pytest.mark.integration

PFAD = "/haushaltsbuch"
APP = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
IBAN = "DE02120300000000202051"
HERKUNFT = "https://app.homelab"
PEM = (
    rsa.generate_private_key(public_exponent=65537, key_size=2048)
    .private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    .decode()
)


def _tag(vor: int) -> str:
    return (dt.date.today() - dt.timedelta(days=vor)).isoformat()


def umsatz(
    ref: str | None, vor: int, betrag: str, name: str, richtung: str = "DBIT"
) -> dict[str, Any]:
    seite = "creditor" if richtung == "DBIT" else "debtor"
    return {
        "entry_reference": ref,
        "transaction_amount": {"currency": "EUR", "amount": betrag},
        "credit_debit_indicator": richtung,
        "status": "BOOK",
        "booking_date": _tag(vor),
        seite: {"name": name},
        "remittance_information": [f"{name} Rechnung"],
    }


class Bank:
    """Was Enable Banking antworten würde - und was gefragt wurde."""

    def __init__(self) -> None:
        self.umsaetze: list[dict[str, Any]] = [
            umsatz("r1", 5, "39.95", "Telekom"),
            umsatz("r2", 3, "3420.00", "Muster GmbH", "CRDT"),
            {**umsatz("r3", 0, "12.00", "Bäcker"), "status": "PDNG"},
        ]
        self.fehler: dict[str, tuple[int, str]] = {}
        self.zustand = ""
        self.anfragen: list[httpx.Request] = []
        self.sitzung = 0

    def __call__(self, anfrage: httpx.Request) -> httpx.Response:
        self.anfragen.append(anfrage)
        pfad = anfrage.url.path
        for teil, (status, code) in self.fehler.items():
            if teil in pfad:
                return httpx.Response(status, json={"message": code, "error": code, "code": status})
        if pfad == "/aspsps":
            return httpx.Response(
                200,
                json={"aspsps": [{"name": "DKB", "country": "DE", "psu_types": ["personal"]}]},
            )
        if pfad == "/auth":
            self.zustand = json.loads(anfrage.content)["state"]
            return httpx.Response(
                200, json={"url": "https://bank.example/login", "authorization_id": "a"}
            )
        if pfad == "/sessions":
            self.sitzung += 1
            bis = (dt.datetime.now(dt.UTC) + dt.timedelta(days=90)).isoformat()
            return httpx.Response(
                200,
                json={
                    "session_id": f"s-{self.sitzung}",
                    "access": {"valid_until": bis},
                    "accounts": [
                        {
                            "uid": f"u-{self.sitzung}",
                            "account_id": {"iban": IBAN},
                            "product": "Girokonto",
                        }
                    ],
                },
            )
        if pfad.endswith("/transactions"):
            return httpx.Response(
                200, json={"transactions": self.umsaetze, "continuation_key": None}
            )
        if pfad.endswith("/balances"):
            return httpx.Response(
                200,
                json={
                    "balances": [
                        {
                            "balance_amount": {"currency": "EUR", "amount": "2345.67"},
                            "balance_type": "CLBD",
                            "reference_date": _tag(0),
                        }
                    ]
                },
            )
        if anfrage.method == "DELETE":
            return httpx.Response(200, json={"message": "OK"})
        return httpx.Response(404, json={"message": "unbekannt"})


@pytest.fixture
def bank(monkeypatch: pytest.MonkeyPatch) -> Iterator[Bank]:
    nachbau = Bank()
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    monkeypatch.setattr(
        bankabruf,
        "KLIENT",
        lambda app_id, pem: EnableBanking(
            app_id, pem, client=httpx.AsyncClient(transport=httpx.MockTransport(nachbau))
        ),
    )
    yield nachbau


async def _app(client: AsyncClient) -> None:
    antwort = await client.put(f"{PFAD}/bank/app", json={"app_id": APP, "schluessel": PEM})
    assert antwort.status_code == 200, antwort.text


async def _verbinden(client: AsyncClient, bank: Bank) -> dict[str, Any]:
    antwort = await client.post(
        f"{PFAD}/bank/verbinden", json={"bank": "DKB", "land": "DE", "herkunft": HERKUNFT}
    )
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["adresse"] == "https://bank.example/login"
    zurueck = await client.post(
        f"{PFAD}/bank/rueckkehr", json={"code": "c", "zustand": bank.zustand}
    )
    assert zurueck.status_code == 200, zurueck.text
    return dict(zurueck.json())


async def _buchungen(client: AsyncClient) -> list[dict[str, Any]]:
    heute = dt.date.today()
    alle = []
    for schritt in (0, 1):
        index = heute.year * 12 + heute.month - 1 - schritt
        antwort = await client.get(
            f"{PFAD}/buchungen", params={"jahr": index // 12, "monat": index % 12 + 1}
        )
        alle += antwort.json()
    return alle


# -------------------------------------------------------------------- App


async def test_app_wird_hinterlegt_und_der_schluessel_nie_gezeigt(client: AsyncClient, bank: Bank):
    assert (await client.get(f"{PFAD}/bank")).json()["app"] is None
    await _app(client)

    stand = (await client.get(f"{PFAD}/bank")).text
    assert APP in stand
    assert "PRIVATE" not in stand
    assert bank.anfragen[0].url.path == "/aspsps"


async def test_unlesbarer_schluessel(client: AsyncClient, bank: Bank):
    antwort = await client.put(f"{PFAD}/bank/app", json={"app_id": APP, "schluessel": "kein pem"})
    assert antwort.status_code == 422
    assert "Schlüssel" in antwort.json()["detail"]


async def test_app_die_enable_banking_nicht_kennt(client: AsyncClient, bank: Bank):
    bank.fehler["/aspsps"] = (401, "UNAUTHORIZED")
    antwort = await client.put(f"{PFAD}/bank/app", json={"app_id": APP, "schluessel": PEM})
    assert antwort.status_code == 422
    assert "kennt diese App-ID" in antwort.json()["detail"]
    assert (await client.get(f"{PFAD}/bank")).json()["app"] is None


async def test_ohne_app_keine_banken(client: AsyncClient, bank: Bank):
    antwort = await client.get(f"{PFAD}/bank/banken")
    assert antwort.status_code == 409


async def test_banken_fuer_privatleute(client: AsyncClient, bank: Bank):
    await _app(client)
    assert [b["name"] for b in (await client.get(f"{PFAD}/bank/banken")).json()] == ["DKB"]


# --------------------------------------------------------------- Verbinden


async def test_verbinden_holt_umsaetze_und_saldo(client: AsyncClient, bank: Bank):
    await _app(client)
    ergebnis = await _verbinden(client, bank)

    assert ergebnis["konten"] == ["DKB Girokonto …2051"]
    (abruf,) = ergebnis["abruf"]
    assert (abruf["neu"], abruf["fehler"]) == (2, "")

    (konto,) = (await client.get(f"{PFAD}/bankkonten")).json()
    assert (konto["iban"], konto["saldo"]) == (IBAN, "2345.67")

    buchungen = await _buchungen(client)
    assert sorted(b["betrag"] for b in buchungen) == ["-39.95", "3420.00"]

    (zugang,) = (await client.get(f"{PFAD}/bank")).json()["zugaenge"]
    assert (zugang["bank"], zugang["freigabe"], zugang["eigen"]) == ("DKB", "aktiv", True)
    assert zugang["konten"] == ["DKB Girokonto …2051"]
    assert zugang["tage"] >= 88

    auth = next(a for a in bank.anfragen if a.url.path == "/auth")
    assert json.loads(auth.content)["redirect_url"] == f"{HERKUNFT}/modul/haushaltsbuch/buchungen"


async def test_zweiter_abruf_bringt_keine_doppelten(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    bank.umsaetze.append(umsatz("r4", 1, "8.50", "Kiosk"))

    (abruf,) = (await client.post(f"{PFAD}/bank/abrufen")).json()
    assert (abruf["neu"], abruf["doppelt"]) == (1, 2)


async def test_was_schon_per_datei_kam_kommt_nicht_doppelt(client: AsyncClient, bank: Bank):
    zeile = dt.date.fromisoformat(_tag(5)).strftime("%d.%m.%Y")
    text = "\n".join(
        [
            f'"Girokonto";"{IBAN}"',
            '"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";'
            '"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)"',
            f'"{zeile}";"{zeile}";"Gebucht";"Ich";"TELEKOM DEUTSCHLAND";"Festnetz";"Ausgang";"";"-39,95"',
            "",
        ]
    )
    datei = {"dateiname": "dkb.csv", "inhalt": base64.b64encode(text.encode()).decode()}
    assert (await client.post(f"{PFAD}/buchungen/einlesen", json=datei)).status_code == 200

    await _app(client)
    (abruf,) = (await _verbinden(client, bank))["abruf"]
    assert abruf["neu"] == 1  # nur das Gehalt; die Telekom stand schon da
    assert len(await _buchungen(client)) == 2


async def test_rueckkehr_ohne_passende_anfrage(client: AsyncClient, bank: Bank):
    await _app(client)
    antwort = await client.post(f"{PFAD}/bank/rueckkehr", json={"code": "c", "zustand": "geraten"})
    assert antwort.status_code == 409
    assert "neu verbinden" in antwort.json()["detail"]


async def test_dieselbe_rueckkehr_zaehlt_nur_einmal(client: AsyncClient, bank: Bank):
    """Zwei gleichzeitige Rückkehren (Doppelklick, doppelt eingehängte Seite)."""
    await _app(client)
    antwort = await client.post(
        f"{PFAD}/bank/verbinden", json={"bank": "DKB", "land": "DE", "herkunft": HERKUNFT}
    )
    assert antwort.status_code == 200, antwort.text
    koerper = {"code": "c", "zustand": bank.zustand}
    erste, zweite = await asyncio.gather(
        client.post(f"{PFAD}/bank/rueckkehr", json=koerper),
        client.post(f"{PFAD}/bank/rueckkehr", json=koerper),
    )
    assert sorted([erste.status_code, zweite.status_code]) == [200, 409]
    stand = (await client.get(f"{PFAD}/bank")).json()
    assert len(stand["zugaenge"]) == 1


async def test_rueckkehr_nur_zur_eigenen_seite(client: AsyncClient, bank: Bank):
    await _app(client)
    antwort = await client.post(
        f"{PFAD}/bank/verbinden",
        json={"bank": "DKB", "land": "DE", "herkunft": "http://irgendwo.example"},
    )
    assert antwort.status_code == 422


async def test_erneut_verbinden_loest_die_alte_freigabe_ab(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    await _verbinden(client, bank)

    (zugang,) = (await client.get(f"{PFAD}/bank")).json()["zugaenge"]
    assert zugang["konten"] == ["DKB Girokonto …2051"]
    beendet = [a.url.path for a in bank.anfragen if a.method == "DELETE"]
    assert beendet == ["/sessions/s-1"]
    assert len((await client.get(f"{PFAD}/bankkonten")).json()) == 1


# ---------------------------------------------------------------- Fehler


async def test_abgelaufene_freigabe_wird_angezeigt(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    bank.fehler["/transactions"] = (401, "EXPIRED_SESSION")

    (abruf,) = (await client.post(f"{PFAD}/bank/abrufen")).json()
    assert "abgelaufen" in abruf["fehler"]
    (zugang,) = (await client.get(f"{PFAD}/bank")).json()["zugaenge"]
    assert zugang["freigabe"] == "abgelaufen"
    assert "neu verbinden" in zugang["letzter_fehler"]

    # Abgelaufenes wird nicht mehr gefragt.
    assert (await client.post(f"{PFAD}/bank/abrufen")).json() == []


async def test_zu_viele_abrufe(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    bank.fehler["/transactions"] = (429, "ASPSP_RATE_LIMIT_EXCEEDED")

    (abruf,) = (await client.post(f"{PFAD}/bank/abrufen")).json()
    assert "vier am Tag" in abruf["fehler"]
    (zugang,) = (await client.get(f"{PFAD}/bank")).json()["zugaenge"]
    assert zugang["freigabe"] == "aktiv"


# ---------------------------------------------------------------- Trennen


async def test_trennen_behaelt_die_buchungen(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    (zugang,) = (await client.get(f"{PFAD}/bank")).json()["zugaenge"]

    antwort = await client.delete(f"{PFAD}/bank/zugaenge/{zugang['id']}")
    assert antwort.status_code == 204
    assert (await client.get(f"{PFAD}/bank")).json()["zugaenge"] == []
    assert len(await _buchungen(client)) == 2
    assert any(a.method == "DELETE" for a in bank.anfragen)


async def test_leser_darf_nicht_verbinden(leser: AsyncClient, bank: Bank):
    antwort = await leser.post(
        f"{PFAD}/bank/verbinden", json={"bank": "DKB", "land": "DE", "herkunft": HERKUNFT}
    )
    assert antwort.status_code == 403
    assert (await leser.get(f"{PFAD}/bank")).status_code == 200


async def test_ohne_app_meldet_der_abruf_warum(client: AsyncClient, bank: Bank):
    await _app(client)
    await _verbinden(client, bank)
    assert (await client.delete(f"{PFAD}/bank/app")).status_code == 204

    (abruf,) = (await client.post(f"{PFAD}/bank/abrufen")).json()
    assert "Enable-Banking-App hinterlegen" in abruf["fehler"]


async def test_nachts_wird_abgerufen(client: AsyncClient, bank: Bank, anwendung):
    await _app(client)
    await _verbinden(client, bank)
    bank.umsaetze.append(umsatz("r9", 0, "4.20", "Kiosk"))

    await bankabruf.nachts(anwendung.state.homepi)

    assert len(await _buchungen(client)) == 3
