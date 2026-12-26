import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { FluchtSicht, LotsenSicht } from "../api";
import { FluchtSpieler } from "./Flucht";
import { LotseSpieler, LotseTafel } from "./Lotse";

const NAMEN = ["Aaron", "Lisa"];

function lotse(rest: Partial<LotsenSicht> = {}): LotsenSicht {
  return {
    spiel: "lotse",
    rolle: "steuer",
    steuer: 1,
    lotse: 2,
    breite: 8,
    riffe: [],
    boot: 56,
    hafen: 7,
    spur: [56],
    schrammen: 1,
    schrammen_max: 3,
    zuege: 4,
    zeichen: ["rechts", 2],
    ...rest,
  };
}

describe("Lotse", () => {
  it("wer steuert, fährt - und sieht das Zeichen des Lotsen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<LotseSpieler sicht={lotse()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Lisa: → nach rechts")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Fahren nach oben" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "fahren", richtung: "hoch" });
    expect(screen.getByRole("status")).toHaveTextContent("Schrammen: 1 von 3");
  });

  it("der Lotse sieht die Riffe und gibt Zeichen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <LotseSpieler
        sicht={lotse({ rolle: "lotse", riffe: [48, 49] })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    const karte = within(screen.getByRole("group", { name: "Seekarte" }));
    expect(karte.getAllByRole("img", { name: /Riff/ })).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: "Zeichen: Halt!" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zeichen", richtung: "halt" });
    expect(screen.queryByRole("button", { name: /Fahren/ })).toBeNull();
  });

  it("die Tafel zeigt nur, was auch der Steuermann sieht", () => {
    render(<LotseTafel sicht={lotse({ rolle: null })} namen={NAMEN} />);
    expect(screen.getByText("Aaron steuert, Lisa lotst.")).toBeInTheDocument();
    expect(screen.queryAllByRole("img", { name: /Riff/ })).toHaveLength(0);
  });
});

function flucht(rest: Partial<FluchtSicht> = {}): FluchtSicht {
  const felder: FluchtSicht["felder"] = Array.from({ length: 49 }, () => "land");
  felder[0] = "wasser";
  felder[48] = "wasser";
  felder[6] = "turm";
  felder[41] = "nass";
  return {
    spiel: "flucht",
    breite: 7,
    felder,
    figuren: [42, 43],
    turm: 6,
    dran: 1,
    aktionen: 0,
    aktionen_max: 2,
    saecke: [2, 2],
    gerettet: [false, false],
    runde: 0,
    ...rest,
  };
}

describe("Flucht", () => {
  it("geht auf ein Nachbarfeld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<FluchtSpieler sicht={flucht()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const insel = within(screen.getByRole("group", { name: "Insel" }));
    expect(insel.getByRole("button", { name: "Zeile 7, Spalte 3: Land" })).toBeDisabled();
    await userEvent.click(insel.getByRole("button", { name: "Zeile 6, Spalte 1: Land" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "gehen", feld: 35 });
  });

  it("legt einen Sandsack auf ein nasses Feld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <FluchtSpieler sicht={flucht({ dran: 2 })} sitz={2} namen={NAMEN} ziehe={ziehe} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "▦ Sandsack legen" }));
    await userEvent.click(
      screen.getByRole("button", {
        name: "Zeile 6, Spalte 7: nass - wird als Nächstes überflutet",
      }),
    );
    expect(ziehe).not.toHaveBeenCalled();
    await userEvent.click(
      screen.getByRole("button", { name: "Zeile 6, Spalte 2: Land" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "damm", feld: 36 });
  });

  it("wer nicht dran ist, wartet", () => {
    render(<FluchtSpieler sicht={flucht()} sitz={2} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Zug beenden" })).toBeNull();
  });
});
