import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { TandemSicht } from "../api";
import { TandemSpieler } from "./TandemSpieler";
import { TandemTafel } from "./TandemTafel";

const NAMEN = ["Aaron", "Lisa", "Tom", "Mia"];

function leer(): string[] {
  const felder = Array<string>(64).fill("");
  felder[4] = "wK";
  felder[60] = "bK";
  return felder;
}

function tandem(rest: Partial<TandemSicht> = {}): TandemSicht {
  return {
    spiel: "tandem",
    bretter: [
      {
        felder: leer(),
        schach: false,
        letzter: null,
        notation: [],
        weiss: 1,
        schwarz: 2,
      },
      {
        felder: leer(),
        schach: false,
        letzter: null,
        notation: ["Ke1-e2"],
        weiss: 4,
        schwarz: 3,
      },
    ],
    eigenes: 1,
    weiss: false,
    dran: [1, 3],
    reserven: [[], ["wQ"], ["bN", "bN"], []],
    reserve: ["S", "S"],
    zuege: { e8: ["d8", "f8"] },
    setzbar: { S: ["d5", "e5"] },
    ...rest,
  };
}

describe("Tandemschach am Handy", () => {
  it("setzt eine Figur aus der Reserve: erst die Figur, dann das Feld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TandemSpieler sicht={tandem()} sitz={3} namen={NAMEN} ziehe={ziehe} />);
    expect(
      screen.getByText("Du spielst Schwarz an Brett B - mit Aaron"),
    ).toBeInTheDocument();
    const reserve = within(screen.getByRole("group", { name: "Deine Reserve" }));
    await userEvent.click(
      reserve.getByRole("button", { name: "Springer einsetzen (2)" }),
    );
    const brett = within(screen.getByRole("group", { name: "Brett B" }));
    expect(brett.getByRole("button", { name: "d4" })).toBeDisabled();
    await userEvent.click(brett.getByRole("button", { name: "e5" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", figur: "S", nach: "e5" });
  });

  it("zieht wie im Schach", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TandemSpieler sicht={tandem()} sitz={3} namen={NAMEN} ziehe={ziehe} />);
    const brett = within(screen.getByRole("group", { name: "Brett B" }));
    await userEvent.click(brett.getByRole("button", { name: "e8: schwarzer König" }));
    await userEvent.click(brett.getByRole("button", { name: "f8" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: "e8", nach: "f8" });
  });

  it("zeigt das Brett des Partners und seine Reserve, ohne dass man dort ziehen kann", () => {
    render(<TandemSpieler sicht={tandem()} sitz={3} namen={NAMEN} ziehe={vi.fn()} />);
    const partner = within(screen.getByRole("region", { name: "Brett A mit Aaron" }));
    expect(partner.queryAllByRole("button")).toHaveLength(0);
    expect(partner.getByText("Aaron: keine Reserve")).toBeInTheDocument();
  });

  it("wer nicht dran ist, kann nichts antippen", () => {
    render(
      <TandemSpieler
        sicht={tandem({ dran: [2, 4] })}
        sitz={3}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Mia ist dran")).toBeInTheDocument();
    const reserve = within(screen.getByRole("group", { name: "Deine Reserve" }));
    expect(
      reserve.getByRole("button", { name: "Springer einsetzen (2)" }),
    ).toBeDisabled();
  });

  it("die Tafel zeigt beide Bretter mit Reserven", () => {
    render(<TandemTafel sicht={tandem({ eigenes: null, weiss: null })} namen={NAMEN} />);
    expect(screen.getByRole("group", { name: "Brett A" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Brett B" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "weiße Dame" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "schwarzer Springer (2)" }),
    ).toBeInTheDocument();
  });
});
