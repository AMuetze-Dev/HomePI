import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { GoSicht } from "../api";
import { GoSpieler } from "./GoSpieler";
import { GoTafel } from "./GoTafel";

const NAMEN = ["Aaron", "Lisa"];

function go(rest: Partial<GoSicht> = {}): GoSicht {
  return {
    spiel: "go",
    groesse: 9,
    komi: 7.5,
    brett: Array.from({ length: 81 }, () => 0),
    schwarz: 1,
    dran: 1,
    letzter: null,
    gepasst: 0,
    gefangen: [0, 0],
    gebiet: null,
    punkte: null,
    ...rest,
  };
}

describe("Go am Handy", () => {
  it("wählt einen Punkt und setzt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const brett = Array.from({ length: 81 }, (_, i) => (i === 0 ? 2 : 0));
    render(<GoSpieler sicht={go({ brett })} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(
      screen.getByRole("button", { name: "A1: weiß, Stein von Lisa" }),
    ).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "E5" }));
    await userEvent.click(screen.getByRole("button", { name: "Auf E5 setzen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", feld: 40 });
  });

  it("passt nach Rückfrage - und warnt, wenn danach gezählt wird", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<GoSpieler sicht={go({ gepasst: 1 })} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Lisa hat gepasst.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Passen" }));
    const frage = await screen.findByRole("alertdialog", { name: "Passen und zählen?" });
    await userEvent.click(within(frage).getByRole("button", { name: "Passen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "passen" });
  });
});

describe("Go auf der Tafel", () => {
  it("zeigt am Ende Fläche und Punkte", () => {
    const brett = Array.from({ length: 81 }, (_, i) => (i === 4 ? 1 : 0));
    const gebiet = Array.from({ length: 81 }, (_, i) => (i === 4 ? 1 : i < 40 ? 1 : 2));
    render(
      <GoTafel
        sicht={go({ brett, gebiet, punkte: [40, 48.5], dran: null, gepasst: 2 })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Aaron: 40 Punkte")).toBeInTheDocument();
    expect(screen.getByText("Lisa: 48,5 Punkte (mit 7,5 Komi)")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "A1: Gebiet von Aaron" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "E1: schwarz, Stein von Aaron" }),
    ).toBeInTheDocument();
  });
});
