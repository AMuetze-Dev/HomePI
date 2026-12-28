import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { StadtSicht } from "../api";
import { StadtSpieler, StadtTafel } from "./StadtLand";

const NAMEN = ["Aaron", "Lisa"];
const KATEGORIEN = ["Stadt", "Land", "Fluss", "Name", "Tier", "Beruf"];

function sicht(rest: Partial<StadtSicht> = {}): StadtSicht {
  return {
    spiel: "stadtland",
    plaetze: 2,
    kategorien: KATEGORIEN,
    buchstabe: "B",
    runde: 1,
    runden: 5,
    phase: "schreiben",
    stopp_um: null,
    abgegeben: [false, false],
    meine: null,
    tabelle: [],
    punkte: [0, 0],
    am_zug: [1, 2],
    ...rest,
  };
}

describe("Stadt, Land, Fluss", () => {
  it("schreiben und abgeben", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<StadtSpieler sicht={sicht()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByLabelText("Buchstabe B")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Stadt" }), "Berlin");
    await userEvent.type(screen.getByRole("textbox", { name: "Tier" }), "Bär");
    await userEvent.click(screen.getByRole("button", { name: "Fertig - Stopp!" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "abgeben",
      antworten: ["Berlin", "", "", "", "Bär", ""],
    });
  });

  it("werten: Punkte, streichen, weiter", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const zelle = (wort: string, punkte: number) => ({
      wort,
      punkte,
      gestrichen: false,
      falsch: false,
    });
    const tabelle = [
      KATEGORIEN.map((_, i) => zelle(i === 0 ? "Berlin" : "", i === 0 ? 5 : 0)),
      KATEGORIEN.map((_, i) => zelle(i === 0 ? "Berlin" : "", i === 0 ? 5 : 0)),
    ];
    const s = sicht({
      phase: "werten",
      tabelle,
      punkte: [5, 5],
      abgegeben: [true, true],
    });
    render(<StadtSpieler sicht={s} sitz={2} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getAllByRole("button", { name: "streichen" })[0]!);
    expect(ziehe).toHaveBeenCalledWith({ art: "streichen", platz: 1, spalte: 0 });
    await userEvent.click(screen.getByRole("button", { name: "Nächste Runde" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "weiter", runde: 1 });
    render(<StadtTafel sicht={s} namen={NAMEN} />);
    expect(screen.getAllByRole("table")).toHaveLength(2);
  });

  it("zu viert stehen vier Plätze da", () => {
    render(
      <StadtTafel
        sicht={sicht({
          plaetze: 4,
          abgegeben: [true, false, false, false],
          punkte: [0, 0, 0, 0],
        })}
        namen={["A", "B", "C", "D"]}
      />,
    );
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
  });
});
