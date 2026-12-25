import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { KalahaSicht } from "../api";
import { KalahaSpieler } from "./KalahaSpieler";
import { KalahaTafel } from "./KalahaTafel";

const NAMEN = ["Aaron", "Lisa"];

function kalaha(rest: Partial<KalahaSicht> = {}): KalahaSicht {
  return {
    spiel: "kalaha",
    mulden: [
      [4, 4, 0, 4, 4, 4],
      [4, 4, 4, 4, 4, 4],
    ],
    speicher: [0, 0],
    dran: 1,
    letzter: null,
    nochmal: false,
    gefangen: 0,
    ...rest,
  };
}

describe("Kalaha am Handy", () => {
  it("sät aus einer eigenen Mulde, leere sind gesperrt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KalahaSpieler sicht={kalaha()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("button", { name: "Mulde 3: leer" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Mulde 2: 4 Steine" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "mulde", mulde: 1 });
    expect(
      screen.getByRole("img", { name: "Mulde 1 von Lisa: 4 Steine" }),
    ).toBeInTheDocument();
  });

  it("sagt, wenn man nochmal dran ist", () => {
    render(
      <KalahaSpieler
        sicht={kalaha({ nochmal: true, speicher: [1, 0], letzter: [1, 2] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Im Speicher gelandet - nochmal!")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Dein Speicher: 1 Stein" }),
    ).toBeInTheDocument();
  });
});

describe("Kalaha auf der Tafel", () => {
  it("zeigt beide Seiten und Speicher", () => {
    render(<KalahaTafel sicht={kalaha({ speicher: [3, 5] })} namen={NAMEN} />);
    expect(
      screen.getByRole("img", { name: "Speicher von Aaron: 3 Steine" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Speicher von Lisa: 5 Steine" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
