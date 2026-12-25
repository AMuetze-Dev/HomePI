import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ReversiSicht } from "../api";
import { ReversiSpieler } from "./ReversiSpieler";
import { ReversiTafel } from "./ReversiTafel";

const NAMEN = ["Aaron", "Lisa"];

function reversi(rest: Partial<ReversiSicht> = {}): ReversiSicht {
  const brett = Array<number>(64).fill(0);
  brett[27] = brett[36] = 2;
  brett[28] = brett[35] = 1;
  return {
    spiel: "reversi",
    brett,
    dran: 1,
    ziele: [19, 26, 37, 44],
    letzter: null,
    gedreht: [],
    ausgesetzt: null,
    zaehler: [2, 2],
    ...rest,
  };
}

describe("Reversi am Handy", () => {
  it("setzt mit einem Tipp, aber nur auf erlaubte Felder", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<ReversiSpieler sicht={reversi()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const brett = screen.getByRole("group", { name: "Reversibrett" });
    expect(within(brett).getByRole("button", { name: "a8" })).toBeDisabled();
    await userEvent.click(within(brett).getByRole("button", { name: "d6" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", feld: 19 });
  });

  it("sagt, wenn jemand aussetzen musste", () => {
    render(
      <ReversiSpieler
        sicht={reversi({ ausgesetzt: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.getByText("Lisa konnte nicht setzen - du bist nochmal dran."),
    ).toBeInTheDocument();
  });
});

describe("Reversi auf der Tafel", () => {
  it("zeigt Steine und den Stand", () => {
    render(<ReversiTafel sicht={reversi()} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "d5: Stein von Lisa" })).toBeInTheDocument();
    expect(screen.getByText("Aaron: 2")).toBeInTheDocument();
  });
});
