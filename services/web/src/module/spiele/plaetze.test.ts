import { describe, expect, it } from "vitest";

import type { Sitz, SpielInfo } from "./api";
import {
  abendSatz,
  hinderungsgrund,
  paarDa,
  spieltMit,
  teamNamen,
  teamVon,
  tischVoll,
  zufallsSpiel,
} from "./plaetze";
import { SPIELE, tisch } from "./testdaten";

function sitze(...namen: (string | null)[]): Sitz[] {
  return [1, 2, 3, 4].map((nummer) => ({
    nummer,
    name: namen[nummer - 1] ?? null,
    verbunden: true,
  }));
}

function spiel(kennung: string, modus: SpielInfo["modus"]): SpielInfo {
  return { ...SPIELE[0]!, kennung, titel: kennung, modus };
}

describe("Plätze am Tisch", () => {
  it("teilt die Teams über Kreuz", () => {
    expect([1, 2, 3, 4].map(teamVon)).toEqual([1, 2, 1, 2]);
  });

  it("allein geht immer, Duelle erst zu zweit", () => {
    const allein = tisch({ sitze: sitze("Aaron") });
    expect(hinderungsgrund("einzel", allein)).toBeNull();
    expect(hinderungsgrund("duell", allein)).toMatch(/zwei am Tisch/);
    expect(hinderungsgrund("gemeinsam", allein)).toMatch(/zwei am Tisch/);
    expect(paarDa(allein)).toBe(false);
  });

  it("ein Spiel des Tages geht auch allein - 2 gegen 2 nicht", () => {
    const allein = tisch({ sitze: sitze("Aaron") });
    expect(hinderungsgrund("duell", allein, true)).toBeNull();
    expect(hinderungsgrund("teams", allein, true)).not.toBeNull();
  });

  it("wer auf Platz 2 sitzt, während 1 frei ist, hat kein Paar", () => {
    // Aaron ist gegangen, Lisa und Tom sitzen noch: Duelle gehen nicht.
    const stand = tisch({ sitze: sitze(null, "Lisa", "Tom") });
    expect(hinderungsgrund("duell", stand)).not.toBeNull();
  });

  it("2 gegen 2 zählt, wer fehlt", () => {
    expect(hinderungsgrund("teams", tisch({ sitze: sitze("A", "B") }))).toMatch(
      /fehlen noch 2 Personen/,
    );
    expect(hinderungsgrund("teams", tisch({ sitze: sitze("A", "B", "C") }))).toMatch(
      /fehlt noch eine Person/,
    );
    const voll = tisch({ sitze: sitze("A", "B", "C", "D") });
    expect(hinderungsgrund("teams", voll)).toBeNull();
    expect(tischVoll(voll)).toBe(true);
  });

  it("weiß, ob dieses Gerät mitspielt", () => {
    expect(spieltMit(tisch({ mein_sitz: 3, spieler: [1, 2] }))).toBe(false);
    expect(spieltMit(tisch({ mein_sitz: 2, spieler: [1, 2] }))).toBe(true);
    expect(spieltMit(tisch({ mein_sitz: null, spieler: [1, 2] }))).toBe(false);
  });

  it("nennt Teams mit Namen", () => {
    const stand = tisch({ sitze: sitze("Aaron", "Lisa", "Tom", "Mia") });
    expect(teamNamen(stand, 1)).toBe("Aaron & Tom");
    expect(teamNamen(stand, 2)).toBe("Lisa & Mia");
  });
});

describe("Zufallsspiel", () => {
  const spiele = [
    spiel("vier", "duell"),
    spiel("schach", "duell"),
    spiel("minenfeld", "einzel"),
    spiel("teamschiffe", "teams"),
  ];

  it("lost nur, was gerade geht, und nicht das letzte noch einmal", () => {
    const stand = tisch({ spiel: "vier" });
    for (const z of [0, 0.5, 0.99]) {
      expect(zufallsSpiel(spiele, stand, "duell", () => z)?.kennung).toBe("schach");
    }
  });

  it("nimmt das letzte, wenn es nur eines gibt", () => {
    const stand = tisch({ spiel: "minenfeld", sitze: sitze("Aaron") });
    expect(zufallsSpiel(spiele, stand, "einzel", () => 0)?.kennung).toBe("minenfeld");
  });

  it("gibt nichts, wenn in der Spielart nichts geht", () => {
    expect(zufallsSpiel(spiele, tisch({ sitze: sitze("Aaron") }), "duell")).toBeNull();
    expect(zufallsSpiel(spiele, tisch(), "teams")).toBeNull();
  });

  it("verträgt einen Zufall von genau 1", () => {
    expect(zufallsSpiel(spiele, tisch(), "duell", () => 1)).not.toBeNull();
  });
});

describe("Stand des Abends", () => {
  it("schweigt, solange heute nichts zählte", () => {
    expect(abendSatz(tisch())).toBeNull();
    expect(abendSatz(tisch({ abend: null }))).toBeNull();
  });

  it("nennt den Abend mit Namen", () => {
    const stand = tisch({ abend: { siege: [2, 1], remis: 1, partien: 4 } });
    expect(abendSatz(stand)).toBe("Heute: Aaron 2 : 1 Lisa, 1 unentschieden");
  });
});
