import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { AlleinSicht, CodeSicht, WortRennSicht } from "../api";
import { SpielerAnsicht } from "../katalog";

const NAMEN = ["Aaron", "Lisa", "Clara"];

function wort(rest: Partial<WortRennSicht> = {}): AlleinSicht {
  return {
    spiel: "allein",
    innen: {
      spiel: "wortrennen",
      laenge: 5,
      hoechstens: 6,
      versuche: [
        [{ wort: "KATZE", wertung: ["richtig", "anderswo", "nicht", "nicht", "nicht"] }],
        [],
      ],
      anzahl: [1, 0],
      erraten: [],
      fertig: [false, false],
      wort: null,
      tageswort: false,
      ...rest,
    },
  };
}

function code(rest: Partial<CodeSicht> = {}): AlleinSicht {
  return {
    spiel: "allein",
    innen: {
      spiel: "code",
      farben: 6,
      laenge: 4,
      phase: "raten",
      eigener_code: [0, 1, 2, 3],
      codes: [[0, 1, 2, 3], null],
      versteckt: [true, true],
      versuche: [[], []],
      grenze: 10,
      am_zug: [1],
      ...rest,
    },
  };
}

describe("Allein-Fassung", () => {
  it("spielt auf Platz 3 die Ansicht von Platz 1 - mit den eigenen Versuchen", () => {
    render(<SpielerAnsicht sicht={wort()} sitz={3} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Noch 5 von 6 Versuchen.")).toBeInTheDocument();
    expect(screen.getByText(/morgen gibt es ein neues/)).toBeInTheDocument();
    expect(screen.queryByText(/Lisa/)).not.toBeInTheDocument();
  });

  it("Codeknacker allein: raten ohne eigenen Code und ohne Gegner", () => {
    render(<SpielerAnsicht sicht={code()} sitz={2} namen={NAMEN} ziehe={vi.fn()} />);
    expect(
      screen.getByRole("button", { name: /Raten \(1 von 10\)/ }),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Dein Code/)).not.toBeInTheDocument();
    expect(screen.queryByText(/auf deinen Code/)).not.toBeInTheDocument();
  });

  it("Codeknacker allein verrät am Ende den Code", () => {
    render(
      <SpielerAnsicht
        sicht={code({
          phase: "ende",
          codes: [
            [0, 1, 2, 3],
            [5, 5, 4, 4],
          ],
          am_zug: [],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText(/Der Code war/)).toBeInTheDocument();
  });
});
