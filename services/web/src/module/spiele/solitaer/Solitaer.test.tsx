import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { PyramidenSicht, ZellenSicht } from "../api";
import { FreieZellenSpieler, FreieZellenTafel } from "./FreieZellen";
import { PyramideSpieler, PyramideTafel } from "./Pyramide";

const NAMEN = ["Aaron"];

function pyramide(rest: Partial<PyramidenSicht> = {}): PyramidenSicht {
  const karten: (string | null)[] = Array<string | null>(28).fill(null);
  karten[0] = "herz-K";
  karten[1] = "pik-6";
  karten[2] = "karo-7";
  karten[21] = "kreuz-K";
  return {
    spiel: "pyramide",
    spieler: 1,
    pyramide: karten,
    frei: [1, 2, 21],
    stapel: 10,
    abfall: "herz-2",
    durchgang: 1,
    durchgaenge: 2,
    zuege: 3,
    uebrig: 4,
    ...rest,
  };
}

describe("Pyramide", () => {
  it("zwei Karten antippen räumt ein Paar ab", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<PyramideSpieler sicht={pyramide()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const p = within(screen.getByRole("group", { name: "Pyramide" }));
    // Die Spitze liegt verdeckt unter zwei Karten - nur ein Bild, kein Knopf.
    expect(p.queryByRole("button", { name: "Herz-König" })).toBeNull();
    await userEvent.click(p.getByRole("button", { name: "Pik-6" }));
    expect(screen.getByText("Pik-6 - welche Karte dazu?")).toBeInTheDocument();
    await userEvent.click(p.getByRole("button", { name: "Karo-7" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "paar", karten: ["pik-6", "karo-7"] });
  });

  it("ein König geht allein", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<PyramideSpieler sicht={pyramide()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Kreuz-König" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "paar", karten: ["kreuz-K"] });
  });

  it("der Stapel ist irgendwann durch", () => {
    render(
      <PyramideSpieler
        sicht={pyramide({ stapel: 0, durchgang: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Stapel durch" })).toBeDisabled();
  });

  it("die Tafel zeigt die Pyramide", () => {
    render(<PyramideTafel sicht={pyramide()} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "Herz-König" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("In der Pyramide: 4 von 28");
  });
});

function zellen(rest: Partial<ZellenSicht> = {}): ZellenSicht {
  return {
    spiel: "freiezellen",
    spieler: 1,
    spalten: [["herz-8", "pik-7"], ["kreuz-9"], [], ["karo-A"], [], [], [], []],
    zellen: ["pik-5", null, null, null],
    ziele: { herz: [], karo: [], pik: [], kreuz: [] },
    zuege: 0,
    abgelegt: 0,
    ...rest,
  };
}

describe("Freie Zellen", () => {
  it("eine Folge in eine andere Spalte", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<FreieZellenSpieler sicht={zellen()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const spalte1 = within(screen.getByRole("list", { name: "Spalte 1" }));
    await userEvent.click(spalte1.getByRole("button", { name: "Herz-8" }));
    const spalte2 = within(screen.getByRole("list", { name: "Spalte 2" }));
    await userEvent.click(spalte2.getByRole("button", { name: "Kreuz-9" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "bewegen",
      von: "spalte-0",
      karte: "herz-8",
      nach: "spalte-1",
    });
  });

  it("parkt eine Karte in einer Zelle und legt ein Ass aufs Ziel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<FreieZellenSpieler sicht={zellen()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Pik-7" }));
    await userEvent.click(screen.getByRole("button", { name: "In eine Zelle" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "bewegen",
      von: "spalte-0",
      karte: "pik-7",
      nach: "zelle",
    });
    await userEvent.click(screen.getByRole("button", { name: "Karo-Ass" }));
    await userEvent.click(screen.getByRole("button", { name: "Aufs Ziel" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "bewegen",
      von: "spalte-3",
      karte: "karo-A",
      nach: "ziel",
    });
  });

  it("die Tafel zeigt alle acht Spalten", () => {
    render(<FreieZellenTafel sicht={zellen()} namen={NAMEN} />);
    expect(screen.getAllByRole("list")).toHaveLength(8);
  });
});
