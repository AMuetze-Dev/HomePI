import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { FuenfSicht } from "../api";
import { FuenfSpieler } from "./FuenfSpieler";
import { FuenfTafel } from "./FuenfTafel";

const NAMEN = ["Aaron", "Lisa"];

function fuenf(rest: Partial<FuenfSicht> = {}): FuenfSicht {
  return {
    spiel: "fuenf",
    groesse: 15,
    brett: Array<number>(225).fill(0),
    dran: 1,
    letzter: null,
    reihe: [],
    ...rest,
  };
}

describe("Fünf in einer Reihe am Handy", () => {
  it("erst wählen, dann bestätigen - die Punkte sind klein", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<FuenfSpieler sicht={fuenf()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const brett = screen.getByRole("group", { name: "Spielbrett" });
    await userEvent.click(within(brett).getByRole("button", { name: "H8" }));
    expect(ziehe).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Auf H8 setzen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", feld: 7 * 15 + 7 });
  });

  it("besetzte Punkte und fremde Züge sind gesperrt", () => {
    const brett = Array<number>(225).fill(0);
    brett[0] = 2;
    render(
      <FuenfSpieler sicht={fuenf({ brett })} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.getByRole("button", { name: "A1: Stein von Lisa" })).toBeDisabled();
  });
});

describe("Fünf in einer Reihe auf der Tafel", () => {
  it("zeigt die Steine", () => {
    const brett = Array<number>(225).fill(0);
    brett[16] = 1;
    render(<FuenfTafel sicht={fuenf({ brett, dran: 2 })} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "B2: Stein von Aaron" })).toBeInTheDocument();
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
  });
});
