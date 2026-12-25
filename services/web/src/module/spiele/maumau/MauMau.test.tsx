import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { MauSicht } from "../api";
import { MauSpieler } from "./MauSpieler";
import { MauTafel } from "./MauTafel";

const NAMEN = ["Aaron", "Lisa"];

function mau(rest: Partial<MauSicht> = {}): MauSicht {
  return {
    spiel: "maumau",
    hand: ["kreuz-B", "herz-K", "pik-7"],
    spielbar: ["kreuz-B", "herz-K"],
    karten: [3, 4],
    oben: "herz-9",
    wunsch: null,
    strafe: 0,
    stapel: 18,
    dran: 1,
    gezogen: false,
    letztes: null,
    ...rest,
  };
}

describe("Mau-Mau am Handy", () => {
  it("legt eine passende Karte, unpassende sind gesperrt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MauSpieler sicht={mau()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const hand = within(screen.getByRole("group", { name: "Deine Hand" }));
    expect(hand.getByRole("button", { name: "Pik-7" })).toBeDisabled();
    await userEvent.click(hand.getByRole("button", { name: "Herz-König" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "herz-K" });
    expect(screen.getByRole("img", { name: "Lisa: 4 Karten" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Herz-9" })).toBeInTheDocument();
  });

  it("fragt beim Buben nach der Wunschfarbe", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MauSpieler sicht={mau()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Kreuz-Bube" }));
    expect(ziehe).not.toHaveBeenCalled();
    const wahl = within(screen.getByRole("group", { name: "Wunschfarbe" }));
    await userEvent.click(wahl.getByRole("button", { name: "♦ Karo" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "legen",
      karte: "kreuz-B",
      wunsch: "karo",
    });
  });

  it("zieht die Strafe und gibt nach dem Ziehen weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <MauSpieler
        sicht={mau({ strafe: 4, letztes: [2, "legt eine Sieben - 4 ziehen"] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Lisa legt eine Sieben - 4 ziehen.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "4 Karten ziehen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen" });
    rerender(
      <MauSpieler sicht={mau({ gezogen: true })} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Weitergeben" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "weiter" });
  });
});

describe("Mau-Mau auf der Tafel", () => {
  it("zeigt nur Rückseiten und den Wunsch", () => {
    render(
      <MauTafel
        sicht={mau({ hand: null, spielbar: [], wunsch: "pik", dran: 2 })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByRole("img", { name: "Aaron: 3 Karten" })).toBeInTheDocument();
    expect(screen.getByText("Gewünscht: ♠ Pik")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).not.toBeInTheDocument();
  });
});
