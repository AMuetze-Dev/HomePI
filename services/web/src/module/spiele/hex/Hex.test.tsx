import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { HexSicht } from "../api";
import { HexSpieler } from "./HexSpieler";
import { HexTafel } from "./HexTafel";

const NAMEN = ["Aaron", "Lisa"];

function hex(rest: Partial<HexSicht> = {}): HexSicht {
  return {
    spiel: "hex",
    groesse: 9,
    brett: Array.from({ length: 81 }, () => 0),
    dran: 1,
    letzter: null,
    darf_tauschen: false,
    getauscht: false,
    weg: [],
    ...rest,
  };
}

describe("Hex am Handy", () => {
  it("wählt ein Feld und setzt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<HexSpieler sicht={hex()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du: oben ↔ unten")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "C2" }));
    await userEvent.click(screen.getByRole("button", { name: "Auf C2 setzen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", feld: 11 });
  });

  it("bietet dem Zweiten das Tauschen an", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const brett = Array.from({ length: 81 }, (_, i) => (i === 40 ? 1 : 0));
    render(
      <HexSpieler
        sicht={hex({ brett, dran: 2, darf_tauschen: true, letzter: 40 })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByRole("button", { name: "E5: Stein von Aaron" })).toBeDisabled();
    await userEvent.click(
      screen.getByRole("button", { name: "Ersten Stein übernehmen" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "tauschen" });
  });
});

describe("Hex auf der Tafel", () => {
  it("zeigt Steine und Richtungen", () => {
    const brett = Array.from({ length: 81 }, (_, i) => (i === 0 ? 2 : 0));
    render(<HexTafel sicht={hex({ brett, dran: 1 })} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "A1: Stein von Lisa" })).toBeInTheDocument();
    expect(screen.getByText("Lisa: links ↔ rechts")).toBeInTheDocument();
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
  });
});
