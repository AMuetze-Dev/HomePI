"""Die Fristgrenzen der Spielrechtspruefung - je ein Tag davor und danach.

Durch den ganzen Weg des Trainers: DFBnet-JSON -> `trainer.pruefen` ->
dieselben Regeldateien wie beim StaffelPilot. Eine Grenze, die hier um einen
Tag verrutscht, verrutscht dort auch - deshalb steht jede einzeln da.

    § 56 (1)    Pflichtspielrecht ab einem Datum (Wartefrist nach Wechsel)
    § 68 (2) a) Wartefrist 5 Tage nach einem Einsatz oben; der Folgetag ist Tag 1
    § 68 (2) b) Stammspieler: ab dem 5. Pflichtspiel oben, mindestens 50 %;
                hoechstens zwei duerfen eingesetzt werden
    § 68 (2) c) U23: am 1. Juli das 23. Lebensjahr noch nicht vollendet -
                ausser an den letzten vier Spieltagen
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from homepi_pruefdienst import katalog, trainer
from homepi_pruefdienst.regelwerk import vorlagen_ausrollen

SPIELTAG = dt.date(2026, 12, 13)  # ein Sonntag
EIGENE = "SV Muster 2"
OBEN = "SV Muster"


@pytest.fixture
def regelordner(tmp_path):
    ordner = tmp_path / "regeln"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()
    yield ordner
    katalog.zuruecksetzen()


def spieler(nummer: int, geboren: dt.date = dt.date(1995, 3, 1), **mehr: Any) -> dict[str, Any]:
    return {
        "playerId": f"P{nummer}",
        "firstName": "Spieler",
        "lastName": f"Nr{nummer}",
        "playerIdCardNumber": f"PASS{nummer}",
        "dateOfBirth": geboren.isoformat(),
        "jerseyNumber": str(nummer),
        "captain": nummer == 1,
        "playerPhoto": {"timestamp": "2024-08-01T10:00:00Z"},
        "eligibleForTeam": True,
        "eligibleForClub": True,
        "beginDateForCompetitiveMatches": "2020-07-01",
        **mehr,
    }


def einsatz(
    tag: dt.date, fuer: str = OBEN, spieltag: int = 1, wettbewerb: str = "Meisterschaft"
) -> dict[str, Any]:
    return {
        "matchId": f"{fuer}-{tag}",
        "kickoff": f"{tag}T15:00:00+01:00",
        "homeTeamName": fuer,
        "awayTeamName": "Gegner",
        "homeTeamId": "OBEN",
        "awayTeamId": "GEGNER",
        "teamId": "OBEN",
        "competitionTypeName": wettbewerb,
        "playedMinutesNormalized": 90,
        "matchDay": spieltag,
    }


def pruefen(
    regelordner,
    elf: list[dict[str, Any]],
    einsaetze: dict[str, list[dict[str, Any]]] | None = None,
    *,
    bank: list[dict[str, Any]] | None = None,
    spieltag: int = 10,
    spieltage: int = 26,
    tag: dt.date = SPIELTAG,
    hoehere: list[str] | None = None,
) -> set[tuple[str, str]]:
    abholung = trainer.Abholung(
        spiel={
            "kennung": "K",
            "heim": EIGENE,
            "gast": "FC Gast",
            "datum": tag.isoformat(),
            "uhrzeit": "14:00",
            "spieltag": spieltag,
            "spielklasse": "Kreisoberliga",
            "wettbewerb": "Meisterschaft",
        },
        mannschaften=[{"id": "EIGEN", "teamName": EIGENE}, {"id": "GAST", "teamName": "FC Gast"}],
        eigene_id="EIGEN",
        aufstellung={"lineUpPlayers": elf, "reservePlayers": bank or []},
        einsaetze={k: {"appearances": v} for k, v in (einsaetze or {}).items()},
    )
    mannschaft = {
        "name": EIGENE,
        "altersklasse": "maenner",
        "spieltage": spieltage,
        "hoehere": [OBEN] if hoehere is None else hoehere,
    }
    ergebnis = trainer.pruefen(abholung, mannschaft, regelordner)
    return {(b["regel"], b["person"]) for b in ergebnis["befunde"] if b["schwere"] != "hinweis"}


WARTEFRIST = ("stammspieler_wartefrist", "Nr5, Spieler")


# ── § 68 (2) a): Wartefrist ───────────────────────────────────────────────


class TestWartefrist:
    @pytest.mark.parametrize("tage", [1, 2, 3, 4, 5])
    def test_bis_einschliesslich_tag_fuenf_gesperrt(self, regelordner, tage: int) -> None:
        """Samstag oben gespielt: Sonntag ist Tag 1, Donnerstag Tag 5."""
        gefunden = pruefen(
            regelordner,
            [spieler(5)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=tage))]},
        )

        assert WARTEFRIST in gefunden

    @pytest.mark.parametrize("tage", [6, 7, 14])
    def test_ab_tag_sechs_frei(self, regelordner, tage: int) -> None:
        gefunden = pruefen(
            regelordner,
            [spieler(5)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=tage))]},
        )

        assert WARTEFRIST not in gefunden

    def test_am_selben_tag_keine_wartefrist(self, regelordner) -> None:
        """Das ist § 56 (6), nicht die Wartefrist."""
        gefunden = pruefen(regelordner, [spieler(5)], {"P5": [einsatz(SPIELTAG)]})

        assert WARTEFRIST not in gefunden

    def test_nur_einsaetze_fuer_die_hoehere_zaehlen(self, regelordner) -> None:
        gefunden = pruefen(
            regelordner,
            [spieler(5)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=2), fuer=EIGENE)]},
        )

        assert WARTEFRIST not in gefunden

    def test_auf_der_bank_vor_dem_spiel_auch(self, regelordner) -> None:
        gefunden = pruefen(
            regelordner,
            [spieler(1)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=2))]},
            bank=[spieler(5)],
        )

        assert WARTEFRIST in gefunden

    def test_ohne_hoehere_mannschaft_keine_wartefrist(self, regelordner) -> None:
        gefunden = pruefen(
            regelordner,
            [spieler(5)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=2))]},
            hoehere=[],
        )

        assert WARTEFRIST not in gefunden


# ── § 68 (2) c): U23 ──────────────────────────────────────────────────────


class TestU23:
    """Stichtag 1. Juli 2026 fuer die Saison 2026/27."""

    def _mit_geburtstag(self, regelordner, geboren: dt.date, **mehr: Any) -> set[tuple[str, str]]:
        return pruefen(
            regelordner,
            [spieler(5, geboren)],
            {"P5": [einsatz(SPIELTAG - dt.timedelta(days=2))]},
            **mehr,
        )

    def test_23_am_2_juli_ist_noch_u23(self, regelordner) -> None:
        assert WARTEFRIST not in self._mit_geburtstag(regelordner, dt.date(2003, 7, 2))

    def test_23_genau_am_1_juli_ist_nicht_mehr_u23(self, regelordner) -> None:
        """Am 1. Juli vollendet - also nicht mehr "noch nicht vollendet"."""
        assert WARTEFRIST in self._mit_geburtstag(regelordner, dt.date(2003, 7, 1))

    def test_im_fruehjahr_zaehlt_der_1_juli_des_vorjahres(self, regelordner) -> None:
        """Ein Spiel im Maerz 2027 gehoert zur Saison 2026/27: Stichtag
        bleibt der 1. Juli 2026, nicht 2027."""
        maerz = dt.date(2027, 3, 14)
        gefunden = pruefen(
            regelordner,
            [spieler(5, dt.date(2003, 7, 2))],
            {"P5": [einsatz(maerz - dt.timedelta(days=2))]},
            tag=maerz,
        )

        assert WARTEFRIST not in gefunden

    def test_bis_fuenf_spieltage_vor_schluss_gilt_die_ausnahme(self, regelordner) -> None:
        assert WARTEFRIST not in self._mit_geburtstag(
            regelordner, dt.date(2004, 1, 1), spieltag=22, spieltage=26
        )

    def test_an_den_letzten_vier_spieltagen_nicht(self, regelordner) -> None:
        assert WARTEFRIST in self._mit_geburtstag(
            regelordner, dt.date(2004, 1, 1), spieltag=23, spieltage=26
        )

    def test_ohne_saisonlaenge_gilt_die_ausnahme_und_es_steht_dabei(self, regelordner) -> None:
        gefunden = self._mit_geburtstag(regelordner, dt.date(2004, 1, 1), spieltag=25, spieltage=0)

        assert WARTEFRIST not in gefunden
        assert ("spieltage_unbekannt", "") in gefunden


# ── § 68 (2) b): Stammspieler ─────────────────────────────────────────────


def _oben(spiele: int, davon: int) -> list[dict[str, Any]]:
    """`davon` Einsaetze in `spiele` Spielen oben, alle laenger als die
    Wartefrist her."""
    return [
        einsatz(SPIELTAG - dt.timedelta(days=7 * (k + 2)), spieltag=spiele - k)
        for k in range(davon)
    ]


LIMIT = ("stammspieler_limit", "")


class TestStammspieler:
    def _drei(self, regelordner, spiele: int, davon: int) -> set[tuple[str, str]]:
        """Drei Spieler mit derselben Quote oben - einer zu viel, wenn sie
        als Stammspieler zaehlen (hoechstens zwei duerfen mitspielen)."""
        einsaetze = {f"P{n}": _oben(spiele, davon) for n in (5, 6, 7)}
        return pruefen(regelordner, [spieler(n) for n in (5, 6, 7)], einsaetze)

    def test_drei_von_fuenf_sind_stammspieler(self, regelordner) -> None:
        assert LIMIT in self._drei(regelordner, spiele=5, davon=3)

    def test_zwei_von_fuenf_sind_es_nicht(self, regelordner) -> None:
        assert LIMIT not in self._drei(regelordner, spiele=5, davon=2)

    def test_genau_die_haelfte_reicht(self, regelordner) -> None:
        assert LIMIT in self._drei(regelordner, spiele=6, davon=3)

    def test_vor_dem_fuenften_spiel_gibt_es_keine(self, regelordner) -> None:
        assert LIMIT not in self._drei(regelordner, spiele=4, davon=4)

    def test_zwei_stammspieler_sind_erlaubt(self, regelordner) -> None:
        einsaetze = {f"P{n}": _oben(6, 6) for n in (5, 6)}

        assert LIMIT not in pruefen(regelordner, [spieler(5), spieler(6), spieler(7)], einsaetze)

    def test_freundschaftsspiele_oben_zaehlen_nicht(self, regelordner) -> None:
        freundschaft = [
            einsatz(SPIELTAG - dt.timedelta(days=7 * (k + 2)), wettbewerb="Freundschaftsspiele")
            for k in range(6)
        ]
        einsaetze = {f"P{n}": freundschaft for n in (5, 6, 7)}

        assert LIMIT not in pruefen(regelordner, [spieler(n) for n in (5, 6, 7)], einsaetze)

    def test_u23_zaehlen_nicht_zur_obergrenze(self, regelordner) -> None:
        einsaetze = {f"P{n}": _oben(6, 6) for n in (5, 6, 7)}
        elf = [spieler(5), spieler(6), spieler(7, dt.date(2005, 1, 1))]

        assert LIMIT not in pruefen(regelordner, elf, einsaetze)

    def test_vor_dem_spiel_zaehlt_die_bank_mit(self, regelordner) -> None:
        einsaetze = {f"P{n}": _oben(6, 6) for n in (5, 6, 7)}

        assert LIMIT in pruefen(regelordner, [spieler(5), spieler(6)], einsaetze, bank=[spieler(7)])


# ── § 56 (1): Pflichtspielrecht ab einem Datum ────────────────────────────


class TestPflichtspielrecht:
    def _ab(self, regelordner, tag: dt.date) -> set[tuple[str, str]]:
        return pruefen(regelordner, [spieler(5, beginDateForCompetitiveMatches=tag.isoformat())])

    def test_am_spieltag_selbst_darf_er(self, regelordner) -> None:
        assert ("pflichtspielrecht_spaeter", "Nr5, Spieler") not in self._ab(regelordner, SPIELTAG)

    def test_einen_tag_spaeter_noch_nicht(self, regelordner) -> None:
        assert ("pflichtspielrecht_spaeter", "Nr5, Spieler") in self._ab(
            regelordner, SPIELTAG + dt.timedelta(days=1)
        )

    def test_kein_spielrecht_fuer_die_mannschaft(self, regelordner) -> None:
        assert ("spielrecht_fehlt", "Nr5, Spieler") in pruefen(
            regelordner, [spieler(5, eligibleForTeam=False)]
        )
