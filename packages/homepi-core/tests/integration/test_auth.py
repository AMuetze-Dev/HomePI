"""Anmeldung gegen eine echte Datenbank.

Als Integration markiert: Benutzer, Sitzungen und Rechte liegen in Postgres,
und gegen eine nachgebaute Sitzung würde man vor allem den Nachbau testen.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from homepi_core import Base, Modul, ServiceSettings, Zugang, create_service, register_aus
from homepi_core.auth import AktuellerBenutzer, Rolle, erfordert
from homepi_core.auth import speicher as auth_speicher
from homepi_core.auth.cookies import NAME as COOKIE
from homepi_core.auth.modelle import Sitzung
from homepi_core.testing.datenbank import datenbank_fuer_tests

pytestmark = pytest.mark.integration

#: Nur eine Datenbank, die erkennbar zum Testen da ist - diese Tests
#: rufen drop_all auf.
URL = datenbank_fuer_tests()
PASSWORT = "korrekt-pferd-batterie-heftklammer"


def _geschuetztes_modul() -> Modul:
    router = APIRouter()

    @router.get("/offen", summary="Ohne Anmeldung")
    async def offen() -> dict[str, bool]:
        return {"offen": True}

    @router.get("/meins", summary="Nur angemeldet")
    async def meins(benutzer: AktuellerBenutzer) -> dict[str, str]:
        return {"benutzer": benutzer.name}

    @router.get(
        "/verwaltung",
        summary="Nur für Verwalter",
        dependencies=[erfordert("probe", Rolle.VERWALTER)],
    )
    async def verwaltung() -> dict[str, bool]:
        return {"ok": True}

    @router.get(
        "/lesen",
        summary="Ab Leser",
        dependencies=[erfordert("probe", Rolle.LESER)],
    )
    async def lesen() -> dict[str, bool]:
        return {"ok": True}

    # Zugang.SELBST: das Modul prueft Endpunkt fuer Endpunkt, damit
    # '/offen' auch ohne Anmeldung erreichbar bleibt.
    return Modul(id="probe", titel="Probe", router=router, zugang=Zugang.SELBST)


@pytest.fixture
async def app_und_kontext():
    einstellungen = ServiceSettings(
        service_name="auth-test", service_version="0.0.1", database_url=URL
    )
    app = create_service(
        einstellungen, module=register_aus([_geschuetztes_modul()]), anmeldung=True
    )
    kontext = app.state.homepi

    async with kontext.db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)

    yield app, kontext
    await kontext.db.dispose()


@pytest.fixture
async def client(app_und_kontext) -> AsyncIterator[AsyncClient]:
    app, _ = app_und_kontext
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def benutzer(app_und_kontext):
    """Ein Benutzer mit der Rolle 'nutzer' für das Artefakt 'probe'."""
    _, kontext = app_und_kontext
    async with kontext.db.session() as sitzung:
        angelegt = await auth_speicher.lege_benutzer_an(sitzung, "aaron", PASSWORT, "Aaron M.")
        await auth_speicher.setze_recht(sitzung, angelegt.id, "probe", Rolle.NUTZER)
        return angelegt


async def _anmelden(client: AsyncClient, name: str = "aaron", passwort: str = PASSWORT):
    return await client.post("/auth/anmelden", json={"name": name, "passwort": passwort})


# --- Anmelden --------------------------------------------------------------


class TestDrossel:
    """Gegen Durchprobieren - Pflicht, seit die Anmeldung aus dem Internet
    erreichbar ist."""

    async def test_nach_fuenf_fehlversuchen_hilft_auch_das_richtige_passwort_nicht(
        self, client: AsyncClient, benutzer
    ) -> None:
        """Sonst probiert ein Skript einfach weiter, bis es trifft - die
        Sperre waere nur eine Verzoegerung."""
        for _ in range(5):
            await _anmelden(client, passwort="falsch")

        antwort = await _anmelden(client)

        assert antwort.status_code == 429
        assert "Minute" in antwort.json()["detail"]
        assert COOKIE not in antwort.cookies

    async def test_eine_erfolgreiche_anmeldung_setzt_den_zaehler_zurueck(
        self, client: AsyncClient, benutzer
    ) -> None:
        for _ in range(4):
            await _anmelden(client, passwort="falsch")
        assert (await _anmelden(client)).status_code == 200

        for _ in range(4):
            await _anmelden(client, passwort="falsch")

        assert (await _anmelden(client)).status_code == 200

    async def test_ein_unbekannter_name_wird_genauso_gesperrt(
        self, client: AsyncClient, benutzer
    ) -> None:
        """Wuerde nur ein echtes Konto gesperrt, verriete die Sperre, welche
        Namen es gibt."""
        for _ in range(5):
            await _anmelden(client, name="gibtsnicht", passwort="falsch")

        antwort = await _anmelden(client, name="gibtsnicht", passwort="falsch")

        assert antwort.status_code == 429

    async def test_die_sperre_trifft_nur_diesen_namen(self, client: AsyncClient, benutzer) -> None:
        for _ in range(5):
            await _anmelden(client, name="gibtsnicht", passwort="falsch")

        assert (await _anmelden(client)).status_code == 200


class TestStartpasswortTolerant:
    async def test_abgetippt_mit_leerzeichen_geht_es(
        self, client: AsyncClient, app_und_kontext
    ) -> None:
        """Am 03.12.2026 im Rundgang: "hbkn hzag 4rpr uft7" wurde abgelehnt,
        weil auf dem Zettel Bindestriche standen."""
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.lege_benutzer_an(
                sitzung, "neu", "hbkn-hzag-4rpr-uft7", "Neu", wechsel_erzwingen=True
            )
            await sitzung.commit()

        antwort = await _anmelden(client, name="neu", passwort="HBKN hzag 4rpr uft7")

        assert antwort.status_code == 200

    async def test_auch_beim_wechsel_gilt_es_abgetippt(
        self, client: AsyncClient, app_und_kontext
    ) -> None:
        """Der Wechsel bekommt das Startpasswort so, wie es bei der Anmeldung
        getippt wurde - die Oberflaeche fragt es nicht noch einmal ab."""
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.lege_benutzer_an(
                sitzung, "neu", "hbkn-hzag-4rpr-uft7", "Neu", wechsel_erzwingen=True
            )
            await sitzung.commit()
        await _anmelden(client, name="neu", passwort="hbkn hzag 4rpr uft7")

        antwort = await client.post(
            "/auth/passwort",
            json={"altes_passwort": "hbkn hzag 4rpr uft7", "neues_passwort": "ein-ganz-eigenes"},
        )

        assert antwort.status_code < 300, antwort.text

    async def test_ein_eigenes_passwort_bleibt_genau(
        self, client: AsyncClient, app_und_kontext
    ) -> None:
        """Nur das Startpasswort hat eine bekannte Form. Ein eigenes, das
        zufaellig so aussieht, wird nicht umgeformt."""
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.lege_benutzer_an(sitzung, "eigen", "hbkn-hzag-4rpr-uft7", "Eigen")
            await sitzung.commit()

        antwort = await _anmelden(client, name="eigen", passwort="hbkn hzag 4rpr uft7")

        assert antwort.status_code == 401


class TestFehlendesRecht:
    async def test_sagt_in_worten_was_fehlt(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)

        antwort = await client.get("/probe/verwaltung")

        assert antwort.status_code == 403
        assert "„Verwalten“" in antwort.json()["detail"]


class TestAnmelden:
    async def test_richtige_daten_setzen_ein_cookie(self, client: AsyncClient, benutzer) -> None:
        antwort = await _anmelden(client)

        assert antwort.status_code == 200
        assert antwort.json()["name"] == "aaron"
        assert COOKIE in antwort.cookies

    async def test_cookie_ist_httponly_und_lax(self, client: AsyncClient, benutzer) -> None:
        # httponly: ein XSS-Fund im Frontend liefert damit kein Token.
        antwort = await _anmelden(client)

        gesetzt = antwort.headers["set-cookie"].lower()
        assert "httponly" in gesetzt
        assert "samesite=lax" in gesetzt

    async def test_cookie_ist_lokal_nicht_secure(self, client: AsyncClient, benutzer) -> None:
        """In der Entwicklung läuft alles über http - secure=True wäre ein
        Cookie, das der Browser nie sendet."""
        antwort = await _anmelden(client)

        assert "secure" not in antwort.headers["set-cookie"].lower()

    async def test_falsches_passwort_wird_abgelehnt(self, client: AsyncClient, benutzer) -> None:
        antwort = await _anmelden(client, passwort="falsch-aber-lang-genug")

        assert antwort.status_code == 401
        assert COOKIE not in antwort.cookies

    async def test_unbekannter_benutzer_klingt_genauso(self, client: AsyncClient, benutzer) -> None:
        # Sonst liesse sich herausfinden, wer ein Konto hat.
        unbekannt = await _anmelden(client, name="gibtsnicht")
        falsch = await _anmelden(client, passwort="falsch-aber-lang-genug")

        assert unbekannt.status_code == falsch.status_code == 401
        assert unbekannt.json()["detail"] == falsch.json()["detail"]

    async def test_antwort_enthaelt_die_rechte(self, client: AsyncClient, benutzer) -> None:
        koerper = (await _anmelden(client)).json()

        assert koerper["rechte"] == {"probe": "nutzer"}

    async def test_passwort_steht_nirgends_in_der_antwort(
        self, client: AsyncClient, benutzer
    ) -> None:
        antwort = await _anmelden(client)

        assert PASSWORT not in antwort.text
        assert "passwort_hash" not in antwort.text


# --- Geschützte Endpunkte --------------------------------------------------


class TestZugriff:
    async def test_offener_endpunkt_braucht_nichts(self, client: AsyncClient) -> None:
        assert (await client.get("/probe/offen")).status_code == 200

    async def test_ohne_anmeldung_401(self, client: AsyncClient) -> None:
        antwort = await client.get("/probe/meins")

        assert antwort.status_code == 401
        assert "problem+json" in antwort.headers["content-type"]

    async def test_mit_anmeldung_erlaubt(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)

        antwort = await client.get("/probe/meins")

        assert antwort.status_code == 200
        assert antwort.json()["benutzer"] == "aaron"

    async def test_zu_niedrige_rolle_ergibt_403(self, client: AsyncClient, benutzer) -> None:
        # Angemeldet ja, aber nur 'nutzer' statt 'verwalter'.
        await _anmelden(client)

        antwort = await client.get("/probe/verwaltung")

        assert antwort.status_code == 403
        assert antwort.json()["benoetigt"] == "verwalter"

    async def test_hoehere_rolle_deckt_die_niedrigere(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)

        assert (await client.get("/probe/lesen")).status_code == 200

    async def test_recht_fuer_ein_anderes_artefakt_hilft_nicht(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        """Der Kern des Modells: wer StaffelPilot verwaltet, kommt damit nicht
        an die Geräte im Haus."""
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.entziehe_recht(sitzung, benutzer.id, "probe")
            await auth_speicher.setze_recht(sitzung, benutzer.id, "woanders", Rolle.VERWALTER)

        await _anmelden(client)

        assert (await client.get("/probe/lesen")).status_code == 403

    async def test_erfundenes_cookie_wird_abgelehnt(self, client: AsyncClient) -> None:
        client.cookies.set(COOKIE, "ausgedacht")

        assert (await client.get("/probe/meins")).status_code == 401


# --- Sitzungen -------------------------------------------------------------


class TestSitzungen:
    async def test_token_liegt_nur_gehasht_in_der_datenbank(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        # Ein Datenbankabzug soll keine lebenden Sitzungen enthalten.
        antwort = await _anmelden(client)
        token = antwort.cookies[COOKIE]

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            eintraege = (await sitzung.execute(select(Sitzung))).scalars().all()

        assert len(eintraege) == 1
        assert eintraege[0].token_hash != token
        assert token not in eintraege[0].token_hash

    async def test_abmelden_loescht_die_sitzung(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        await _anmelden(client)

        antwort = await client.post("/auth/abmelden")

        assert antwort.status_code == 204
        assert (await client.get("/probe/meins")).status_code == 401

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            assert (await sitzung.execute(select(Sitzung))).scalars().all() == []

    async def test_abgelaufene_sitzung_wird_abgewiesen(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        await _anmelden(client)

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            eintrag = (await sitzung.execute(select(Sitzung))).scalar_one()
            eintrag.laeuft_ab = datetime.now(UTC) - timedelta(minutes=1)

        assert (await client.get("/probe/meins")).status_code == 401

    async def test_aufraeumen_entfernt_nur_abgelaufene(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        await _anmelden(client)
        _, kontext = app_und_kontext

        async with kontext.db.session() as sitzung:
            assert await auth_speicher.raeume_abgelaufene_auf(sitzung) == 0
            eintrag = (await sitzung.execute(select(Sitzung))).scalar_one()
            eintrag.laeuft_ab = datetime.now(UTC) - timedelta(minutes=1)

        async with kontext.db.session() as sitzung:
            assert await auth_speicher.raeume_abgelaufene_auf(sitzung) == 1

    async def test_ich_nennt_benutzer_und_rechte(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)

        koerper = (await client.get("/auth/ich")).json()

        assert koerper["anzeigename"] == "Aaron M."
        assert koerper["rechte"] == {"probe": "nutzer"}


# --- Passwort ändern -------------------------------------------------------


class TestPasswortAendern:
    async def test_aendert_das_passwort(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)
        neu = "ganz-anderes-langes-passwort"

        antwort = await client.post(
            "/auth/passwort", json={"altes_passwort": PASSWORT, "neues_passwort": neu}
        )

        assert antwort.status_code == 204
        client.cookies.clear()
        assert (await _anmelden(client, passwort=neu)).status_code == 200
        assert (await _anmelden(client, passwort=PASSWORT)).status_code == 401

    async def test_die_eigene_sitzung_bleibt(self, client: AsyncClient, benutzer) -> None:
        """Wer gerade sein Passwort geändert hat, sitzt davor und hat sich
        ausgewiesen. Ihn hinauszuwerfen hieße, ihn nach einem erzwungenen
        Erstwechsel auf die Anmeldeseite zu schicken."""
        await _anmelden(client)

        await client.post(
            "/auth/passwort",
            json={"altes_passwort": PASSWORT, "neues_passwort": "ganz-anderes-langes-passwort"},
        )

        assert (await client.get("/auth/ich")).status_code == 200

    async def test_alle_anderen_geraete_fliegen_raus(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        """Wer das Passwort ändert, tut das häufig genau deshalb - eine
        weiterlaufende fremde Sitzung wäre dann fatal."""
        app, kontext = app_und_kontext
        await _anmelden(client)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as anderes_geraet:
            await _anmelden(anderes_geraet)
            assert (await anderes_geraet.get("/auth/ich")).status_code == 200

            await client.post(
                "/auth/passwort",
                json={"altes_passwort": PASSWORT, "neues_passwort": "ganz-anderes-langes-passwort"},
            )

            assert (await anderes_geraet.get("/auth/ich")).status_code == 401

        async with kontext.db.session() as sitzung:
            uebrig = (await sitzung.execute(select(Sitzung))).scalars().all()
            assert len(uebrig) == 1

    async def test_falsches_altes_passwort_aendert_nichts(
        self, client: AsyncClient, benutzer
    ) -> None:
        await _anmelden(client)

        antwort = await client.post(
            "/auth/passwort",
            json={"altes_passwort": "stimmt-nicht-ganz", "neues_passwort": "neues-langes-passwort"},
        )

        assert antwort.status_code == 401
        assert (await _anmelden(client)).status_code == 200

    async def test_untaugliches_neues_passwort_wird_abgelehnt(
        self, client: AsyncClient, benutzer
    ) -> None:
        await _anmelden(client)

        antwort = await client.post(
            "/auth/passwort", json={"altes_passwort": PASSWORT, "neues_passwort": "kurz"}
        )

        assert antwort.status_code == 422


# --- Benutzerverwaltung ----------------------------------------------------


class TestBenutzer:
    async def test_doppelter_name_wird_abgelehnt(self, benutzer, app_und_kontext) -> None:
        _, kontext = app_und_kontext

        with pytest.raises(Exception, match="vergeben"):
            async with kontext.db.session() as sitzung:
                await auth_speicher.lege_benutzer_an(sitzung, "AARON", PASSWORT)

    async def test_deaktiviertes_konto_kommt_nicht_rein(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            geladen = await auth_speicher.finde_benutzer(sitzung, "aaron")
            geladen.aktiv = False

        assert (await _anmelden(client)).status_code == 401

    async def test_sperren_beendet_die_laufende_sitzung(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        """Ohne das Beenden waere die Sperre bis zum Ablauf der Sitzung
        wirkungslos - bis zu vierzehn Tage."""
        _, kontext = app_und_kontext
        await _anmelden(client)
        assert (await client.get("/auth/ich")).status_code == 200

        async with kontext.db.session() as sitzung:
            geladen = await auth_speicher.finde_benutzer(sitzung, "aaron")
            geladen.aktiv = False
            await auth_speicher.melde_ueberall_ab(sitzung, geladen.id)

        assert (await client.get("/auth/ich")).status_code == 401

    async def test_loeschen_nimmt_rechte_und_sitzungen_mit(
        self, client: AsyncClient, benutzer, app_und_kontext
    ) -> None:
        """Cascade, nicht Handarbeit: eine verwaiste Sitzung waere ein
        gueltiges Token ohne Konto dahinter."""
        _, kontext = app_und_kontext
        await _anmelden(client)

        async with kontext.db.session() as sitzung:
            geladen = await auth_speicher.finde_benutzer(sitzung, "aaron")
            await sitzung.delete(geladen)

        async with kontext.db.session() as sitzung:
            assert await auth_speicher.finde_benutzer(sitzung, "aaron") is None
            uebrig = await sitzung.execute(select(Sitzung))
            assert uebrig.scalars().all() == []

        assert (await client.get("/auth/ich")).status_code == 401

    async def test_recht_setzen_ist_idempotent(self, benutzer, app_und_kontext) -> None:
        _, kontext = app_und_kontext

        async with kontext.db.session() as sitzung:
            await auth_speicher.setze_recht(sitzung, benutzer.id, "probe", Rolle.VERWALTER)
            await auth_speicher.setze_recht(sitzung, benutzer.id, "probe", Rolle.LESER)

        async with kontext.db.session() as sitzung:
            geladen = await auth_speicher.finde_benutzer(sitzung, "aaron")
            assert auth_speicher.rechte_von(geladen) == {"probe": Rolle.LESER}


class TestVerwalterSchutz:
    """Ueber die Kommandozeile handelt niemand als jemand - der Selbstschutz
    des Verwaltungs-Artefakts greift hier also nicht. Uebrig bleibt die
    Zaehlung, und die muss halten."""

    async def test_zaehlt_nur_verwalter_der_verwaltung(self, benutzer, app_und_kontext) -> None:
        from homepi_core.auth import VERWALTUNG

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            assert await auth_speicher.zaehle_verwalter(sitzung) == 0

            await auth_speicher.setze_recht(sitzung, benutzer.id, "probe", Rolle.VERWALTER)
            assert await auth_speicher.zaehle_verwalter(sitzung) == 0

            await auth_speicher.setze_recht(sitzung, benutzer.id, VERWALTUNG, Rolle.VERWALTER)
            assert await auth_speicher.zaehle_verwalter(sitzung) == 1

    async def test_eine_niedrigere_rolle_zaehlt_nicht(self, benutzer, app_und_kontext) -> None:
        from homepi_core.auth import VERWALTUNG

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.setze_recht(sitzung, benutzer.id, VERWALTUNG, Rolle.NUTZER)

            assert await auth_speicher.zaehle_verwalter(sitzung) == 0
            assert not await auth_speicher.ist_verwalter(sitzung, benutzer.id)

    async def test_ein_gesperrtes_konto_zaehlt_weiter(self, benutzer, app_und_kontext) -> None:
        """Sonst liesse sich die Ersteinrichtung wieder oeffnen, indem man den
        letzten Verwalter sperrt."""
        from homepi_core.auth import VERWALTUNG

        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            await auth_speicher.setze_recht(sitzung, benutzer.id, VERWALTUNG, Rolle.VERWALTER)
            geladen = await auth_speicher.finde_benutzer(sitzung, "aaron")
            assert geladen is not None
            geladen.aktiv = False

        async with kontext.db.session() as sitzung:
            assert await auth_speicher.zaehle_verwalter(sitzung) == 1
            assert not await auth_speicher.einrichtung_noetig(sitzung)


# --- Darstellung je Konto ----------------------------------------------------


class TestDarstellung:
    """Farbschema, Grundfarbe und Bewegung gehoeren dem Konto: Wer sich auf
    dem Handy anmeldet, sieht dieselbe Seite wie am Rechner."""

    async def test_ohne_anmeldung_gibt_es_keine(self, client: AsyncClient) -> None:
        assert (await client.get("/auth/darstellung")).status_code == 401

    async def test_ein_neues_konto_hat_noch_keine(self, client: AsyncClient, benutzer) -> None:
        # null und nicht die Voreinstellung: Die Oberflaeche soll dann die
        # Wahl aus dem Browser ins Konto uebernehmen, statt sie mit
        # "System" zu ueberschreiben.
        await _anmelden(client)

        antwort = await client.get("/auth/darstellung")

        assert antwort.status_code == 200
        assert antwort.json() is None

    async def test_merkt_sie_sich_ueber_die_sitzung_hinaus(
        self, client: AsyncClient, benutzer
    ) -> None:
        await _anmelden(client)
        wahl = {"thema": "dunkel", "grund": "moos", "bewegung_reduziert": True}

        assert (await client.put("/auth/darstellung", json=wahl)).status_code == 200
        client.cookies.clear()
        await _anmelden(client)

        assert (await client.get("/auth/darstellung")).json() == wahl

    async def test_ueberschreibt_die_alte(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)
        await client.put(
            "/auth/darstellung",
            json={"thema": "dunkel", "grund": "moos", "bewegung_reduziert": True},
        )

        await client.put(
            "/auth/darstellung",
            json={"thema": "hell", "grund": "nocturne", "bewegung_reduziert": False},
        )

        assert (await client.get("/auth/darstellung")).json()["thema"] == "hell"

    async def test_nimmt_kein_unbekanntes_thema(self, client: AsyncClient, benutzer) -> None:
        await _anmelden(client)

        antwort = await client.put(
            "/auth/darstellung",
            json={"thema": "lila", "grund": "nocturne", "bewegung_reduziert": False},
        )

        assert antwort.status_code == 422

    async def test_geht_auch_vor_dem_passwortwechsel(
        self, client: AsyncClient, app_und_kontext
    ) -> None:
        # Wer mit dem Startpasswort ankommt, sitzt vor genau dieser Seite -
        # und soll sie dabei schon dunkel stellen koennen.
        _, kontext = app_und_kontext
        async with kontext.db.session() as sitzung:
            neu = await auth_speicher.lege_benutzer_an(sitzung, "neu", PASSWORT, "Neu")
            neu.passwort_wechseln = True
            await sitzung.commit()
        await _anmelden(client, name="neu")

        antwort = await client.put(
            "/auth/darstellung",
            json={"thema": "dunkel", "grund": "nocturne", "bewegung_reduziert": False},
        )

        assert antwort.status_code == 200
