import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { VierSicht } from "../api";
import { VierSpieler } from "./VierSpieler";
import { VierTafel } from "./VierTafel";

const NAMEN = ["Aaron", "Lisa"];

function vier(rest: Partial<VierSicht> = {}): VierSicht {
  return {
    spiel: "vier",
    breite: 7,
    hoehe: 6,
    brett: Array.from({ length: 6 }, () => Array<number>(7).fill(0)),
    dran: 1,
    letzter: null,
    gewinnreihe: [],
    ...rest,
  };
}

describe("Vier gewinnt am Handy", () => {
  it("wirft mit einem Tipp in die Spalte ein", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<VierSpieler sicht={vier()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "In Spalte 4 einwerfen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "einwurf", spalte: 3 });
  });

  it("wartet, wenn der andere dran ist", () => {
    render(
      <VierSpieler sicht={vier({ dran: 2 })} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "In Spalte 1 einwerfen" })).toBeDisabled();
  });

  it("eine volle Spalte nimmt nichts mehr", () => {
    const brett = vier().brett.map((zeile) => zeile.map((_, x) => (x === 0 ? 1 : 0)));
    render(
      <VierSpieler sicht={vier({ brett })} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.getByRole("button", { name: "In Spalte 1 einwerfen" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "In Spalte 2 einwerfen" })).toBeEnabled();
  });
});

describe("Vier gewinnt auf der Tafel", () => {
  it("zeigt, wessen Steine wo liegen", () => {
    const brett = vier().brett.map((zeile, y) =>
      zeile.map((_, x) => (y === 5 && x === 3 ? 2 : 0)),
    );
    render(<VierTafel sicht={vier({ brett, dran: 1 })} namen={NAMEN} />);
    const feld = screen.getByRole("group", { name: "Brett" });
    expect(within(feld).getByRole("img", { name: "D6: Lisa" })).toBeInTheDocument();
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
