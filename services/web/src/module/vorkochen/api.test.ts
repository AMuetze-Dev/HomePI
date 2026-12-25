import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";

let aufrufe: { url: string; init: RequestInit }[] = [];

beforeEach(() => {
  aufrufe = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init: RequestInit) => {
      aufrufe.push({ url, init });
      return Promise.resolve(new Response("{}", { status: 200 }));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const REZEPT: api.RezeptEingabe = {
  name: "Dal",
  art: "gericht",
  kueche: "indisch",
  beschreibung: "",
  portionen: 4,
  ertrag_faktor: 1,
  zutaten: [{ name: "Linsen", gramm: 500 }],
  schritte: [],
};

/** Die Gegenstellen stehen in modules/vorkochen, router.py. */
describe("Pfade zum Backend", () => {
  it.each<[string, () => Promise<unknown>, string]>([
    ["Stand", () => api.ladeStand(), "/vorkochen/stand"],
    ["Einstellungen", () => api.ladeEinstellungen(), "/vorkochen/einstellungen"],
    ["Plan", () => api.ladePlan("p/1"), "/vorkochen/plaene/p%2F1"],
    ["Ablauf", () => api.ladeAblauf("p1"), "/vorkochen/plaene/p1/ablauf"],
    ["Rezepte", () => api.ladeRezepte(), "/vorkochen/rezepte"],
    ["Rezept", () => api.ladeRezept("r1"), "/vorkochen/rezepte/r1"],
    ["Zutaten", () => api.ladeZutaten(), "/vorkochen/zutaten"],
    [
      "Lebensmittel",
      () => api.sucheLebensmittel("Käse & Brot"),
      "/vorkochen/lebensmittel?q=K%C3%A4se%20%26%20Brot",
    ],
  ])("liest: %s", async (_was, aufruf, pfad) => {
    await aufruf();
    expect(aufrufe).toHaveLength(1);
    expect(aufrufe[0]!.url).toBe(pfad);
    expect(aufrufe[0]!.init.method ?? "GET").toBe("GET");
    expect(aufrufe[0]!.init.credentials).toBe("include");
  });

  it.each<[string, () => Promise<unknown>, string, string, unknown]>([
    [
      "andere Zusammenstellung",
      () => api.wuerfle("p1"),
      "POST",
      "/vorkochen/plaene/p1/neu",
      undefined,
    ],
    [
      "tauschen",
      () => api.tausche("p1", "r1"),
      "POST",
      "/vorkochen/plaene/p1/tauschen",
      { rezept_id: "r1" },
    ],
    [
      "Status der Woche",
      () => api.setzePlanStatus("p1", "gekocht"),
      "POST",
      "/vorkochen/plaene/p1/status",
      { status: "gekocht" },
    ],
    [
      "Kochschritt",
      () => api.merkeSchritt("p1", 3),
      "PUT",
      "/vorkochen/plaene/p1/schritt",
      { schritt: 3 },
    ],
    [
      "gewogene Menge zurücknehmen",
      () => api.wiege("p1", "r1", null),
      "PUT",
      "/vorkochen/plaene/p1/gewogen",
      { rezept_id: "r1", gramm: null },
    ],
    [
      "Etiketten der Woche",
      () => api.druckeWoche("p1"),
      "POST",
      "/vorkochen/plaene/p1/drucken",
      { basis: window.location.origin },
    ],
    [
      "Etiketten eines Rezepts",
      () => api.druckeRezept("r1", 6),
      "POST",
      "/vorkochen/rezepte/r1/drucken",
      { basis: window.location.origin, anzahl: 6 },
    ],
    [
      "Drucker prüfen",
      () => api.pruefeDrucker("192.168.0.9"),
      "POST",
      "/vorkochen/drucker/pruefen",
      { adresse: "192.168.0.9" },
    ],
    [
      "Rezept anlegen",
      () => api.legeRezeptAn(REZEPT),
      "POST",
      "/vorkochen/rezepte",
      REZEPT,
    ],
    [
      "Rezept ändern",
      () => api.aendereRezept("r1", REZEPT),
      "PUT",
      "/vorkochen/rezepte/r1",
      REZEPT,
    ],
    [
      "Rezept löschen",
      () => api.loescheRezept("r1"),
      "DELETE",
      "/vorkochen/rezepte/r1",
      undefined,
    ],
    [
      "Status eines Rezepts",
      () => api.setzeStatus("r1", "probe"),
      "POST",
      "/vorkochen/rezepte/r1/status",
      { status: "probe" },
    ],
    [
      "bewerten",
      () => api.bewerte("r1", false, "p1"),
      "POST",
      "/vorkochen/rezepte/r1/bewertung",
      { gut: false, plan_id: "p1" },
    ],
    [
      "Ideen bestellen",
      () => api.bestelle([{ art: "sosse", anzahl: 2 }], "scharf"),
      "POST",
      "/vorkochen/auftraege",
      { wuensche: [{ art: "sosse", anzahl: 2 }], freitext: "scharf" },
    ],
    [
      "Auftrag wiederholen",
      () => api.nochmal("a1"),
      "POST",
      "/vorkochen/auftraege/a1/nochmal",
      undefined,
    ],
    [
      "Zutat ändern",
      () => api.aendereZutat("z1", { vorrat: true }),
      "PATCH",
      "/vorkochen/zutaten/z1",
      { vorrat: true },
    ],
    [
      "Produkt nach EAN",
      () => api.holeProdukt("4001"),
      "POST",
      "/vorkochen/lebensmittel/ean/4001",
      undefined,
    ],
    [
      "Lebensmittel anlegen",
      () =>
        api.legeLebensmittelAn({ name: "Tofu", kcal: 120, eiweiss: 13, fett: 7, kh: 1 }),
      "POST",
      "/vorkochen/lebensmittel",
      { name: "Tofu", kcal: 120, eiweiss: 13, fett: 7, kh: 1 },
    ],
    [
      "Posten auf die Einkaufsliste - ein anderes Artefakt",
      () => api.aufDieListe("Reis 500 g", 2),
      "POST",
      "/einkaufsliste/eintraege",
      { text: "Reis 500 g", anzahl: 2 },
    ],
  ])("schreibt: %s", async (_was, aufruf, methode, pfad, koerper) => {
    await aufruf();
    expect(aufrufe).toHaveLength(1);
    const { url, init } = aufrufe[0]!;
    expect(url).toBe(pfad);
    expect(init.method).toBe(methode);
    expect(
      typeof init.body === "string" ? (JSON.parse(init.body) as unknown) : init.body,
    ).toEqual(koerper);
  });
});
