import { describe, expect, it } from "vitest";

import { hatBegonnen, istVorbei, wannGeprueft } from "./zeit";

// Ortszeit bauen, damit der Test in jeder Zeitzone dasselbe meint.
const JETZT = new Date(2026, 11, 9, 12, 0);

function vor(minuten: number): string {
  return new Date(JETZT.getTime() - minuten * 60_000).toISOString();
}

describe("wann geprüft wurde", () => {
  it("eben", () => {
    expect(wannGeprueft(vor(0), JETZT)).toBe("gerade eben");
  });

  it("vor einer und vor mehreren Minuten", () => {
    expect(wannGeprueft(vor(1), JETZT)).toBe("vor 1 Minute");
    expect(wannGeprueft(vor(59), JETZT)).toBe("vor 59 Minuten");
  });

  it("heute und gestern mit Uhrzeit", () => {
    expect(wannGeprueft(new Date(2026, 11, 9, 8, 5).toISOString(), JETZT)).toBe(
      "heute um 08:05",
    );
    expect(wannGeprueft(new Date(2026, 11, 8, 18, 30).toISOString(), JETZT)).toBe(
      "gestern um 18:30",
    );
  });

  it("früher mit Datum", () => {
    expect(wannGeprueft(new Date(2026, 11, 7, 18, 30).toISOString(), JETZT)).toBe(
      "am 07.12.2026 um 18:30",
    );
  });

  it("ohne lesbaren Zeitpunkt leer", () => {
    expect(wannGeprueft("quatsch", JETZT)).toBe("");
  });
});

describe("ob ein Spiel vorbei ist", () => {
  it("gestern ja, heute und morgen nein", () => {
    expect(istVorbei("2026-12-08", JETZT)).toBe(true);
    expect(istVorbei("2026-12-09", JETZT)).toBe(false);
    expect(istVorbei("2026-12-10", JETZT)).toBe(false);
  });

  it("ohne Datum nicht", () => {
    expect(istVorbei(null, JETZT)).toBe(false);
  });
});

describe("ob ein Spiel begonnen hat", () => {
  it("an anderen Tagen entscheidet das Datum", () => {
    expect(hatBegonnen("2026-12-08", "20:00", JETZT)).toBe(true);
    expect(hatBegonnen("2026-12-10", "08:00", JETZT)).toBe(false);
  });

  it("heute die Anstoßzeit", () => {
    expect(hatBegonnen("2026-12-09", "11:59", JETZT)).toBe(true);
    expect(hatBegonnen("2026-12-09", "12:01", JETZT)).toBe(false);
  });

  it("heute ohne Anstoßzeit ja, ohne Datum nein", () => {
    expect(hatBegonnen("2026-12-09", "", JETZT)).toBe(true);
    expect(hatBegonnen(null, "", JETZT)).toBe(false);
  });
});
