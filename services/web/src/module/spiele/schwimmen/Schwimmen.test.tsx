import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SchwimmSicht } from "../api";
import { SchwimmSpieler } from "./SchwimmSpieler";
import { SchwimmTafel } from "./SchwimmTafel";

const NAMEN = ["Aaron", "Lisa"];

function schwimm(rest: Partial<SchwimmSicht> = {}): SchwimmSicht {
  return {
    spiel: "schwimmen",
    haende: [["herz-A", "herz-K", "pik-7"], null],
    werte: [21, null],
    mitte: ["herz-10", "karo-8", "kreuz-9"],
    stapel: 20,
    dran: 1,
    phase: "runde",
    runde: 1,
    leben: [3, 2],
    geklopft: null,
    geschoben: 0,
    verlierer: null,
    grund: null,
    letztes: null,
    ...rest,
  };
}

describe("Schwimmen am Handy", () => {
  it("tauscht je eine Karte aus Hand und Mitte", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SchwimmSpieler sicht={schwimm()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Deine Hand zählt 21")).toBeInTheDocument();
    expect(screen.getByRole("listitem", { name: "Lisa: 2 Leben" })).toBeInTheDocument();
    await userEvent.click(
      within(screen.getByRole("group", { name: "Deine Hand" })).getByRole("button", {
        name: "Pik-7",
      }),
    );
    await userEvent.click(
      within(screen.getByRole("group", { name: "Mitte" })).getByRole("button", {
        name: "Herz-10",
      }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Pik-7 gegen Herz-10" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "tauschen",
      hand: "pik-7",
      mitte: "herz-10",
    });
  });

  it("klopfen, schieben, alle tauschen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SchwimmSpieler sicht={schwimm()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Klopfen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "klopfen" });
    await userEvent.click(screen.getByRole("button", { name: "Alle tauschen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "alle" });
  });

  it("sagt, wenn der andere geklopft hat", () => {
    render(
      <SchwimmSpieler
        sicht={schwimm({ geklopft: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Lisa hat geklopft - dein letzter Zug.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Klopfen" })).not.toBeInTheDocument();
  });

  it("zeigt die Auswertung und geht in die nächste Runde", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SchwimmSpieler
        sicht={schwimm({
          phase: "auswertung",
          dran: null,
          haende: [
            ["herz-A", "herz-K", "pik-7"],
            ["kreuz-7", "pik-8", "karo-9"],
          ],
          werte: [21, 9],
          verlierer: 2,
          grund: "21 gegen 9",
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Lisa verliert ein Leben - 21 gegen 9")).toBeInTheDocument();
    expect(
      within(screen.getByRole("group", { name: "Hand von Lisa" })).getByRole("img", {
        name: "Karo-9",
      }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nächste Runde" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });
});

describe("Schwimmen auf der Tafel", () => {
  it("zeigt die Mitte, keine Hand", () => {
    render(<SchwimmTafel sicht={schwimm({ haende: [null, null] })} namen={NAMEN} />);
    expect(
      within(screen.getByRole("group", { name: "Mitte" })).getByRole("img", {
        name: "Karo-8",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Aaron: 3 Karten" })).toBeInTheDocument();
  });
});
