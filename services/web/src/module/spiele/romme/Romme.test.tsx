import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { RommeSicht } from "../api";
import { RommeSpieler } from "./RommeSpieler";
import { RommeTafel } from "./RommeTafel";

const NAMEN = ["Aaron", "Lisa"];

function romme(rest: Partial<RommeSicht> = {}): RommeSicht {
  return {
    spiel: "romme",
    hand: ["kreuz-7", "pik-7", "herz-7", "karo-B", "karo-D", "karo-K", "joker-1"],
    karten: [7, 13],
    tisch: [],
    ablage: "pik-2",
    stapel: 30,
    draussen: [false, false],
    dran: 1,
    schritt: "handeln",
    erstauslage: 40,
    letztes: null,
    rest: null,
    ...rest,
  };
}

async function waehle(...namen: string[]) {
  const hand = within(screen.getByRole("group", { name: "Deine Hand" }));
  for (const n of namen) await userEvent.click(hand.getByRole("button", { name: n }));
}

describe("Rommé am Handy", () => {
  it("zieht vom Stapel oder nimmt die Ablage", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <RommeSpieler
        sicht={romme({ schritt: "ziehen" })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Pik-2 nehmen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen", von: "ablage" });
  });

  it("merkt zwei Gruppen vor und legt sie zusammen aus", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<RommeSpieler sicht={romme()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await waehle("Kreuz-7", "Pik-7", "Herz-7");
    await userEvent.click(screen.getByRole("button", { name: "Als Gruppe vormerken" }));
    await waehle("Karo-Bube", "Karo-Dame", "Karo-König");
    await userEvent.click(screen.getByRole("button", { name: "Als Gruppe vormerken" }));
    expect(
      within(screen.getByRole("group", { name: "Deine Hand" })).getAllByRole("button"),
    ).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "2 Gruppen auslegen" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "auslegen",
      meldungen: [
        ["kreuz-7", "pik-7", "herz-7"],
        ["karo-B", "karo-D", "karo-K"],
      ],
    });
  });

  it("legt an und ab", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <RommeSpieler
        sicht={romme({
          draussen: [true, false],
          tisch: [{ art: "satz", karten: ["herz-9", "pik-9", "kreuz-9"], start: 0 }],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await waehle("Joker");
    await userEvent.click(screen.getByRole("button", { name: "An Meldung 1 anlegen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "anlegen", karte: "joker-1", an: 0 });
    await waehle("Karo-König");
    await userEvent.click(screen.getByRole("button", { name: "Karo-König ablegen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "ablegen", karte: "karo-K" });
  });
});

describe("Rommé auf der Tafel", () => {
  it("zeigt die Meldungen und am Ende den Rest", () => {
    render(
      <RommeTafel
        sicht={romme({
          hand: null,
          dran: null,
          tisch: [{ art: "folge", karten: ["herz-7", "herz-8", "herz-9"], start: 7 }],
          rest: ["pik-K"],
        })}
        namen={NAMEN}
      />,
    );
    expect(
      within(screen.getByRole("group", { name: "Meldung 1: Folge" })).getByRole("img", {
        name: "Herz-8",
      }),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("group", { name: "Übrig geblieben" })).getByRole("img", {
        name: "Pik-König",
      }),
    ).toBeInTheDocument();
  });
});
