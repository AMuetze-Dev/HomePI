import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { NonoSicht, SchiebeSicht, SteckSicht } from "../api";
import { NonogrammSpieler, NonogrammTafel } from "./Nonogramm";
import { SchiebepuzzleSpieler } from "./Schiebepuzzle";
import { SteckbrettSpieler } from "./Steckbrett";

const NAMEN = ["Aaron", "Lisa"];

function nono(rest: Partial<NonoSicht> = {}): NonoSicht {
  return {
    spiel: "nonogramm",
    spieler: 1,
    breite: 5,
    hoehe: 5,
    zeilen: [[5], [1, 1], [], [3], [1]],
    spalten: [[2], [1], [1, 1], [1], [2, 1]],
    felder: Array<number>(25).fill(0),
    zeilen_fertig: [false, false, true, false, false],
    spalten_fertig: Array<boolean>(5).fill(false),
    aufgeloest: null,
    ...rest,
  };
}

describe("Nonogramm", () => {
  it("füllt sofort und schickt den Zug - mit dem Kreuz bleibt ein Feld leer", async () => {
    let fertig: () => void = () => undefined;
    const ziehe = vi.fn(() => new Promise<void>((r) => (fertig = r)));
    render(<NonogrammSpieler sicht={nono()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const raster = within(screen.getByRole("group", { name: "Nonogramm" }));
    await userEvent.click(
      raster.getByRole("button", { name: "Zeile 1, Spalte 1: leer" }),
    );
    // Noch bevor der Server antwortet, ist das Feld gefüllt.
    expect(
      raster.getByRole("button", { name: "Zeile 1, Spalte 1: gefüllt" }),
    ).toBeInTheDocument();
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", feld: 0, wert: "voll" });
    fertig();
    await userEvent.click(screen.getByRole("button", { name: "× Bleibt leer" }));
    await userEvent.click(
      raster.getByRole("button", { name: "Zeile 3, Spalte 2: leer" }),
    );
    expect(ziehe).toHaveBeenLastCalledWith({ art: "setzen", feld: 11, wert: "kreuz" });
  });

  it("zeigt die Zahlen am Rand und streicht fertige Zeilen", () => {
    render(<NonogrammSpieler sicht={nono()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByLabelText("Zeile 2: 1, 1")).toBeInTheDocument();
    expect(screen.getByLabelText("Zeile 3: leer")).toHaveAttribute("data-fertig");
  });

  it("wer zuschaut, kann nicht malen - zu zweit malen beide", () => {
    const { unmount } = render(
      <NonogrammSpieler sicht={nono()} sitz={2} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    unmount();
    render(
      <NonogrammSpieler
        sicht={nono({ spieler: null })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getAllByRole("button").length).toBeGreaterThan(25);
  });

  it("die Tafel zeigt das Bild", () => {
    render(<NonogrammTafel sicht={nono()} namen={NAMEN} />);
    expect(screen.getAllByRole("img", { name: /Zeile/ })).toHaveLength(25);
  });
});

function steck(): SteckSicht {
  const loecher = Array.from({ length: 49 }, (_, i) => {
    const x = i % 7;
    const y = Math.floor(i / 7);
    return (x >= 2 && x <= 4) || (y >= 2 && y <= 4);
  });
  return {
    spiel: "steckbrett",
    spieler: 1,
    stifte: loecher.map((l, i) => l && i !== 24),
    loecher,
    spruenge: { "10": [24], "22": [24], "26": [24], "38": [24] },
    uebrig: 32,
    letzter: null,
  };
}

describe("Steckbrett", () => {
  it("erst den Stift, dann das Loch", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SteckbrettSpieler sicht={steck()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const b = within(screen.getByRole("group", { name: "Steckbrett" }));
    expect(b.getByRole("button", { name: "d4: frei" })).toBeDisabled();
    await userEvent.click(b.getByRole("button", { name: "d6: Stift" }));
    await userEvent.click(b.getByRole("button", { name: "d4: frei" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "springen", von: 10, nach: 24 });
  });
});

describe("Schiebepuzzle", () => {
  it("schiebt nur, was in Reihe oder Spalte der Lücke liegt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht: SchiebeSicht = {
      spiel: "schiebepuzzle",
      spieler: 1,
      seite: 3,
      felder: [1, 2, 3, 4, 5, 6, 0, 7, 8],
      schiebbar: [0, 3, 7, 8],
      zuege: 4,
      richtig: 6,
    };
    render(<SchiebepuzzleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("button", { name: "Zeile 2, Spalte 2: 5" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Zeile 3, Spalte 3: 8" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "schieben", feld: 8 });
    expect(screen.getByRole("status")).toHaveTextContent("6 von 8 am Platz");
  });
});
