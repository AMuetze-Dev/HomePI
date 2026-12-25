import type { MockInstance } from "vitest";

import type {
  JokerEintrag,
  JokerMeins,
  Frage,
  Katalog,
  OeffentlicheFrage,
  Runde,
  Rundenstand,
  Steuerung,
} from "./api";

export const JETZT = "2026-11-28T20:00:00Z";

/**
 * Eine Aktion, die der Server behält: Sie liefert `stand`, und jeder Abruf
 * danach auch.
 *
 * Die Seiten fragen im Test alle anderthalb Sekunden nach. Vergisst die
 * Attrappe, was die Aktion geändert hat, nimmt der nächste Abruf es wieder
 * weg - einzeln merkt das niemand, im vollen Lauf wird der Test rot.
 */
export function bewirkt<T, L extends unknown[], A extends unknown[]>(
  laden: MockInstance<(...args: L) => Promise<T>>,
  aktion: MockInstance<(...args: A) => Promise<T>>,
  stand: T,
): void {
  aktion.mockImplementation(() => {
    laden.mockImplementation(() => Promise.resolve(stand));
    return Promise.resolve(stand);
  });
}

export function oeffentlicheFrage(
  mehr: Partial<OeffentlicheFrage> = {},
): OeffentlicheFrage {
  return {
    nummer: 1,
    anzahl: 5,
    kategorie: "Erdkunde",
    typ: "freitext",
    punkte: 2,
    text: "Hauptstadt von Frankreich?",
    hat_bild: false,
    optionen: [],
    mehrfach: false,
    elemente: [],
    minimum: null,
    maximum: null,
    schritt: null,
    einheit: "",
    links: [],
    rechts: [],
    bildoptionen: [],
    hat_ton: false,
    loesung: null,
    verteilung: [],
    ...mehr,
  };
}

export function rundenstand(mehr: Partial<Rundenstand> = {}): Rundenstand {
  return {
    code: "ABC234",
    titel: "Kneipenquiz",
    status: "laeuft",
    phase: "offen",
    frage: oeffentlicheFrage(),
    bild_sichtbar: false,
    frist: null,
    jetzt: JETZT,
    rangliste: [
      { name: "Anna", punkte: 4, rang: 1, team: null },
      { name: "Ben", punkte: 1, rang: 2, team: null },
    ],
    anzahl_antworten: 1,
    buzzer: null,
    buzzer_frei_seit: JETZT,
    teams: [],
    beitritt_offen: true,
    joker: [],
    joker_einsaetze: [],
    ich: {
      name: "Anna",
      punkte: 4,
      rang: 1,
      antwort: null,
      buzzer_position: null,
      buzzer_urteil: null,
      team: null,
      joker: jokerMeins(),
    },
    ...mehr,
  };
}

export function frage(mehr: Partial<Frage> = {}): Frage {
  return {
    id: "f1",
    position: 1,
    text: "Hauptstadt von Frankreich?",
    kategorie: "Erdkunde",
    punkte: 2,
    zeitlimit: 30,
    hat_bild: false,
    medien: [],
    daten: { typ: "freitext", loesungen: ["Paris"] },
    verlinkt_aus: null,
    herkunft: null,
    gespielt: null,
    ...mehr,
  };
}

export function runde(mehr: Partial<Runde> = {}): Runde {
  return {
    id: "r1",
    code: "ABC234",
    katalog_id: "k1",
    katalog_titel: "Kneipenquiz",
    status: "laeuft",
    anzahl_spieler: 2,
    angelegt: JETZT,
    beitritt_offen: true,
    ...mehr,
  };
}

export function katalog(mehr: Partial<Katalog> = {}): Katalog {
  return {
    id: "k1",
    titel: "Kneipenquiz",
    beschreibung: "",
    anzahl_fragen: 2,
    geaendert: JETZT,
    freigegeben: false,
    ...mehr,
  };
}

export function steuerung(mehr: Partial<Steuerung> = {}): Steuerung {
  const fragen = [
    frage(),
    frage({
      id: "f2",
      text: "Wer buzzert?",
      daten: { typ: "buzzer", loesung: "Zugspitze" },
    }),
  ];
  return {
    runde: runde(),
    phase: "offen",
    frage: fragen[0]!,
    fragen,
    beantwortet: [],
    bild_sichtbar: false,
    frist: null,
    jetzt: JETZT,
    spieler: [
      {
        id: "s1",
        name: "Anna",
        punkte: 4,
        rang: 1,
        zuletzt_gesehen: JETZT,
        verbunden: true,
        team_id: null,
      },
      {
        id: "s2",
        name: "Ben",
        punkte: 1,
        rang: 2,
        zuletzt_gesehen: JETZT,
        verbunden: false,
        team_id: null,
      },
    ],
    antworten: [
      {
        id: "a1",
        spieler_id: "s1",
        spieler: "Anna",
        anzeige: "Paris",
        eingeloggt: true,
        punkte: null,
        richtig: null,
        wert: { text: "Paris" },
      },
    ],
    buzzer: [],
    buzzer_frei_seit: JETZT,
    teams: [],
    joker: [],
    joker_einsaetze: [],
    joker_verdienen: [],
    joker_gaben: [],
    ...mehr,
  };
}

export function jokerMeins(mehr: Partial<JokerMeins> = {}): JokerMeins {
  return {
    verfuegbar: [],
    anzahl: {},
    passend: [],
    eingesetzt: [],
    hilfe: {
      weg: [],
      spion: [],
      buchstabe: null,
      laenge: null,
      bereich: null,
      richtung: null,
      fest: null,
      paar: null,
      freilos: false,
      abschreiben: false,
    },
    frist: null,
    nachspielzeit_bis: null,
    schild: false,
    ...mehr,
  };
}

export const JOKERKATALOG: JokerEintrag[] = [
  {
    kennung: "fuenfzig",
    name: "50:50",
    beschreibung: "Zwei falsche Antworten verschwinden.",
    gruppe: "Wissen",
    ziel: false,
    einsatz: false,
  },
  {
    kennung: "buchstabe",
    name: "Erster Buchstabe",
    beschreibung: "Zeigt den ersten Buchstaben.",
    gruppe: "Wissen",
    ziel: false,
    einsatz: false,
  },
  {
    kennung: "doppelt",
    name: "Doppelte Punkte",
    beschreibung: "Diese Frage zählt doppelt.",
    gruppe: "Punkte",
    ziel: false,
    einsatz: false,
  },
  {
    kennung: "wette",
    name: "Wette",
    beschreibung: "Setz 1 bis 5 Punkte.",
    gruppe: "Punkte",
    ziel: false,
    einsatz: true,
  },
  {
    kennung: "freilos",
    name: "Freilos",
    beschreibung: "Halbe Punkte ohne Antwort.",
    gruppe: "Punkte",
    ziel: false,
    einsatz: false,
  },
  {
    kennung: "klau",
    name: "Punkteklau",
    beschreibung: "Nimmt jemandem einen Punkt.",
    gruppe: "Gegeneinander",
    ziel: true,
    einsatz: false,
  },
];
