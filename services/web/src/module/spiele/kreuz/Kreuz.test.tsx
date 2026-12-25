import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { KreuzSicht } from "../api";
import { KreuzSpieler } from "./KreuzSpieler";
import { KreuzTafel } from "./KreuzTafel";

const NAMEN = ["Aaron", "Lisa"];

/**
 * HUND waagrecht in Zeile 1, HAUS senkrecht ab demselben H:
 *   H U N D
 *   A . . .
 *   U . . .
 *   S . . .
 */
function kreuz(rest: Partial<KreuzSicht> = {}): KreuzSicht {
  const felder: (string | null)[] = Array<string | null>(16).fill(null);
  for (const i of [0, 1, 2, 3, 4, 8, 12]) felder[i] = "";
  felder[1] = "U";
  const von = Array<number>(16).fill(0);
  von[1] = 2;
  return {
    spiel: "kreuzwort",
    breite: 4,
    hoehe: 4,
    felder,
    von,
    woerter: [
      {
        nummer: 1,
        x: 0,
        y: 0,
        richtung: "waagrecht",
        laenge: 4,
        sitz: 1,
        hinweis: "Bellender Freund",
        richtig: false,
      },
      {
        nummer: 1,
        x: 0,
        y: 0,
        richtung: "senkrecht",
        laenge: 4,
        sitz: 2,
        hinweis: null,
        richtig: false,
      },
    ],
    loesung: null,
    ...rest,
  };
}

describe("Kreuzwort am Handy", () => {
  it("zeigt eigene Hinweise und sagt, wer die anderen hat", () => {
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    const waagrecht = screen.getByRole("region", { name: "Waagrecht" });
    expect(within(waagrecht).getByText("Bellender Freund")).toBeInTheDocument();
    const senkrecht = screen.getByRole("region", { name: "Senkrecht" });
    expect(within(senkrecht).getByText("Hinweis bei Lisa")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Zeile 1, Spalte 2: U von Lisa" }),
    ).toBeInTheDocument();
  });

  it("Feld antippen, Wort eintippen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(
      screen.getByRole("button", { name: "Zeile 1, Spalte 1: Nummer 1, leer" }),
    );
    expect(screen.getByText("1 waagrecht")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Wort" }), "hund");
    await userEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "wort", wort: 0, text: "hund" });
  });

  it("ein zweiter Tipp auf die Kreuzung wechselt die Richtung", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const ecke = screen.getByRole("button", {
      name: "Zeile 1, Spalte 1: Nummer 1, leer",
    });
    await userEvent.click(ecke);
    await userEvent.click(ecke);
    expect(screen.getByText("1 senkrecht")).toBeInTheDocument();
    expect(screen.getByText(/den Hinweis hat Lisa/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Leeren" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "leeren", wort: 1 });
  });
});

describe("Kreuzwort auf der Tafel", () => {
  it("zählt die gefundenen Wörter und zeigt am Ende alles", () => {
    const loesung = kreuz().felder.map((f) => (f === null ? null : "X"));
    render(
      <KreuzTafel
        sicht={kreuz({
          woerter: kreuz().woerter.map((w) => ({
            ...w,
            hinweis: "Tier",
            richtig: false,
          })),
          loesung,
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("0 von 2 Wörtern gefunden.")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Zeile 1, Spalte 2: U von Lisa, richtig: X" }),
    ).toBeInTheDocument();
    const hinweise = within(screen.getByRole("list", { name: "Hinweise" }));
    expect(hinweise.getAllByRole("listitem")[1]).toHaveTextContent("1 senkrecht: Tier");
  });
});
