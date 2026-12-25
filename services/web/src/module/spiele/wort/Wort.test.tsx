import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { WortSicht } from "../api";
import { WortSpieler } from "./WortSpieler";
import { WortTafel } from "./WortTafel";

const NAMEN = ["Aaron", "Lisa"];

function wort(rest: Partial<WortSicht> = {}): WortSicht {
  return {
    spiel: "wortduell",
    laenge: 5,
    phase: "raten",
    woerter: ["TISCH", null],
    versteckt: [true, true],
    versuche: [
      [
        {
          wort: "SCHAF",
          wertung: ["anderswo", "anderswo", "anderswo", "nicht", "nicht"],
        },
      ],
      [],
    ],
    grenze: 6,
    am_zug: [1, 2],
    ...rest,
  };
}

describe("Wortduell am Handy", () => {
  it("versteckt ein Wort und warnt nur, wenn es unbekannt ist", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <WortSpieler
        sicht={wort({
          phase: "verstecken",
          woerter: [null, null],
          versteckt: [false, true],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    const feld = screen.getByLabelText("Dein geheimes Wort");
    await userEvent.type(feld, "qwert");
    expect(screen.getByText(/Kenne ich nicht/)).toBeInTheDocument();
    await userEvent.clear(feld);
    await userEvent.type(feld, "tisch");
    expect(screen.queryByText(/Kenne ich nicht/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Wort verstecken" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "verstecken", wort: "TISCH" });
  });

  it("schlägt ein Wort vor", async () => {
    render(
      <WortSpieler
        sicht={wort({
          phase: "verstecken",
          woerter: [null, null],
          versteckt: [false, false],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Wort vorschlagen" }));
    expect(screen.getByLabelText<HTMLInputElement>("Dein geheimes Wort").value).toMatch(
      /^.{5}$/,
    );
  });

  it("rät und zeigt die Wertung je Buchstabe", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<WortSpieler sicht={wort()} sitz={2} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Rate Aarons Wort - noch 6 von 6.")).toBeInTheDocument();
    expect(
      screen.getByRole("listitem", {
        name: /^Versuch 1: SCHAF: S kommt vor, aber woanders, .* F kommt nicht vor$/,
      }),
    ).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Dein Versuch"), "stuhl{Enter}");
    expect(ziehe).toHaveBeenCalledWith({ art: "raten", wort: "STUHL" });
  });
});

describe("Wortduell auf der Tafel", () => {
  it("zeigt am Ende beide gesuchten Wörter", () => {
    render(
      <WortTafel
        sicht={wort({ phase: "ende", woerter: ["TISCH", "STUHL"], am_zug: [] })}
        namen={NAMEN}
      />,
    );
    expect(
      screen.getByRole("heading", { name: "Aaron suchte STUHL" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Lisa suchte TISCH" }),
    ).toBeInTheDocument();
  });
});
