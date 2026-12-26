import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { KennenSicht } from "../api";
import { KennenSpieler } from "./KennenSpieler";
import { KennenTafel } from "./KennenTafel";

const NAMEN = ["Aaron", "Lisa"];

function kennen(rest: Partial<KennenSicht> = {}): KennenSicht {
  return {
    spiel: "kennen",
    runde: 3,
    runden: 10,
    frage: "Berge oder Meer?",
    optionen: ["Berge", "Meer"],
    phase: "fragen",
    beantwortet: [false, false],
    antworten: [null, null],
    punkte: [1, 2],
    partner: [2, 1],
    ...rest,
  };
}

describe("Wer kennt wen besser am Handy", () => {
  it("antwortet erst, wenn beides gewählt ist", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KennenSpieler sicht={kennen()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const antworten = screen.getByRole("button", { name: "Antworten" });
    expect(antworten).toBeDisabled();
    const ich = within(screen.getByRole("group", { name: "Deine Antwort" }));
    await userEvent.click(ich.getByRole("button", { name: "Meer" }));
    const tipp = within(screen.getByRole("group", { name: "Was antwortet Lisa?" }));
    await userEvent.click(tipp.getByRole("button", { name: "Berge" }));
    await userEvent.click(antworten);
    expect(ziehe).toHaveBeenCalledWith({ art: "antworten", selbst: 1, tipp: 0 });
  });

  it("wartet nach der eigenen Antwort", () => {
    render(
      <KennenSpieler
        sicht={kennen({ beantwortet: [true, false], antworten: [[1, 0], null] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.getByText("Du: Meer - Tipp für Lisa: Berge. Warte auf Lisa …"),
    ).toBeVisible();
  });

  it("deckt auf, zählt und geht weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <KennenSpieler
        sicht={kennen({
          phase: "aufgedeckt",
          beantwortet: [true, true],
          antworten: [
            [1, 0],
            [0, 0],
          ],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Tipp: Berge - richtig ✓")).toBeInTheDocument();
    expect(screen.getByText("Tipp: Berge - daneben ✗")).toBeInTheDocument();
    expect(screen.getByText("Du 1 · Lisa 2")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nächste Frage" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });
});

describe("Wer kennt wen besser auf der Tafel", () => {
  it("verrät vor dem Aufdecken nur, wer fertig ist", () => {
    render(<KennenTafel sicht={kennen({ beantwortet: [true, false] })} namen={NAMEN} />);
    expect(screen.getByText("Aaron: hat geantwortet ✓")).toBeInTheDocument();
    expect(screen.getByText("Lisa: überlegt …")).toBeInTheDocument();
  });
});

describe("Paar gegen Paar", () => {
  const VIER = ["Aaron", "Lisa", "Tom", "Mia"];
  const paare = (rest: Partial<KennenSicht> = {}) =>
    kennen({
      beantwortet: [false, false, false, false],
      antworten: [null, null, null, null],
      punkte: [1, 0, 2, 1],
      partner: [3, 4, 1, 2],
      ...rest,
    });

  it("tippt den Partner, nicht den Nachbarn", () => {
    render(<KennenSpieler sicht={paare()} sitz={2} namen={VIER} ziehe={vi.fn()} />);
    expect(screen.getByRole("group", { name: "Was antwortet Mia?" })).toBeInTheDocument();
  });

  it("nennt, auf wen noch gewartet wird", () => {
    render(
      <KennenSpieler
        sicht={paare({
          beantwortet: [true, false, true, false],
          antworten: [[0, 1], null, null, null],
        })}
        sitz={1}
        namen={VIER}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText(/Warte auf Lisa, Mia/)).toBeInTheDocument();
  });

  it("deckt alle vier auf und zählt je Paar", () => {
    render(
      <KennenTafel
        sicht={paare({
          phase: "aufgedeckt",
          beantwortet: [true, true, true, true],
          antworten: [
            [0, 1],
            [0, 0],
            [1, 0],
            [1, 1],
          ],
        })}
        namen={VIER}
      />,
    );
    const liste = within(screen.getByRole("list", { name: "Aufgedeckt" }));
    expect(liste.getAllByRole("listitem")).toHaveLength(4);
    expect(liste.getByText(/Tipp für Tom: Meer - richtig/)).toBeInTheDocument();
    expect(screen.getByText("Aaron & Tom 3 · Lisa & Mia 1")).toBeInTheDocument();
  });
});
