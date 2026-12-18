"""Der Enable-Banking-Client gegen einen nachgebauten Server - ohne Netz."""

from __future__ import annotations

import base64
import datetime as dt
import json
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from homepi_haushaltsbuch import enablebanking
from homepi_haushaltsbuch.enablebanking import BankFehler, EnableBanking, SchluesselUngueltig

APP = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
JETZT = dt.datetime(2026, 12, 18, 12, 0, tzinfo=dt.UTC)


@pytest.fixture(scope="module")
def schluessel() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def pem(schluessel: rsa.RSAPrivateKey) -> str:
    return schluessel.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


def _b64(teil: str) -> bytes:
    return base64.urlsafe_b64decode(teil + "=" * (-len(teil) % 4))


def bank(pem: str, antworten, gesehen: list[httpx.Request] | None = None) -> EnableBanking:
    def behandeln(anfrage: httpx.Request) -> httpx.Response:
        if gesehen is not None:
            gesehen.append(anfrage)
        return antworten(anfrage)

    client = httpx.AsyncClient(transport=httpx.MockTransport(behandeln))
    return EnableBanking(APP, pem, client=client, uhr=lambda: JETZT)


# ------------------------------------------------------------------- JWT


def test_jwt_ist_rs256_mit_app_als_kid(pem, schluessel):
    token = enablebanking.jwt(APP, pem, JETZT)
    kopf, inhalt, signatur = token.split(".")
    assert json.loads(_b64(kopf)) == {"typ": "JWT", "alg": "RS256", "kid": APP}
    angaben = json.loads(_b64(inhalt))
    assert angaben["iss"] == "enablebanking.com"
    assert angaben["aud"] == "api.enablebanking.com"
    assert angaben["exp"] - angaben["iat"] <= 3600
    schluessel.public_key().verify(
        _b64(signatur), f"{kopf}.{inhalt}".encode(), padding.PKCS1v15(), hashes.SHA256()
    )


@pytest.mark.parametrize(
    "kaputt", ["", "kein pem", "-----BEGIN PRIVATE KEY-----\nAAAA\n-----END PRIVATE KEY-----"]
)
def test_unlesbarer_schluessel(kaputt):
    with pytest.raises(SchluesselUngueltig):
        enablebanking.pruefe_schluessel(kaputt)


def test_ec_schluessel_passt_nicht():
    from cryptography.hazmat.primitives.asymmetric import ec

    ec_pem = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode()
    )
    with pytest.raises(SchluesselUngueltig, match="RSA"):
        enablebanking.pruefe_schluessel(ec_pem)


@pytest.mark.parametrize("app", ["", "nicht-uuid", APP + "x"])
def test_app_id_muss_uuid_sein(app):
    with pytest.raises(SchluesselUngueltig):
        enablebanking.pruefe_app_id(app)


# ----------------------------------------------------------------- Abläufe


async def test_banken_mit_bearer(pem):
    gesehen: list[httpx.Request] = []
    eb = bank(pem, lambda a: httpx.Response(200, json={"aspsps": []}), gesehen)
    assert await eb.banken("DE") == {"aspsps": []}
    anfrage = gesehen[0]
    assert anfrage.url.path == "/aspsps"
    assert anfrage.url.params["country"] == "DE"
    assert anfrage.url.params["service"] == "AIS"
    assert anfrage.headers["authorization"].startswith("Bearer ")


async def test_anfragen_schickt_nur_lesezugriff(pem):
    gesehen: list[httpx.Request] = []
    eb = bank(
        pem,
        lambda a: httpx.Response(
            200, json={"url": "https://bank.example/x", "authorization_id": "id"}
        ),
        gesehen,
    )
    adresse = await eb.anfragen(
        bank="DKB",
        land="DE",
        gueltig_bis=JETZT + dt.timedelta(days=90),
        zustand="abc",
        rueckkehr="https://app.homelab/modul/haushaltsbuch/buchungen",
    )
    assert adresse == "https://bank.example/x"
    koerper = json.loads(gesehen[0].content)
    assert gesehen[0].url.path == "/auth"
    assert koerper["aspsp"] == {"name": "DKB", "country": "DE"}
    assert koerper["psu_type"] == "personal"
    assert koerper["state"] == "abc"
    assert koerper["access"]["valid_until"].startswith("2027-03-18T12:00:00")
    assert koerper["access"]["balances"] is True
    assert koerper["access"]["transactions"] is True


async def test_umsaetze_folgt_dem_fortsetzungsschluessel(pem):
    seiten = {
        None: {"transactions": [{"n": 1}], "continuation_key": "k1"},
        "k1": {"transactions": [], "continuation_key": "k2"},
        "k2": {"transactions": [{"n": 2}], "continuation_key": None},
    }
    gesehen: list[httpx.Request] = []
    eb = bank(
        pem,
        lambda a: httpx.Response(200, json=seiten[a.url.params.get("continuation_key")]),
        gesehen,
    )
    assert await eb.umsaetze("uid-1", dt.date(2025, 12, 18)) == [{"n": 1}, {"n": 2}]
    assert gesehen[0].url.path == "/accounts/uid-1/transactions"
    assert gesehen[0].url.params["date_from"] == "2025-12-18"
    assert gesehen[0].url.params["strategy"] == "longest"


async def test_umsaetze_haelt_nach_hoechstens_vielen_seiten(pem):
    eb = bank(
        pem, lambda a: httpx.Response(200, json={"transactions": [{}], "continuation_key": "immer"})
    )
    assert len(await eb.umsaetze("uid", dt.date(2026, 1, 1))) == enablebanking.HOECHSTENS_SEITEN


async def test_fehler_der_bank_kommt_mit_ihrem_satz(pem):
    eb = bank(
        pem,
        lambda a: httpx.Response(
            429, json={"message": "Rate limit", "code": 429, "error": "ASPSP_RATE_LIMIT_EXCEEDED"}
        ),
    )
    with pytest.raises(BankFehler) as fehler:
        await eb.salden("uid")
    assert fehler.value.fehlercode == "ASPSP_RATE_LIMIT_EXCEEDED"
    assert "vier" in fehler.value.detail


async def test_abgelaufene_sitzung_ist_erkennbar(pem):
    eb = bank(pem, lambda a: httpx.Response(401, json={"message": "x", "error": "EXPIRED_SESSION"}))
    with pytest.raises(BankFehler) as fehler:
        await eb.umsaetze("uid", dt.date(2026, 1, 1))
    assert fehler.value.abgelaufen


async def test_nicht_erreichbar(pem):
    def weg(anfrage: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("weg")

    with pytest.raises(BankFehler, match="nicht erreichbar"):
        await bank(pem, weg).banken("DE")


async def test_sitzung_beenden(pem):
    gesehen: list[httpx.Request] = []
    eb = bank(pem, lambda a: httpx.Response(200, json={"message": "OK"}), gesehen)
    await eb.sitzung_beenden("s-1")
    assert (gesehen[0].method, gesehen[0].url.path) == ("DELETE", "/sessions/s-1")


def test_kein_zahlungsendpunkt_im_code():
    """Der Pi soll technisch kein Geld bewegen können - nicht einmal aus Versehen."""
    quelle = Path(enablebanking.__file__).parent
    for datei in quelle.rglob("*.py"):
        text = datei.read_text(encoding="utf-8")
        for verboten in ("/payments", "payment_type", '"PIS"', "'PIS'"):
            assert verboten not in text, f"{datei.name} enthält {verboten}"
