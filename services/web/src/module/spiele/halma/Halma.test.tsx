import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { HalmaSicht } from "../api";
import { HalmaSpieler } from "./HalmaSpieler";
import { HalmaTafel } from "./HalmaTafel";

const NAMEN = ["Aaron", "Lisa"];

/** Dasselbe Sternbrett wie auf dem Server: 121 Löcher, oben nach unten. */
function stern(): { orte: [number, number][]; lager: number[] } {
  const orte: [number, number][] = [];
  const lager: number[] = [];
  for (let r = -8; r <= 8; r++) {
    for (let q = -8; q <= 8; q++) {
      const s = -q - r;
      const unten = q >= -4 && r >= -4 && s >= -4;
      const oben = q <= 4 && r <= 4 && s <= 4;
      if (!unten && !oben) continue;
      orte.push([2 * q + r + 12, r + 8]);
      lager.push(r > 4 ? 1 : r < -4 ? 2 : 0);
    }
  }
  return { orte, lager };
}

function halma(rest: Partial<HalmaSicht> = {}): HalmaSicht {
  const { orte, lager } = stern();
  return {
    spiel: "halma",
    orte,
    steine: [...lager],
    lager,
    dran: 1,
    letzter: null,
    zuege: [],
    im_ziel: [0, 0],
    zugzahl: 0,
    ...rest,
  };
}

// Die Spitze unten ist das letzte Loch, die oben das erste.
const SPITZE_UNTEN = 120;
const VOR_DER_SPITZE = 118;

describe("Halma am Handy", () => {
  it("erst den Stein, dann das Ziel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = halma({ zuege: [{ von: VOR_DER_SPITZE, nach: [98, 99] }] });
    render(<HalmaSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    expect(screen.getByText("Du spielst von unten nach oben.")).toBeInTheDocument();

    // Die Spitze kann nicht ziehen - sie ist zu.
    expect(
      screen.getByRole("button", { name: "Reihe 1, Loch 1: dein Stein" }),
    ).toBeDisabled();
    const stein = screen.getByRole("button", { name: "Reihe 2, Loch 1: dein Stein" });
    await userEvent.click(stein);
    expect(stein).toHaveAttribute("aria-pressed", "true");

    const ziel = screen.getByRole("button", { name: "Reihe 5, Loch 1" });
    expect(ziel).toBeEnabled();
    expect(screen.getByRole("button", { name: "Reihe 5, Loch 3" })).toBeDisabled();
    await userEvent.click(ziel);
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: VOR_DER_SPITZE, nach: 98 });
  });

  it("ein zweiter Tipp auf den Stein hebt die Wahl auf", async () => {
    const sicht = halma({ zuege: [{ von: VOR_DER_SPITZE, nach: [98] }] });
    render(<HalmaSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    const stein = screen.getByRole("button", { name: "Reihe 2, Loch 1: dein Stein" });
    await userEvent.click(stein);
    await userEvent.click(stein);
    expect(stein).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Reihe 5, Loch 1" })).toBeDisabled();
  });

  it("zeigt die Meldung des Servers wörtlich", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Dieser Zug ist nicht erlaubt."));
    const sicht = halma({ zuege: [{ von: VOR_DER_SPITZE, nach: [98] }] });
    render(<HalmaSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(
      screen.getByRole("button", { name: "Reihe 2, Loch 1: dein Stein" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Reihe 5, Loch 1" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Dieser Zug ist nicht erlaubt.",
    );
  });

  it("wartet, wenn der andere dran ist", () => {
    render(
      <HalmaSpieler sicht={halma({ dran: 2 })} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    for (const loch of screen.getAllByRole("button")) expect(loch).toBeDisabled();
  });

  it("der zweite Platz sieht sein Lager unten", () => {
    render(
      <HalmaSpieler sicht={halma({ dran: 2 })} sitz={2} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(
      screen.getByRole("button", { name: "Reihe 1, Loch 1: dein Stein" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Reihe 17, Loch 1: Stein von Aaron" }),
    ).toBeInTheDocument();
  });
});

describe("Halma auf der Tafel", () => {
  it("zeigt das Brett, wer dran ist und wie weit jeder ist", () => {
    render(
      <HalmaTafel
        sicht={halma({
          im_ziel: [3, 1],
          zugzahl: 12,
          letzter: [SPITZE_UNTEN, VOR_DER_SPITZE],
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    expect(screen.getByText("Aaron: 3 von 10 im Ziel")).toBeInTheDocument();
    expect(screen.getByText("Lisa: 1 von 10 im Ziel")).toBeInTheDocument();
    expect(screen.getByText("12 Züge")).toBeInTheDocument();
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(
      screen.getByRole("img", { name: "Reihe 1, Loch 1: Stein von Aaron" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Reihe 17, Loch 1: Stein von Lisa" }),
    ).toBeInTheDocument();
  });
});
