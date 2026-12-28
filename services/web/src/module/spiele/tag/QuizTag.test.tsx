import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { OeffentlicheFrage } from "../../quiz/api";
import type { QuizTagSicht } from "../api";
import { QuizTagSpieler } from "./QuizTag";

const NAMEN = ["Aaron", "Lisa"];

const FRAGE: OeffentlicheFrage = {
  nummer: 1,
  anzahl: 3,
  kategorie: "Erdkunde",
  typ: "auswahl",
  punkte: 1,
  text: "Welcher Fluss fließt durch Köln?",
  hat_bild: false,
  optionen: ["Elbe", "Rhein", "Main", "Weser"],
  mehrfach: false,
  elemente: [],
  minimum: null,
  maximum: null,
  schritt: null,
  einheit: "",
  links: [],
  rechts: [],
  bildoptionen: [],
  hat_ton: false,
  loesung: null,
  verteilung: [],
};

function sicht(rest: Partial<QuizTagSicht> = {}): QuizTagSicht {
  return {
    spiel: "quiztag",
    quelle: "ki",
    anzahl: 3,
    stand: ["offen", "fertig"],
    start: null,
    dauer: [null, 95],
    frage: null,
    punkte: null,
    auswertung: [],
    am_zug: [1],
    ...rest,
  };
}

describe("Quiz des Tages", () => {
  it("vor dem Los: was der andere hat, und der Knopf", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<QuizTagSpieler sicht={sicht()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("✓ 1:35")).toBeInTheDocument();
    expect(screen.queryByText(/Welcher Fluss/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Los" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "los" });
  });

  it("eine Frage wie im Quiz beantworten", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const laeuft = sicht({
      stand: ["laeuft", "offen"],
      start: new Date().toISOString(),
      frage: FRAGE,
    });
    render(<QuizTagSpieler sicht={laeuft} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("timer")).toBeInTheDocument();
    expect(screen.getByText("Frage 1 von 3 · Erdkunde")).toBeInTheDocument();
    const knopf = screen.getByRole("button", { name: "Antworten" });
    expect(knopf).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: "Rhein" }));
    await userEvent.click(knopf);
    expect(ziehe).toHaveBeenCalledWith({
      art: "antwort",
      nummer: 1,
      antwort: { auswahl: [1] },
    });
  });

  it("danach die Auflösung - mit den Antworten des anderen, wenn er fertig ist", () => {
    const fertig = sicht({
      stand: ["fertig", "fertig"],
      dauer: [80, 95],
      punkte: [2, 1],
      am_zug: [],
      auswertung: [
        {
          frage: {
            ...FRAGE,
            loesung: { anzeige: "Rhein" } as OeffentlicheFrage["loesung"],
          },
          meine: "Rhein",
          richtig: true,
          andere: "Elbe",
          andere_richtig: false,
        },
      ],
    });
    render(<QuizTagSpieler sicht={fertig} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("2 von 3 · 1:20")).toBeInTheDocument();
    expect(screen.getByText("Richtig: Rhein")).toBeInTheDocument();
    expect(screen.getByText(/Lisa: Elbe/)).toHaveTextContent("✗ falsch");
  });
});
