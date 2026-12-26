import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { WhistSicht } from "../api";
import { WhistSpieler, WhistTafel } from "./Whist";

const NAMEN = ["Aaron", "Lisa", "Tom", "Mia"];

function whist(rest: Partial<WhistSicht> = {}): WhistSicht {
  return {
    spiel: "whist",
    hand: ["herz-2", "herz-K", "pik-5"],
    spielbar: ["herz-2", "herz-K"],
    karten: [3, 3, 4, 4],
    stich: [
      [3, "herz-9"],
      [4, "herz-10"],
    ],
    letzter_stich: null,
    letzter_sieger: null,
    trumpf: "pik",
    trumpfkarte: "pik-7",
    stiche: [4, 5],
    punkte: [1, 2],
    ziel: 5,
    dran: 1,
    vorhand: 3,
    phase: "spiel",
    runde: 2,
    team: 1,
    ...rest,
  };
}

describe("Whist", () => {
  it("legt eine Karte, die bedient - andere sind gesperrt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<WhistSpieler sicht={whist()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const hand = within(screen.getByRole("group", { name: "Deine Hand" }));
    expect(hand.getByRole("button", { name: "Pik-5" })).toBeDisabled();
    await userEvent.click(hand.getByRole("button", { name: "Herz-König" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "herz-K" });
  });

  it("zeigt Stand, Trumpf, Stich und den Partner", () => {
    render(<WhistSpieler sicht={whist()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Aaron & Tom: 1 von 5 (ihr)")).toBeInTheDocument();
    expect(screen.getByText("Trumpf ♠ Pik")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Tom (Partner): 4 Karten" }),
    ).toBeInTheDocument();
    const stich = within(screen.getByRole("group", { name: "Stich" }));
    expect(stich.getByText("Tom")).toBeInTheDocument();
    expect(stich.getByText("Tom spielt aus")).toBeInTheDocument();
  });

  it("nach der Runde: Punkte und weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <WhistSpieler
        sicht={whist({ phase: "auswertung", stiche: [8, 5], dran: null })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("+2 Punkte")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nächste Runde" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });

  it("die Tafel zeigt keine Hand", () => {
    render(<WhistTafel sicht={whist({ hand: null, team: null })} namen={NAMEN} />);
    expect(screen.queryByRole("group", { name: "Deine Hand" })).toBeNull();
    expect(screen.getByRole("group", { name: "Stich" })).toBeInTheDocument();
  });
});
