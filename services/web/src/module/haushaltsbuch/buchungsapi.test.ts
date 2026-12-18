import { afterEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";
import { betragAusEingabe, ibanLesbar, kurzdatum } from "./anzeige";

function antworteMit(body: unknown, status = 200): ReturnType<typeof vi.fn> {
  const gefaelscht = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  });
  vi.stubGlobal("fetch", gefaelscht);
  return gefaelscht;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

const DEZEMBER = { jahr: 2026, monat: 12 };

/** Jeder Aufruf mit Methode und Pfad - so steht der Vertrag an einer Stelle. */
const FAELLE: [string, () => Promise<unknown>, string, RegExp][] = [
  ["Monat", () => api.ladeMonat(DEZEMBER, true), "GET", /\/monat\?jahr=2026&monat=12$/],
  [
    "Monat ohne Zahlen",
    () => api.ladeMonat(DEZEMBER, false),
    "GET",
    /\/monat\?jahr=2026&monat=12&zahlen=false$/,
  ],
  ["Ansicht", () => api.ladeAnsicht(), "GET", /\/ansicht$/],
  ["Ansicht setzen", () => api.setzeAnsicht({ zahlen: false }), "PUT", /\/ansicht$/],
  ["Bankkonten", () => api.ladeBankkonten(), "GET", /\/bankkonten$/],
  [
    "Bankkonto anlegen",
    () => api.legeBankkontoAn({ name: "TR" }),
    "POST",
    /\/bankkonten$/,
  ],
  [
    "Bankkonto ändern",
    () => api.aendereBankkonto("k1", { konto_id: null }),
    "PATCH",
    /\/bankkonten\/k1$/,
  ],
  [
    "Bankkonto entfernen",
    () => api.entferneBankkonto("k1"),
    "DELETE",
    /\/bankkonten\/k1$/,
  ],
  [
    "Einlesen",
    () => api.liesAuszugEin({ dateiname: "a.csv", inhalt: "eA==" }),
    "POST",
    /\/buchungen\/einlesen$/,
  ],
  [
    "Buchungen",
    () => api.ladeBuchungen(DEZEMBER, true),
    "GET",
    /\/buchungen\?jahr=2026&monat=12$/,
  ],
  ["Offene", () => api.ladeOffeneBuchungen(), "GET", /\/buchungen\?offen=true$/],
  [
    "Zuordnen",
    () => api.ordneBuchungZu("b1", { kategorie_id: "c1" }),
    "PATCH",
    /\/buchungen\/b1$/,
  ],
  ["Regeln", () => api.ladeRegeln(), "GET", /\/regeln$/],
  ["Regel entfernen", () => api.entferneRegel("r1"), "DELETE", /\/regeln\/r1$/],
  ["Budgets", () => api.ladeBudgets(), "GET", /\/budgets$/],
  ["Budget setzen", () => api.setzeBudget("c1", "10.00"), "PUT", /\/budgets\/c1$/],
  ["Budget entfernen", () => api.entferneBudget("c1"), "DELETE", /\/budgets\/c1$/],
  ["Vorschläge", () => api.ladeVorschlaege(true), "GET", /\/vorschlaege$/],
  [
    "Vorschläge ohne Zahlen",
    () => api.ladeVorschlaege(false),
    "GET",
    /\/vorschlaege\?zahlen=false$/,
  ],
  [
    "Vorschlag annehmen",
    () => api.nimmVorschlagAn({ schluessel: "neu-1" }),
    "POST",
    /\/vorschlaege\/annehmen$/,
  ],
  [
    "Vorschlag ignorieren",
    () => api.ignoriereVorschlag("neu-1"),
    "POST",
    /\/vorschlaege\/ignorieren$/,
  ],
  ["Jahr", () => api.ladeJahr(2026, true), "GET", /\/jahr\?jahr=2026$/],
  [
    "Jahr ohne Zahlen",
    () => api.ladeJahr(2026, false),
    "GET",
    /\/jahr\?jahr=2026&zahlen=false$/,
  ],
  ["Statistik", () => api.ladeStatistik(true), "GET", /\/statistik$/],
  [
    "Statistik ohne Zahlen",
    () => api.ladeStatistik(false),
    "GET",
    /\/statistik\?zahlen=false$/,
  ],
  ["Bankstand", () => api.ladeBankstand(), "GET", /\/bank$/],
  [
    "Bank-App setzen",
    () => api.setzeBankApp({ app_id: "a", schluessel: "pem" }),
    "PUT",
    /\/bank\/app$/,
  ],
  ["Bank-App entfernen", () => api.entferneBankApp(), "DELETE", /\/bank\/app$/],
  ["Banken", () => api.ladeBanken(), "GET", /\/bank\/banken$/],
  [
    "Bank verbinden",
    () => api.verbindeBank({ bank: "DKB", land: "DE", herkunft: "https://a" }),
    "POST",
    /\/bank\/verbinden$/,
  ],
  [
    "Freigabe einlösen",
    () => api.loeseFreigabeEin({ code: "c", zustand: "z" }),
    "POST",
    /\/bank\/rueckkehr$/,
  ],
  ["Banken abrufen", () => api.rufeBankenAb(), "POST", /\/bank\/abrufen$/],
  ["Bank trennen", () => api.trenneBank("z1"), "DELETE", /\/bank\/zugaenge\/z1$/],
];

describe("Buchungen über die Leitung", () => {
  it.each(FAELLE)("%s", async (_name, aufruf, methode, pfad) => {
    const gefaelscht = antworteMit({}, methode === "DELETE" ? 204 : 200);

    await aufruf();

    const [adresse, init] = gefaelscht.mock.calls[0] as [string, RequestInit];
    expect(adresse).toMatch(pfad);
    expect(init.method ?? "GET").toBe(methode);
  });

  it("schickt den Betrag eines Budgets als Zeichenkette", async () => {
    const gefaelscht = antworteMit({});

    await api.setzeBudget("c1", "150.50");

    const [, init] = gefaelscht.mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(init.body as string)).toEqual({ betrag: "150.50" });
  });
});

describe("Eingaben und Anzeige", () => {
  it.each([
    ["150,50", "150.50"],
    ["1.200", "1200.00"],
    ["1.200,5", "1200.50"],
    ["80", "80.00"],
    [" 12 € ", "12.00"],
    ["", null],
    ["zwölf", null],
    ["1,234", null],
  ])("liest %s als %s", (eingabe, erwartet) => {
    expect(betragAusEingabe(eingabe)).toBe(erwartet);
  });

  it("gliedert eine IBAN in Vierergruppen", () => {
    expect(ibanLesbar("DE02120300000000202051")).toBe("DE02 1203 0000 0000 2020 51");
  });

  it("kürzt ein Datum auf Tag und Monat", () => {
    expect(kurzdatum("2026-12-03")).toBe("03.12.");
  });
});
