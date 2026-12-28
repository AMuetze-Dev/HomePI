import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { BJSicht, HoldemSicht, HTSicht } from "../api";
import { BJSpieler, BJTafel } from "./Blackjack";
import { HoldemSpieler, HoldemTafel } from "./Holdem";
import { HTSpieler } from "./HoeherTiefer";

const NAMEN = ["Aaron", "Lisa"];

function bj(rest: Partial<BJSicht> = {}): BJSicht {
  return {
    spiel: "blackjack",
    bank: [],
    bank_wert: null,
    haende: [[], []],
    werte: [0, 0],
    einsatz: [0, 0],
    status: ["setzt", "setzt"],
    chips: [100, 100],
    gewinn: [0, 0],
    phase: "setzen",
    runde: 1,
    runden: 8,
    einsaetze: [10, 20, 50],
    am_zug: [1, 2],
    darf_doppeln: false,
    ...rest,
  };
}

describe("Blackjack am Handy", () => {
  it("erst setzen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<BJSpieler sicht={bj()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("listitem", { name: "Du: 100 Chips" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "20 setzen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", einsatz: 20 });
  });

  it("Karte, Stehen, Verdoppeln - und die Bank zeigt nur eine", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = bj({
      phase: "spielen",
      bank: ["herz-10", null],
      bank_wert: 10,
      haende: [
        ["pik-5", "karo-6"],
        ["herz-9", "kreuz-9"],
      ],
      werte: [11, 18],
      einsatz: [20, 10],
      status: ["spielt", "steht"],
      am_zug: [1],
      darf_doppeln: true,
    });
    render(<BJSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Bank zeigt 10")).toBeInTheDocument();
    const bank = screen.getByRole("group", { name: "Karten der Bank" });
    expect(
      within(bank).getByRole("img", { name: "verdeckte Karte" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Lisa - steht bei 18")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Verdoppeln" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "doppeln" });
    await userEvent.click(screen.getByRole("button", { name: "Karte" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "karte" });
  });

  it("die Auswertung zeigt, was die Runde gebracht hat", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = bj({
      phase: "auswertung",
      bank: ["herz-10", "pik-8"],
      bank_wert: 18,
      haende: [
        ["pik-K", "karo-9"],
        ["herz-9", "kreuz-7"],
      ],
      werte: [19, 16],
      status: ["steht", "steht"],
      chips: [120, 90],
      gewinn: [20, -10],
    });
    render(<BJTafel sicht={sicht} namen={NAMEN} />);
    expect(screen.getByText("Bank hat 18")).toBeInTheDocument();
    expect(screen.getByText("+20")).toBeInTheDocument();
    expect(screen.getByText("−10")).toBeInTheDocument();
    render(<BJSpieler sicht={sicht} sitz={2} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Nächste Runde" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });
});

function holdem(rest: Partial<HoldemSicht> = {}): HoldemSicht {
  return {
    spiel: "poker",
    haende: [
      ["herz-A", "pik-K"],
      [null, null],
    ],
    board: [],
    stapel_chips: [195, 190],
    setzt: [5, 10],
    pott: 15,
    strasse: "preflop",
    knopf: 1,
    blinds: [5, 10],
    hand: 1,
    haende_max: 16,
    aktion: ["kleiner Blind 5", "großer Blind 10"],
    am_zug: [1],
    meine_hand: null,
    zu_zahlen: 5,
    min_auf: 20,
    max_auf: 200,
    ausgang: null,
    ...rest,
  };
}

describe("Poker am Handy", () => {
  it("mitgehen, aussteigen oder erhöhen - die Karten des anderen bleiben zu", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<HoldemSpieler sicht={holdem()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const lisa = screen.getByRole("group", { name: "Hand von Lisa" });
    expect(within(lisa).getAllByRole("img", { name: "verdeckte Karte" })).toHaveLength(2);
    expect(screen.getByRole("status", { name: "Pott 15" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Mitgehen (5)" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "mitgehen" });
    await userEvent.click(screen.getByRole("button", { name: "Alles (200)" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "erhoehen", auf: 200 });
    await userEvent.click(screen.getByRole("button", { name: "20" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "erhoehen", auf: 20 });
    await userEvent.click(screen.getByRole("button", { name: "Aussteigen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "aussteigen" });
  });

  it("checken, wenn nichts zu zahlen ist, und die eigene Hand hat einen Namen", () => {
    const sicht = holdem({
      strasse: "flop",
      board: ["herz-K", "karo-7", "kreuz-2"],
      setzt: [0, 0],
      zu_zahlen: 0,
      min_auf: 10,
      meine_hand: "Ein Paar",
      am_zug: [1],
    });
    render(<HoldemSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Checken" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aussteigen" })).not.toBeInTheDocument();
    expect(screen.getByText("Du - Ein Paar")).toBeInTheDocument();
  });

  it("wer nicht dran ist, wartet; die Tafel zeigt keine Hand", () => {
    render(<HoldemSpieler sicht={holdem()} sitz={2} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Aaron ist dran.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Mitgehen/ })).not.toBeInTheDocument();
  });

  it("beim Showdown sehen alle beide Hände", () => {
    const sicht = holdem({
      haende: [
        ["herz-A", "pik-A"],
        ["karo-K", "kreuz-D"],
      ],
      strasse: "aus",
      board: ["pik-2", "herz-9", "karo-A", "kreuz-5", "herz-B"],
      am_zug: [1, 2],
      ausgang: {
        gewinner: 1,
        pott: 40,
        gezeigt: true,
        haende: ["Drilling", "Höchste Karte"],
        grund: "Drilling schlägt Höchste Karte.",
      },
    });
    render(<HoldemTafel sicht={sicht} namen={NAMEN} />);
    expect(screen.getByText("Aaron gewinnt 40 Chips.")).toBeInTheDocument();
    expect(screen.getByText("Lisa - Höchste Karte")).toBeInTheDocument();
    expect(
      screen.queryByRole("img", { name: "verdeckte Karte" }),
    ).not.toBeInTheDocument();
  });
});

function ht(rest: Partial<HTSicht> = {}): HTSicht {
  return {
    spiel: "hoehertiefer",
    offen: "herz-7",
    punkte: [2, 1],
    runde: 4,
    runden: 15,
    getippt: [false, false],
    mein_tipp: null,
    letzte: null,
    am_zug: [1, 2],
    ...rest,
  };
}

describe("Höher oder tiefer", () => {
  it("tippt höher oder tiefer, dann wartet man auf den anderen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <HTSpieler sicht={ht()} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    expect(screen.getByText("Karte 4 von 15")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "▲ Höher" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "tipp", richtung: "hoeher" });
    rerender(
      <HTSpieler
        sicht={ht({ getippt: [true, false], mein_tipp: "hoeher", am_zug: [2] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Dein Tipp: höher. Lisa tippt noch.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "▼ Tiefer" })).not.toBeInTheDocument();
  });
});
