import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Ergebnis } from "./Ergebnis";
import { ERGEBNIS } from "./testdaten";

const JETZT = new Date(2026, 11, 9, 12, 0);

function zeige(pruefung = ERGEBNIS) {
  return render(<Ergebnis pruefung={pruefung} jetzt={JETZT} />);
}

describe("Ergebnis einer Prüfung", () => {
  it("stellt die Spieler mit Befund voran, den Verstoß zuerst", () => {
    // Absichtlich verkehrt herum: die Reihenfolge kommt aus dem Prüfdienst.
    zeige({ ...ERGEBNIS, spieler: [...ERGEBNIS.spieler].reverse() });
    const zuKlaeren = screen.getByRole("list", { name: "Zu klären" });
    const zeilen = within(zuKlaeren).getAllByRole("listitem");
    expect(zeilen).toHaveLength(2);
    expect(zeilen[0]).toHaveTextContent("Tom Krüger");
    expect(zeilen[0]).toHaveTextContent("nicht spielberechtigt");
    expect(zeilen[1]).toHaveTextContent("Jan Wolf");
    expect(zeilen[1]).toHaveTextContent("selbst prüfen");
  });

  it("fasst die Spielberechtigten zusammen und klappt sie bei einem Befund ein", async () => {
    zeige();
    const gruppe = screen.getByText("1 Spieler spielberechtigt");
    expect(
      screen.getByRole("list", { name: "Spielberechtigt", hidden: true }),
    ).not.toBeVisible();
    await userEvent.click(gruppe);
    const liste = screen.getByRole("list", { name: "Spielberechtigt" });
    expect(liste).toBeVisible();
    expect(liste).toHaveTextContent("Max Schulz");
  });

  it("zeigt alle offen, wenn alle spielen dürfen", () => {
    const ok = ERGEBNIS.spieler[2]!;
    zeige({
      ...ERGEBNIS,
      gesamt: "zulaessig",
      zusammenfassung: "Alle spielberechtigt.",
      spieler: [ok, { ...ok, name: "Ole Berg", pass_nr: "0104" }],
      mannschaft: [],
    });
    expect(screen.queryByRole("list", { name: "Zu klären" })).not.toBeInTheDocument();
    expect(screen.getByText("2 Spieler spielberechtigt")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Spielberechtigt" })).toBeVisible();
  });

  it("zeigt beim Verstoß Paragraf, Grund und Erklärung", () => {
    zeige();
    const liste = screen.getByRole("list", { name: "Zu klären" });
    expect(
      within(liste).getByText("§ 68 Abs. 4 · Wartefrist nach Einsatz oben"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Spielte vor 3 Tagen in SV Musterstadt."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Nach einem Einsatz oben ruht das Spielrecht unten fünf Tage."),
    ).toBeInTheDocument();
  });

  it("markiert Ersatzspieler", () => {
    zeige();
    const zeilen = within(screen.getByRole("list", { name: "Zu klären" })).getAllByRole(
      "listitem",
    );
    expect(zeilen[1]).toHaveTextContent("Bank");
  });

  it("zeigt Befunde zur ganzen Aufstellung vor den Spielberechtigten", () => {
    zeige();
    const abschnitt = screen.getByRole("region", {
      name: "Betrifft die ganze Aufstellung",
    });
    expect(abschnitt).toHaveTextContent(
      "3 Stammspieler der höheren Mannschaft aufgestellt, erlaubt sind 2.",
    );
    const ok = screen.getByText("1 Spieler spielberechtigt");
    expect(
      abschnitt.compareDocumentPosition(ok) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("sagt, wann geprüft wurde", () => {
    zeige();
    expect(screen.getByText(/Geprüft am 07\.12\.2026 um 18:30\./)).toBeInTheDocument();
  });

  it("nennt den Entwurf knapp in der Zeile mit dem Prüfzeitpunkt", () => {
    zeige({ ...ERGEBNIS, entwurf: true });
    expect(
      screen.getByText(/Geprüft am 07\.12\.2026 um 18:30 \(Entwurf\)\./),
    ).toBeInTheDocument();
  });

  it("schweigt zum Entwurf, wenn die Aufstellung freigegeben ist", () => {
    zeige({ ...ERGEBNIS, entwurf: false });
    expect(screen.queryByText(/Entwurf/)).not.toBeInTheDocument();
  });

  it("sagt, wenn das Ergebnis nur vorläufig ist", () => {
    zeige({ ...ERGEBNIS, vorlaeufig: true, hoehere: ["SV Musterstadt"] });
    expect(screen.getByText(/Vorläufig/)).toHaveTextContent("SV Musterstadt");
  });

  it("sagt, wenn Angaben aus DFBnet fehlten", () => {
    zeige({ ...ERGEBNIS, unvollstaendig: true });
    expect(screen.getByText(/unvollständig/)).toBeInTheDocument();
  });

  it("nennt die Regeln, nach denen geprüft wurde, nach Regeldatei", async () => {
    zeige();
    await userEvent.click(screen.getByText("Wonach geprüft wird (2 Regeln)"));
    expect(screen.getByRole("heading", { name: "paragraf_68.py" })).toBeInTheDocument();
    expect(
      screen.getByText("Fünf Tage Pause nach einem Einsatz in einer höheren Mannschaft."),
    ).toBeInTheDocument();
  });

  it("erklärt, wenn keine Aufstellung gefunden wurde", () => {
    zeige({
      ...ERGEBNIS,
      gesamt: "keine_aufstellung",
      zusammenfassung: "Keine Aufstellung gefunden.",
      spieler: [],
      mannschaft: [],
    });
    expect(screen.getByText("Keine Aufstellung gefunden.")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Zu klären" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Spieler spielberechtigt$/)).not.toBeInTheDocument();
  });
});
