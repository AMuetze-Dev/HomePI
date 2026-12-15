"""Die Alexa-Einkaufsliste, wie Home Assistant sie kennt.

Home Assistant haelt die Anmeldung bei Amazon (Integration "Alexa Devices")
und macht aus jeder Alexa-Liste eine To-do-Liste. Dieses Modul liest und
aendert genau eine davon. Es entscheidet nichts.

Der Name der Liste enthaelt die Mailadresse des Amazon-Kontos. Er steht
deshalb nur im Anfragekoerper, nie in der Adresse (httpx protokolliert
Adressen) und nie in einer Fehlermeldung.
"""

from __future__ import annotations

from typing import Any

import httpx

from .dienst import AlexaArtikel, AlexaZugang

_OFFEN = "needs_action"
_ERLEDIGT = "completed"

#: Das Neuladen fragt Amazon - das dauert auch mal.
ZEITLIMIT = httpx.Timeout(30.0)


class HaFehler(Exception):
    """Mit einem Text, der so auf der Seite stehen darf."""


class HomeAssistant:
    def __init__(self, zugang: AlexaZugang, client: httpx.AsyncClient) -> None:
        self._zugang = zugang
        self._client = client

    async def _dienst(self, name: str, daten: dict[str, object], *, antwort: bool = False) -> Any:
        adresse = f"{self._zugang.url}/api/services/todo/{name}"
        try:
            ergebnis = await self._client.post(
                f"{adresse}?return_response" if antwort else adresse,
                headers={"Authorization": f"Bearer {self._zugang.token}"},
                json={"entity_id": self._zugang.liste, **daten},
            )
        except httpx.HTTPError as fehler:
            raise HaFehler(
                f"Home Assistant ist nicht erreichbar ({type(fehler).__name__})."
            ) from fehler
        if ergebnis.status_code == httpx.codes.UNAUTHORIZED:
            raise HaFehler("Home Assistant lehnt das Token ab.")
        if not ergebnis.is_success:
            raise HaFehler(f"Home Assistant antwortet mit {ergebnis.status_code}.")
        if not antwort:
            return None
        try:
            return ergebnis.json()
        except ValueError as fehler:
            raise HaFehler("Die Antwort von Home Assistant ist unverständlich.") from fehler

    async def artikel(self) -> list[AlexaArtikel]:
        """Alle Artikel, frisch von Amazon.

        Von selbst laedt Home Assistant die Liste nur beim Start und verlaesst
        sich danach auf Meldungen von Amazon; geht eine verloren, fehlt der
        Artikel. Nichts zu loeschen loescht nichts, laedt aber neu.
        """
        await self._dienst("remove_item", {"item": []})
        daten = await self._dienst("get_items", {"status": [_OFFEN, _ERLEDIGT]}, antwort=True)
        # Ist die Liste gerade nicht verfuegbar, antwortet Home Assistant ohne
        # Fehler, nur ohne sie. Das ist keine leere Liste.
        listen = daten.get("service_response") if isinstance(daten, dict) else None
        liste = listen.get(self._zugang.liste) if isinstance(listen, dict) else None
        if not isinstance(liste, dict) or not isinstance(liste.get("items"), list):
            raise HaFehler("Die Alexa-Liste ist in Home Assistant gerade nicht verfügbar.")
        return [
            AlexaArtikel(str(a["uid"]), str(a.get("summary") or ""), a.get("status") == _OFFEN)
            for a in liste["items"]
            if a.get("uid")
        ]

    async def setze(self, uid: str, *, offen: bool) -> None:
        await self._dienst("update_item", {"item": uid, "status": _OFFEN if offen else _ERLEDIGT})
