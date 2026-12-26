import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { FlugSicht, Handkarte } from "../api";
import { FlugSpieler } from "./FlugSpieler";
import { FlugTafel } from "./FlugTafel";

const NAMEN = ["Aaron", "Lisa"];

const nichts = { farbe: null, zahl: null, nicht_farben: [], nicht_zahlen: [] };

function hand(werte: (string | null)[], start = 1): Handkarte[] {
  return werte.map((karte, i) => ({
    id: `k${start + i}`,
    karte,
    wissen: nichts,
    markiert: false,
  }));
}

function flug(rest: Partial<FlugSicht> = {}): FlugSicht {
  return {
    spiel: "blindflug",
    eigene: hand([null, null, null, null, null]),
    partner: hand(["rot-1", "rot-3", "blau-1", "weiss-5", "gelb-2"], 6),
    reihen: { rot: 0, gelb: 0, gruen: 0, blau: 0, weiss: 0 },
    ablage: [],
    hinweise: 8,
    blitze: 0,
    stapel: 40,
    dran: 1,
    rest_zuege: null,
    punkte: 0,
    letztes: null,
    ...rest,
  };
}

function zeige(sicht: FlugSicht, ziehe = vi.fn().mockResolvedValue(undefined)) {
  render(<FlugSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

describe("Blindflug am Handy", () => {
  it("die eigenen Karten zeigen keinen Wert - nur, was man weiß", () => {
    const eigene = hand([null, null, null, null, null]);
    eigene[0] = { ...eigene[0]!, wissen: { ...nichts, farbe: "rot", nicht_zahlen: [1] } };
    zeige(flug({ eigene }));
    const meine = within(screen.getByRole("group", { name: "Deine Karten" }));
    expect(
      meine.getByRole("button", { name: "Deine Karte 1: Rot, Zahl unbekannt, nicht 1" }),
    ).toBeInTheDocument();
    expect(
      meine.getByRole("button", {
        name: "Deine Karte 2: Farbe unbekannt, Zahl unbekannt",
      }),
    ).toBeInTheDocument();
  });

  it("gibt Hinweise nur zu dem, was der Partner wirklich hat", async () => {
    const ziehe = zeige(flug());
    const hinweis = within(screen.getByRole("group", { name: "Hinweis an Lisa" }));
    expect(hinweis.queryByRole("button", { name: /Grün/ })).toBeNull();
    expect(hinweis.queryByRole("button", { name: "Alle 4er" })).toBeNull();
    await userEvent.click(hinweis.getByRole("button", { name: "● Rot" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "hinweis", farbe: "rot" });
    await userEvent.click(hinweis.getByRole("button", { name: "Alle 1er" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "hinweis", zahl: 1 });
  });

  it("ohne Hinweise sind die Hinweisknöpfe gesperrt und es steht da, was hilft", () => {
    zeige(flug({ hinweise: 0 }));
    const hinweis = within(screen.getByRole("group", { name: "Hinweis an Lisa" }));
    for (const k of hinweis.getAllByRole("button")) expect(k).toBeDisabled();
    expect(screen.getByText(/leg eine Karte ab/)).toBeInTheDocument();
  });

  it("wählt eine eigene Karte und spielt sie aus", async () => {
    const ziehe = zeige(flug({ hinweise: 5 }));
    expect(screen.getByRole("button", { name: "Ausspielen" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: /^Deine Karte 3:/ }));
    await userEvent.click(screen.getByRole("button", { name: "Ausspielen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ausspielen", karte: "k3" });
  });

  it("bei vollen Hinweisen bringt Ablegen nichts - der Knopf ist aus", async () => {
    zeige(flug({ hinweise: 8 }));
    await userEvent.click(screen.getByRole("button", { name: /^Deine Karte 1:/ }));
    expect(screen.getByRole("button", { name: "Ablegen" })).toBeDisabled();
  });

  it("legt ab, wenn ein Hinweis fehlt", async () => {
    const ziehe = zeige(flug({ hinweise: 7 }));
    await userEvent.click(screen.getByRole("button", { name: /^Deine Karte 2:/ }));
    await userEvent.click(screen.getByRole("button", { name: "Ablegen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ablegen", karte: "k2" });
  });

  it("warnt bei zwei Blitzen und zählt die letzten Züge", () => {
    zeige(flug({ blitze: 2, rest_zuege: 1 }));
    expect(screen.getByText("Blitze: 2 von 3")).toBeInTheDocument();
    expect(screen.getByText("Noch 1 Zug")).toBeInTheDocument();
  });

  it("nicht dran: keine Hinweise, keine Knöpfe, Karten gesperrt", () => {
    zeige(flug({ dran: 2 }));
    expect(screen.queryByRole("group", { name: "Hinweis an Lisa" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Ausspielen" })).toBeNull();
    const meine = within(screen.getByRole("group", { name: "Deine Karten" }));
    for (const k of meine.getAllByRole("button")) expect(k).toBeDisabled();
  });
});

describe("Blindflug auf der Tafel", () => {
  it("zeigt Reihen und Stand, aber keine Hand", () => {
    render(
      <FlugTafel
        sicht={flug({
          eigene: hand([null, null, null, null, null]),
          partner: hand([null, null, null, null, null], 6),
          reihen: { rot: 2, gelb: 0, gruen: 0, blau: 0, weiss: 0 },
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByRole("img", { name: "Reihe Rot: bis 2" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: /Hand von/ })).toBeNull();
    expect(screen.queryByRole("group", { name: "Deine Karten" })).toBeNull();
  });
});

describe("nach dem Ende der Partie", () => {
  it("ist nichts mehr antippbar - auch nach einem Aufgeben", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    zeige(flug({ dran: null }), ziehe);
    expect(screen.queryByText("Du bist dran")).toBeNull();
    for (const knopf of screen.queryAllByRole("button")) {
      if (/Spielanleitung/.test(knopf.getAttribute("aria-label") ?? "")) continue;
      if (!(knopf as HTMLButtonElement).disabled) await userEvent.click(knopf);
    }
    expect(ziehe).not.toHaveBeenCalled();
  });
});
