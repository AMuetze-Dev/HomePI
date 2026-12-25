import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { NebelSicht } from "../api";
import { NebelSpieler } from "./NebelSpieler";
import { NebelTafel } from "./NebelTafel";

const NAMEN = ["Aaron", "Lisa"];

function nebel(rest: Partial<NebelSicht> = {}): NebelSicht {
  return {
    spiel: "nebel",
    breite: 6,
    hoehe: 6,
    phase: "gefecht",
    figuren: [
      { feld: 32, sitz: 1, staerke: 3, enttarnt: false },
      { feld: 35, sitz: 1, staerke: 0, enttarnt: false },
      { feld: 26, sitz: 2, staerke: null, enttarnt: false },
      { feld: 0, sitz: 2, staerke: 4, enttarnt: true },
    ],
    bereit: [true, true],
    dran: 1,
    zuege: [{ von: 32, nach: [26, 31, 33] }],
    reihen: [],
    letzter: null,
    kampf: null,
    gefallen: [[], []],
    ...rest,
  };
}

describe("Nebelschlacht am Handy", () => {
  it("wählt eine Figur und greift an", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<NebelSpieler sicht={nebel()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const feld = screen.getByRole("group", { name: "Schlachtfeld" });
    await userEvent.click(within(feld).getByRole("button", { name: "c1: deine 3" }));
    await userEvent.click(
      within(feld).getByRole("button", { name: "c2: verdeckte Figur von Lisa" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: 32, nach: 26 });
    expect(within(feld).getByRole("button", { name: "f1: deine Krone" })).toBeDisabled();
  });

  it("stellt beim Aufstellen um und meldet sich bereit", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = nebel({
      phase: "aufstellen",
      bereit: [false, false],
      dran: null,
      zuege: [],
      reihen: [24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35],
    });
    render(<NebelSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "c1: deine 3" }));
    await userEvent.click(screen.getByRole("button", { name: "a1" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "tauschen", a: 32, b: 30 });
    await userEvent.click(screen.getByRole("button", { name: "Bereit" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "bereit" });
  });

  it("erzählt den letzten Kampf", () => {
    const sicht = nebel({
      kampf: { angreifer: 4, verteidiger: 3, sitz: 2, ausgang: "angreifer" },
    });
    render(<NebelSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Lisas 4 schlägt deine 3.")).toBeInTheDocument();
  });
});

describe("Nebelschlacht auf der Tafel", () => {
  it("zeigt nur Enttarntes", () => {
    render(
      <NebelTafel
        sicht={nebel({
          figuren: nebel().figuren.map((f) => ({
            ...f,
            staerke: f.enttarnt ? f.staerke : null,
          })),
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByRole("img", { name: "a6: 4 von Lisa" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "c1: verdeckte Figur von Aaron" }),
    ).toBeInTheDocument();
  });
});
