import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { BackgammonSicht } from "../api";
import { BackgammonSpieler } from "./BackgammonSpieler";
import { BackgammonTafel } from "./BackgammonTafel";

const NAMEN = ["Aaron", "Lisa"];

function brett(): number[] {
  const b = Array<number>(24).fill(0);
  b[23] = 2;
  b[12] = 5;
  b[7] = 3;
  b[5] = 5;
  b[0] = -2;
  b[11] = -5;
  b[16] = -3;
  b[18] = -5;
  return b;
}

function backgammon(rest: Partial<BackgammonSicht> = {}): BackgammonSicht {
  return {
    spiel: "backgammon",
    brett: brett(),
    bar: [0, 0],
    ab: [0, 0],
    dran: 1,
    wurf: [3, 5],
    wuerfel: [3, 5],
    zuege: [
      { von: 12, nach: [9, 7] },
      { von: 7, nach: [4, 2] },
    ],
    letzte: [],
    verfallen: [],
    ...rest,
  };
}

describe("Backgammon am Handy", () => {
  it("zieht von Zunge zu Zunge", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <BackgammonSpieler sicht={backgammon()} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    const tisch = screen.getByRole("group", { name: "Backgammonbrett" });
    expect(
      within(tisch).getByRole("button", { name: "Zunge 6: 5 deine Steine" }),
    ).toBeDisabled();
    await userEvent.click(
      within(tisch).getByRole("button", { name: "Zunge 13: 5 deine Steine" }),
    );
    await userEvent.click(within(tisch).getByRole("button", { name: "Zunge 10: leer" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: 12, nach: 9 });
  });

  it("zählt für den zweiten Platz aus seiner Sicht", () => {
    render(
      <BackgammonSpieler
        sicht={backgammon({ dran: 2, zuege: [] })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.getByRole("button", { name: "Zunge 6: 5 deine Steine" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Zunge 24: 2 deine Steine" }),
    ).toBeInTheDocument();
  });

  it("zeigt den Wurf und was davon noch übrig ist", () => {
    render(
      <BackgammonSpieler
        sicht={backgammon({ wuerfel: [5] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("img", { name: "Wurf: 3 (gesetzt), 5" })).toBeInTheDocument();
  });

  it("trägt ab", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const b = Array<number>(24).fill(0);
    b[2] = 1;
    b[23] = -15;
    render(
      <BackgammonSpieler
        sicht={backgammon({ brett: b, ab: [14, 0], zuege: [{ von: 2, nach: ["aus"] }] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Zunge 3: 1 dein Stein" }));
    await userEvent.click(screen.getByRole("button", { name: "Abtragen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: 2, nach: "aus" });
  });
});

describe("Backgammon auf der Tafel", () => {
  it("zeigt das Brett aus Sicht von Platz 1", () => {
    render(<BackgammonTafel sicht={backgammon()} namen={NAMEN} />);
    expect(
      screen.getByRole("img", { name: "Zunge 1: 2 Steine von Lisa" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
  });
});
