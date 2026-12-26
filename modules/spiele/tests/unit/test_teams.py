"""Schiffe im Team: zwei gegen zwei, reihum schießen."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.teams import TEAMSCHIFFE, TeamSchiffeZustand, mitglieder, team


def zug(z: TeamSchiffeZustand, sitz: int, **daten: Any) -> TeamSchiffeZustand:
    return TEAMSCHIFFE.ziehen(z, sitz, daten, random.Random(1))


def aufgestellt(beginner: int = 1) -> TeamSchiffeZustand:
    z = TEAMSCHIFFE.neu(beginner, random.Random(4))
    z = zug(z, 1, art="zufall")
    z = zug(z, 3, art="bereit")  # der Partner meldet für das Team
    z = zug(z, 4, art="zufall")
    z = zug(z, 2, art="bereit")
    return z


def test_teams_und_mitglieder() -> None:
    assert [team(p) for p in (1, 2, 3, 4)] == [1, 2, 1, 2]
    assert mitglieder(1) == (1, 3) and mitglieder(2) == (2, 4)
    assert TEAMSCHIFFE.modus == "teams"


def test_beide_im_team_stellen_dieselbe_flotte_auf() -> None:
    z = TEAMSCHIFFE.neu(1, random.Random(4))
    assert TEAMSCHIFFE.am_zug(z) == frozenset({1, 2, 3, 4})
    z = zug(z, 1, art="zufall")
    eins = TEAMSCHIFFE.sicht(z, 1)
    drei = TEAMSCHIFFE.sicht(z, 3)
    zwei = TEAMSCHIFFE.sicht(z, 2)
    assert eins.schiffe.felder == drei.schiffe.felder
    assert eins.schiffe.model_dump_json() != zwei.schiffe.model_dump_json()


def test_die_gegner_sehen_die_flotte_nicht() -> None:
    z = aufgestellt()
    eigene = TEAMSCHIFFE.sicht(z, 1).schiffe.felder[0]
    fremd = TEAMSCHIFFE.sicht(z, 2).schiffe.felder[0]
    tafel = TEAMSCHIFFE.sicht(z, None).schiffe.felder[0]
    assert eigene.schiffe and not fremd.schiffe and not tafel.schiffe


def _wasser(z: TeamSchiffeZustand, ziel_team: int) -> tuple[int, int]:
    seite = z.schiffe.seiten[ziel_team - 1]
    belegt = set()
    from homepi_spiele.regeln.schiffe import FLOTTE, felder

    for i, s in enumerate(seite.schiffe):
        if s is not None:
            belegt |= set(felder(s, FLOTTE[i][1]))
    return next(
        (x, y)
        for x in range(10)
        for y in range(10)
        if (x, y) not in belegt and (x, y) not in seite.beschossen
    )


def test_reihum_eins_zwei_drei_vier() -> None:
    z = aufgestellt(beginner=1)
    folge = []
    for _ in range(4):
        schuetze = TEAMSCHIFFE.sicht(z, None).schuetze
        assert schuetze is not None
        folge.append(schuetze)
        x, y = _wasser(z, 3 - team(schuetze))
        z = zug(z, schuetze, art="schuss", x=x, y=y)
    assert folge == [1, 2, 3, 4]


def test_der_partner_darf_nicht_fuer_den_schuetzen_schiessen() -> None:
    z = aufgestellt(beginner=1)
    with pytest.raises(Regelverstoss, match="Teampartner"):
        zug(z, 3, art="schuss", x=0, y=0)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="schuss", x=0, y=0)
    with pytest.raises(Regelverstoss, match="nicht mit"):
        zug(z, 5, art="schuss", x=0, y=0)


def test_treffer_heisst_derselbe_schiesst_nochmal() -> None:
    z = aufgestellt(beginner=1)
    from homepi_spiele.regeln.schiffe import FLOTTE, felder

    ziel = z.schiffe.seiten[1].schiffe[0]
    assert ziel is not None
    x, y = felder(ziel, FLOTTE[0][1])[0]
    z = zug(z, 1, art="schuss", x=x, y=y)
    assert TEAMSCHIFFE.sicht(z, None).schuetze == 1


def test_sieg_gehoert_dem_team() -> None:
    z = aufgestellt(beginner=1)
    from homepi_spiele.regeln.schiffe import FLOTTE, felder

    for i, s in enumerate(z.schiffe.seiten[1].schiffe):
        assert s is not None
        for x, y in felder(s, FLOTTE[i][1]):
            if TEAMSCHIFFE.ergebnis(z):
                break
            z = zug(z, 1, art="schuss", x=x, y=y)
    ergebnis = TEAMSCHIFFE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert TEAMSCHIFFE.am_zug(z) == frozenset()


# ------------------------------------------------- Brettspiele im Team

from homepi_spiele.regeln.teams import (  # noqa: E402
    TEAMBRETTER,
    TEAMVIER,
    TeamBrettZustand,
)


def bzug(z: TeamBrettZustand, sitz: int, spalte: int) -> TeamBrettZustand:
    return TEAMVIER.ziehen(z, sitz, {"art": "einwurf", "spalte": spalte}, random.Random(1))


def test_im_team_ziehen_die_partner_abwechselnd() -> None:
    z = TEAMVIER.neu(1, random.Random(1))
    assert TEAMVIER.am_zug(z) == frozenset({1})
    z = bzug(z, 1, 0)
    assert TEAMVIER.am_zug(z) == frozenset({2})
    z = bzug(z, 2, 1)
    assert TEAMVIER.am_zug(z) == frozenset({3})
    z = bzug(z, 3, 0)
    assert TEAMVIER.am_zug(z) == frozenset({4})
    z = bzug(z, 4, 1)
    assert TEAMVIER.am_zug(z) == frozenset({1})


def test_wer_nicht_an_der_reihe_ist_wird_abgelehnt() -> None:
    z = TEAMVIER.neu(1, random.Random(1))
    with pytest.raises(Regelverstoss, match="Teampartner"):
        bzug(z, 3, 0)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        bzug(z, 2, 0)


def test_beginnt_platz_zwei_beginnt_dessen_team() -> None:
    z = TEAMVIER.neu(2, random.Random(1))
    assert TEAMVIER.am_zug(z) == frozenset({2})


def test_die_sicht_ist_die_des_teams() -> None:
    z = bzug(TEAMVIER.neu(1, random.Random(1)), 1, 3)
    drei = TEAMVIER.sicht(z, 3)
    assert drei.spiel == "teambrett" and drei.team == 1 and drei.zieher == 2
    assert drei.innen["spiel"] == "vier" and drei.innen["dran"] == 2
    assert TEAMVIER.sicht(z, None).team is None


def test_das_team_gewinnt() -> None:
    z = TEAMVIER.neu(1, random.Random(1))
    for sitz, spalte in ((1, 0), (2, 1), (3, 0), (4, 1), (1, 0), (2, 1), (3, 0)):
        z = bzug(z, sitz, spalte)
    ergebnis = TEAMVIER.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert TEAMVIER.am_zug(z) == frozenset()
    assert TEAMVIER.sicht(z, 1).zieher is None


@pytest.mark.parametrize("spiel", TEAMBRETTER, ids=lambda s: s.kennung)
def test_jedes_teambrett_beginnt_und_hat_sichten(spiel: Any) -> None:
    assert spiel.modus == "teams" and spiel.familie == "brett"
    z = spiel.neu(1, random.Random(3))
    assert spiel.am_zug(z) == frozenset({1})
    for platz in (1, 2, 3, 4, None):
        assert spiel.sicht(z, platz).innen["spiel"] == spiel.innen.kennung
