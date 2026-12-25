import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SechsSicht } from "../api";
import { SechsSpieler } from "./SechsSpieler";
import { SechsTafel } from "./SechsTafel";

const NAMEN = ["Aaron", "Lisa"];

function sechs(rest: Partial<SechsSicht> = {}): SechsSicht {
  return {
    spiel: "sechsundsechzig",
    hand: ["kreuz-9", "herz-A", "pik-K", "pik-D"],
    spielbar: ["herz-A", "pik-K", "pik-D", "kreuz-9"],
    darf_tauschen: false,
    karten: [4, 5],
    talon: 7,
    trumpfkarte: "herz-10",
    trumpf: "herz",
    stich: [],
    letzter_stich: null,
    stichsieger: null,
    punkte: [14, 0],
    stiche: [1, 0],
    meldungen: [],
    spielpunkte: [2, 3],
    dran: 1,
    phase: "spiel",
    runde: 3,
    rundensieger: null,
    gewinn: 0,
    grund: null,
    ...rest,
  };
}

describe("Sechsundsechzig am Handy", () => {
  it("spielt eine erlaubte Karte aus", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SechsSpieler
        sicht={sechs({ spielbar: ["pik-K", "pik-D"] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Trumpf ♥ Herz - Talon 7 Karten")).toBeInTheDocument();
    expect(screen.getByText("Du: 2 von 7")).toBeInTheDocument();
    const hand = within(screen.getByRole("group", { name: "Deine Hand" }));
    expect(hand.getByRole("button", { name: "Herz-Ass" })).toBeDisabled();
    await userEvent.click(hand.getByRole("button", { name: "Pik-König" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "pik-K" });
  });

  it("zeigt den Stich und Meldungen und bietet den Tausch an", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SechsSpieler
        sicht={sechs({
          stich: [[2, "karo-10"]],
          meldungen: [[2, "karo", 20]],
          darf_tauschen: true,
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(
      within(screen.getByRole("group", { name: "Stich" })).getByRole("img", {
        name: "Karo-10",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Lisa meldet 20 in Karo")).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Trumpf-Neun gegen die offene Karte tauschen" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "tauschen" });
  });

  it("nach der Runde geht es weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SechsSpieler
        sicht={sechs({
          phase: "auswertung",
          dran: null,
          rundensieger: 2,
          gewinn: 2,
          grund: "70 Augen - Schneider",
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(
      screen.getByText("Lisa gewinnt die Runde: 2 Spielpunkte (70 Augen - Schneider)"),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nächste Runde" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });
});

describe("Sechsundsechzig auf der Tafel", () => {
  it("zeigt den letzten Stich, keine Hand", () => {
    render(
      <SechsTafel
        sicht={sechs({
          hand: null,
          spielbar: [],
          letzter_stich: [
            [1, "pik-A"],
            [2, "pik-9"],
          ],
          stichsieger: 1,
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Stich an Aaron")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).not.toBeInTheDocument();
  });
});
