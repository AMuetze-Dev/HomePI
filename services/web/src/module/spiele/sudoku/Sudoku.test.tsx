import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SudokuSicht } from "../api";
import { SudokuSpieler } from "./SudokuSpieler";
import { SudokuTafel } from "./SudokuTafel";

const NAMEN = ["Aaron", "Lisa"];

function sudoku(rest: Partial<SudokuSicht> = {}): SudokuSicht {
  const vorgabe = Array<number>(81).fill(0);
  vorgabe[0] = 5;
  vorgabe[10] = 3;
  const eintraege = Array<number>(81).fill(0);
  eintraege[1] = 7;
  const von = Array<number>(81).fill(0);
  von[1] = 2;
  return {
    spiel: "sudoku",
    vorgabe,
    eintraege,
    von,
    notizen: Array.from({ length: 81 }, () => []),
    konflikte: [],
    markiert: [],
    pruefungen: 0,
    offen: 78,
    loesung: null,
    ...rest,
  };
}

describe("Sudoku am Handy", () => {
  it("Feld antippen, dann die Zahl", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SudokuSpieler sicht={sudoku()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const gitter = screen.getByRole("group", { name: "Sudoku" });
    expect(
      within(gitter).getByRole("button", { name: "Zeile 1, Spalte 1: 5, Vorgabe" }),
    ).toBeDisabled();
    expect(
      within(gitter).getByRole("button", { name: "Zeile 1, Spalte 2: 7 von Lisa" }),
    ).toBeEnabled();
    await userEvent.click(
      within(gitter).getByRole("button", { name: "Zeile 1, Spalte 3: leer" }),
    );
    await userEvent.click(
      within(screen.getByRole("group", { name: "Zahlen" })).getByRole("button", {
        name: "4",
      }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "eintragen", feld: 2, zahl: 4 });
  });

  it("schreibt Notizen und löscht", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SudokuSpieler sicht={sudoku()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(
      screen.getByRole("button", { name: "Zeile 1, Spalte 3: leer" }),
    );
    await userEvent.click(screen.getByRole("radio", { name: "Notiz" }));
    await userEvent.click(screen.getByRole("button", { name: "6" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "notiz", feld: 2, zahl: 6 });
    await userEvent.click(screen.getByRole("button", { name: "Löschen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "notiz", feld: 2, zahl: 0 });
  });

  it("zeigt doppelte und falsche Zahlen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SudokuSpieler
        sicht={sudoku({ konflikte: [0, 1], markiert: [1], pruefungen: 1 })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(
      screen.getByRole("button", {
        name: "Zeile 1, Spalte 2: 7 von dir, doppelt, falsch",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("1× nachgesehen")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Fehler zeigen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "pruefen" });
  });
});

describe("Sudoku auf der Tafel", () => {
  it("zeigt, wie weit die beiden sind", () => {
    render(<SudokuTafel sicht={sudoku({ markiert: [1, 2] })} namen={NAMEN} />);
    expect(
      screen.getByText("Noch 78 Felder frei. 2 Zahlen sind falsch."),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Zeile 1, Spalte 2: 7 von Lisa, falsch" }),
    ).toBeInTheDocument();
  });

  it("zeigt am Ende die Lösung", () => {
    const loesung = Array.from({ length: 81 }, (_, i) => (i % 9) + 1);
    render(<SudokuTafel sicht={sudoku({ loesung })} namen={NAMEN} />);
    expect(
      screen.getByRole("img", { name: "Zeile 1, Spalte 3: 3, Lösung" }),
    ).toBeInTheDocument();
  });
});
