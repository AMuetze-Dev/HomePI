import type { SchiffeSicht, SpielInfo, Tischstand } from "./api";

export const SPIELE: SpielInfo[] = [
  {
    kennung: "minenfeld",
    titel: "Minenfeld",
    beschreibung: "Felder aufdecken, ohne eine Mine zu treffen.",
    ziel: "Alle sicheren Felder aufdecken.",
    ablauf: ["Tippen deckt auf.", "Zahlen sagen, wie viele Minen daneben liegen."],
    gemeinsam: false,
    modus: "einzel",
    familie: "raten",
  },
  {
    kennung: "teamschiffe",
    titel: "Schiffe im Team",
    beschreibung: "Zwei Teams, zwei Flotten.",
    ziel: "Die Flotte des anderen Teams versenken.",
    ablauf: ["Platz 1 und 3 gegen 2 und 4.", "Reihum schießen."],
    gemeinsam: false,
    modus: "teams",
    familie: "brett",
  },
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

/** Ein Tisch, wie der Server ihn schickt. Mit einer Partie spielen - wenn
 * nichts anderes gesagt ist - Platz 1 und 2 ein Duell. */
export function tisch(rest: Partial<Tischstand> = {}): Tischstand {
  const laeuft = rest.partie !== undefined && rest.partie !== null;
  return {
    code: "ABC23",
    sitze: [
      { nummer: 1, name: "Aaron", verbunden: true },
      { nummer: 2, name: "Lisa", verbunden: true },
      { nummer: 3, name: null, verbunden: false },
      { nummer: 4, name: null, verbunden: false },
    ],
    mein_sitz: 1,
    spiel: null,
    gemeinsam: false,
    modus: laeuft ? "duell" : null,
    spieler: laeuft ? [1, 2] : [],
    partie_nummer: 0,
    partie: null,
    am_zug: [],
    ergebnis: null,
    bilanz: { siege: [0, 0], remis: 0, partien: 0 },
    abend: { siege: [0, 0], remis: 0, partien: 0 },
    ...rest,
  };
}
