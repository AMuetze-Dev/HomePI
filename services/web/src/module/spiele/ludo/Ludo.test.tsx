import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { LudoSicht } from "../api";
import { RING, zelle } from "./brett";
import { LudoSpieler, LudoTafel } from "./Ludo";

const NAMEN = ["Aaron", "Lisa"];

function sicht(rest: Partial<LudoSicht> = {}): LudoSicht {
  return {
    spiel: "ludo",
    plaetze: 2,
    farben: [0, 2],
    figuren: [[-1, -1, -1, 5], null, [-1, -1, -1, -1], null],
    dran: 1,
    farbe: 0,
    wurf: null,
    phase: "wuerfeln",
    ziele: {},
    versuche: 0,
    letztes: null,
    am_zug: [1],
    ...rest,
  };
}

describe("Ludo", () => {
  it("das Brett: vierzig Felder, jede Farbe startet zehn weiter", () => {
    expect(new Set(RING.map((z) => z.join())).size).toBe(40);
    expect(zelle(1, 0, 0)).toEqual([6, 0]);
    expect(zelle(0, 0, 41)).toEqual([2, 5]);
  });

  it("würfeln, dann die hüpfende Figur antippen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <LudoSpieler sicht={sicht()} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Würfeln" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "wuerfeln" });
    rerender(
      <LudoSpieler
        sicht={sicht({ wurf: 6, phase: "ziehen", ziele: { "0": 0, "3": 11 } })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getAllByRole("button", { name: /ziehen$/ })).toHaveLength(2);
    await userEvent.click(
      screen.getByRole("button", { name: "Rot 4, 5 Felder unterwegs ziehen" }),
    );
    expect(ziehe).toHaveBeenLastCalledWith({ art: "ziehen", figur: 3 });
  });

  it("die Tafel zeigt die Farben und keine Knöpfe", () => {
    render(<LudoTafel sicht={sicht()} namen={NAMEN} />);
    expect(screen.getByText(/Aaron - ist dran/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
