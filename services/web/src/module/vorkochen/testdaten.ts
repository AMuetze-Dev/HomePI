import type { Ablauf, Plan, Rezept, Stand } from "./api";

export function rezept(rest: Partial<Rezept> = {}): Rezept {
  return {
    id: "r1",
    name: "Linsen-Dal",
    art: "gericht",
    kueche: "indisch",
    beschreibung: "",
    status: "neu",
    portionen: 4,
    ertrag_faktor: 1,
    herkunft: "ki",
    zutaten: [{ zutat_id: "z1", name: "Linsen", gramm: 500, zugeordnet: true }],
    schritte: [
      { text: "Kochen.", geraet: "herd", aktiv_min: 5, passiv_min: 20, temperatur: null },
    ],
    naehrwerte: { kcal: 520, eiweiss: 28, fett: 9, kh: 70 },
    kosten: 1.2,
    dauer_min: 25,
    gut: 0,
    schlecht: 0,
    ...rest,
  };
}

export function plan(rest: Partial<Plan> = {}): Plan {
  return {
    id: "p1",
    kochtag: "2026-12-20",
    status: "entwurf",
    boxen: [
      {
        nummer: 1,
        tag: 1,
        person: "Kochender",
        probe: false,
        teile: [
          { art: "eiweiss", rezept_id: "e1", name: "Hähnchen", gramm: 180 },
          { art: "beilage", rezept_id: "b1", name: "Reis", gramm: 250 },
        ],
        naehrwerte: { kcal: 1180, eiweiss: 62, fett: 20, kh: 150 },
        kosten: 2.1,
        preise_fehlen: false,
      },
    ],
    gerichte: [
      {
        person: "Geniesserin",
        rezept_id: "r1",
        name: "Linsen-Dal",
        portionen: 5,
        probe: false,
        naehrwerte: { kcal: 520, eiweiss: 28, fett: 9, kh: 70 },
        kosten: 1.2,
        preise_fehlen: false,
      },
    ],
    luecken: [],
    einkauf: [
      {
        zutat_id: "z1",
        name: "Hähnchenbrust",
        gramm: 1800,
        packungen: 1,
        text: "Hähnchenbrust 2 kg",
        kosten: 10.69,
        vorrat: false,
      },
      {
        zutat_id: "z2",
        name: "Basmatireis",
        gramm: 600,
        packungen: 2,
        text: "Basmatireis 500 g",
        kosten: 3.0,
        vorrat: false,
      },
      {
        zutat_id: "z3",
        name: "Salz",
        gramm: 12,
        packungen: 1,
        text: "Salz 20 g",
        kosten: null,
        vorrat: true,
      },
    ],
    kosten_einkauf: 13.69,
    preise_fehlen: false,
    budget_woche: 138.46,
    dauer_min: 95,
    zeit_max_min: 120,
    schritt: 0,
    ...rest,
  };
}

export function stand(rest: Partial<Stand> = {}): Stand {
  return {
    eingerichtet: true,
    schluessel: true,
    plan: plan(),
    woche: null,
    bewerten: [],
    ideen: [],
    proben: [],
    auftraege: [],
    hindernis: null,
    bewaehrt: { eiweiss: 2, beilage: 2, gemuese: 2, sosse: 4, gericht: 2 },
    quelle_naehrwerte: "BLS",
    drucker: false,
    ...rest,
  };
}

export function ablauf(rest: Partial<Ablauf> = {}): Ablauf {
  return {
    schritte: [
      {
        nummer: 1,
        start: 0,
        uhr: "0:00",
        rezept_id: "e1",
        rezept: "Hähnchen",
        text: "Hähnchen würfeln und würzen.",
        geraet: "hand",
        temperatur: null,
        aktiv_min: 10,
        passiv_min: 0,
        timer_min: null,
        zutaten: ["Hähnchenbrust 1,8 kg"],
      },
      {
        nummer: 2,
        start: 10,
        uhr: "0:10",
        rezept_id: "e1",
        rezept: "Hähnchen",
        text: "Backen.",
        geraet: "ofen",
        temperatur: 200,
        aktiv_min: 2,
        passiv_min: 25,
        timer_min: 25,
        zutaten: [],
      },
    ],
    dauer_min: 37,
    packen: [
      {
        rezept_id: "e1",
        name: "Hähnchen",
        art: "eiweiss",
        geplant_g: 1350,
        gewogen_g: null,
        portionen: [180, 180],
      },
    ],
    schritt: 0,
    ...rest,
  };
}
