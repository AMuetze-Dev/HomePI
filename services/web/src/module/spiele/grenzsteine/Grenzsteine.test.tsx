import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { GrenzSicht, GrenzStein } from "../api";
import { GrenzSpieler } from "./GrenzSpieler";
import { GrenzTafel } from "./GrenzTafel";

const NAMEN = ["Aaron", "Lisa"];

function steine(): GrenzStein[] {
  return Array.from({ length: 9 }, () => ({
    seiten: [[], []],
    besitzer: null,
    zuerst_voll: null,
  }));
}

function grenze(rest: Partial<GrenzSicht> = {}): GrenzSicht {
  return {
    spiel: "grenzsteine",
    hand: ["rot-4", "orange-9", "gelb-2", "gruen-3", "gruen-5", "lila-7"],
    karten: [6, 6],
    steine: steine(),
    beweisbar: Array(9).fill(false) as boolean[],
    stapel: 42,
    dran: 1,
    letztes: null,
    ...rest,
  };
}

function zeige(sicht: GrenzSicht, ziehe = vi.fn().mockResolvedValue(undefined)) {
  render(<GrenzSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

const brett = () => within(screen.getByRole("group", { name: "Grenzsteine" }));
const hand = () => within(screen.getByRole("group", { name: "Deine Hand" }));

describe("Grenzsteine am Handy", () => {
  it("erst Karte, dann Stein - vorher sind alle Steine gesperrt", async () => {
    const ziehe = zeige(grenze());
    for (const s of brett().getAllByRole("button")) expect(s).toBeDisabled();
    await userEvent.click(hand().getByRole("button", { name: "Lila 7" }));
    expect(screen.getByText("Lila 7 - an welchen Stein?")).toBeInTheDocument();
    await userEvent.click(brett().getByRole("button", { name: /^Stein 5:/ }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "lila-7", stein: 4 });
  });

  it("volle und vergebene Steine nehmen nichts mehr", async () => {
    const s = steine();
    s[0] = { seiten: [["rot-1", "rot-2", "rot-3"], []], besitzer: null, zuerst_voll: 1 };
    s[1] = { seiten: [[], []], besitzer: 2, zuerst_voll: null };
    zeige(grenze({ steine: s }));
    await userEvent.click(hand().getByRole("button", { name: "Rot 4" }));
    expect(brett().getByRole("button", { name: /^Stein 1: du 3 von 3/ })).toBeDisabled();
    expect(
      brett().getByRole("button", { name: /^Stein 2:.*gehört Lisa/ }),
    ).toBeDisabled();
    expect(brett().getByRole("button", { name: /^Stein 3:/ })).toBeEnabled();
  });

  it("beansprucht einen Stein, den der Server für beweisbar hält", async () => {
    const beweisbar = Array(9).fill(false) as boolean[];
    beweisbar[6] = true;
    const ziehe = zeige(grenze({ beweisbar, dran: 2 }));
    await userEvent.click(screen.getByRole("button", { name: "Stein 7 beanspruchen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "anspruch", stein: 6 });
  });

  it("nicht dran: Hand und Steine gesperrt", () => {
    zeige(grenze({ dran: 2 }));
    for (const k of hand().getAllByRole("button")) expect(k).toBeDisabled();
    for (const s of brett().getAllByRole("button")) expect(s).toBeDisabled();
  });

  it("eine Ablehnung steht wörtlich da, die gewählte Karte bleibt", async () => {
    const ziehe = vi
      .fn()
      .mockRejectedValue(new Error("Dieser Stein ist schon vergeben."));
    zeige(grenze(), ziehe);
    await userEvent.click(hand().getByRole("button", { name: "Rot 4" }));
    await userEvent.click(brett().getByRole("button", { name: /^Stein 1:/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("schon vergeben");
    expect(hand().getByRole("button", { name: "Rot 4" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });
});

describe("Grenzsteine auf der Tafel", () => {
  it("zählt die Steine je Spieler und zeigt keine Hand", () => {
    const s = steine();
    s[3] = { seiten: [["rot-1"], ["blau-2"]], besitzer: 1, zuerst_voll: 1 };
    render(<GrenzTafel sicht={grenze({ hand: null, steine: s })} namen={NAMEN} />);
    expect(screen.getByText("Aaron: 1 Stein")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /Stein 4:.*gehört Aaron/ }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).toBeNull();
  });
});

describe("nach dem Ende der Partie", () => {
  it("ist nichts mehr antippbar - auch nach einem Aufgeben", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    zeige(grenze({ dran: null }), ziehe);
    expect(screen.queryByText("Du bist dran")).toBeNull();
    for (const knopf of screen.queryAllByRole("button")) {
      if (/Spielanleitung/.test(knopf.getAttribute("aria-label") ?? "")) continue;
      if (!(knopf as HTMLButtonElement).disabled) await userEvent.click(knopf);
    }
    expect(ziehe).not.toHaveBeenCalled();
  });
});
