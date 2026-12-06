/** Beispieldaten für die Komponententests. */
import type { Abrechnung, Auftrag, Spiel, Strecke, Ueberblick, Vorgaben } from "./api";

export const SPIEL: Spiel = {
  id: "s1",
  kennung: "k1",
  datum: "2026-12-06",
  uhrzeit: "11:00",
  heim: "SG Gebergrund Goppeln",
  gast: "Dresdner SC 1898 2",
  spielklasse: "Stadtliga A",
  mannschaftsart: "Herren",
  spielstaette: {
    name: "SpA Wittgensdorfer Str.",
    strasse: "Wittgensdorfer Str. 1",
    plz: "01257",
    ort: "Dresden",
  },
  gespann: [
    {
      rolle: "SR",
      name: "Max Muster",
      strasse: "A-Str. 1",
      plz: "01067",
      ort: "Dresden",
    },
    {
      rolle: "SRA1",
      name: "Paul Probe",
      strasse: "B-Str. 2",
      plz: "01069",
      ort: "Dresden",
    },
  ],
};

export const VORGABEN: Vorgaben = {
  km_abrechnung: false,
  spesen: { klasse: "Stadtliga A Herren", sr: "30", sra: "25" },
  saetze: { fahrer_km: "0.30", mitfahrer_km: "0.03" },
  ort_und_datum: "Dresden, 06.12.2026",
};

export const STRECKEN: Strecke[] = [
  {
    rolle: "SR",
    start: "A-Str. 1, 01067 Dresden",
    ziel: "Wittgensdorfer Str. 1, 01257 Dresden",
    km: "21",
    oepnv: {
      betrag: "7.20",
      text: "2 × Einzelfahrt TZ Dresden à 3,60 €",
      stufe: "Einzelfahrt TZ Dresden",
      zonen: 1,
      minuten: 29,
      grund: "",
    },
    hinweis: "",
    google_kfz: "https://www.google.com/maps/dir/?api=1&travelmode=driving",
    google_oepnv: "https://www.google.com/maps/dir/?api=1&travelmode=transit",
  },
];

export function auftrag(rest: Partial<Auftrag> = {}): Auftrag {
  return {
    id: "a1",
    zustand: "laeuft",
    schritt: "Lese Eigene Daten",
    fortschritt: 40,
    meldung: "",
    angelegt: "2026-12-06T10:00:00Z",
    geaendert: "2026-12-06T10:00:05Z",
    ...rest,
  };
}

export function ueberblick(rest: Partial<Ueberblick> = {}): Ueberblick {
  return {
    zugang: "sr-123",
    spiele_geholt: new Date().toISOString(),
    spiele: [SPIEL],
    auftrag: null,
    pruefdienst: "bereit",
    ...rest,
  };
}

export const ABRECHNUNG: Abrechnung = {
  personen: [
    {
      rolle: "SR",
      fahrtkosten: "7.20",
      berechnet: "7.20",
      von_hand: false,
      mitfahrer_km: "0",
      mitfahrer_betrag: "0.00",
      spesen: "30.00",
      gesamt: "37.20",
      zeile: ["ÖPNV", "hin und zurück", "", ""],
    },
    {
      rolle: "SRA1",
      fahrtkosten: "0.00",
      berechnet: "0.00",
      von_hand: false,
      mitfahrer_km: "0",
      mitfahrer_betrag: "0.00",
      spesen: "25.00",
      gesamt: "25.00",
      zeile: ["ÖPNV", "hin und zurück", "", ""],
    },
  ],
  gesamt: "62.20",
};
