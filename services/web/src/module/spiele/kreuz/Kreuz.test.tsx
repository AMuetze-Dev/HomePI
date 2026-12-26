import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { KreuzSicht } from "../api";
import { KreuzSpieler } from "./KreuzSpieler";
import { KreuzTafel } from "./KreuzTafel";

const NAMEN = ["Aaron", "Lisa"];

const feld = (z: number, s: number) =>
  screen.getByRole("button", { name: new RegExp(`^Zeile ${z}, Spalte ${s}:`) });
const tastatur = () => screen.getByRole("textbox", { name: /Buchstaben für/ });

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

  it("Feld antippen und direkt lostippen - kein eigenes Eingabefeld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.queryByRole("textbox", { name: "Wort" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Eintragen" })).toBeNull();
    await userEvent.click(feld(1, 1));
    expect(screen.getByText("1 waagrecht")).toBeInTheDocument();
    // Die Tastatur geht auf, ohne dass man ein Feld sucht.
    expect(tastatur()).toHaveFocus();
    await userEvent.keyboard("hd");
    expect(ziehe).toHaveBeenNthCalledWith(1, { art: "buchstabe", feld: 0, zeichen: "H" });
    // Weiter im Wort - auch über einen Buchstaben des anderen hinweg.
    expect(ziehe).toHaveBeenNthCalledWith(2, { art: "buchstabe", feld: 1, zeichen: "D" });
  });

  it("zeigt den Buchstaben sofort, noch bevor der Server antwortet", async () => {
    const ziehe = vi.fn(() => new Promise<void>(() => {}));
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(feld(1, 1));
    await userEvent.keyboard("h");
    expect(feld(1, 1)).toHaveAccessibleName(/Nummer 1, H von dir/);
  });

  it("Rücktaste: auf einem leeren Feld zurück und das vorige wegradieren", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = kreuz();
    sicht.felder[2] = "N";
    sicht.von[2] = 1;
    render(<KreuzSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    // Auf dem leeren D-Feld: zurück und das N wegradieren.
    await userEvent.click(feld(1, 4));
    await userEvent.keyboard("{Backspace}");
    expect(ziehe).toHaveBeenLastCalledWith({ art: "buchstabe", feld: 2, zeichen: "" });
    // Auf einem beschriebenen Feld: genau dieses.
    await userEvent.click(feld(1, 2));
    await userEvent.keyboard("{Backspace}");
    expect(ziehe).toHaveBeenLastCalledWith({ art: "buchstabe", feld: 1, zeichen: "" });
  });

  it("Umlaute werden zu zwei Buchstaben, Ziffern zählen nicht", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(feld(1, 1));
    await userEvent.keyboard("ü7");
    expect(ziehe.mock.calls.map((c: unknown[]) => c[0])).toEqual([
      { art: "buchstabe", feld: 0, zeichen: "U" },
      { art: "buchstabe", feld: 1, zeichen: "E" },
    ]);
  });

  it("lehnt der Server ab, steht seine Meldung da und der Buchstabe verschwindet", async () => {
    const ziehe = vi
      .fn()
      .mockRejectedValue(new Error("Das Feld gehört zu einem fertigen Wort."));
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(feld(1, 1));
    await userEvent.keyboard("x");
    expect(await screen.findByRole("alert")).toHaveTextContent("fertigen Wort");
    expect(feld(1, 1)).toHaveAccessibleName("Zeile 1, Spalte 1: Nummer 1, leer");
  });

  it("ein zweiter Tipp auf die Kreuzung wechselt die Richtung, dann geht es nach unten", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(feld(1, 1));
    await userEvent.click(feld(1, 1));
    expect(screen.getByText("1 senkrecht")).toBeInTheDocument();
    expect(screen.getByText(/den Hinweis hat Lisa/)).toBeInTheDocument();
    await userEvent.keyboard("ha");
    expect(ziehe).toHaveBeenLastCalledWith({ art: "buchstabe", feld: 4, zeichen: "A" });
    await userEvent.click(screen.getByRole("button", { name: "Wort leeren" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "leeren", wort: 1 });
  });

  it("ein Hinweis aus der Liste setzt die Schreibmarke ins erste leere Feld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<KreuzSpieler sicht={kreuz()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: /Bellender Freund/ }));
    expect(tastatur()).toHaveFocus();
    await userEvent.keyboard("h");
    expect(ziehe).toHaveBeenLastCalledWith({ art: "buchstabe", feld: 0, zeichen: "H" });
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
