import type { SchiffeSicht, SpielInfo, Tischstand } from "./api";

export const SPIELE: SpielInfo[] = [
  {
    kennung: "schiffe",
    titel: "Schiffe versenken",
    beschreibung: "Flotte verdeckt aufstellen, abwechselnd schießen.",
    ziel: "Die ganze Flotte des anderen versenken.",
    ablauf: ["Beide stellen gleichzeitig auf.", "Wer trifft, darf noch einmal."],
    gemeinsam: false,
    modus: "duell",
    familie: "brett",
  },
];

export const FLOTTE = [
  ["Träger", 5],
  ["Schlachtschiff", 4],
  ["Kreuzer", 3],
  ["U-Boot", 3],
  ["Zerstörer", 2],
] as const;

export function flotte(rest: { versenkt?: boolean; gesetzt?: boolean | null } = {}) {
  return FLOTTE.map(([name, laenge]) => ({
    name,
    laenge,
    versenkt: rest.versenkt ?? false,
    gesetzt: rest.gesetzt === undefined ? null : rest.gesetzt,
  }));
}

export function schiffe(rest: Partial<SchiffeSicht> = {}): SchiffeSicht {
  return {
    spiel: "schiffe",
    phase: "aufstellen",
    groesse: 10,
    felder: [
      { schiffe: [], schuesse: [] },
      { schiffe: [], schuesse: [] },
    ],
    flotten: [flotte({ gesetzt: false }), flotte()],
    bereit: [false, false],
    dran: null,
    letzter_schuss: null,
    ...rest,
  };
}

export function tisch(rest: Partial<Tischstand> = {}): Tischstand {
  return {
    code: "ABC23",
    sitze: [
      { nummer: 1, name: "Aaron", verbunden: true },
      { nummer: 2, name: "Lisa", verbunden: true },
    ],
    mein_sitz: 1,
    spiel: null,
    gemeinsam: false,
    partie_nummer: 0,
    partie: null,
    am_zug: [],
    ergebnis: null,
    bilanz: { siege: [0, 0], remis: 0, partien: 0 },
    ...rest,
  };
}
