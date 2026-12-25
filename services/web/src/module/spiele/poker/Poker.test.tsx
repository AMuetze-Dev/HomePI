import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { PokerFeld, PokerSicht } from "../api";
import { PokerSpieler } from "./PokerSpieler";
import { PokerTafel } from "./PokerTafel";

const NAMEN = ["Aaron", "Lisa"];
const FELDER: PokerFeld[] = [
  "einer",
  "zweier",
  "dreier",
  "vierer",
  "fuenfer",
  "sechser",
  "dreierpasch",
  "viererpasch",
  "fullhouse",
  "kleine",
  "grosse",
  "poker",
  "chance",
];

function leer(): Record<PokerFeld, number | null> {
  return Object.fromEntries(FELDER.map((f) => [f, null])) as Record<
    PokerFeld,
    number | null
  >;
}

function poker(rest: Partial<PokerSicht> = {}): PokerSicht {
  return {
    spiel: "wuerfelpoker",
    wuerfel: [1, 1, 1, 1, 1],
    gehalten: [false, false, false, false, false],
    wurf: 0,
    wuerfe: 3,
    dran: 1,
    bloecke: [leer(), leer()],
    moeglich: {},
    oben: [0, 0],
    bonus: [0, 0],
    summen: [0, 0],
    letzter: null,
    ...rest,
  };
}

describe("Würfelpoker am Handy", () => {
  it("würfelt zuerst alle", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<PokerSpieler sicht={poker()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Würfeln (noch 3)" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "wuerfeln",
      halten: [false, false, false, false, false],
    });
  });

  it("hält angetippte Würfel und trägt mit einem Tipp ein", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = poker({
      wurf: 1,
      wuerfel: [6, 6, 2, 6, 3],
      moeglich: { sechser: 18, dreierpasch: 23, chance: 23, poker: 0 },
    });
    render(<PokerSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);

    const wuerfel = within(screen.getByRole("group", { name: "Würfel" }));
    await userEvent.click(wuerfel.getByRole("button", { name: "Würfel 1: 6" }));
    await userEvent.click(wuerfel.getByRole("button", { name: "Würfel 2: 6" }));
    expect(
      wuerfel.getByRole("button", { name: "Würfel 1: 6, gehalten" }),
    ).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "Würfeln (noch 2)" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "wuerfeln",
      halten: [true, true, false, false, false],
    });

    await userEvent.click(
      screen.getByRole("button", { name: "Dreierpasch: 23 eintragen" }),
    );
    expect(ziehe).toHaveBeenLastCalledWith({ art: "eintragen", feld: "dreierpasch" });
  });

  it("wer nicht dran ist, sieht nur den Block", () => {
    render(
      <PokerSpieler
        sicht={poker({ dran: 2, wurf: 1, moeglich: { chance: 5 } })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /eintragen/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Würfeln/ })).not.toBeInTheDocument();
  });
});

describe("Würfelpoker auf der Tafel", () => {
  it("zeigt Wurf, Block und Summen", () => {
    const bloecke = [leer(), leer()];
    bloecke[0]!.fullhouse = 25;
    render(
      <PokerTafel
        sicht={poker({ wurf: 2, wuerfel: [2, 3, 4, 5, 6], bloecke, summen: [25, 0] })}
        namen={NAMEN}
      />,
    );
    expect(
      screen.getByRole("img", { name: "Wurf 2 von 3: 2, 3, 4, 5, 6" }),
    ).toBeVisible();
    const block = screen.getByRole("table", { name: "Spielblock" });
    expect(within(block).getByRole("row", { name: /Full House 25/ })).toBeInTheDocument();
    expect(within(block).getByRole("row", { name: "Summe 25 0" })).toBeInTheDocument();
  });
});
