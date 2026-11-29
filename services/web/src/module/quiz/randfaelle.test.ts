import { describe, expect, it } from "vitest";

import { codeAusEingabe, restSekunden, versatzVon } from "./abruf";
import { beitrittsAdresse, leitungsAdresse } from "./adresse";
import { alsEingabe, entwurfAus, leererEntwurf, vollstaendig } from "./entwurf";
import { oeffentlicheFrage } from "./testdaten";
import { bereinigt, LEERE_FRAGE, zeilen } from "./vorlage";

/*
 * Randfälle der reinen Helfer: Grenzen, Eingaben vom Handy in allen
 * Schreibweisen und Werte, die nie kommen sollten - und doch kommen, etwa
 * nach einer Typänderung der Frage.
 */

const NULL = Date.parse("2026-11-29T20:00:00Z");

describe("Countdown", () => {
  it("rundet einen angebrochenen Rest auf - bei 0,1 s steht noch 1", () => {
    expect(restSekunden("2026-11-29T20:00:00.100Z", 0, NULL)).toBe(1);
    expect(restSekunden("2026-11-29T20:00:00.000Z", 0, NULL)).toBe(0);
  });

  it("zeigt bei einer unlesbaren Frist null statt NaN", () => {
    expect(restSekunden("kaputt", 0, NULL)).toBe(0);
  });

  it("rechnet mit einer Uhr, die nachgeht", () => {
    const versatz = versatzVon("2026-11-29T20:00:00Z", NULL - 30_000);
    expect(versatz).toBe(30_000);
    expect(restSekunden("2026-11-29T20:00:30Z", versatz, NULL - 30_000)).toBe(30);
  });
});

describe("Codes eintippen", () => {
  it("entfernt Leerraum aller Art und Striche", () => {
    expect(codeAusEingabe("\tab c\n-2 3 4 ")).toBe("ABC234");
  });

  it("lässt andere Zeichen stehen - das Backend lehnt sie ab", () => {
    expect(codeAusEingabe("abc_234")).toBe("ABC_234");
  });
});

describe("Adressen", () => {
  it("verträgt eine Basis mit einem oder mehreren Schrägstrichen am Ende", () => {
    expect(beitrittsAdresse("https://quiz.example/", "ABC234")).toBe(
      "https://quiz.example/modul/quiz/spielen?code=ABC234",
    );
    expect(beitrittsAdresse("https://quiz.example//", "ABC234")).toBe(
      "https://quiz.example/modul/quiz/spielen?code=ABC234",
    );
  });

  it("kodiert den Moderatorcode für die Adresse", () => {
    expect(leitungsAdresse("https://q.example", "AB CD&x")).toBe(
      "https://q.example/modul/quiz/leiten?zugang=AB%20CD%26x",
    );
  });
});

describe("Antwortentwurf", () => {
  const zahl = oeffentlicheFrage({ typ: "zahl" });

  it.each([
    ["1,5", true],
    ["-3", true],
    ["1e3", true],
    ["", false],
    ["   ", false],
    ["abc", false],
    ["Infinity", false],
    ["1,5,3", false],
  ])("hält %j für %s", (eingabe, ergebnis) => {
    expect(vollstaendig(zahl, { ...leererEntwurf(zahl), zahl: eingabe })).toBe(ergebnis);
  });

  it("schickt das Komma als Punkt", () => {
    expect(alsEingabe(zahl, { ...leererEntwurf(zahl), zahl: "2,75" })).toEqual({
      zahl: 2.75,
      eingeloggt: true,
    });
  });

  it("schickt einen Hotspot ohne Stelle ohne Koordinaten", () => {
    const hotspot = oeffentlicheFrage({ typ: "hotspot" });
    expect(alsEingabe(hotspot, leererEntwurf(hotspot))).toEqual({ eingeloggt: true });
    expect(vollstaendig(hotspot, { ...leererEntwurf(hotspot), x: 0, y: 0 })).toBe(true);
  });

  it("verlangt beim Zuordnen jede Zeile", () => {
    const zuordnen = oeffentlicheFrage({ typ: "zuordnen", links: ["A", "B"] });
    const entwurf = { ...leererEntwurf(zuordnen), zuordnung: { "0": "r1" } };
    expect(vollstaendig(zuordnen, entwurf)).toBe(false);
    expect(
      vollstaendig(zuordnen, { ...entwurf, zuordnung: { "0": "r1", "1": "r2" } }),
    ).toBe(true);
  });

  it("legt den Schätzregler in die Mitte des Bereichs", () => {
    const schaetzung = oeffentlicheFrage({
      typ: "schaetzung",
      minimum: -10,
      maximum: 30,
    });
    expect(leererEntwurf(schaetzung).zahl).toBe("10");
  });

  it("übersteht gespeicherte Werte vom falschen Typ", () => {
    const frage = oeffentlicheFrage({ typ: "zahl" });
    const entwurf = entwurfAus(frage, {
      text: 3,
      zahl: "drei",
      auswahl: "0",
      x: "1",
      reihenfolge: null,
      zuordnung: null,
    });
    expect(entwurf).toEqual(leererEntwurf(frage));
  });

  it("nimmt Freitext aus Leerzeichen nicht an", () => {
    const frage = oeffentlicheFrage();
    expect(vollstaendig(frage, { ...leererEntwurf(frage), text: " \n\t" })).toBe(false);
  });
});

describe("Frage bereinigen", () => {
  it("wirft leere Lösungen und Elemente weg und schneidet Ränder ab", () => {
    const frage = bereinigt({
      ...LEERE_FRAGE,
      text: "  Frage?  ",
      kategorie: " Erdkunde ",
      daten: { typ: "freitext", loesungen: [" Paris ", "", "  ", "paris"] },
    });
    expect(frage.text).toBe("Frage?");
    expect(frage.kategorie).toBe("Erdkunde");
    expect(frage.daten).toEqual({ typ: "freitext", loesungen: ["Paris", "paris"] });
  });

  it("behält ein halbes Paar, damit das Backend es benennt", () => {
    const frage = bereinigt({
      ...LEERE_FRAGE,
      daten: {
        typ: "zuordnen",
        paare: [
          { links: " A ", rechts: " 1 " },
          { links: "", rechts: "" },
          { links: "B", rechts: "" },
        ],
      },
    });
    expect(frage.daten).toEqual({
      typ: "zuordnen",
      paare: [
        { links: "A", rechts: "1" },
        { links: "B", rechts: "" },
      ],
    });
  });

  it("trägt keine gespeicherten Kennungen in die Anfrage", () => {
    const gespeichert = { ...LEERE_FRAGE, id: "f1", position: 3 } as typeof LEERE_FRAGE;
    expect(Object.keys(bereinigt(gespeichert)).sort()).toEqual(
      ["daten", "kategorie", "punkte", "text", "zeitlimit"].sort(),
    );
  });

  it("teilt eingefügten Windows-Text an jedem Zeilenende", () => {
    expect(zeilen("a\r\nb\nc").map((z) => z.trim())).toEqual(["a", "b", "c"]);
  });
});
