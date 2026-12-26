import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ExpSicht } from "../api";
import { ExpSpieler } from "./ExpSpieler";
import { ExpTafel } from "./ExpTafel";

const NAMEN = ["Aaron", "Lisa"];
const leer = () => ({ gelb: [], blau: [], weiss: [], gruen: [], rot: [] });

function exp(rest: Partial<ExpSicht> = {}): ExpSicht {
  return {
    spiel: "expedition",
    hand: [
      "blau-3",
      "blau-10",
      "rot-w1",
      "rot-2",
      "gelb-5",
      "weiss-6",
      "gruen-4",
      "gruen-9",
    ],
    legbar: ["blau-10", "rot-w1", "rot-2", "gelb-5", "weiss-6", "gruen-4", "gruen-9"],
    karten: [8, 8],
    expeditionen: [{ ...leer(), blau: ["blau-4"] }, leer()],
    ablagen: { ...leer(), gelb: ["gelb-8"] },
    stapel: 40,
    punkte: [-16, 0],
    dran: 1,
    phase: "legen",
    abgelegt: null,
    letztes: null,
    ...rest,
  };
}

function zeige(sicht: ExpSicht, ziehe = vi.fn().mockResolvedValue(undefined)) {
  render(<ExpSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

const hand = () => within(screen.getByRole("group", { name: "Deine Hand" }));

describe("Expedition am Handy", () => {
  it("ohne gewählte Karte geht weder Anlegen noch Ablegen", () => {
    zeige(exp());
    expect(screen.getByRole("button", { name: "Anlegen" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Ablegen" })).toBeDisabled();
    expect(screen.getByText("Wähle eine Karte aus deiner Hand.")).toBeInTheDocument();
  });

  it("wählt eine Karte und legt sie an", async () => {
    const ziehe = zeige(exp());
    await userEvent.click(hand().getByRole("button", { name: "Rot Wette" }));
    expect(hand().getByRole("button", { name: "Rot Wette" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "rot-w1" });
  });

  it("eine zu kleine Karte lässt sich nur ablegen - und sagt warum", async () => {
    const ziehe = zeige(exp());
    await userEvent.click(hand().getByRole("button", { name: "Blau 3" }));
    expect(screen.getByText(/passt nicht mehr an deine Expedition/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Anlegen" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Ablegen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ablegen", karte: "blau-3" });
  });

  it("zweimal dieselbe Karte tippen hebt die Wahl wieder auf", async () => {
    zeige(exp());
    const k = () => hand().getByRole("button", { name: "Gelb 5" });
    await userEvent.click(k());
    await userEvent.click(k());
    expect(k()).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Ablegen" })).toBeDisabled();
  });

  it("nach dem Legen wird gezogen - die gerade abgelegte Karte ist gesperrt", async () => {
    const ziehe = zeige(
      exp({
        phase: "ziehen",
        ablagen: { ...leer(), gelb: ["gelb-8"], blau: ["blau-3"] },
        abgelegt: "blau-3",
      }),
    );
    const ziehen = within(screen.getByRole("group", { name: "Karte ziehen" }));
    expect(ziehen.getByRole("button", { name: "Blau 3 nehmen" })).toBeDisabled();
    await userEvent.click(ziehen.getByRole("button", { name: "Gelb 8 nehmen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen", quelle: "gelb" });
    await userEvent.click(ziehen.getByRole("button", { name: "Vom Stapel (40)" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen", quelle: "stapel" });
    expect(screen.queryByRole("button", { name: "Anlegen" })).toBeNull();
  });

  it("nicht dran: Hand gesperrt, keine Knöpfe", () => {
    zeige(exp({ dran: 2 }));
    expect(screen.queryByRole("button", { name: "Anlegen" })).toBeNull();
    for (const k of hand().getAllByRole("button")) expect(k).toBeDisabled();
  });

  it("zeigt Punkte und eine Ablehnung wörtlich", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Du bist nicht dran."));
    zeige(exp(), ziehe);
    expect(screen.getByText("Punkte: du -16 · Lisa 0")).toBeInTheDocument();
    await userEvent.click(hand().getByRole("button", { name: "Gelb 5" }));
    await userEvent.click(screen.getByRole("button", { name: "Ablegen" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Du bist nicht dran.");
    // Die Wahl bleibt stehen.
    expect(hand().getByRole("button", { name: "Gelb 5" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });
});

describe("Expedition auf der Tafel", () => {
  it("zeigt beide Expeditionen, Ablagen und Punkte, keine Hand", () => {
    render(<ExpTafel sicht={exp({ hand: null, legbar: [] })} namen={NAMEN} />);
    expect(screen.getByText("Aaron: -16 Punkte")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Ablage Gelb: Gelb 8" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Blau: 1 Karte" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).toBeNull();
  });
});

describe("nach dem Ende der Partie", () => {
  it("ist nichts mehr antippbar - auch nach einem Aufgeben", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    zeige(exp({ dran: null }), ziehe);
    expect(screen.queryByText("Du bist dran")).toBeNull();
    for (const knopf of screen.queryAllByRole("button")) {
      if (/Spielanleitung/.test(knopf.getAttribute("aria-label") ?? "")) continue;
      if (!(knopf as HTMLButtonElement).disabled) await userEvent.click(knopf);
    }
    expect(ziehe).not.toHaveBeenCalled();
  });
});
