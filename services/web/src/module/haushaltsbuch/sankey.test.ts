import { describe, expect, it } from "vitest";

import type { Flussbild, Knoten, Knotenart } from "./api";
import { baueFlussbild, type Aufbau, type Platz } from "./sankey";

function knoten(
  id: string,
  ebene: number,
  betrag: number,
  art: Knotenart,
  beschriftung = id,
): Knoten {
  return { id, beschriftung, art, ebene, betrag: betrag.toFixed(2) };
}

/**
 * Ein Haushalt, wie ihn das Backend liefert: Einnahmen → Summe →
 * Kategorien samt Rest → Posten.
 */
function haushalt(
  einnahmen: number[],
  kategorien: Record<string, number[]>,
  namen = (id: string) => id,
): Flussbild {
  const summe = einnahmen.reduce((a, b) => a + b, 0);
  const bild: Flussbild = { ebenen: 4, knoten: [], fluesse: [] };
  const posten: Knoten[] = [];
  let hinaus = 0;

  einnahmen.forEach((betrag, i) => {
    bild.knoten.push(knoten(`e${i}`, 0, betrag, "einnahme", namen(`e${i}`)));
    bild.fluesse.push({ von: `e${i}`, nach: "summe", betrag: betrag.toFixed(2) });
  });
  bild.knoten.push(knoten("summe", 1, summe, "summe", "Einnahmen gesamt"));
  for (const [name, betraege] of Object.entries(kategorien)) {
    const einzelsumme = betraege.reduce((a, b) => a + b, 0);
    hinaus += einzelsumme;
    bild.knoten.push(knoten(name, 2, einzelsumme, "kategorie", namen(name)));
    bild.fluesse.push({ von: "summe", nach: name, betrag: einzelsumme.toFixed(2) });
    betraege.forEach((betrag, i) => {
      const id = `${name}-${i}`;
      posten.push(knoten(id, 3, betrag, "posten", namen(id)));
      bild.fluesse.push({ von: name, nach: id, betrag: betrag.toFixed(2) });
    });
  }
  if (summe > hinaus) {
    bild.knoten.push(knoten("rest", 2, summe - hinaus, "rest", "Bleibt übrig"));
    bild.fluesse.push({
      von: "summe",
      nach: "rest",
      betrag: (summe - hinaus).toFixed(2),
    });
  }
  bild.knoten.push(...posten);
  return bild;
}

/** Zwei Personen, sieben Kategorien, vierzig Posten - die meisten klein. */
const GROSS = haushalt([2600, 150, 1900, 250], {
  wohnen: [980, 120, 60, 45.5],
  essen: [420, 80, 12],
  sparen: [300, 200, 100],
  mobil: [160, 49, 22.5, 8, 4],
  abos: Array.from({ length: 12 }, (_, i) => 3 + i),
  kram: Array.from({ length: 12 }, (_, i) => 0.5 + i / 2),
  ohne: [7],
});

function spalte(aufbau: Aufbau, ebene: number): Platz[] {
  return aufbau.plaetze.filter((p) => p.knoten.ebene === ebene);
}

function platz(aufbau: Aufbau, id: string): Platz {
  const treffer = aufbau.plaetze.find((p) => p.id === id);
  if (!treffer) throw new Error(`kein Platz für ${id}`);
  return treffer;
}

const mitte = (p: Platz) => p.y + p.hoehe / 2;

describe("Flussbild", () => {
  it("gibt für einen leeren Haushalt nichts zurück statt zu rechnen", () => {
    const leer = baueFlussbild({ knoten: [], fluesse: [], ebenen: 0 }, 1040);

    expect(leer.plaetze).toEqual([]);
    expect(leer.hoehe).toBe(0);
  });

  it("setzt jede Stufe in eine eigene Spalte", () => {
    const aufbau = baueFlussbild(GROSS, 1040);
    const x = [0, 1, 2, 3].map((e) => new Set(spalte(aufbau, e).map((p) => p.x)));

    expect(x.map((s) => s.size)).toEqual([1, 1, 1, 1]);
    const werte = x.map((s) => [...s][0] ?? 0);
    expect(werte).toEqual([...werte].sort((a, b) => a - b));
  });

  it("misst alle Spalten mit demselben Maßstab", () => {
    const aufbau = baueFlussbild(GROSS, 1040);
    const proEuro = platz(aufbau, "summe").hoehe / platz(aufbau, "summe").wert;

    // Wohnen und Miete sind groß genug, dass keine Mindesthöhe mitspielt.
    for (const id of ["e0", "wohnen", "wohnen-0", "rest"]) {
      const p = platz(aufbau, id);
      expect(p.hoehe / p.wert).toBeCloseTo(proEuro, 5);
    }
  });

  it("gibt auch einem Zwergbetrag eine sichtbare Höhe", () => {
    expect(platz(baueFlussbild(GROSS, 1040), "kram-0").hoehe).toBeGreaterThan(1);
  });

  it.each([1040, 335])("lässt bei %i px kein Band ein anderes kreuzen", (breite) => {
    const aufbau = baueFlussbild(GROSS, breite);

    for (let ebene = 0; ebene < 3; ebene++) {
      const baender = aufbau.baender
        .filter((b) => b.von.ebene === ebene)
        .sort((a, b) => a.vonY - b.vonY);
      const ziele = baender.map((b) => b.nachY);
      expect(ziele).toEqual([...ziele].sort((a, b) => a - b));
    }
  });

  it("füllt die Kante der Summe von beiden Seiten genau aus", () => {
    const aufbau = baueFlussbild(GROSS, 1040);
    const summe = platz(aufbau, "summe");
    const hinein = aufbau.baender.filter((b) => b.nach.id === "summe");
    const hinaus = aufbau.baender.filter((b) => b.von.id === "summe");

    expect(hinein.reduce((s, b) => s + b.nachDicke, 0)).toBeCloseTo(summe.hoehe, 5);
    expect(hinaus.reduce((s, b) => s + b.vonDicke, 0)).toBeCloseTo(summe.hoehe, 5);
  });

  it("stellt jede Kategorie auf die Höhe ihrer Posten", () => {
    const aufbau = baueFlussbild(GROSS, 1040);
    const posten = spalte(aufbau, 3).filter((p) => p.id.startsWith("abos-"));
    const oben = Math.min(...posten.map((p) => p.y));
    const unten = Math.max(...posten.map((p) => p.y + p.hoehe));

    expect(mitte(platz(aufbau, "abos"))).toBeGreaterThan(oben);
    expect(mitte(platz(aufbau, "abos"))).toBeLessThan(unten);
  });

  it.each([
    [1040, 14],
    [335, 24],
  ])(
    "hält bei %i px jeder Beschriftung %i px Platz, auch bei vielen kleinen Posten",
    (breite, zeile) => {
      const aufbau = baueFlussbild(GROSS, breite);

      for (const ebene of [0, 2, 3]) {
        const reihe = spalte(aufbau, ebene).sort((a, b) => a.y - b.y);
        for (let i = 1; i < reihe.length; i++) {
          const [oben, unten] = [reihe[i - 1]!, reihe[i]!];
          expect(oben.y + oben.hoehe).toBeLessThan(unten.y);
          expect(mitte(unten) - mitte(oben)).toBeGreaterThanOrEqual(zeile);
        }
      }
    },
  );

  it.each([1040, 700, 335, 280])("bleibt bei %i px in seiner Breite", (breite) => {
    const aufbau = baueFlussbild(GROSS, breite);

    expect(aufbau.breite).toBe(breite);
    for (const p of aufbau.plaetze) {
      expect(p.x).toBeGreaterThanOrEqual(0);
      expect(p.x).toBeLessThan(breite);
      expect(p.y).toBeGreaterThanOrEqual(0);
      expect(p.y + p.hoehe).toBeLessThanOrEqual(aufbau.hoehe);
      expect(p.text.y).toBeGreaterThanOrEqual(0);
    }
  });

  it("beginnt am Telefon oben links mit den Einnahmen", () => {
    // Vierzig Posten sind dort 1500 px hoch. Mittig ausgerichtet stünden die
    // Einnahmen einen ganzen Bildschirm weiter unten als ihre erste Kategorie.
    const aufbau = baueFlussbild(GROSS, 335);

    expect(platz(aufbau, "e0").y).toBeLessThan(60);
    expect(platz(aufbau, "summe").y).toBeLessThan(60);
  });

  it("kürzt nur, was keinen Platz hat", () => {
    const lang = haushalt([100], { k: [60] }, (id) =>
      id === "k-0" ? "Private Haftpflichtversicherung mit Schlüsselverlust" : id,
    );

    expect(platz(baueFlussbild(lang, 335), "k-0").text.name).toMatch(/^Private Haft.*…$/);
    expect(platz(baueFlussbild(GROSS, 335), "wohnen-0").text.name).toBe("wohnen-0");
  });

  it.each([335, 689, 800, 1040])(
    "schreibt bei %i px die üblichen Kategorienamen aus",
    (breite) => {
      const bild = haushalt([1000], { Versicherungen: [60], Investments: [50], k: [1] });
      const aufbau = baueFlussbild(bild, breite);

      expect(platz(aufbau, "Versicherungen").text.name).toBe("Versicherungen");
      expect(platz(aufbau, "Investments").text.name).toBe("Investments");
      // Auch zweizeilig bleibt jeder Kategorie ihr Platz.
      const reihe = spalte(aufbau, 2);
      for (let i = 1; i < reihe.length; i++) {
        expect(mitte(reihe[i]!) - mitte(reihe[i - 1]!)).toBeGreaterThanOrEqual(26);
      }
    },
  );

  it("kürzt vor der Klammer, die zwei gleiche Namen unterscheidet", () => {
    const lang = haushalt([100, 100], { k: [60] }, (id) =>
      id === "e0"
        ? "Gehaltszahlung brutto (Alex)"
        : id === "e1"
          ? "Gehaltszahlung brutto (Sam)"
          : id,
    );
    const aufbau = baueFlussbild(lang, 335);

    expect(platz(aufbau, "e0").text.name).toMatch(/^Geh.*… \(Alex\)$/);
    expect(platz(aufbau, "e1").text.name).toMatch(/^Geh.*… \(Sam\)$/);
  });

  it("richtet sich nach der gemessenen Schrift, wenn es eine gibt", () => {
    const schmal = baueFlussbild(GROSS, 335, () => 1);
    const weit = baueFlussbild(GROSS, 335, (text) => text.length * 50);

    expect(platz(schmal, "wohnen-0").text.name).toBe("wohnen-0");
    expect(platz(weit, "wohnen-0").text.name).toMatch(/…$/);
  });

  it("stellt einen Fehlbetrag zu den Einnahmen, ohne dass etwas fehlt", () => {
    const knapp = haushalt([1000], { wohnen: [1000] });
    knapp.knoten.push(knoten("fehlbetrag", 0, 200, "fehlbetrag"));
    knapp.fluesse.push({ von: "fehlbetrag", nach: "summe", betrag: "200.00" });
    const aufbau = baueFlussbild(knapp, 1040);

    expect(platz(aufbau, "fehlbetrag").x).toBe(platz(aufbau, "e0").x);
  });

  it("überspringt einen Fluss, dessen Knoten es nicht gibt", () => {
    // Das Backend liefert so etwas nicht - aber ein halb geladenes Bild darf
    // die Seite nicht mit einem Fehler abräumen.
    const kaputt: Flussbild = {
      ...GROSS,
      fluesse: [...GROSS.fluesse, { von: "summe", nach: "gibtsnicht", betrag: "5.00" }],
    };

    expect(baueFlussbild(kaputt, 1040).baender).toHaveLength(GROSS.fluesse.length);
  });
});
