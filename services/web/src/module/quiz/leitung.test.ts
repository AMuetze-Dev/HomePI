import { describe, expect, it } from "vitest";

import type { AntwortSicht, Frage } from "./api";
import {
  bildProblem,
  naechsteHandlung,
  offlineSeit,
  sortierteAntworten,
  STANDARDZEIT,
  verteilungAus,
  zeitFuer,
} from "./leitung";
import { frage, steuerung } from "./testdaten";

const AUSWAHL: Frage = frage({
  id: "f3",
  daten: {
    typ: "auswahl",
    optionen: [
      { text: "Rot", richtig: true },
      { text: "Blau", richtig: false },
      { text: "Grün", richtig: false },
    ],
  },
});

function antwort(mehr: Partial<AntwortSicht>): AntwortSicht {
  return {
    id: "a",
    spieler_id: "s",
    spieler: "Anna",
    anzeige: "",
    eingeloggt: true,
    punkte: null,
    richtig: null,
    wert: {},
    ...mehr,
  };
}

describe("die nächste Handlung", () => {
  const zeit = { timer: true, sekunden: 20 };

  it("zeigt eine verdeckte Frage - mit der gewählten Zeit", () => {
    expect(
      naechsteHandlung(steuerung({ phase: "bereit" }), undefined, zeit),
    ).toMatchObject({
      wort: "Frage zeigen",
      aktion: { art: "zeigen", timer: true, sekunden: 20 },
    });
  });

  it("ohne Timer ohne Sekunden", () => {
    expect(
      naechsteHandlung(steuerung({ phase: "bereit" }), undefined, {
        timer: false,
        sekunden: 20,
      })?.aktion,
    ).toEqual({ art: "zeigen", timer: false });
  });

  it("sperrt, solange noch jemand fehlt - und löst auf, wenn alle da sind", () => {
    const offen = steuerung({ phase: "offen" });
    expect(naechsteHandlung(offen, undefined, zeit)?.wort).toBe("Eingabe sperren");
    const alleDa = { ...offen, spieler: offen.spieler.slice(0, 1) };
    expect(naechsteHandlung(alleDa, undefined, zeit)?.wort).toBe("Auflösen");
  });

  it("zählt einen Entwurf nicht als Antwort", () => {
    const s = steuerung({ phase: "offen" });
    const tippt = {
      ...s,
      spieler: s.spieler.slice(0, 1),
      antworten: [antwort({ eingeloggt: false })],
    };
    expect(naechsteHandlung(tippt, undefined, zeit)?.wort).toBe("Eingabe sperren");
  });

  it("löst auf, wenn die Zeit um ist - da ist nichts mehr zu sperren", () => {
    const offen = steuerung({ phase: "offen" });
    expect(naechsteHandlung(offen, undefined, zeit, true)?.wort).toBe("Auflösen");
  });

  it("wartet beim Buzzer auf das Urteil, solange jemand dran ist", () => {
    const s = steuerung({ phase: "offen" });
    const dran = {
      ...s,
      frage: s.fragen[1]!,
      buzzer: [
        { spieler_id: "s", spieler: "Oma", position: 1, urteil: "wartet" as const },
      ],
    };
    expect(naechsteHandlung(dran, undefined, zeit)).toBeNull();
    const falsch = {
      ...dran,
      buzzer: [{ ...dran.buzzer[0]!, urteil: "falsch" as const }],
    };
    expect(naechsteHandlung(falsch, undefined, zeit)?.wort).toBe("Auflösen");
  });

  it("gibt den Buzzer nach dem Zeigen erst von Hand frei", () => {
    const s = steuerung({ phase: "offen", buzzer_frei_seit: null });
    const zu = { ...s, frage: s.fragen[1]! };
    expect(naechsteHandlung(zu, undefined, { timer: true, sekunden: 20 })).toEqual({
      wort: "Buzzer freigeben",
      symbol: "start",
      aktion: { art: "buzzer/freigeben", timer: true, sekunden: 20 },
    });
    expect(
      naechsteHandlung(zu, undefined, { timer: false, sekunden: 20 })?.aktion,
    ).toEqual({ art: "buzzer/freigeben", timer: false });
  });

  it("löst beim freien Buzzer gleich auf", () => {
    const s = steuerung({ phase: "offen" });
    expect(naechsteHandlung({ ...s, frage: s.fragen[1]! }, undefined, zeit)?.wort).toBe(
      "Auflösen",
    );
  });

  it("geht nach dem Auflösen weiter - oder nirgends hin", () => {
    const s = steuerung({ phase: "aufgeloest" });
    expect(naechsteHandlung(s, s.fragen[1], zeit)?.aktion).toEqual({
      art: "frage",
      frage_id: "f2",
    });
    expect(naechsteHandlung(s, undefined, zeit)).toBeNull();
  });

  it("tut in einer beendeten Runde nichts", () => {
    const s = steuerung({ phase: "bereit" });
    expect(
      naechsteHandlung(
        { ...s, runde: { ...s.runde, status: "beendet" } },
        undefined,
        zeit,
      ),
    ).toBeNull();
  });

  it("zeigt keine Frage, der das Bild fehlt", () => {
    const s = steuerung({
      phase: "bereit",
      frage: frage({ daten: { typ: "bild", loesungen: [] }, hat_bild: false }),
    });
    expect(naechsteHandlung(s, undefined, zeit)).toBeNull();
  });
});

describe("Zeit der Runde", () => {
  it("nimmt die Zeit des Katalogs, sonst die der Runde", () => {
    expect(zeitFuer(frage({ zeitlimit: 45 }), 20)).toBe(45);
    expect(zeitFuer(frage({ zeitlimit: null }), 20)).toBe(20);
    expect(zeitFuer(frage({ zeitlimit: null }), null)).toBe(STANDARDZEIT);
  });
});

describe("Antworten nach dem Auflösen", () => {
  const liste = [
    antwort({ id: "1", spieler: "Ben", richtig: false }),
    antwort({ id: "2", spieler: "Anna", richtig: true }),
    antwort({ id: "3", spieler: "Cem", richtig: null }),
    antwort({ id: "4", spieler: "Dana", richtig: true }),
  ];

  it("stellt die richtigen nach vorn, dann die offenen, dann die falschen", () => {
    expect(sortierteAntworten(liste, true).map((a) => a.id)).toEqual([
      "2",
      "4",
      "3",
      "1",
    ]);
  });

  it("stellt bei Klicks ins Bild den nächsten Treffer nach vorn", () => {
    const klicks = [
      antwort({ id: "weit", richtig: false, abweichung: 400 }),
      antwort({ id: "rand", richtig: true, abweichung: 60 }),
      antwort({ id: "knapp", richtig: false, abweichung: 90 }),
      antwort({ id: "mitte", richtig: true, abweichung: 5 }),
    ];
    expect(sortierteAntworten(klicks, true).map((a) => a.id)).toEqual([
      "mitte",
      "rand",
      "knapp",
      "weit",
    ]);
  });

  it("lässt vor dem Auflösen die Reihenfolge des Eingangs", () => {
    expect(sortierteAntworten(liste, false).map((a) => a.id)).toEqual([
      "1",
      "2",
      "3",
      "4",
    ]);
  });
});

describe("Verteilung", () => {
  it("zählt je Option, auch Mehrfachkreuze", () => {
    const antworten = [
      antwort({ wert: { auswahl: [0] } }),
      antwort({ wert: { auswahl: [0, 2] } }),
      antwort({ wert: { auswahl: [9, -1] } }),
      antwort({ wert: { text: "x" } }),
    ];
    expect(verteilungAus(AUSWAHL, antworten)).toEqual([2, 0, 1]);
  });

  it("gibt es nur bei Auswahl und Bildauswahl", () => {
    expect(verteilungAus(frage(), [antwort({ wert: { text: "Paris" } })])).toBeNull();
  });
});

describe("Bild", () => {
  it("ist bei einer Frage ohne Bildpflicht kein Problem", () => {
    expect(bildProblem(frage())).toBeNull();
  });

  it("fehlt bei Bild- und Hotspotfrage", () => {
    expect(bildProblem(frage({ daten: { typ: "bild", loesungen: [] } }))).toMatch(
      /braucht ein Bild/,
    );
    expect(
      bildProblem(
        frage({ daten: { typ: "hotspot", ziele: [{ x: 1, y: 1, radius: 5 }] } }),
      ),
    ).toMatch(/braucht ein Bild/);
    expect(
      bildProblem(frage({ daten: { typ: "bild", loesungen: [] }, hat_bild: true })),
    ).toBeNull();
  });

  it("nennt bei der Bildauswahl die Antworten ohne Bild", () => {
    const bildauswahl = frage({
      medien: ["option-0"],
      daten: {
        typ: "bildauswahl",
        optionen: [
          { text: "A", richtig: true },
          { text: "B", richtig: false },
          { text: "C", richtig: false },
        ],
      },
    });
    expect(bildProblem(bildauswahl)).toBe("Zu Antwort 2 und 3 fehlt noch das Bild.");
  });
});

describe("offline seit", () => {
  const jetzt = "2026-11-29T20:00:00Z";
  it.each([
    ["2026-11-29T19:59:40Z", "gerade eben"],
    ["2026-11-29T19:57:00Z", "vor 3 min"],
    ["2026-11-29T18:30:00Z", "vor 1 h"],
    ["2026-11-27T20:00:00Z", "vor 2 Tagen"],
    ["kaputt", ""],
  ])("%s → %s", (zuletzt, text) => {
    expect(offlineSeit(zuletzt, jetzt)).toBe(text);
  });
});
