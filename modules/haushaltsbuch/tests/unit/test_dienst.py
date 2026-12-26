"""Die Rechnungen des Haushaltsbuchs - ohne Datenbank, in Millisekunden.

Die Zahlen in den Abnahmetests unten stammen aus der Tabelle, die dieses
Artefakt abloest. Sie sind die eigentliche Pruefung: alles andere kann richtig
sein und trotzdem einen Monatsbeitrag falsch ausrechnen.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from homepi_haushaltsbuch import dienst
from homepi_haushaltsbuch.dienst import (
    AnteilOhneGewicht,
    KategorieSicht,
    KontoSicht,
    PersonSicht,
    PostenSicht,
)
from homepi_haushaltsbuch.schemas import Flussbild, Knoten, PersonBilanz


def euro(wert: str) -> Decimal:
    return Decimal(wert)


# ----------------------------------------------------------- Monatsrate


def test_monatlicher_posten_ist_seine_eigene_rate() -> None:
    assert dienst.monatsrate(euro("31.90"), 1) == euro("31.90")


def test_jaehrlicher_posten_wird_auf_zwoelf_monate_verteilt() -> None:
    # 169 / 12 = 14,0833 - aufgerundet, siehe naechster Test.
    assert dienst.monatsrate(euro("169.00"), 12) == euro("14.09")


def test_die_rate_wird_aufgerundet_und_nicht_kaufmaennisch() -> None:
    assert dienst.monatsrate(euro("549.09"), 12) == euro("45.76")


def test_zwoelf_raten_decken_die_abbuchung_immer() -> None:
    """Der eigentliche Zweck des Aufrundens.

    Kaufmaennisch gerundet fehlten bei 169 Euro vier Cent - und zwar genau in
    dem Monat, in dem die Bank zugreift.
    """
    for jahresbetrag in ("169.00", "549.09", "104.00", "0.07", "1133.47"):
        rate = dienst.monatsrate(euro(jahresbetrag), 12)
        assert rate * 12 >= euro(jahresbetrag), jahresbetrag


# ---------------------------------------------------------- Faelligkeit


def test_monatlich_ist_in_jedem_monat_faellig() -> None:
    assert dienst.faelligkeiten(1, 1) == (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)


def test_quartal_ab_februar_trifft_februar_mai_august_november() -> None:
    assert dienst.faelligkeiten(3, 2) == (2, 5, 8, 11)


def test_jaehrlich_trifft_genau_einen_monat() -> None:
    assert dienst.faelligkeiten(12, 1) == (1,)


@pytest.mark.parametrize(
    ("intervall", "faellig_ab", "monat", "erwartet"),
    [
        # Jaehrlich im Januar, jetzt ist November: zehnmal eingezahlt.
        (12, 1, 11, 10),
        # Jaehrlich im Maerz, jetzt November: achtmal.
        (12, 3, 11, 8),
        # Quartalsweise ab Februar - November ist selbst ein Abbuchungsmonat.
        (3, 2, 11, 0),
        (3, 2, 12, 1),
        # Monatlich: es wird nie etwas zurueckgelegt.
        (1, 1, 7, 0),
    ],
)
def test_monate_seit_der_letzten_abbuchung(
    intervall: int, faellig_ab: int, monat: int, erwartet: int
) -> None:
    assert dienst.monate_seit_faelligkeit(intervall, faellig_ab, monat) == erwartet


def test_ruecklagenstand_ist_rate_mal_vergangene_monate() -> None:
    # Amazon Music: 169,00 im Maerz, im November liegen acht Raten bereit.
    assert dienst.ruecklagenstand(euro("169.00"), 12, 3, 11) == euro("112.72")


def test_im_abbuchungsmonat_ist_die_ruecklage_aufgebraucht() -> None:
    assert dienst.ruecklagenstand(euro("549.09"), 12, 1, 1) == euro("0.00")


# ------------------------------------------------------------- Aufteilen


def test_halbe_halbe() -> None:
    assert dienst.aufteilen(euro("200.00"), [1, 1]) == [euro("100.00"), euro("100.00")]


def test_verhaeltnis_eins_zu_zwei() -> None:
    assert dienst.aufteilen(euro("600.00"), [1, 2]) == [euro("200.00"), euro("400.00")]


def test_ein_nicht_teilbarer_betrag_geht_trotzdem_voll_auf() -> None:
    """Der Restcent muss irgendwohin - sonst fehlt er auf dem Konto."""
    teile = dienst.aufteilen(euro("1133.47"), [1, 2])

    assert sum(teile) == euro("1133.47")
    assert teile == [euro("377.82"), euro("755.65")]


def test_drei_drittel_summieren_sich_zum_ganzen() -> None:
    teile = dienst.aufteilen(euro("100.00"), [1, 1, 1])

    assert sum(teile) == euro("100.00")
    assert teile == [euro("33.34"), euro("33.33"), euro("33.33")]


def test_ohne_gewicht_laesst_sich_nichts_aufteilen() -> None:
    with pytest.raises(AnteilOhneGewicht):
        dienst.aufteilen(euro("10.00"), [])


# --------------------------------------------------------- Der Monatsplan
#
# Ein kleiner, vollstaendiger Haushalt. Die Zahlen sind so gewaehlt, dass
# sich jede Behauptung im Kopf nachrechnen laesst.

AARON = PersonSicht(id=uuid.uuid4(), name="Aaron")
JESSI = PersonSicht(id=uuid.uuid4(), name="Jessi")

GEMEINSAM = KontoSicht(id=uuid.uuid4(), name="DKB1", art="verteiler", inhaber_id=None)
AARONS_KONTO = KontoSicht(id=uuid.uuid4(), name="CON1", art="verteiler", inhaber_id=AARON.id)
JESSIS_KONTO = KontoSicht(id=uuid.uuid4(), name="SPK", art="verteiler", inhaber_id=JESSI.id)

WOHNEN = KategorieSicht(id=uuid.uuid4(), name="Wohnen", zaehlt_als_sparen=False)
ANLAGE = KategorieSicht(id=uuid.uuid4(), name="Investments", zaehlt_als_sparen=True)
KONSUM = KategorieSicht(id=uuid.uuid4(), name="Konsum", zaehlt_als_sparen=False)


def posten(
    name: str,
    art: str,
    betrag: str,
    konto: KontoSicht,
    *,
    kategorie: KategorieSicht | None = None,
    intervall: int = 1,
    faellig_ab: int = 1,
    variabel: bool = False,
    aktiv: bool = True,
    anteile: dict[uuid.UUID, int] | None = None,
    anlage_gewicht: int | None = None,
) -> PostenSicht:
    return PostenSicht(
        id=uuid.uuid4(),
        name=name,
        art=art,
        betrag=Decimal(betrag),
        intervall_monate=intervall,
        faelligkeitsmonat=faellig_ab,
        abbuchungstag=1,
        konto_id=konto.id,
        kategorie_id=kategorie.id if kategorie else None,
        variabel=variabel,
        aktiv=aktiv,
        anteile=tuple((person, gewicht) for person, gewicht in (anteile or {}).items()),
        anlage_gewicht=anlage_gewicht,
    )


HAUSHALT = [
    posten("Sold Aaron", "einnahme", "3000.00", AARONS_KONTO),
    posten("Sold Jessi", "einnahme", "1500.00", JESSIS_KONTO),
    # Gemeinsam, 1:2 zu Aarons Lasten.
    posten(
        "Miete",
        "ausgabe",
        "900.00",
        GEMEINSAM,
        kategorie=WOHNEN,
        anteile={JESSI.id: 1, AARON.id: 2},
    ),
    # Gemeinsam, jaehrlich im Januar, halbe-halbe.
    posten(
        "Kfz-Versicherung",
        "ausgabe",
        "600.00",
        GEMEINSAM,
        kategorie=WOHNEN,
        intervall=12,
        faellig_ab=1,
        anteile={JESSI.id: 1, AARON.id: 1},
    ),
    # Nur Aaron.
    posten("MSCI World", "ausgabe", "500.00", AARONS_KONTO, kategorie=ANLAGE),
    posten("Variabel", "ausgabe", "100.00", AARONS_KONTO, kategorie=KONSUM, variabel=True),
]

KONTEN = [GEMEINSAM, AARONS_KONTO, JESSIS_KONTO]
KATEGORIEN = [WOHNEN, ANLAGE, KONSUM]
PERSONEN = [AARON, JESSI]


def bilanz(name: str, monat: int = 6) -> PersonBilanz:
    plan = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=monat)
    return next(p for p in plan.personen if p.name == name)


def test_einnahmen_stehen_bei_der_person_der_das_konto_gehoert() -> None:
    assert bilanz("Aaron").einnahmen == euro("3000.00")
    assert bilanz("Jessi").einnahmen == euro("1500.00")


def test_gemeinsame_kosten_landen_nach_gewicht_bei_den_personen() -> None:
    # Miete 900 im Verhaeltnis 1:2 und Kfz 600/12 = 50 halbe-halbe.
    assert bilanz("Jessi").einzahlung_gemeinschaft == euro("325.00")
    assert bilanz("Aaron").einzahlung_gemeinschaft == euro("625.00")


def test_die_einzahlungen_decken_den_bedarf_genau() -> None:
    plan = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=6)

    assert sum(p.einzahlung_gemeinschaft for p in plan.personen) == plan.gemeinschaft.bedarf


def test_eigene_ausgaben_bleiben_bei_der_person() -> None:
    assert bilanz("Aaron").eigene_ausgaben == euro("600.00")
    assert bilanz("Jessi").eigene_ausgaben == euro("0.00")


def test_sparen_zaehlt_nicht_zu_den_festen_kosten() -> None:
    aaron = bilanz("Aaron")

    # Fest sind nur die Gemeinschaftsanteile: Anlage und Variabel nicht.
    assert aaron.feste_kosten == euro("625.00")
    assert aaron.sparen == euro("500.00")
    assert aaron.variabel == euro("100.00")


def test_moeglich_ist_einkommen_minus_fester_kosten() -> None:
    assert bilanz("Aaron").moeglich == euro("2375.00")


def test_rest_bleibt_nach_allem_uebrig() -> None:
    # 3000 - 625 - 500 - 100
    assert bilanz("Aaron").rest == euro("1775.00")


def test_die_sparquote_ist_ein_prozentwert_mit_einer_nachkommastelle() -> None:
    # 500 von 3000
    assert bilanz("Aaron").sparquote == euro("16.7")


def test_ohne_einnahmen_ist_die_sparquote_null_und_kein_fehler() -> None:
    """Eine frisch angelegte Person hat noch kein Konto - das darf nicht
    durch eine Division durch null auffallen."""
    niemand = PersonSicht(id=uuid.uuid4(), name="Neu")

    plan = dienst.monatsplan([niemand], [], [], [], jahr=2026, monat=6)

    assert plan.personen[0].sparquote == euro("0.0")


def test_faellig_zeigt_nur_was_die_bank_in_diesem_monat_abbucht() -> None:
    januar = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=1)
    juni = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=6)

    assert "Kfz-Versicherung" in [z.name for z in januar.faellig]
    assert "Kfz-Versicherung" not in [z.name for z in juni.faellig]


def test_ruecklagen_fuehren_nur_die_unregelmaessigen_posten() -> None:
    plan = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=6)

    assert [z.name for z in plan.ruecklagen] == ["Kfz-Versicherung"]
    # Januar abgebucht, Juni: fuenf Raten zu 50.
    assert plan.ruecklagen_summe == euro("250.00")


def test_ein_gemeinsamer_posten_ohne_aufteilung_wird_benannt() -> None:
    verwaist = posten("Niemandes Sache", "ausgabe", "10.00", GEMEINSAM, kategorie=WOHNEN)

    plan = dienst.monatsplan(
        PERSONEN, KONTEN, KATEGORIEN, [*HAUSHALT, verwaist], jahr=2026, monat=6
    )

    assert plan.gemeinschaft.ohne_aufteilung == ["Niemandes Sache"]


def test_gemeinsame_einnahmen_mindern_den_bedarf() -> None:
    kindergeld = posten(
        "Kindergeld",
        "einnahme",
        "250.00",
        GEMEINSAM,
        anteile={JESSI.id: 1, AARON.id: 1},
    )

    plan = dienst.monatsplan(
        PERSONEN, KONTEN, KATEGORIEN, [*HAUSHALT, kindergeld], jahr=2026, monat=6
    )
    jessi = next(p for p in plan.personen if p.name == "Jessi")

    assert jessi.gutschrift_gemeinschaft == euro("125.00")
    assert plan.gemeinschaft.bedarf == euro("700.00")


def test_abgeschaltete_posten_kommen_nicht_vor() -> None:
    """Ein Posten, der pausiert, soll nicht geloescht werden muessen."""
    stillgelegt = posten("Alte Versicherung", "ausgabe", "99.00", AARONS_KONTO, aktiv=False)

    plan = dienst.monatsplan(
        PERSONEN, KONTEN, KATEGORIEN, [*HAUSHALT, stillgelegt], jahr=2026, monat=6
    )

    assert "Alte Versicherung" in [z.name for z in plan.alle]
    assert bilanz("Aaron").eigene_ausgaben == euro("600.00")


def test_ein_pausierter_posten_wird_weder_abgebucht_noch_angespart() -> None:
    """Sonst steht die gekuendigte Versicherung im Januar unter "faellig" und
    treibt das ganze Jahr die Ruecklage hoch, die niemand mehr braucht."""
    gekuendigt = posten(
        "Alter Hausrat", "ausgabe", "120.00", AARONS_KONTO, intervall=12, aktiv=False
    )
    haushalt = [*HAUSHALT, gekuendigt]

    januar = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, haushalt, jahr=2026, monat=1)
    juni = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, haushalt, jahr=2026, monat=6)

    assert "Alter Hausrat" not in [z.name for z in januar.faellig]
    assert "Alter Hausrat" not in [z.name for z in juni.ruecklagen]
    assert juni.ruecklagen_summe == euro("250.00")


def test_einnahmen_sind_weder_abbuchung_noch_ruecklage() -> None:
    """Das Gehalt kommt an, es geht nicht ab - und fuer ein Weihnachtsgeld
    legt niemand jeden Monat etwas zurueck."""
    weihnachtsgeld = posten("Weihnachtsgeld", "einnahme", "600.00", AARONS_KONTO, intervall=12)

    januar = dienst.monatsplan(
        PERSONEN, KONTEN, KATEGORIEN, [*HAUSHALT, weihnachtsgeld], jahr=2026, monat=1
    )
    juni = dienst.monatsplan(
        PERSONEN, KONTEN, KATEGORIEN, [*HAUSHALT, weihnachtsgeld], jahr=2026, monat=6
    )

    assert {z.art for z in januar.faellig} == {"ausgabe"}
    assert [z.name for z in juni.ruecklagen] == ["Kfz-Versicherung"]
    assert juni.ruecklagen_summe == euro("250.00")
    assert "Weihnachtsgeld" in [z.name for z in juni.alle]


def test_kategoriesummen_zaehlen_eigenes_und_anteiliges_zusammen() -> None:
    aaron = bilanz("Aaron")
    wohnen = next(k for k in aaron.nach_kategorie if k.kategorie == "Wohnen")

    # 600 Mietanteil + 25 Kfz-Anteil
    assert wohnen.betrag == euro("625.00")


# --------------------------------------------------------------- Flussbild
#
# Vier Stufen: Einnahmen -> ihre Summe -> Kategorien -> Posten. Wer wovon
# zahlt, steht im Monatsplan und NICHT hier: Solange jede Person einen Anteil
# an jedem Posten als eigenes Band zeichnete, kreuzte alles alles.


def _spalte(bild: Flussbild, ebene: int) -> list[Knoten]:
    return [k for k in bild.knoten if k.ebene == ebene]


def _kanten(bild: Flussbild) -> dict[tuple[str, str], Decimal]:
    name = {k.id: k.beschriftung for k in bild.knoten}
    return {(name[f.von], name[f.nach]): f.betrag for f in bild.fluesse}


def _geht_auf(bild: Flussbild) -> None:
    """Was in einen Knoten fliesst, steht an ihm - und fliesst wieder hinaus."""
    for knoten in bild.knoten:
        zu = [f.betrag for f in bild.fluesse if f.nach == knoten.id]
        ab = [f.betrag for f in bild.fluesse if f.von == knoten.id]
        for seite in (zu, ab):
            assert not seite or sum(seite) == knoten.betrag, knoten.beschriftung


def test_das_flussbild_hat_vier_stufen() -> None:
    bild = dienst.flussbild(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT)

    assert bild.ebenen == 4
    assert {k.art for k in _spalte(bild, 0)} == {"einnahme"}
    assert [k.art for k in _spalte(bild, 1)] == ["summe"]
    assert {k.art for k in _spalte(bild, 2)} == {"kategorie", "rest"}
    assert {k.art for k in _spalte(bild, 3)} == {"posten"}


def test_jeder_fluss_laeuft_genau_eine_stufe_weiter() -> None:
    """Kein Band laeuft an der Summe oder an einer Kategorie vorbei."""
    bild = dienst.flussbild(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT)
    ebene = {k.id: k.ebene for k in bild.knoten}

    assert all(ebene[f.nach] == ebene[f.von] + 1 for f in bild.fluesse)


def test_jeder_knoten_rechts_der_summe_hat_genau_eine_quelle() -> None:
    """Auch ein gemeinsamer Posten: Er haengt an seiner Kategorie, nicht an
    den beiden Personen, die ihn sich teilen."""
    bild = dienst.flussbild(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT)

    for knoten in bild.knoten:
        if knoten.ebene >= 2:
            assert len([f for f in bild.fluesse if f.nach == knoten.id]) == 1


def test_die_summe_traegt_alle_einnahmen_und_jede_stufe_geht_auf() -> None:
    bild = dienst.flussbild(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT)
    summe = _spalte(bild, 1)[0]

    assert summe.beschriftung == "Einnahmen gesamt"
    assert summe.betrag == sum(k.betrag for k in _spalte(bild, 0))
    assert summe.betrag == sum(k.betrag for k in _spalte(bild, 2))
    _geht_auf(bild)


def test_was_uebrig_bleibt_steht_als_letztes_neben_den_kategorien() -> None:
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "2000.00", AARONS_KONTO),
            posten("Miete", "ausgabe", "700.00", AARONS_KONTO, kategorie=WOHNEN),
        ],
    )

    rest = _spalte(bild, 2)[-1]
    assert (rest.art, rest.beschriftung, rest.betrag) == ("rest", "Bleibt übrig", euro("1300.00"))
    assert _kanten(bild)[("Einnahmen gesamt", "Bleibt übrig")] == euro("1300.00")


def test_ein_fehlbetrag_ist_eine_eigene_quelle() -> None:
    """Mehr Ausgaben als Einnahmen: Ohne diesen Knoten floesse aus der Summe
    mehr heraus als hinein, und niemand saehe, warum."""
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "2000.00", AARONS_KONTO),
            posten("Miete", "ausgabe", "2300.00", AARONS_KONTO, kategorie=WOHNEN),
        ],
    )

    fehlt = _spalte(bild, 0)[-1]
    summe = _spalte(bild, 1)[0]
    assert (fehlt.art, fehlt.beschriftung, fehlt.betrag) == (
        "fehlbetrag",
        "Fehlbetrag",
        euro("300.00"),
    )
    # Nicht "Einnahmen gesamt": 2300 sind hier nicht hereingekommen.
    assert (summe.beschriftung, summe.betrag) == ("Einnahmen + Fehlbetrag", euro("2300.00"))
    assert "rest" not in {k.art for k in bild.knoten}
    _geht_auf(bild)


def test_gehen_einnahmen_und_ausgaben_auf_gibt_es_weder_rest_noch_fehlbetrag() -> None:
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "700.00", AARONS_KONTO),
            posten("Miete", "ausgabe", "700.00", AARONS_KONTO, kategorie=WOHNEN),
        ],
    )

    assert {k.art for k in bild.knoten} == {"einnahme", "summe", "kategorie", "posten"}


def test_posten_ohne_kategorie_sammeln_sich_hinter_den_kategorien() -> None:
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "2000.00", AARONS_KONTO),
            posten("Miete", "ausgabe", "700.00", AARONS_KONTO, kategorie=WOHNEN),
            posten("Irgendwas", "ausgabe", "900.00", AARONS_KONTO),
        ],
    )

    assert [k.beschriftung for k in _spalte(bild, 2)] == [
        "Wohnen",
        "Ohne Kategorie",
        "Bleibt übrig",
    ]
    assert _kanten(bild)[("Ohne Kategorie", "Irgendwas")] == euro("900.00")


def test_ein_gemeinsamer_posten_ohne_aufteilung_faellt_nicht_heraus() -> None:
    """Der Monatsplan warnt vor ihm; abgebucht wird er trotzdem."""
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "2000.00", AARONS_KONTO),
            posten("Miete", "ausgabe", "700.00", GEMEINSAM, kategorie=WOHNEN),
        ],
    )

    assert _kanten(bild)[("Wohnen", "Miete")] == euro("700.00")
    assert _spalte(bild, 2)[-1].betrag == euro("1300.00")


def test_die_reihenfolge_folgt_der_spalte_davor() -> None:
    """Posten stehen in der Reihenfolge ihrer Kategorien - dann kreuzt nichts."""
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "3000.00", AARONS_KONTO),
            posten("Sold", "einnahme", "4000.00", JESSIS_KONTO),
            posten("Prämie", "einnahme", "100.00", AARONS_KONTO),
            posten("Kino", "ausgabe", "500.00", AARONS_KONTO, kategorie=KONSUM),
            posten("Strom", "ausgabe", "90.00", JESSIS_KONTO, kategorie=WOHNEN),
            posten("Buch", "ausgabe", "20.00", JESSIS_KONTO, kategorie=KONSUM),
            posten("Miete", "ausgabe", "800.00", AARONS_KONTO, kategorie=WOHNEN),
        ],
    )

    # Einnahmen bleiben je Person beisammen, die groesste zuerst.
    assert [k.beschriftung for k in _spalte(bild, 0)] == ["Gehalt", "Prämie", "Sold"]
    assert [k.beschriftung for k in _spalte(bild, 2)] == ["Wohnen", "Konsum", "Bleibt übrig"]
    assert [k.beschriftung for k in _spalte(bild, 3)] == ["Miete", "Strom", "Kino", "Buch"]


def test_gleiche_namen_sagen_wem_sie_gehoeren() -> None:
    """Zwei Balken "Gehalt" untereinander waeren nicht zu unterscheiden, seit
    kein Konto mehr dazwischensteht."""
    bild = dienst.flussbild(
        PERSONEN,
        KONTEN,
        KATEGORIEN,
        [
            posten("Gehalt", "einnahme", "3000.00", AARONS_KONTO),
            posten("Gehalt", "einnahme", "2000.00", JESSIS_KONTO),
            posten("Handy", "ausgabe", "30.00", AARONS_KONTO, kategorie=KONSUM),
            posten("Handy", "ausgabe", "20.00", GEMEINSAM, kategorie=KONSUM),
        ],
    )

    assert [k.beschriftung for k in _spalte(bild, 0)] == ["Gehalt (Aaron)", "Gehalt (Jessi)"]
    assert [k.beschriftung for k in _spalte(bild, 3)] == ["Handy (Aaron)", "Handy (gemeinsam)"]


def test_ohne_ausgaben_endet_das_bild_beim_rest() -> None:
    bild = dienst.flussbild(
        PERSONEN, KONTEN, KATEGORIEN, [posten("Gehalt", "einnahme", "10.00", AARONS_KONTO)]
    )

    assert bild.ebenen == 3
    assert [k.beschriftung for k in bild.knoten] == ["Gehalt", "Einnahmen gesamt", "Bleibt übrig"]


def test_ein_leerer_haushalt_ergibt_ein_leeres_bild() -> None:
    bild = dienst.flussbild([], [], [], [])

    assert bild.knoten == []
    assert bild.fluesse == []
    assert bild.ebenen == 0


# ------------------------------------------- Anlage aus dem Ueberschuss
#
# Ein Depot, das sich nicht auf einen Betrag festlegt, sondern auf einen
# Anteil an dem, was uebrig bleibt. Die Zahlen sind mit Absicht rund: 2000
# herein, 700 Miete, 300 bleiben als Puffer liegen - 1000 zum Anlegen, und
# die Gewichtung 10/50/30/10 macht daraus 100/500/300/100.

DEPOT = KategorieSicht(id=uuid.uuid4(), name="Depot", zaehlt_als_sparen=True)


def anleger(sockel: str = "300.00") -> PersonSicht:
    return PersonSicht(id=AARON.id, name="Aaron", sockel=Decimal(sockel))


def etfs(*gewichte: int) -> list[PostenSicht]:
    return [
        posten(
            f"ETF {nummer}",
            "ausgabe",
            "0.00",
            AARONS_KONTO,
            kategorie=DEPOT,
            anlage_gewicht=gewicht,
        )
        for nummer, gewicht in enumerate(gewichte, start=1)
    ]


def anlageplan(
    *,
    einkommen: str = "2000.00",
    miete: str = "700.00",
    sockel: str = "300.00",
    gewichte: tuple[int, ...] = (10, 50, 30, 10),
    weitere: list[PostenSicht] | None = None,
) -> tuple[list[PersonSicht], list[PostenSicht]]:
    alle = [
        posten("Gehalt", "einnahme", einkommen, AARONS_KONTO),
        posten("Miete", "ausgabe", miete, AARONS_KONTO, kategorie=WOHNEN),
        *etfs(*gewichte),
        *(weitere or []),
    ]
    return [anleger(sockel)], alle


def anlagezeilen(personen: list[PersonSicht], alle: list[PostenSicht]) -> dict[str, Decimal]:
    plan = dienst.monatsplan(personen, KONTEN, [*KATEGORIEN, DEPOT], alle, jahr=2026, monat=6)
    return {z.name: z.monatsrate for z in plan.alle if z.name.startswith("ETF")}


def test_die_gewichtung_verteilt_was_ueber_dem_sockel_bleibt() -> None:
    """Der Fall aus der Aufgabe: 10/50/30/10 auf vier ETFs."""
    personen, alle = anlageplan()

    assert anlagezeilen(personen, alle) == {
        "ETF 1": euro("100.00"),
        "ETF 2": euro("500.00"),
        "ETF 3": euro("300.00"),
        "ETF 4": euro("100.00"),
    }


def test_mehr_kosten_heissen_sofort_weniger_anlage() -> None:
    """Das ist der Zweck: der Betrag haengt an den Kosten, nicht an einer Zahl,
    die jemand nachpflegen muss."""
    personen, alle = anlageplan(miete="900.00")

    assert sum(anlagezeilen(personen, alle).values()) == euro("800.00")


def test_der_sockel_bleibt_liegen() -> None:
    personen, alle = anlageplan()
    plan = dienst.monatsplan(personen, KONTEN, [*KATEGORIEN, DEPOT], alle, jahr=2026, monat=6)
    aaron = next(p for p in plan.personen if p.name == "Aaron")

    assert aaron.anlage == euro("1000.00")
    assert aaron.rest == euro("300.00")


def test_ohne_ueberschuss_wird_nichts_angelegt() -> None:
    """Und erst recht nichts Negatives - ein ETF-Sparplan mit minus 200 Euro
    waere eine Abbuchung in die falsche Richtung."""
    personen, alle = anlageplan(miete="1900.00")

    assert set(anlagezeilen(personen, alle).values()) == {euro("0.00")}


def test_kein_cent_geht_beim_verteilen_verloren() -> None:
    personen, alle = anlageplan(einkommen="2000.07", gewichte=(1, 1, 1))
    zeilen = anlagezeilen(personen, alle)

    assert sum(zeilen.values()) == euro("1000.07")


def test_die_anlage_zaehlt_als_sparen() -> None:
    personen, alle = anlageplan()
    plan = dienst.monatsplan(personen, KONTEN, [*KATEGORIEN, DEPOT], alle, jahr=2026, monat=6)
    aaron = next(p for p in plan.personen if p.name == "Aaron")

    assert aaron.sparen == euro("1000.00")
    assert aaron.sparquote == Decimal("50.0")


def test_jede_person_legt_ihren_eigenen_ueberschuss_an() -> None:
    """Getrennte Toepfe: Jessis Depot haengt an Jessis Konto."""
    jessi = PersonSicht(id=JESSI.id, name="Jessi", sockel=Decimal("0.00"))
    jessis_etf = posten(
        "ETF Jessi", "ausgabe", "0.00", JESSIS_KONTO, kategorie=DEPOT, anlage_gewicht=1
    )
    personen, alle = anlageplan(weitere=[posten("Sold Jessi", "einnahme", "500.00", JESSIS_KONTO)])

    plan = dienst.monatsplan(
        [*personen, jessi], KONTEN, [*KATEGORIEN, DEPOT], [*alle, jessis_etf], jahr=2026, monat=6
    )
    zeilen = {z.name: z.monatsrate for z in plan.alle}

    assert zeilen["ETF Jessi"] == euro("500.00")
    assert zeilen["ETF 2"] == euro("500.00")


def test_ein_pausierter_anlageposten_bekommt_nichts() -> None:
    personen, alle = anlageplan(gewichte=(1,))
    pausiert = posten(
        "ETF ruht",
        "ausgabe",
        "0.00",
        AARONS_KONTO,
        kategorie=DEPOT,
        anlage_gewicht=1,
        aktiv=False,
    )

    zeilen = anlagezeilen(personen, [*alle, pausiert])

    assert zeilen["ETF 1"] == euro("1000.00")
    assert zeilen["ETF ruht"] == euro("0.00")


def test_eine_feste_ruecklage_geht_der_anlage_vor() -> None:
    """Was die Bank im Januar abbucht, steht nicht zur Anlage frei."""
    personen, alle = anlageplan(
        gewichte=(1,),
        weitere=[
            posten(
                "Kfz",
                "ausgabe",
                "1200.00",
                AARONS_KONTO,
                kategorie=WOHNEN,
                intervall=12,
                faellig_ab=1,
            )
        ],
    )

    assert anlagezeilen(personen, alle)["ETF 1"] == euro("900.00")


def test_ohne_anlageposten_rechnet_sich_nichts_anders() -> None:
    """Die Zusage fuer jeden bestehenden Haushalt."""
    vorher = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, HAUSHALT, jahr=2026, monat=6)

    assert vorher.personen[0].anlage == euro("0.00")
    assert vorher.personen[0].rest == euro("1775.00")


def test_das_flussbild_zeigt_die_anlage_mit_ihrem_betrag() -> None:
    """Sonst faellt ein Depot aus dem Bild, sobald es sich am Ueberschuss
    orientiert - sein Betrag steht ja nirgends."""
    personen, alle = anlageplan(gewichte=(1,))

    bild = dienst.flussbild(personen, KONTEN, [*KATEGORIEN, DEPOT], alle)
    knoten = {k.id: k for k in bild.knoten}
    zum_etf = [f for f in bild.fluesse if knoten[f.nach].beschriftung == "ETF 1"]

    assert [f.betrag for f in zum_etf] == [euro("1000.00")]


# ------------------------------------------------------------ Umbuchungen
#
# Was jede Person von ihrem Konto, auf dem das Geld ankommt, auf welches
# andere Konto ueberweisen muss. Frueher stand das nur als Kante im Sankey.


def umbuchungen(
    alle: list[PostenSicht],
    konten: list[KontoSicht] | None = None,
    personen: list[PersonSicht] | None = None,
) -> list[tuple[str, str | None, str, Decimal]]:
    plan = dienst.monatsplan(
        personen or PERSONEN,
        konten or KONTEN,
        [*KATEGORIEN, DEPOT],
        alle,
        jahr=2026,
        monat=6,
    )
    return [(u.person, u.von_konto, u.nach_konto, u.betrag) for u in plan.umbuchungen]


def test_jede_person_ueberweist_ihren_anteil_aufs_gemeinsame_konto() -> None:
    # Miete 900 im Verhaeltnis 1:2, Kfz 600 im Jahr halbe-halbe = 50 im Monat.
    assert umbuchungen(HAUSHALT) == [
        ("Aaron", "CON1", "DKB1", euro("625.00")),
        ("Jessi", "SPK", "DKB1", euro("325.00")),
    ]


def test_ein_verbrauchskonto_wird_vom_verteilerkonto_gefuellt() -> None:
    verbrauch = KontoSicht(id=uuid.uuid4(), name="CON2", art="verbrauch", inhaber_id=AARON.id)
    netflix = posten("Netflix", "ausgabe", "24.98", verbrauch, kategorie=KONSUM)

    assert ("Aaron", "CON1", "CON2", euro("24.98")) in umbuchungen(
        [*HAUSHALT, netflix], [*KONTEN, verbrauch]
    )


def test_gemeinsame_einnahmen_mindern_die_ueberweisung() -> None:
    """250 Kindergeld landen auf dem gemeinsamen Konto - so viel weniger muss hin."""
    kindergeld = posten(
        "Kindergeld",
        "einnahme",
        "250.00",
        GEMEINSAM,
        anteile={JESSI.id: 1, AARON.id: 1},
    )

    assert umbuchungen([*HAUSHALT, kindergeld]) == [
        ("Aaron", "CON1", "DKB1", euro("500.00")),
        ("Jessi", "SPK", "DKB1", euro("200.00")),
    ]


def test_zusammen_kommt_genau_der_bedarf_des_gemeinsamen_kontos_an() -> None:
    """Auf den Cent - auch bei Betraegen, die sich nicht glatt teilen lassen."""
    krumm = [
        *HAUSHALT,
        posten("Strom", "ausgabe", "100.01", GEMEINSAM, anteile={JESSI.id: 1, AARON.id: 2}),
        posten("Kindergeld", "einnahme", "255.00", GEMEINSAM, anteile={JESSI.id: 1, AARON.id: 1}),
    ]
    plan = dienst.monatsplan(PERSONEN, KONTEN, KATEGORIEN, krumm, jahr=2026, monat=6)

    assert sum(u.betrag for u in plan.umbuchungen) == plan.gemeinschaft.bedarf


def test_bleibt_auf_dem_gemeinsamen_konto_etwas_uebrig_geht_es_zurueck() -> None:
    """Der Monatsplan rechnet es jeder Person zu - dann muss es auch zu ihr."""
    alle = [
        posten("Kindergeld", "einnahme", "1000.00", GEMEINSAM, anteile={JESSI.id: 1, AARON.id: 1}),
        posten("Strom", "ausgabe", "200.00", GEMEINSAM, anteile={JESSI.id: 1, AARON.id: 1}),
    ]

    assert umbuchungen(alle) == [
        ("Aaron", "DKB1", "CON1", euro("400.00")),
        ("Jessi", "DKB1", "SPK", euro("400.00")),
    ]


def test_was_auf_einem_eigenen_konto_ueberbleibt_bleibt_dort() -> None:
    """Es gehoert der Person ohnehin - eine Rueckbuchung waere erfunden."""
    tagesgeld = KontoSicht(id=uuid.uuid4(), name="TG", art="sparen", inhaber_id=AARON.id)
    zinsen = posten("Zinsen", "einnahme", "5.00", tagesgeld)

    assert umbuchungen([zinsen], [*KONTEN, tagesgeld]) == []


def test_ein_gemeinsamer_posten_ohne_aufteilung_bucht_niemand_um() -> None:
    """Er steht im Monatsplan unter ohne_aufteilung - hier waere er geraten."""
    alle = [posten("Miete", "ausgabe", "900.00", GEMEINSAM, kategorie=WOHNEN)]

    assert umbuchungen(alle) == []


def test_ohne_eigenes_konto_bleibt_die_herkunft_offen() -> None:
    ohne_konto = [GEMEINSAM, AARONS_KONTO]
    alle = [posten("Miete", "ausgabe", "900.00", GEMEINSAM, anteile={JESSI.id: 1, AARON.id: 2})]

    assert umbuchungen(alle, ohne_konto) == [
        ("Aaron", "CON1", "DKB1", euro("600.00")),
        ("Jessi", None, "DKB1", euro("300.00")),
    ]


def test_ohne_verteilerkonto_ist_die_quelle_das_konto_mit_dem_einkommen() -> None:
    karte = KontoSicht(id=uuid.uuid4(), name="Karte", art="verbrauch", inhaber_id=JESSI.id)
    giro = KontoSicht(id=uuid.uuid4(), name="Giro", art="verbrauch", inhaber_id=JESSI.id)
    alle = [
        posten("Sold", "einnahme", "2000.00", giro),
        posten("Kino", "ausgabe", "30.00", karte, kategorie=KONSUM),
    ]

    assert umbuchungen(alle, [karte, giro]) == [("Jessi", "Giro", "Karte", euro("30.00"))]


def test_die_anlage_geht_mit_ihrem_betrag_aufs_depot() -> None:
    depot = KontoSicht(id=uuid.uuid4(), name="Depot", art="sparen", inhaber_id=AARON.id)
    alle = [
        posten("Gehalt", "einnahme", "2000.00", AARONS_KONTO),
        posten("Miete", "ausgabe", "700.00", AARONS_KONTO, kategorie=WOHNEN),
        posten("ETF", "ausgabe", "0.00", depot, kategorie=DEPOT, anlage_gewicht=1),
        posten("Alt", "ausgabe", "99.00", depot, kategorie=DEPOT, aktiv=False),
    ]

    assert umbuchungen(alle, [*KONTEN, depot], [anleger()]) == [
        ("Aaron", "CON1", "Depot", euro("1000.00"))
    ]


def test_jaehrliches_wird_monatlich_zurueckgelegt() -> None:
    """Wie im Monatsplan: die Rate, nicht die Abbuchung."""
    ruecklage = KontoSicht(id=uuid.uuid4(), name="RL", art="ruecklage", inhaber_id=AARON.id)
    kfz = posten("Kfz", "ausgabe", "169.00", ruecklage, kategorie=WOHNEN, intervall=12)

    assert umbuchungen([kfz], [*KONTEN, ruecklage]) == [("Aaron", "CON1", "RL", euro("14.09"))]
