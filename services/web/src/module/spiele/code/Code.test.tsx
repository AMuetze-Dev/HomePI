import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { CodeSicht } from "../api";
import { CodeSpieler } from "./CodeSpieler";
import { CodeTafel } from "./CodeTafel";

const NAMEN = ["Aaron", "Lisa"];

function code(rest: Partial<CodeSicht> = {}): CodeSicht {
  return {
    spiel: "code",
    farben: 6,
    laenge: 4,
    phase: "verstecken",
    eigener_code: null,
    codes: [null, null],
    versteckt: [false, false],
    versuche: [[], []],
    grenze: 10,
    am_zug: [1, 2],
    ...rest,
  };
}

describe("Codeknacker am Handy", () => {
  it("setzt einen Code aus der Palette zusammen und versteckt ihn", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<CodeSpieler sicht={code()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const palette = screen.getByRole("group", { name: "Farben" });
    for (const farbe of ["Blau", "Blau", "Grün", "Weiß"]) {
      await userEvent.click(within(palette).getByRole("button", { name: farbe }));
    }
    expect(
      screen.getByRole("button", { name: "Platz 3: Grün - entfernen" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Code verstecken" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "verstecken", code: [0, 0, 2, 5] });
  });

  it("der Knopf geht erst, wenn alle vier Plätze belegt sind", () => {
    render(<CodeSpieler sicht={code()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Code verstecken" })).toBeDisabled();
  });

  it("zeigt Versuche mit Bewertung und rät weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = code({
      phase: "raten",
      eigener_code: [1, 1, 1, 1],
      codes: [[1, 1, 1, 1], null],
      versteckt: [true, true],
      versuche: [[{ code: [0, 1, 2, 3], schwarz: 1, weiss: 2 }], []],
    });
    render(<CodeSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const liste = screen.getByRole("list", { name: "Deine Versuche" });
    expect(within(liste).getByText("1 richtig, 2 an anderer Stelle")).toBeInTheDocument();
    const palette = screen.getByRole("group", { name: "Farben" });
    for (const farbe of ["Gelb", "Gelb", "Gelb", "Gelb"]) {
      await userEvent.click(within(palette).getByRole("button", { name: farbe }));
    }
    await userEvent.click(screen.getByRole("button", { name: "Raten (2 von 10)" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "raten", code: [3, 3, 3, 3] });
  });
});

describe("Codeknacker auf der Tafel", () => {
  it("zeigt den Fortschritt beider, aber keinen Code", () => {
    const sicht = code({
      phase: "raten",
      versteckt: [true, true],
      versuche: [[{ code: [0, 1, 2, 3], schwarz: 4, weiss: 0 }], []],
    });
    render(<CodeTafel sicht={sicht} namen={NAMEN} />);
    expect(screen.getByText("Aaron hat geknackt - in 1 Versuch.")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Versuche von Lisa" })).toBeInTheDocument();
  });
});
