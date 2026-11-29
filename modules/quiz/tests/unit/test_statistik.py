"""Themenbloecke und Statistik eines Abends - rein, ohne Datenbank."""

from __future__ import annotations

from homepi_quiz.statistik import (
    Ergebnis,
    Fragebild,
    block_ende,
    blockstand,
    bloecke,
    statistik,
)


def _f(nr: int, kategorie: str) -> Fragebild:
    return Fragebild(id=f"f{nr}", nummer=nr, text=f"Frage {nr}", kategorie=kategorie)


KATALOG = [
    _f(1, "Erdkunde"),
    _f(2, "erdkunde "),
    _f(3, "Natur"),
    _f(4, ""),
    _f(5, ""),
    _f(6, "Erdkunde"),
]
LEUTE = {"a": "Anna", "b": "Ben", "c": "Cem"}


def _e(frage: int, wer: str, punkte: int, richtig: bool | None = None) -> Ergebnis:
    return Ergebnis(
        frage_id=f"f{frage}",
        wer=wer,
        punkte=punkte,
        richtig=punkte > 0 if richtig is None else richtig,
    )


# ------------------------------------------------------------------ Bloecke


def test_bloecke_folgen_der_kategorie_in_katalogreihenfolge() -> None:
    teile = bloecke(KATALOG)
    assert [(b.titel, b.fragen) for b in teile] == [
        ("Erdkunde", ["f1", "f2"]),
        ("Natur", ["f3"]),
        ("Ohne Kategorie", ["f4", "f5"]),
        ("Erdkunde", ["f6"]),
    ]


def test_ohne_fragen_keine_bloecke() -> None:
    assert bloecke([]) == []


def test_blockstand_zaehlt_nur_die_fragen_des_blocks() -> None:
    block = bloecke(KATALOG)[0]
    stand = blockstand(
        block,
        erledigt={"f1", "f2", "f3"},
        ergebnisse=[_e(1, "a", 2), _e(2, "a", 1), _e(2, "b", 3), _e(3, "c", 9)],
        teilnehmer=LEUTE,
    )
    assert (stand.titel, stand.anzahl, stand.gespielt, stand.fertig) == ("Erdkunde", 2, 2, True)
    assert [(r.name, r.punkte, r.rang) for r in stand.rangliste] == [
        ("Anna", 3, 1),
        ("Ben", 3, 1),
        ("Cem", 0, 3),
    ]


def test_block_laeuft_noch() -> None:
    stand = blockstand(bloecke(KATALOG)[0], erledigt={"f1"}, ergebnisse=[], teilnehmer=LEUTE)
    assert (stand.gespielt, stand.fertig) == (1, False)


def test_block_ende_erst_wenn_alle_fragen_des_blocks_gespielt_sind() -> None:
    teile = bloecke(KATALOG)
    assert block_ende(teile, "f1", erledigt={"f1"}) is None
    assert block_ende(teile, "f2", erledigt={"f1", "f2"}) == teile[0]
    # Ein Block aus einer Frage endet mit ihr.
    assert block_ende(teile, "f3", erledigt={"f3"}) == teile[1]
    assert block_ende(teile, None, erledigt={"f1", "f2"}) is None
    assert block_ende(teile, "fx", erledigt={"fx"}) is None


# ------------------------------------------------------------------ Statistik


def test_quote_je_frage_und_gesamt() -> None:
    reihe = [KATALOG[0], KATALOG[2]]
    s = statistik(
        reihe,
        ergebnisse=[
            _e(1, "a", 2),
            _e(1, "b", 0),
            _e(1, "c", 0),
            _e(3, "a", 1),
            _e(3, "b", 1),
        ],
        teilnehmer=LEUTE,
    )
    assert [(q.nummer, q.richtig, q.antworten) for q in s.je_frage] == [(1, 1, 3), (3, 2, 2)]
    assert s.je_frage[0].quote == 1 / 3
    assert s.quote == 3 / 5
    assert s.schwerste is not None and s.schwerste.nummer == 1
    assert s.leichteste is not None and s.leichteste.nummer == 3


def test_unbewertete_antworten_zaehlen_nicht_in_die_quote() -> None:
    offen = Ergebnis(frage_id="f1", wer="a", punkte=0, richtig=None)
    s = statistik([KATALOG[0]], ergebnisse=[offen], teilnehmer=LEUTE)
    q = s.je_frage[0]
    assert (q.richtig, q.antworten, q.quote) == (0, 0, None)
    assert s.quote is None
    assert s.schwerste is None and s.leichteste is None


def test_nur_eine_frage_ist_nicht_schwerste_und_leichteste_zugleich() -> None:
    s = statistik([KATALOG[0]], ergebnisse=[_e(1, "a", 1)], teilnehmer=LEUTE)
    assert s.schwerste is not None
    assert s.leichteste is None


def test_punkteverlauf_je_teilnehmer() -> None:
    reihe = [KATALOG[2], KATALOG[0]]  # gespielt in dieser Reihenfolge
    s = statistik(
        reihe,
        ergebnisse=[_e(3, "a", 1), _e(1, "a", 2), _e(1, "b", 3)],
        teilnehmer=LEUTE,
    )
    assert s.verlauf == {"Anna": [1, 3], "Ben": [0, 3], "Cem": [0, 0]}


def test_ohne_gespielte_fragen() -> None:
    s = statistik([], ergebnisse=[], teilnehmer=LEUTE)
    assert s.je_frage == [] and s.quote is None
    assert s.verlauf == {"Anna": [], "Ben": [], "Cem": []}
