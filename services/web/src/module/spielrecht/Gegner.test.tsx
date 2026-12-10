import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GegnerErgebnis } from "./Gegner";
import { GEGNER } from "./testdaten";

const JETZT = new Date(2026, 11, 9, 12, 0);

function zeige(gegner = GEGNER) {
  return render(<GegnerErgebnis gegner={gegner} jetzt={JETZT} />);
}

describe("Ergebnis der Gegenprüfung", () => {
  it("nennt Gegner, Antwort und Zeitpunkt", () => {
    zeige();
    const ergebnis = screen.getByText("15 Spieler geprüft, 1 möglicher Verstoß.");
    expect(ergebnis.parentElement).toHaveTextContent("FC Beispiel 2");
    expect(ergebnis.parentElement).toHaveTextContent("Geprüft am 07.12.2026 um 18:30.");
  });

  it("zeigt je Befund Spieler, Paragraf und Grund", () => {
    zeige();
    const zeile = screen.getByRole("listitem");
    expect(zeile).toHaveTextContent("Uwe Fremd");
    expect(zeile).toHaveTextContent("§ 68 Abs. 4 · Wartefrist nach Einsatz oben");
    expect(zeile).toHaveTextContent("Spielte vor 2 Tagen in FC Beispiel.");
  });

  it("sagt, dass die höheren Mannschaften nur aus dem Namen kommen", () => {
    zeige();
    expect(screen.getByText(/Vorläufig/)).toHaveTextContent("FC Beispiel");
  });

  it("sagt auch, wenn keine höhere Mannschaft zu erkennen ist", () => {
    zeige({ ...GEGNER, hoehere: [] });
    expect(screen.getByText(/Vorläufig/)).toHaveTextContent("keine höhere Mannschaft");
  });

  it("nennt, was sich nicht prüfen ließ", () => {
    zeige({ ...GEGNER, luecken: ["Es gibt noch keine Spielminuten."] });
    expect(screen.getByText("Es gibt noch keine Spielminuten.")).toBeInTheDocument();
  });

  it("zeigt ohne Befund keine leere Liste", () => {
    zeige({
      ...GEGNER,
      gesamt: "sauber",
      zusammenfassung: "15 Spieler geprüft, kein Verstoß gefunden.",
      befunde: [],
    });
    expect(screen.getByText(/kein Verstoß gefunden/)).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
