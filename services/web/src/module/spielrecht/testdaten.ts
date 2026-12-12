/** Beispieldaten für die Komponententests. */
import type {
  Altersklasse,
  Auftrag,
  Gegner,
  Mannschaft,
  Planer,
  Pruefung,
  Simulation,
  Spiel,
  Ueberblick,
} from "./api";

export const ALTERSKLASSEN: Altersklasse[] = [
  {
    schluessel: "herren",
    name: "Herren",
    bereich: "Männer",
    freigegeben: true,
    hinweis: "",
  },
  { schluessel: "ue32", name: "Ü32", bereich: "Männer", freigegeben: true, hinweis: "" },
  {
    schluessel: "a_junioren",
    name: "A-Junioren (U19)",
    bereich: "Jugend",
    freigegeben: false,
    hinweis: "Die Regeln für die Jugend folgen.",
  },
];

export function mannschaft(mehr: Partial<Mannschaft> = {}): Mannschaft {
  return {
    id: "m1",
    name: "SV Musterstadt II",
    altersklasse: "herren",
    spieltage: 26,
    hoehere: ["SV Musterstadt"],
    hoehere_bestaetigt: true,
    vorschlag: [],
    ...mehr,
  };
}

export const ERGEBNIS: Pruefung = {
  gesamt: "nicht_zulaessig",
  zusammenfassung: "1 Spieler nicht spielberechtigt, 1 zu prüfen.",
  spieler: [
    {
      name: "Tom Krüger",
      pass_nr: "0101",
      trikot: "7",
      aufstellung: "startelf",
      urteil: "nicht_spielberechtigt",
      hinweis: "",
      befunde: [
        {
          regel: "wartefrist",
          regelname: "Wartefrist nach Einsatz oben",
          schwere: "kritisch",
          paragraf: "§ 68 Abs. 4",
          text: "Spielte vor 3 Tagen in SV Musterstadt.",
          person: "Tom Krüger",
          erklaerung: "Nach einem Einsatz oben ruht das Spielrecht unten fünf Tage.",
        },
      ],
    },
    {
      name: "Jan Wolf",
      pass_nr: "0102",
      trikot: "15",
      aufstellung: "bank",
      urteil: "pruefen",
      hinweis: "",
      befunde: [
        {
          regel: "foto",
          regelname: "Spielerfoto",
          schwere: "warnung",
          paragraf: "§ 10",
          text: "Kein Passfoto hinterlegt.",
          person: "Jan Wolf",
          erklaerung: "",
        },
      ],
    },
    {
      name: "Max Schulz",
      pass_nr: "0103",
      trikot: "9",
      aufstellung: "startelf",
      urteil: "spielberechtigt",
      hinweis: "",
      befunde: [],
    },
  ],
  mannschaft: [
    {
      regel: "stammspieler_limit",
      regelname: "Stammspieler",
      schwere: "kritisch",
      paragraf: "§ 68 Abs. 3",
      text: "3 Stammspieler der höheren Mannschaft aufgestellt, erlaubt sind 2.",
      person: "",
      erklaerung:
        "Höchstens zwei Stammspieler einer höheren Mannschaft dürfen mitspielen.",
    },
  ],
  unvollstaendig: false,
  vorlaeufig: false,
  entwurf: false,
  hoehere: ["SV Musterstadt"],
  regeln: [
    {
      schluessel: "wartefrist",
      name: "Wartefrist nach Einsatz oben",
      paragraf: "§ 68 Abs. 4",
      beschreibung: "Fünf Tage Pause nach einem Einsatz in einer höheren Mannschaft.",
      schwere: "kritisch",
      quelle: "paragraf_68.py",
    },
    {
      schluessel: "foto",
      name: "Spielerfoto",
      paragraf: "§ 10",
      beschreibung: "",
      schwere: "warnung",
      quelle: "spielerpass.py",
    },
  ],
  // Ohne Zeitzone: gemeint ist 18:30 dort, wo der Test laeuft - die CI
  // laeuft in UTC, der Rechner daneben in Berlin.
  geprueft: "2026-12-07T18:30:00",
};

export const GEGNER: Gegner = {
  gegner: "FC Beispiel 2",
  gesamt: "verstoss",
  zusammenfassung: "15 Spieler geprüft, 1 möglicher Verstoß.",
  befunde: [
    {
      regel: "wartefrist",
      regelname: "Wartefrist nach Einsatz oben",
      schwere: "kritisch",
      paragraf: "§ 68 Abs. 4",
      text: "Spielte vor 2 Tagen in FC Beispiel.",
      person: "Uwe Fremd",
      erklaerung: "",
    },
  ],
  hoehere: ["FC Beispiel"],
  luecken: [],
  // Ohne Zeitzone: gemeint ist 18:30 dort, wo der Test laeuft - die CI
  // laeuft in UTC, der Rechner daneben in Berlin.
  geprueft: "2026-12-07T18:30:00",
};

export function spiel(mehr: Partial<Spiel> = {}): Spiel {
  return {
    id: "s1",
    mannschaft_id: "m1",
    kennung: "02ABCDEFGH000000VS5489B3VUJG7ER9",
    heim: "SV Musterstadt II",
    gast: "FC Beispiel",
    datum: "2026-12-13",
    uhrzeit: "14:30",
    spieltag: 14,
    spielklasse: "Kreisliga A",
    wettbewerb: "Meisterschaft",
    pruefung: null,
    gegner: null,
    ...mehr,
  };
}

export function auftrag(mehr: Partial<Auftrag> = {}): Auftrag {
  return {
    id: "a1",
    art: "pruefung",
    mannschaft_id: "m1",
    spiel_id: "s1",
    zustand: "laeuft",
    schritt: "Aufstellung lesen",
    fortschritt: 40,
    meldung: "",
    angelegt: "2026-12-07T18:00:00Z",
    geaendert: "2026-12-07T18:00:05Z",
    ...mehr,
  };
}

export function ueberblick(mehr: Partial<Ueberblick> = {}): Ueberblick {
  return {
    zugang: "verein-123",
    mannschaften: [mannschaft()],
    spiele: [spiel()],
    naechste: { m1: "s1" },
    auftraege: [],
    pruefdienst: "bereit",
    altersklassen: ALTERSKLASSEN,
    ...mehr,
  };
}

export function planer(mehr: Partial<Planer> = {}): Planer {
  return {
    zugang: true,
    mannschaften: [
      {
        id: "m0",
        name: "SV Musterstadt",
        kader: { anzahl: 2, geholt: "2026-12-09T09:00:00", veraltet: false },
        auftrag: null,
      },
      {
        id: "m1",
        name: "SV Musterstadt II",
        kader: { anzahl: 2, geholt: "2026-12-09T09:00:00", veraltet: false },
        auftrag: null,
      },
    ],
    spieler: [
      { pass_nr: "0101", name: "Krüger, Tom", mannschaften: ["m0", "m1"] },
      { pass_nr: "0102", name: "Wolf, Jan", mannschaften: ["m1"] },
    ],
    spiele: [
      {
        id: "s0",
        mannschaft_id: "m0",
        kennung: "02ABCDEFGH0",
        heim: "SV Musterstadt",
        gast: "TSV Probe",
        datum: "2026-12-12",
        uhrzeit: "14:00",
        spieltag: 8,
      },
      {
        id: "s1",
        mannschaft_id: "m1",
        kennung: "02ABCDEFGH1",
        heim: "SV Musterstadt II",
        gast: "FC Beispiel",
        datum: "2026-12-13",
        uhrzeit: "14:30",
        spieltag: 14,
      },
    ],
    hinweise: [],
    pruefdienst: "bereit",
    ...mehr,
  };
}

/** Samstag oben - Sonntag unten nicht. */
export function simulation(mehr: Partial<Simulation> = {}): Simulation {
  return {
    name: "Krüger, Tom",
    u23: false,
    ab: "2026-12-13",
    spiele: [
      {
        spiel_id: "s0",
        urteil: "spielberechtigt",
        befunde: [],
        hinweise: [],
        frei_ab: null,
      },
      {
        spiel_id: "s1",
        urteil: "nicht_spielberechtigt",
        befunde: [
          {
            regel: "stammspieler_wartefrist",
            regelname: "Einsatz vor Ablauf der Wartefrist",
            schwere: "kritisch",
            paragraf: "§ 68 (2) a)",
            text: "Spielte am 12.12.2026 in SV Musterstadt.",
            person: "Krüger, Tom",
            erklaerung: "",
          },
        ],
        hinweise: ["Stammspieler bei SV Musterstadt (4 von 8 Spielen)."],
        frei_ab: "2026-12-18",
      },
    ],
    mannschaften: [
      { mannschaft_id: "m0", frei_ab: "2026-12-13" },
      { mannschaft_id: "m1", frei_ab: "2026-12-18" },
    ],
    ...mehr,
  };
}
