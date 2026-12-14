import { describe, expect, it } from "vitest";

import { ApiError } from "../../api/client";
import { heute, tagLesbar } from "./darstellung";
import {
  fach,
  istVerbindungsfehler,
  mitWarteschlange,
  sende,
  speicherAblage,
  type Aktion,
} from "./offline";
import { stand } from "./testdaten";

const abhaken = (nr: string, id: string, erledigt = true): Aktion => ({
  nr,
  art: "abhaken",
  id,
  erledigt,
  geaendert_am: "2026-12-17T08:00:00Z",
});

const melden = (nr: string, produkt: string): Aktion => ({
  nr,
  art: "melden",
  begriff: "Milch",
  produkt,
  kette: "kaufland",
});

describe("Ablage je Benutzer", () => {
  it("haelt Stand und Schlange getrennt je Benutzer", async () => {
    const ablage = speicherAblage();
    const anna = fach(ablage, "anna");
    await anna.merkeStand(stand(), new Date("2026-12-17T08:00:00Z"));
    await anna.reiheEin(abhaken("1", "id-Milch"));

    expect((await anna.ladeStand())?.geholt_am).toBe("2026-12-17T08:00:00.000Z");
    expect(await fach(ablage, "ben").ladeStand()).toBeUndefined();
    expect(await fach(ablage, "ben").warteschlange()).toEqual([]);
  });

  it("zweimal derselbe Eintrag: nur das Letzte zaehlt", async () => {
    const meins = fach(speicherAblage(), "anna");
    await meins.reiheEin(abhaken("1", "id-Milch", true));
    await meins.reiheEin(abhaken("2", "id-Bier", true));
    const schlange = await meins.reiheEin(abhaken("3", "id-Milch", false));

    expect(schlange.map((a) => a.nr)).toEqual(["2", "3"]);
  });

  it("dieselbe Meldung zweimal steht einmal in der Schlange", async () => {
    const meins = fach(speicherAblage(), "anna");
    await meins.reiheEin(melden("1", "Vollmilch"));
    const schlange = await meins.reiheEin(melden("2", "Vollmilch"));

    expect(schlange.map((a) => a.nr)).toEqual(["2"]);
    expect(await meins.entferne(["2"])).toEqual([]);
  });

  it("legt Kopien ab, keine Verweise", async () => {
    const meins = fach(speicherAblage(), "anna");
    const s = stand();
    await meins.merkeStand(s, new Date());
    s.eintraege = [];

    expect((await meins.ladeStand())?.stand.eintraege).toHaveLength(3);
  });
});

describe("Stand mit Warteschlange", () => {
  it("ohne Aktionen bleibt alles", () => {
    const s = stand();
    expect(mitWarteschlange(s, [])).toBe(s);
  });

  it("zeigt Abgehaktes als erledigt", () => {
    const s = mitWarteschlange(stand(), [abhaken("1", "id-Milch")]);

    expect(s.eintraege.find((e) => e.id === "id-Milch")?.erledigt).toBe(true);
    expect(s.eintraege.find((e) => e.id === "id-Bier")?.erledigt).toBe(false);
  });

  it("markiert gemeldete Treffer und zaehlt die Meldung", () => {
    const s = mitWarteschlange(stand(), [melden("1", "weihenstephan h-milch")]);

    const kaufland = s.empfehlung.rangliste[0]!;
    expect(kaufland.treffer.find((t) => t.begriff === "Milch")?.gemeldet).toBe(true);
    expect(kaufland.treffer.find((t) => t.begriff === "Bier")?.gemeldet).toBe(false);
    expect(s.offene_meldungen).toBe(1);
  });

  it("zaehlt eine schon gemeldete Zuordnung nicht doppelt", () => {
    const basis = stand();
    const kaufland = basis.empfehlung.rangliste[0]!;
    kaufland.treffer = kaufland.treffer.map((t) =>
      t.begriff === "Milch" ? { ...t, gemeldet: true } : t,
    );
    basis.offene_meldungen = 1;

    const s = mitWarteschlange(basis, [melden("1", "Weihenstephan H-Milch")]);

    expect(s.offene_meldungen).toBe(1);
    expect(s.empfehlung.ohne_rangliste[0]?.treffer[0]?.gemeldet).toBe(false);
  });
});

describe("Senden", () => {
  it("erkennt fehlende Verbindung", () => {
    expect(istVerbindungsfehler(new TypeError("Failed to fetch"))).toBe(true);
    expect(istVerbindungsfehler(new ApiError("Bad Gateway", 502))).toBe(true);
    expect(istVerbindungsfehler(new ApiError("weg", 404))).toBe(false);
    expect(istVerbindungsfehler(new Error("anders"))).toBe(false);
  });

  it("sendet der Reihe nach und haelt bei fehlender Verbindung an", async () => {
    const gesendet: string[] = [];
    const ergebnis = await sende(
      [abhaken("1", "a"), abhaken("2", "weg"), abhaken("3", "b"), abhaken("4", "c")],
      (aktion) => {
        if (aktion.nr === "2") return Promise.reject(new ApiError("entfernt", 404));
        if (aktion.nr === "3") return Promise.reject(new TypeError("Failed to fetch"));
        gesendet.push(aktion.nr);
        return Promise.resolve();
      },
    );

    expect(ergebnis).toEqual({ gesendet: ["1"], verworfen: ["2"], offline: true });
    expect(gesendet).toEqual(["1"]);
  });
});

describe("Darstellung", () => {
  it("liest Tage als lokale Tage", () => {
    expect(tagLesbar("2026-12-17")).toBe("Do., 17.12.");
    expect(heute(new Date(2026, 0, 5, 23, 30))).toBe("2026-01-05");
  });
});
