"""Der Weg zu Enable Banking: anfragen, Freigabe einlösen, Umsätze und Salden lesen.

Nur der Kontoinformationsdienst (AIS). Ein Endpunkt, der Geld bewegt, kommt
in diesem Paket nicht vor - ein Test sieht nach.

Angemeldet wird mit einem JWT (RS256), das der private Schlüssel der eigenen
Enable-Banking-App signiert; ``kid`` ist die App-ID. Der Schlüssel verlässt den
Pi nie, verschickt wird nur die Unterschrift. PyJWT wäre eine Abhängigkeit
für zwanzig Zeilen - ``cryptography`` ist über homepi-core ohnehin da.

Referenz: https://enablebanking.com/docs/api/reference/
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
from collections.abc import Callable
from typing import Any

import httpx
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from homepi_core import ServiceError

#: Fürs lokale Durchklicken lässt sich ein nachgebauter Dienst einsetzen.
ADRESSE = os.environ.get("HAUSHALTSBUCH_EB_ADRESSE", "https://api.enablebanking.com")
#: Eine Stunde reicht für jeden Abruf; erlaubt wären 24.
TOKEN_DAUER = dt.timedelta(hours=1)
ZEITLIMIT = httpx.Timeout(60.0, connect=10.0)
#: Schutz vor einer Bank, die endlos "es gibt noch mehr" sagt.
HOECHSTENS_SEITEN = 100

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

#: Was die Bank meint, in Sätzen für Menschen.
_SAETZE = {
    "ASPSP_RATE_LIMIT_EXCEEDED": (
        "Die Bank lässt gerade keinen Abruf zu - viele erlauben höchstens vier am Tag. "
        "Der nächste Versuch kommt von selbst."
    ),
    "EXPIRED_SESSION": "Die Freigabe bei der Bank ist abgelaufen. Bitte neu verbinden.",
    "ASPSP_ERROR": "Die Bank hat mit einem Fehler geantwortet. Später noch einmal versuchen.",
}


class SchluesselUngueltig(ServiceError):
    status = 422
    title = "Schlüssel ungültig"


class BankFehler(ServiceError):
    status = 502
    title = "Bankabruf gescheitert"

    def __init__(self, detail: str, *, fehlercode: str = "", http: int = 0) -> None:
        super().__init__(detail)
        self.fehlercode = fehlercode
        self.http = http

    @property
    def abgelaufen(self) -> bool:
        return self.fehlercode == "EXPIRED_SESSION" or self.http == 401


# ------------------------------------------------------------------ Schlüssel


def pruefe_app_id(app_id: str) -> str:
    sauber = app_id.strip().lower()
    if not _UUID.match(sauber):
        raise SchluesselUngueltig(
            "Die App-ID sieht aus wie aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee - "
            "so heißt auch die .pem-Datei, die Enable Banking heruntergeladen hat."
        )
    return sauber


def pruefe_schluessel(pem: str) -> rsa.RSAPrivateKey:
    try:
        schluessel = serialization.load_pem_private_key(pem.strip().encode(), password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise SchluesselUngueltig(
            "Das ist kein lesbarer privater Schlüssel. Gemeint ist die .pem-Datei, "
            "die beim Anlegen der App heruntergeladen wurde - ohne Passwort."
        ) from None
    if not isinstance(schluessel, rsa.RSAPrivateKey):
        raise SchluesselUngueltig("Enable Banking verlangt einen RSA-Schlüssel.")
    return schluessel


def _b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).rstrip(b"=").decode()


def jwt(app_id: str, pem: str, jetzt: dt.datetime) -> str:
    kopf = {"typ": "JWT", "alg": "RS256", "kid": app_id}
    iat = int(jetzt.timestamp())
    angaben = {
        "iss": "enablebanking.com",
        "aud": "api.enablebanking.com",
        "iat": iat,
        "exp": iat + int(TOKEN_DAUER.total_seconds()),
    }
    teile = f"{_b64(json.dumps(kopf).encode())}.{_b64(json.dumps(angaben).encode())}"
    signatur = pruefe_schluessel(pem).sign(teile.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{teile}.{_b64(signatur)}"


# --------------------------------------------------------------------- Client


class EnableBanking:
    def __init__(
        self,
        app_id: str,
        pem: str,
        *,
        client: httpx.AsyncClient | None = None,
        uhr: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
        adresse: str = ADRESSE,
    ) -> None:
        self._app_id = app_id
        self._pem = pem
        self._client = client
        self._uhr = uhr
        self._adresse = adresse.rstrip("/")

    async def __aenter__(self) -> EnableBanking:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.schliessen()

    async def schliessen(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _rufe(
        self,
        methode: str,
        pfad: str,
        *,
        params: dict[str, str] | None = None,
        koerper: dict[str, Any] | None = None,
    ) -> Any:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=ZEITLIMIT)
        kopf = {"Authorization": f"Bearer {jwt(self._app_id, self._pem, self._uhr())}"}
        try:
            antwort = await self._client.request(
                methode, self._adresse + pfad, params=params, json=koerper, headers=kopf
            )
        except httpx.HTTPError as fehler:
            art = type(fehler).__name__
            raise BankFehler(f"Enable Banking ist nicht erreichbar ({art}).") from None
        if antwort.status_code >= 400:
            raise _fehler(antwort)
        try:
            return antwort.json()
        except ValueError:
            raise BankFehler("Enable Banking hat unlesbar geantwortet.") from None

    async def banken(self, land: str) -> Any:
        return await self._rufe(
            "GET", "/aspsps", params={"country": land, "psu_type": "personal", "service": "AIS"}
        )

    async def anfragen(
        self, *, bank: str, land: str, gueltig_bis: dt.datetime, zustand: str, rueckkehr: str
    ) -> str:
        """Startet die Freigabe und gibt die Adresse der Bank zurück."""
        antwort = await self._rufe(
            "POST",
            "/auth",
            koerper={
                "access": {
                    "valid_until": gueltig_bis.astimezone(dt.UTC).isoformat(),
                    "balances": True,
                    "transactions": True,
                },
                "aspsp": {"name": bank, "country": land},
                "state": zustand,
                "redirect_url": rueckkehr,
                "psu_type": "personal",
                "language": "de",
            },
        )
        adresse = antwort.get("url") if isinstance(antwort, dict) else None
        # Unverschlüsselt nur, wenn schon Enable Banking selbst lokal nachgebaut ist.
        erlaubt = ("https://",) if self._adresse.startswith("https://") else ("https://", "http://")
        if not isinstance(adresse, str) or not adresse.startswith(erlaubt):
            raise BankFehler("Enable Banking hat keine Adresse der Bank genannt.")
        return adresse

    async def sitzung(self, code: str) -> dict[str, Any]:
        antwort = await self._rufe("POST", "/sessions", koerper={"code": code})
        if not isinstance(antwort, dict) or not antwort.get("session_id"):
            raise BankFehler("Enable Banking hat keine Sitzung eröffnet.")
        return antwort

    async def sitzung_beenden(self, sitzung_id: str) -> None:
        await self._rufe("DELETE", f"/sessions/{sitzung_id}")

    async def umsaetze(self, konto_uid: str, ab: dt.date) -> list[Any]:
        """Alle Umsätze ab ``ab``, Seite für Seite.

        ``longest`` statt des voreingestellten Verfahrens: Liefert die Bank
        weniger Rückblick als gewünscht, kommt, was sie hat, statt eines
        Fehlers.
        """
        params = {"date_from": ab.isoformat(), "strategy": "longest"}
        alle: list[Any] = []
        for _ in range(HOECHSTENS_SEITEN):
            seite = await self._rufe("GET", f"/accounts/{konto_uid}/transactions", params=params)
            alle += seite.get("transactions") or []
            weiter = seite.get("continuation_key")
            if not weiter:
                break
            params = {**params, "continuation_key": str(weiter)}
        return alle

    async def salden(self, konto_uid: str) -> list[Any]:
        antwort = await self._rufe("GET", f"/accounts/{konto_uid}/balances")
        liste = antwort.get("balances") if isinstance(antwort, dict) else None
        return liste if isinstance(liste, list) else []


def _fehler(antwort: httpx.Response) -> BankFehler:
    try:
        inhalt = antwort.json()
    except ValueError:
        inhalt = {}
    code = str(inhalt.get("error") or "") if isinstance(inhalt, dict) else ""
    satz = _SAETZE.get(code)
    if satz is None:
        text = str(inhalt.get("message") or "") if isinstance(inhalt, dict) else ""
        satz = f"Enable Banking: {text or 'Antwort ' + str(antwort.status_code)}"
    return BankFehler(satz, fehlercode=code, http=antwort.status_code)
