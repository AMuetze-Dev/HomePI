import { describe, expect, it } from "vitest";

import { BEREICHSTITEL } from "./haushaltsbuch/daten";
import {
  BREITE_VOREINSTELLUNG,
  breiteFuer,
  ersteUnterseite,
  OBERFLAECHEN,
  oberflaecheFuer,
  sichtbareUnterseiten,
  traegtTitelSelbst,
  unterseitenFuer,
} from "./register";

describe("Das Register der Oberflächen", () => {
  it("nennt für Staffelpilot die Bereiche in dieser Reihenfolge", () => {
    // Die Reihenfolge ist keine Formalie: Der erste Bereich ist die Fläche,
    // auf der man morgens landet, und die Leiste liest die Liste von oben.
    // Aufgeraeumt am 30.11.2026: Regeldateien stehen unter "Regeln", der
    // DFBnet-Zugang unter "Einstellungen", aus "Ergebnisse" wurde "Statistik".
    expect(sichtbareUnterseiten("staffelpilot").map((u) => u.wort)).toEqual([
      "Übersicht",
      "Spielprüfung",
      "Prüflauf",
      "Statistik",
      "Staffeln",
      "Vorgänge",
      "Regeln",
      "Einstellungen",
      "Leitfaden",
    ]);
  });

  it("behält die alten Adressen, ohne sie in die Leiste zu stellen", () => {
    // Verweise aus dem Leitfaden, der Einrichtung und Lesezeichen zeigen
    // noch dorthin. Sie landen an der Stelle, wo es jetzt steht.
    const alle = unterseitenFuer("staffelpilot").map((u) => u.id);
    const sichtbar = sichtbareUnterseiten("staffelpilot").map((u) => u.id);
    for (const alt of ["regeldateien", "zugang", "ergebnisse"]) {
      expect(alle).toContain(alt);
      expect(sichtbar).not.toContain(alt);
    }
  });

  it("fasst das Kinderzimmer in fünf Bereiche, die Startseite ohne eigenen Eintrag", () => {
    // Neun Bereiche waren zu viele: Plättchen stehen bei den Figuren, Geräte
    // in den Einstellungen. Die Startseite („Heute“) ist die Fläche, auf der
    // die Kachel landet - ein Eintrag in der Leiste wäre doppelt.
    expect(sichtbareUnterseiten("kinderzimmer").map((u) => u.wort)).toEqual([
      "Figuren",
      "Klänge",
      "Geschichten",
      "Tagebuch",
      "Einstellungen",
    ]);
    expect(ersteUnterseite("kinderzimmer")).toBe("uebersicht");
    // Alte Adressen führen weiter dorthin, wo es jetzt steht.
    const alle = unterseitenFuer("kinderzimmer").map((u) => u.id);
    for (const alt of ["spiele", "symbole", "geraete"]) expect(alle).toContain(alt);
  });

  it("nennt die Bereiche des Haushaltsbuchs so wie das Modul selbst", () => {
    // Die Wörter stehen zweimal: hier und in haushaltsbuch/daten.ts, weil die
    // Fläche ihren Titel schon braucht, solange sie lädt - und ein Import
    // zurück ins Register wäre ein Zyklus. Läuft das auseinander, heißt die
    // Fläche anders als der Eintrag, über den man sie aufgemacht hat.
    expect(unterseitenFuer("haushaltsbuch").map((u) => [u.id, u.wort])).toEqual(
      Object.entries(BEREICHSTITEL),
    );
  });

  it("führt im Haushaltsbuch zuerst zum Monatsplan und kennt keine Buchungen", () => {
    // Der Plan wird von Hand gepflegt - eine Entscheidung des Haushalts, siehe
    // modules/haushaltsbuch/AGENTS.md.
    const alle = unterseitenFuer("haushaltsbuch").map((u) => u.id);
    expect(ersteUnterseite("haushaltsbuch")).toBe("uebersicht");
    expect(alle).not.toContain("ueberblick");
    expect(alle).not.toContain("buchungen");
  });

  it("hält die Einrichtung aus der Leiste heraus", () => {
    // Ein Weg und keine Fläche: einmal durchlaufen, danach nur noch bei
    // Bedarf. Als Dauereintrag stünde er ab dem zweiten Tag nur im Weg --
    // eine echte Adresse bleibt er trotzdem, sonst liesse er sich weder
    // verlinken noch nach einem Neuladen fortsetzen.
    expect(sichtbareUnterseiten("staffelpilot").map((u) => u.id)).not.toContain(
      "einrichten",
    );
    expect(unterseitenFuer("staffelpilot").map((u) => u.id)).toContain("einrichten");
  });

  it("lässt ein Artefakt ohne Bereiche seinen Titel selbst tragen", () => {
    // Die Bestellungen haben keine zweite Ebene - die Angabe steht deshalb am
    // Artefakt und nicht an einem Bereich. Ohne diesen Weg stuende ueber
    // ihrer Tafel ein zweites Mal "Bestellungen".
    expect(traegtTitelSelbst("bestellungen")).toBe(true);
    expect(traegtTitelSelbst("staffelpilot", "uebersicht")).toBe(true);
    expect(traegtTitelSelbst("gibtsnicht")).toBe(false);
  });

  it("macht den ersten Bereich zur Startfläche", () => {
    expect(ersteUnterseite("staffelpilot")).toBe("uebersicht");
  });

  it("gibt Modulen ohne Bereiche auch keine", () => {
    // Ein Artefakt ohne zweite Ebene bekommt keine leere Leiste, sondern
    // gar keine - der Platz gehört dann dem Inhalt.
    expect(unterseitenFuer("bestellungen")).toEqual([]);
    expect(ersteUnterseite("bestellungen")).toBeUndefined();
  });

  it("trennt in der Verwaltung Konten von Schlüsseln", () => {
    // Die Konten zuerst: Dorthin führt "Zur Verwaltung" von der Startseite.
    expect(unterseitenFuer("verwaltung").map((u) => u.wort)).toEqual([
      "Konten",
      "Schlüssel & Dienste",
    ]);
    expect(traegtTitelSelbst("verwaltung", "konten")).toBe(true);
    expect(traegtTitelSelbst("verwaltung", "dienste")).toBe(true);
  });

  it("gibt jedem Artefakt die Breite, die seine Flächen brauchen", () => {
    expect(breiteFuer("staffelpilot")).toBe("voll");
    expect(breiteFuer("verwaltung")).toBe("weit");
    // Und wer nichts sagt, bekommt die mittlere.
    expect(breiteFuer("gibtsnicht")).toBe(BREITE_VOREINSTELLUNG);
  });

  it("lässt einen Bereich von der Breite seines Moduls abweichen", () => {
    // Die Spielprüfung lebt von der Breite, das Zugangsformular nicht: Ein
    // Eingabefeld über die ganze Monitorbreite ist unlesbar.
    expect(breiteFuer("staffelpilot", "spiele")).toBe("voll");
    expect(breiteFuer("staffelpilot", "zugang")).toBe("text");
    expect(breiteFuer("staffelpilot", "staffeln")).toBe("normal");
  });

  it("fällt für einen Bereich ohne eigene Angabe auf das Modul zurück", () => {
    expect(breiteFuer("staffelpilot", "uebersicht")).toBe("voll");
    // Und für einen erfundenen Bereich ebenso - die Seite leitet den ohnehin
    // auf den ersten um, aber die Breite darf dabei nicht undefiniert sein.
    expect(breiteFuer("staffelpilot", "gibtsnicht")).toBe("voll");
  });

  it("fällt für unbekannte Artefakte auf die Voreinstellung zurück", () => {
    // Ein Artefakt ohne eigene Oberfläche bekommt die generische Ansicht -
    // und die braucht trotzdem eine Breite.
    expect(oberflaecheFuer("gibtsnicht")).toBeUndefined();
    expect(breiteFuer("gibtsnicht")).toBe(BREITE_VOREINSTELLUNG);
    expect(unterseitenFuer("gibtsnicht")).toEqual([]);
  });

  it("vergibt jede Kennung nur einmal", () => {
    // Zwei Einträge mit derselben Kennung wären ein stiller Fehler: Der
    // zweite würde nie gefunden, weil die Suche beim ersten stehenbleibt.
    const kennungen = OBERFLAECHEN.map((o) => o.id);
    expect(new Set(kennungen).size).toBe(kennungen.length);
  });

  it("hält die Bereichskennungen je Modul eindeutig und adresstauglich", () => {
    for (const oberflaeche of OBERFLAECHEN) {
      const ids = (oberflaeche.unterseiten ?? []).map((u) => u.id);
      expect(new Set(ids).size, `${oberflaeche.id}: doppelte Bereiche`).toBe(ids.length);
      for (const id of ids) {
        // Die Kennung landet in der Adresse. Umlaute und Großbuchstaben
        // wären dort eine Quelle für Verwechslungen.
        expect(id, `${oberflaeche.id}/${id}`).toMatch(/^[a-z][a-z0-9-]*$/);
      }
    }
  });
});
