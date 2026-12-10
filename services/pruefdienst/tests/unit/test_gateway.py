"""Der Draht zum Artefakt — gegen einen nachgebauten Server.

`httpx` bringt dafür einen eigenen Transport mit: kein Port, kein Warten, und
trotzdem echte Anfragen mit echten Statuscodes.
"""

from __future__ import annotations

import httpx
import pytest

from homepi_pruefdienst.gateway import Gateway, GatewayFehler


def gateway(antwort: object, **rest: object) -> tuple[Gateway, list[httpx.Request]]:
    """Ein Gateway, dessen Gegenstelle mitschreibt.

    `antwort` ist entweder eine feste Antwort oder eine Funktion über die
    Anfrage — damit lässt sich auch das Verhalten über mehrere Aufrufe prüfen.
    """
    gesehen: list[httpx.Request] = []

    def handler(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        if callable(antwort):
            return antwort(anfrage)
        return antwort  # type: ignore[return-value]

    verbindung = Gateway("http://artefakt", "dienst", "geheim", **rest)  # type: ignore[arg-type]
    verbindung._client = httpx.Client(
        base_url="http://artefakt", transport=httpx.MockTransport(handler)
    )
    return verbindung, gesehen


class TestAnmelden:
    def test_name_und_passwort_gehen_hin(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json={}))

        dienst.anmelden()

        assert gesehen[0].url.path == "/auth/anmelden"
        assert b"geheim" in gesehen[0].content

    def test_eine_abgelehnte_anmeldung_sagt_wer(self) -> None:
        """Sonst steht im Protokoll ein 401 und niemand weiss, welches Konto."""
        dienst, _ = gateway(httpx.Response(401, text="nope"))

        with pytest.raises(GatewayFehler, match="dienst"):
            dienst.anmelden()


class TestSitzungscookie:
    def test_auch_ein_secure_cookie_geht_ueber_das_interne_netz(self) -> None:
        """In Produktion setzt das Gateway das Sitzungscookie mit `Secure`.
        Der Dienst spricht es aber direkt ueber http://gateway:8000 an - und
        ein Client, der sich daran haelt, schickt das Cookie nie mit. Am
        30.11.2026 auf dem Pi: Anmeldung 200, danach jede Anfrage 401."""

        def handler(anfrage: httpx.Request) -> httpx.Response:
            if anfrage.url.path == "/auth/anmelden":
                return httpx.Response(
                    200,
                    json={},
                    headers={
                        "set-cookie": "homepi_sitzung=abc; HttpOnly; Path=/; SameSite=lax; Secure"
                    },
                )
            if "homepi_sitzung=abc" not in anfrage.headers.get("cookie", ""):
                return httpx.Response(401, text="Für diese Seite ist eine Anmeldung nötig")
            return httpx.Response(200, json={"id": "a1"})

        dienst, _ = gateway(handler)
        dienst.anmelden()

        assert dienst.offener_auftrag() == {"id": "a1"}


class TestSitzungLaeuftAb:
    def test_bei_401_wird_einmal_neu_angemeldet(self) -> None:
        """Eine Sitzung laeuft nach vierzehn Tagen ab; ein Dienst, der Wochen
        laeuft, trifft das."""
        zustand = {"angemeldet": False}

        def handler(anfrage: httpx.Request) -> httpx.Response:
            if anfrage.url.path == "/auth/anmelden":
                zustand["angemeldet"] = True
                return httpx.Response(200, json={})
            if not zustand["angemeldet"]:
                return httpx.Response(401, text="abgelaufen")
            return httpx.Response(200, json={"id": "a1"})

        dienst, gesehen = gateway(handler)

        assert dienst.offener_auftrag() == {"id": "a1"}
        assert [a.url.path for a in gesehen] == [
            "/staffelpilot/auftraege/offen",
            "/auth/anmelden",
            "/staffelpilot/auftraege/offen",
        ]

    def test_aber_nicht_zweimal(self) -> None:
        """Mehr waere eine Schleife, die einen echten Fehler verschluckt.

        Scheitert schon die neue Anmeldung, zeigt die Meldung dorthin und
        nicht auf den Aufruf, der sie ausgeloest hat - sonst sucht jemand den
        Fehler beim Prueflauf, und er steht beim Konto.
        """
        dienst, gesehen = gateway(httpx.Response(401, text="nein"))

        with pytest.raises(GatewayFehler, match="Anmeldung"):
            dienst.offener_auftrag()

        assert [a.url.path for a in gesehen] == [
            "/staffelpilot/auftraege/offen",
            "/auth/anmelden",
        ]


class TestAufrufe:
    def test_ein_fehler_nennt_pfad_und_antwort(self) -> None:
        dienst, _ = gateway(httpx.Response(409, text="Es läuft schon einer"))

        with pytest.raises(GatewayFehler, match="läuft schon einer"):
            dienst.fortschritt("a1", zeile="x")

    def test_aus_problem_json_bleibt_nur_der_satz_fuer_menschen(self) -> None:
        """Die Meldung landet beim Staffelleiter unter "Gescheitert".

        Vorher stand dort die ganze Antwort - Methode, Pfad, Statuscode und
        das rohe JSON samt request_id. Der eine Satz, um den es ging, steckte
        mittendrin, und auf dem Telefon schob die Zeile die Seite aus dem Bild.
        """
        dienst, _ = gateway(
            httpx.Response(
                404,
                headers={"Content-Type": "application/problem+json"},
                json={
                    "type": "about:blank",
                    "title": "Kein DFBnet-Zugang hinterlegt",
                    "status": 404,
                    "detail": "Es ist kein DFBnet-Zugang hinterlegt",
                    "request_id": "3aa707d1",
                },
            )
        )

        with pytest.raises(GatewayFehler) as fehler:
            dienst.zugang()

        assert str(fehler.value) == "Es ist kein DFBnet-Zugang hinterlegt"
        # Wer im Protokoll sucht, braucht trotzdem den Aufruf - der steht im
        # Traceback, nicht in der Meldung.
        assert "POST /staffelpilot/zugang/abholen: 404" in "".join(fehler.value.__notes__)

    def test_ohne_detail_reicht_der_titel(self) -> None:
        dienst, _ = gateway(httpx.Response(403, json={"title": "Keine Berechtigung"}))

        with pytest.raises(GatewayFehler) as fehler:
            dienst.fortschritt("a1", zeile="x")

        assert str(fehler.value) == "Keine Berechtigung"

    def test_eine_leere_antwort_ist_keine(self) -> None:
        """204 hat keinen Koerper - `json()` daran waere ein Fehler, den
        niemand gemacht hat."""
        dienst, _ = gateway(httpx.Response(204))

        assert dienst.abschluss("a1", "fertig") is None

    def test_der_zugang_kommt_als_paar(self) -> None:
        dienst, gesehen = gateway(
            httpx.Response(200, json={"benutzer": "sl42", "passwort": "geheim"})
        )

        assert dienst.zugang() == ("sl42", "geheim")
        assert gesehen[0].method == "POST", "ein Geheimnis gehört nicht in eine URL"

    def test_einspielen_schickt_staffel_und_spiele(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json={"angelegt": 1}))

        dienst.einspielen("s1", [{"dfbnet_id": "M-1"}])

        assert b"s1" in gesehen[0].content
        assert b"M-1" in gesehen[0].content

    def test_mannschaften_gehen_als_ganzes(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json=[]))

        dienst.mannschaften_setzen("s1", [{"name": "SV A"}])

        assert gesehen[0].method == "PUT"
        assert gesehen[0].url.path == "/staffelpilot/staffeln/s1/mannschaften"

    def test_der_uebertragungsstand_kommt_durch(self) -> None:
        dienst, _ = gateway(httpx.Response(200, json={"pausiert": True, "offen": 2}))

        assert dienst.uebertragung() == {"pausiert": True, "offen": 2}

    def test_eine_uebertragung_wird_einzeln_gemeldet(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json={}))

        dienst.uebertragung_abschliessen("u1", "fehler", "Zeitüberschreitung")

        assert gesehen[0].url.path == "/staffelpilot/uebertragungen/u1/abschluss"
        assert b"Zeit" in gesehen[0].content


def test_der_client_wird_geschlossen() -> None:
    dienst, _ = gateway(httpx.Response(200, json={}))

    with dienst as offen:
        assert offen is dienst

    assert dienst._client.is_closed


class TestFuerEinKonto:
    def test_jeder_aufruf_nennt_es(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json=[]))

        dienst.fuer("k7").staffeln()

        assert gesehen[0].url.params["konto"] == "k7"

    def test_neben_den_eigenen_angaben(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json=[]))

        dienst.fuer("k7").karten("P-1")

        assert dict(gesehen[0].url.params) == {"pass_nr": "P-1", "konto": "k7"}

    def test_das_gateway_selbst_bleibt_wie_es_war(self) -> None:
        dienst, gesehen = gateway(httpx.Response(200, json=[]))

        dienst.fuer("k7")
        dienst.staffeln()

        assert "konto" not in gesehen[0].url.params

    def test_auch_der_regelsatz_und_der_zugang(self) -> None:
        dienst, gesehen = gateway(
            httpx.Response(200, json={"benutzer": "b", "passwort": "p", "aus": []})
        )
        fuer = dienst.fuer("k7")

        fuer.regelsatz()
        fuer.zugang()

        assert [g.url.params["konto"] for g in gesehen] == ["k7", "k7"]


class TestDarfSchreiben:
    """Das Artefakt soll wissen, ob hinausgeht, was vorgemerkt ist.

    Am 30.11.2026 stand in der Oberflaeche "Was vorgemerkt ist, geht
    hinaus", waehrend der Dienst mit PRUEFDIENST_DARF_SCHREIBEN=0 lief und
    alle 30 Sekunden ins Protokoll schrieb, dass nichts hinausgeht.
    """

    def test_jede_anfrage_sagt_es(self) -> None:
        with Gateway("http://x", "b", "p", darf_schreiben=False) as aus:
            assert aus._client.headers["X-Pruefdienst-Darf-Schreiben"] == "0"
        with Gateway("http://x", "b", "p", darf_schreiben=True) as an:
            assert an._client.headers["X-Pruefdienst-Darf-Schreiben"] == "1"

    def test_ohne_angabe_sagt_sie_nichts(self) -> None:
        with Gateway("http://x", "b", "p") as offen:
            assert "X-Pruefdienst-Darf-Schreiben" not in offen._client.headers


def test_die_einsatzuebersicht_geht_als_pdf_hinaus() -> None:
    dienst, gesehen = gateway(httpx.Response(204))

    dienst.fuer("k1").einsatzuebersicht_ablegen("sp1", "gast", b"%PDF-1.7")

    assert gesehen[-1].method == "PUT"
    assert gesehen[-1].url.path == "/staffelpilot/spiele/sp1/einsatzuebersicht/gast"
    assert gesehen[-1].url.params["konto"] == "k1"
    assert gesehen[-1].headers["content-type"] == "application/pdf"
    assert gesehen[-1].content == b"%PDF-1.7"
