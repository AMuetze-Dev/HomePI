"""Der Draht zum Artefakt. Hier fällt HTTP an, hier steht keine Entscheidung."""

from __future__ import annotations

import copy
import logging
from typing import Any, Self

import httpx

logger = logging.getLogger(__name__)


class GatewayFehler(RuntimeError):
    """Das Artefakt hat anders geantwortet als erwartet."""


def _meldung(antwort: httpx.Response) -> str:
    """Der Satz fuer Menschen aus einer Fehlerantwort (RFC 9457).

    Ohne problem+json bleibt es bei Statuscode und Anfang des Koerpers -
    ein Proxy davor antwortet auch mal mit HTML.
    """
    try:
        problem = antwort.json()
    except ValueError:
        problem = None
    if isinstance(problem, dict):
        for schluessel in ("detail", "title"):
            wert = problem.get(schluessel)
            if isinstance(wert, str) and wert:
                return wert
    return f"{antwort.status_code} {antwort.text[:300]}"


#: Der Kopf, mit dem jede Anfrage sagt, ob der Dienst in DFBnet eintragen darf.
DARF_SCHREIBEN_KOPF = "X-Pruefdienst-Darf-Schreiben"


class Gateway:
    """Der Prüfdienst meldet sich wie jeder andere Benutzer an.

    Kein eigener Schlüssel, kein Sonderweg: er bekommt ein Konto mit der Rolle
    `verwalter` für `staffelpilot` und ein Sitzungscookie wie ein Mensch. Dass
    es das Konto des Dienstes ist, weiß das Artefakt aus seiner Umgebung
    (`STAFFELPILOT_DIENSTKONTO`); nur dieses eine sieht alle Staffelleiter. So
    steht in jedem Zugriffsprotokoll, wer gearbeitet hat, und ein Konto, das
    abhandenkommt, lässt sich sperren wie jedes andere.
    """

    def __init__(
        self,
        basis: str,
        benutzer: str,
        passwort: str,
        zeit_s: float = 30.0,
        darf_schreiben: bool | None = None,
    ) -> None:
        self._benutzer = benutzer
        self._passwort = passwort
        # Jede Anfrage sagt, ob er in DFBnet eintragen darf. Sonst behauptete
        # die Oberflaeche "geht hinaus", waehrend PRUEFDIENST_DARF_SCHREIBEN
        # aus war (30.11.2026).
        kopf = (
            {} if darf_schreiben is None else {DARF_SCHREIBEN_KOPF: "1" if darf_schreiben else "0"}
        )
        self._client = httpx.Client(base_url=basis.rstrip("/"), timeout=zeit_s, headers=kopf)
        self._konto = ""

    def fuer(self, konto: str) -> Self:
        """Dasselbe Gateway, aber mit den Augen eines Staffelleiters.

        Jeder Aufruf nennt dann sein Konto: der Dienst sieht nur dessen
        Staffeln, liest dessen Einstellungen und holt dessen Zugang. Er
        **koennte** alles sehen -- im Lauf eines Einzelnen soll er es nicht.

        Verbindung und Sitzung sind dieselben.
        """
        anderes = copy.copy(self)
        anderes._konto = konto
        return anderes

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.schliessen()

    def schliessen(self) -> None:
        self._client.close()

    # ── Anmeldung ─────────────────────────────────────────────────────────

    def anmelden(self) -> None:
        antwort = self._client.post(
            "/auth/anmelden", json={"name": self._benutzer, "passwort": self._passwort}
        )
        if antwort.status_code != 200:
            raise GatewayFehler(
                f"Anmeldung als {self._benutzer!r} gescheitert: "
                f"{antwort.status_code} {antwort.text[:200]}"
            )
        # In Produktion kommt das Sitzungscookie mit `Secure`. Der Dienst
        # spricht das Gateway aber direkt im Docker-Netz ueber http an, und
        # httpx schickt ein solches Cookie dort nie mit: Anmeldung 200,
        # danach jede Anfrage 401 (so am 30.11.2026 auf dem Pi). Also das
        # Cookie ohne das Attribut ablegen - es verlaesst das interne Netz
        # nicht, denn der Dienst spricht niemanden sonst mit diesem Client an.
        self._client.cookies.clear()
        for name, wert in antwort.cookies.items():
            self._client.cookies.set(name, wert)

    def _ruf(self, methode: str, pfad: str, **kwargs: Any) -> httpx.Response:
        """Ein Aufruf, und bei 401 genau ein zweiter.

        Eine Sitzung läuft nach vierzehn Tagen ab; ein Dienst, der Wochen
        läuft, trifft das. Einmal neu anmelden und wiederholen ist die ganze
        Behandlung — mehr wäre eine Schleife, die einen echten Fehler
        verschluckt.
        """
        if self._konto:
            kwargs["params"] = {**kwargs.get("params", {}), "konto": self._konto}
        antwort = self._client.request(methode, pfad, **kwargs)
        if antwort.status_code == 401:
            self.anmelden()
            antwort = self._client.request(methode, pfad, **kwargs)
        return antwort

    def _json(self, methode: str, pfad: str, **kwargs: Any) -> Any:
        antwort = self._ruf(methode, pfad, **kwargs)
        if antwort.status_code >= 400:
            # Die Meldung geht als Grund eines gescheiterten Auftrags an die
            # Oberflaeche. Dort gehoert der Satz aus problem+json hin, nicht
            # die rohe Antwort; der Aufruf selbst steht im Traceback.
            fehler = GatewayFehler(_meldung(antwort))
            fehler.add_note(f"{methode} {pfad}: {antwort.status_code}")
            raise fehler
        return antwort.json() if antwort.content else None

    # ── Aufträge ──────────────────────────────────────────────────────────

    def offener_auftrag(self) -> dict[str, Any] | None:
        return self._json("GET", "/staffelpilot/auftraege/offen")  # type: ignore[no-any-return]

    def fortschritt(self, auftrag_id: str, **felder: Any) -> None:
        self._json("POST", f"/staffelpilot/auftraege/{auftrag_id}/fortschritt", json=felder)

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self._json(
            "POST",
            f"/staffelpilot/auftraege/{auftrag_id}/abschluss",
            json={"zustand": zustand, "meldung": meldung},
        )

    # ── Stammdaten ────────────────────────────────────────────────────────

    def staffeln(self) -> list[dict[str, Any]]:
        return self._json("GET", "/staffelpilot/staffeln")  # type: ignore[no-any-return]

    def staffel_aendern(self, staffel_id: str, felder: dict[str, Any]) -> dict[str, Any]:
        """Einzelne Felder einer Staffel. Ausgelassene bleiben stehen."""
        return self._json(  # type: ignore[no-any-return]
            "PATCH", f"/staffelpilot/staffeln/{staffel_id}", json=felder
        )

    def spiel(self, spiel_id: str) -> dict[str, Any]:
        """Ein Spielbericht mit seiner DFBnet-Kennung und seinem Spieltag.

        Die Warteschlange merkt eine Freigabe unter der **eigenen** Kennung des
        Artefakts vor. Um sie einzutragen, braucht der Dienst die von DFBnet --
        und den Spieltag, um den Bericht in der Trefferliste wiederzufinden.
        """
        return self._json("GET", f"/staffelpilot/spiele/{spiel_id}")  # type: ignore[no-any-return]

    def vorgang(self, vorgang_id: str) -> dict[str, Any]:
        """Ein Vorgang mit Grund und Text.

        Fuer die Fallanlage: der Tatbestand, den DFBnet im Formular verlangt,
        steht am Vorgang und nicht am Spielbericht. Er wird **frisch gelesen**
        und nicht aus der Warteschlange mitgeschleppt -- zwischen Vormerken und
        Anlegen kann der Staffelleiter ihn noch korrigiert haben, und was im
        Verfahren steht, soll das Spaetere sein.
        """
        return self._json("GET", f"/staffelpilot/vorgaenge/{vorgang_id}")  # type: ignore[no-any-return]

    def ansicht(self, auftrag_id: str, art: str, bild: bytes, schritt: str = "") -> None:
        """Ein Abbild der Seite ans Artefakt. Fehler bleiben folgenlos.

        **Das Zusehen darf den Lauf nicht gefaehrden.** Eine Vorschau, die
        beim Hochladen scheitert und dabei einen Prueflauf mitnimmt, waere
        schlimmer als gar keine -- deshalb wird hier geschluckt, was sonst
        nirgends geschluckt wird, und eine Zeile ins Protokoll geschrieben.
        """
        if not bild:
            return
        try:
            self._ruf(
                "PUT",
                f"/staffelpilot/auftraege/{auftrag_id}/ansicht/{art}",
                content=bild,
                headers={"Content-Type": "image/jpeg", "X-Schritt": schritt[:200]},
            )
        except Exception:
            logger.warning("Das Abbild liess sich nicht ablegen", exc_info=True)

    def einsatzuebersicht_ablegen(self, spiel_id: str, seite: str, pdf: bytes) -> None:
        """Das gedruckte Blatt ans Spiel. Ein Fehler hier ist einer: anders als
        beim Zusehen ist dieses PDF das ganze Ergebnis."""
        self._json(
            "PUT",
            f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/{seite}",
            content=pdf,
            headers={"Content-Type": "application/pdf"},
        )

    def staffeln_aus_dfbnet(self, staffeln: list[dict[str, Any]]) -> dict[str, Any]:
        """Die Liste "Eigene Staffeln" ins Artefakt.

        Dort wird abgeglichen und nichts geloescht; was hier ankommt, ist die
        Liste, wie DFBnet sie fuehrt.
        """
        return self._json(  # type: ignore[no-any-return]
            "PUT", "/staffelpilot/staffeln/aus-dfbnet", json={"staffeln": staffeln}
        )

    def regeldateien(self) -> list[dict[str, Any]]:
        """Die Regeldateien, ohne Quelltext -- Namen und Schalter."""
        return self._json("GET", "/staffelpilot/regeldateien")  # type: ignore[no-any-return]

    def regeldatei(self, datei_id: str) -> dict[str, Any]:
        """Eine Regeldatei mit ihrem Quelltext."""
        return self._json("GET", f"/staffelpilot/regeldateien/{datei_id}")  # type: ignore[no-any-return]

    def vorlagen_uebergeben(self, vorlagen: list[dict[str, Any]]) -> dict[str, Any]:
        """Die mitgelieferten Regeldateien anbieten. Das Artefakt entscheidet.

        Einmalig, und das Artefakt sagt es auch: nach der Uebergabe kommt
        "schon geschehen" zurueck. Der Vermerk liegt dort und nicht hier --
        dieser Ordner ueberlebt kein neues Abbild, die Datenbank schon.
        """
        antwort = self._json(
            "POST", "/staffelpilot/regeldateien/vorlagen", json={"vorlagen": vorlagen}
        )
        return dict(antwort)

    def regeln(self) -> list[dict[str, Any]]:
        """Der Regelkatalog, wie er im Artefakt steht -- mit den Schaltern."""
        return self._json("GET", "/staffelpilot/regeln")  # type: ignore[no-any-return]

    def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Melden, was es gibt.

        Vollstaendig und nicht als Aenderung: eine Regel, die es nicht mehr
        gibt, soll auch keinen Schalter mehr haben. Die Schalter der uebrigen
        bleiben stehen -- sie gehoeren dem Staffelleiter.
        """
        return self._json(  # type: ignore[no-any-return]
            "PUT", "/staffelpilot/regeln", json={"regeln": regeln}
        )

    def regelsatz(self) -> dict[str, Any]:
        """Der Regelsatz dessen, fuer den geprueft wird: was aus ist, welche
        Werte gelten."""
        return self._json("GET", "/staffelpilot/regelsatz")  # type: ignore[no-any-return]

    def einstellungen(self) -> dict[str, Any]:
        return self._json("GET", "/staffelpilot/einstellungen")  # type: ignore[no-any-return]

    def karten(self, pass_nr: str, seit: object = None) -> list[dict[str, Any]]:
        """Die Karten einer Person. Der Speicher fuer Paragraf 58.

        Ohne Passnummer wird gar nicht gefragt: das Artefakt wuerde 422
        antworten, und ein Fehler im Protokoll waere hier eine Falschmeldung
        -- die Person hat schlicht keine Nummer im Bericht.
        """
        if not pass_nr:
            return []
        werte: dict[str, Any] = {"pass_nr": pass_nr}
        if seit is not None:
            werte["seit"] = str(seit)
        return self._json("GET", "/staffelpilot/karten", params=werte)  # type: ignore[no-any-return]

    def zugang(self) -> tuple[str, str]:
        """Die DFBnet-Zugangsdaten. Der einzige Ort, an dem sie herauskommen."""
        daten = self._json("POST", "/staffelpilot/zugang/abholen")
        return str(daten["benutzer"]), str(daten["passwort"])

    def einspielen(
        self, staffel_id: str, spiele: list[dict[str, Any]], nur_karten: bool = False
    ) -> dict[str, Any]:
        """Spiele einspielen. `nur_karten`: Befunde und Haken bleiben, wie sie
        sind -- fuer "Karten nachholen"."""
        return self._json(  # type: ignore[no-any-return]
            "POST",
            "/staffelpilot/import",
            json={"staffel_id": staffel_id, "spiele": spiele, "nur_karten": nur_karten},
        )

    def spielkennungen(self, staffel_id: str) -> list[str]:
        """Die DFBnet-Kennungen der Spiele, die das Artefakt schon kennt."""
        return self._json(  # type: ignore[no-any-return]
            "GET", f"/staffelpilot/staffeln/{staffel_id}/spielkennungen"
        )

    def mannschaften(self, staffel_id: str) -> list[dict[str, Any]]:
        """Die Meldung einer Staffel, wie sie im Artefakt steht.

        Mit den hoeherklassigen Mannschaften, die der Staffelleiter gepflegt
        oder bestaetigt hat -- daran haengt Paragraf 68.
        """
        return self._json(  # type: ignore[no-any-return]
            "GET", f"/staffelpilot/staffeln/{staffel_id}/mannschaften"
        )

    def mannschaften_setzen(
        self, staffel_id: str, mannschaften: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return self._json(  # type: ignore[no-any-return]
            "PUT",
            f"/staffelpilot/staffeln/{staffel_id}/mannschaften",
            json={"mannschaften": mannschaften},
        )

    # ── Übertragung ───────────────────────────────────────────────────────

    def uebertragung(self) -> dict[str, Any]:
        return self._json("GET", "/staffelpilot/uebertragungen")  # type: ignore[no-any-return]

    def uebertragung_uebernehmen(self) -> dict[str, Any] | None:
        """Die naechste offene Zeile - und sie gehoert dann uns.

        Uebernehmen und nicht nur lesen: sonst greifen zwei Dienste nach
        derselben Zeile und tragen dieselbe Freigabe zweimal ein.
        """
        return self._json("POST", "/staffelpilot/uebertragungen/naechste")  # type: ignore[no-any-return]

    def uebertragung_abschliessen(
        self,
        uebertragung_id: str,
        zustand: str,
        meldung: str = "",
        aktenzeichen: str = "",
    ) -> None:
        """Das Ergebnis einer Zeile melden -- bei der Fallanlage samt Nummer.

        Das Aktenzeichen gehoert an den Vorgang und nicht in die Meldung: aus
        ihm entsteht die Mail an den Sportrichter, und eine Protokollzeile
        laesst sich nicht abschicken.
        """
        self._json(
            "POST",
            f"/staffelpilot/uebertragungen/{uebertragung_id}/abschluss",
            json={
                "zustand": zustand,
                "meldung": meldung,
                "aktenzeichen": aktenzeichen,
            },
        )


class SchiriGateway(Gateway):
    """Derselbe Draht, aber zum Artefakt `schiedsrichter`.

    Ein eigenes Objekt mit eigener Sitzung, weil die Schiri-Abrufe in einem
    eigenen Faden laufen: ein Prueflauf fuer StaffelPilot dauert Minuten, und
    wer auf seine Quittung wartet, soll nicht dahinter anstehen.
    """

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None:
        """Haelt bis zu `warten` Sekunden, bis ein Auftrag kommt."""
        return self._json(  # type: ignore[no-any-return]
            "GET", "/schiedsrichter/auftraege/offen", params={"warten": warten}
        )

    def zugang(self) -> tuple[str, str]:
        daten = self._json("POST", "/schiedsrichter/zugang/abholen")
        return str(daten["benutzer"]), str(daten["passwort"])

    def fortschritt(self, auftrag_id: str, **felder: Any) -> None:
        self._json("POST", f"/schiedsrichter/auftraege/{auftrag_id}/fortschritt", json=felder)

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self._json(
            "POST",
            f"/schiedsrichter/auftraege/{auftrag_id}/abschluss",
            json={"zustand": zustand, "meldung": meldung},
        )

    def spiele_einspielen(self, auftrag_id: str, spiele: list[dict[str, Any]]) -> int:
        return int(
            self._json(
                "PUT", "/schiedsrichter/spiele", json={"auftrag_id": auftrag_id, "spiele": spiele}
            )
        )


class TrainerGateway(Gateway):
    """Derselbe Draht, aber zum Artefakt `spielrecht`.

    Eigenes Objekt mit eigener Sitzung, weil die Pruefungen der Trainer in
    einem eigenen Faden laufen: wer vor dem Anpfiff seine Aufstellung prueft,
    soll nicht hinter einem Prueflauf des StaffelPilot anstehen.
    """

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None:
        """Haelt bis zu `warten` Sekunden, bis ein Auftrag kommt."""
        return self._json(  # type: ignore[no-any-return]
            "GET", "/spielrecht/auftraege/offen", params={"warten": warten}
        )

    def zugang(self) -> tuple[str, str]:
        daten = self._json("POST", "/spielrecht/zugang/abholen")
        return str(daten["benutzer"]), str(daten["passwort"])

    def fortschritt(self, auftrag_id: str, **felder: Any) -> None:
        self._json("POST", f"/spielrecht/auftraege/{auftrag_id}/fortschritt", json=felder)

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self._json(
            "POST",
            f"/spielrecht/auftraege/{auftrag_id}/abschluss",
            json={"zustand": zustand, "meldung": meldung},
        )

    def spiele_einspielen(self, auftrag_id: str, spiele: list[dict[str, Any]]) -> None:
        self._json("PUT", f"/spielrecht/auftraege/{auftrag_id}/spiele", json={"spiele": spiele})

    def ergebnis_einspielen(self, auftrag_id: str, ergebnis: dict[str, Any]) -> None:
        self._json("PUT", f"/spielrecht/auftraege/{auftrag_id}/ergebnis", json=ergebnis)

    def gegner_einspielen(self, auftrag_id: str, ergebnis: dict[str, Any]) -> None:
        self._json("PUT", f"/spielrecht/auftraege/{auftrag_id}/gegner", json=ergebnis)

    def kader_einspielen(self, auftrag_id: str, kader: dict[str, Any]) -> None:
        self._json("PUT", f"/spielrecht/auftraege/{auftrag_id}/kader", json=kader)

    def simulation_holen(self, auftrag_id: str) -> dict[str, Any]:
        return dict(self._json("GET", f"/spielrecht/auftraege/{auftrag_id}/simulation"))

    def simulation_einspielen(self, auftrag_id: str, ergebnis: dict[str, Any]) -> None:
        self._json("PUT", f"/spielrecht/auftraege/{auftrag_id}/simulation", json=ergebnis)
