import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { KaeseSicht } from "../api";
import { KaeseSpieler } from "./KaeseSpieler";
import { KaeseTafel } from "./KaeseTafel";

const NAMEN = ["Aaron", "Lisa"];

function kaese(rest: Partial<KaeseSicht> = {}): KaeseSicht {
  return {
    spiel: "kaese",
    kaestchen_zahl: 5,
    waagrecht: Array.from({ length: 6 }, () => Array<number>(5).fill(0)),
    senkrecht: Array.from({ length: 5 }, () => Array<number>(6).fill(0)),
    kaestchen: Array.from({ length: 5 }, () => Array<number>(5).fill(0)),
    dran: 1,
    letzter: null,
    punkte: [0, 0],
    ...rest,
  };
}

describe("Käsekästchen am Handy", () => {
  it("zieht einen Strich zwischen zwei Punkten", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KaeseSpieler sicht={kaese()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const feld = screen.getByRole("group", { name: "Kästchenfeld" });
    await userEvent.click(within(feld).getByRole("button", { name: "Strich A1 bis B1" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "strich", richtung: "h", x: 0, y: 0 });
    await userEvent.click(within(feld).getByRole("button", { name: "Strich B2 bis B3" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "strich", richtung: "v", x: 1, y: 1 });
  });

  it("gezogene Striche sind gesperrt", () => {
    const sicht = kaese();
    sicht.waagrecht[0]![0] = 2;
    render(<KaeseSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(
      screen.getByRole("button", { name: "Strich A1 bis B1: gezogen von Lisa" }),
    ).toBeDisabled();
  });
});

describe("Käsekästchen auf der Tafel", () => {
  it("zeigt, wem die Kästchen gehören", () => {
    const sicht = kaese({ punkte: [1, 0] });
    sicht.kaestchen[0]![0] = 1;
    render(<KaeseTafel sicht={sicht} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "Kästchen A1: Aaron" })).toBeInTheDocument();
    expect(screen.getByText("Aaron: 1")).toBeInTheDocument();
  });
});
