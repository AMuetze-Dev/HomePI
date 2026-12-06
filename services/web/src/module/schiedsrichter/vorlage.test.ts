import { describe, expect, it } from "vitest";

import type { PersonEingabe } from "./api";
import { SPIEL, STRECKEN, VORGABEN } from "./testdaten";
import {
  eingabe,
  euro,
  feldwert,
  kopfAus,
  mitStrecken,
  moeglicheFahrer,
  personenAus,
  wannGeholt,
  wechsle,
  wochentag,
  zahl,
} from "./vorlage";

describe("Vorlage der Quittung", () => {
  it("übernimmt Gespann, Spesen und Verkehrsmittel", () => {
    const personen = personenAus(SPIEL, VORGABEN);
    expect(personen.map((p) => [p.rolle, p.wohnort, p.verkehrsmittel, p.spesen])).toEqual(
      [
        ["SR", "01067 Dresden", "oepnv", "30"],
        ["SRA1", "01069 Dresden", "oepnv", "25"],
      ],
    );
  });

  it("nimmt auf Landesebene den Pkw und ohne Tabelle keine Spesen", () => {
    const personen = personenAus(SPIEL, {
      ...VORGABEN,
      km_abrechnung: true,
      spesen: null,
    });
    expect(personen.every((p) => p.verkehrsmittel === "kfz" && p.spesen === "0")).toBe(
      true,
    );
  });

  it("baut den Kopf", () => {
    expect(kopfAus(SPIEL, VORGABEN)).toEqual({
      datum: "2026-12-06",
      spielort: "SpA Wittgensdorfer Str.",
      heim: "SG Gebergrund Goppeln",
      gast: "Dresdner SC 1898 2",
      ort_und_datum: "Dresden, 06.12.2026",
    });
  });

  it("trägt Strecken ein, aber nicht über Eingetipptes", () => {
    const personen = personenAus(SPIEL, VORGABEN);
    const neu = mitStrecken(personen, STRECKEN, new Set(["SR.km_selbst"]));
    const sr = neu[0] as PersonEingabe;
    expect(sr.oepnv_betrag).toBe("7.20");
    expect(sr.oepnv_text).toBe("2 × Einzelfahrt TZ Dresden à 3,60 €");
    expect(sr.km_selbst).toBe("0");
    expect(sr.km_mit).toBe("21");
    expect(neu[1]).toEqual(personen[1]);
  });

  it("lässt nur Fahrer als Mitnahme zu und wählt beim Wechsel den ersten", () => {
    let personen = personenAus(SPIEL, VORGABEN);
    expect(moeglicheFahrer(personen, "SRA1")).toEqual([]);
    personen = wechsle(personen, "SR", "kfz", "21");
    expect(personen[0]?.km_selbst).toBe("21");
    expect(moeglicheFahrer(personen, "SRA1")).toEqual(["SR"]);
    personen = wechsle(personen, "SRA1", "mitfahrer");
    expect(personen[1]?.mitfahrt_bei).toBe("SR");
    // Faehrt der Fahrer nicht mehr, verliert der Mitfahrer ihn.
    expect(wechsle(personen, "SR", "oepnv")[1]?.mitfahrt_bei).toBeNull();
    personen = wechsle(personen, "SRA1", "oepnv");
    expect(personen[1]?.mitfahrt_bei).toBeNull();
  });

  it("schickt Zahlen mit Punkt und leere Felder als 0", () => {
    const personen = personenAus(SPIEL, VORGABEN).map((p) => ({
      ...p,
      oepnv_betrag: "7,20",
      km_selbst: "",
      fahrtkosten_von_hand: p.rolle === "SR" ? "12,5" : null,
    }));
    const daten = eingabe(
      kopfAus(SPIEL, VORGABEN),
      { fahrer_km: "0,35", mitfahrer_km: "0.03" },
      personen,
    );
    expect(daten.saetze.fahrer_km).toBe("0.35");
    expect(daten.personen[0]).toMatchObject({
      oepnv_betrag: "7.20",
      km_selbst: "0",
      fahrtkosten_von_hand: "12.5",
    });
    expect(daten.personen[1]?.fahrtkosten_von_hand).toBeNull();
  });

  it("zeigt Geld und Zahlen deutsch", () => {
    expect(euro("1234.5")).toBe("1.234,50 €");
    expect(euro("x")).toBe("–");
    expect(feldwert("7.20")).toBe("7,20");
    expect(feldwert(null)).toBe("");
    expect(zahl(" 3,6 ")).toBe("3.6");
    expect(wochentag("2026-12-06")).toBe("So");
  });

  it("sagt, wann zuletzt geholt wurde", () => {
    const jetzt = new Date("2026-12-06T12:00:00");
    expect(wannGeholt("2026-12-06T11:59:40", jetzt)).toBe("gerade eben");
    expect(wannGeholt("2026-12-06T11:55:00", jetzt)).toBe("vor 5 Min.");
    expect(wannGeholt("2026-12-06T08:30:00", jetzt)).toBe("heute 08:30");
    expect(wannGeholt("2026-12-05T18:20:00", jetzt)).toBe("gestern 18:20");
    expect(wannGeholt("2026-12-01T18:20:00", jetzt)).toBe("1.12.2026 18:20");
  });
});
