import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { MuehleSicht } from "../api";
import { MuehleSpieler } from "./MuehleSpieler";
import { MuehleTafel } from "./MuehleTafel";

const NAMEN = ["Aaron", "Lisa"];

/** Dieselben Punkte wie auf dem Server: aussen, Mitte, innen; oben links zuerst. */
function punkte(): { orte: [number, number][]; namen: string[] } {
  const orte: [number, number][] = [];
  for (let ring = 0; ring < 3; ring++) {
    const lo = ring;
    const hi = 6 - ring;
    orte.push([lo, lo], [3, lo], [hi, lo], [hi, 3], [hi, hi], [3, hi], [lo, hi], [lo, 3]);
  }
  return { orte, namen: orte.map(([x, y]) => `${"abcdefg"[x]}${7 - y}`) };
}

function muehle(rest: Partial<MuehleSicht> = {}): MuehleSicht {
  const { orte, namen } = punkte();
  return {
    spiel: "muehle",
    orte,
    namen,
    steine: Array<number>(24).fill(0),
    dran: 1,
    aktion: null,
    ziele: [],
    zuege: [],
    zu_setzen: [9, 9],
    auf_dem_brett: [0, 0],
    springen: [false, false],
    muss_schlagen: false,
    letzter: null,
    geschlagen: null,
    muehle: [],
    ...rest,
  };
}

const A7 = 0;
const D7 = 1;
const A4 = 7;

describe("Mühle am Handy", () => {
  it("setzt mit einem Tipp", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = muehle({ aktion: "setzen", ziele: [A7, D7], zu_setzen: [7, 8] });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Setze einen Stein, noch 7.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "g7" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "d7" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", nach: D7 });
  });

  it("zieht: erst den Stein, dann das Ziel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const steine = Array<number>(24).fill(0);
    steine[A7] = 1;
    const sicht = muehle({
      aktion: "ziehen",
      steine,
      zu_setzen: [0, 0],
      zuege: [{ von: A7, nach: [D7, A4] }],
    });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Ziehe einen Stein.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "d7" })).toBeDisabled();
    const stein = screen.getByRole("button", { name: "a7: dein Stein" });
    await userEvent.click(stein);
    expect(stein).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "a4" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen", von: A7, nach: A4 });
  });

  it("sagt, wenn man springen darf", () => {
    const sicht = muehle({
      aktion: "ziehen",
      zu_setzen: [0, 0],
      springen: [true, false],
    });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(
      screen.getByText("Nur noch drei Steine: Du darfst springen."),
    ).toBeInTheDocument();
  });

  it("nach einer Mühle nimmt man dem anderen einen Stein", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const steine = Array<number>(24).fill(0);
    steine[A4] = 2;
    const sicht = muehle({
      aktion: "schlagen",
      muss_schlagen: true,
      steine,
      ziele: [A4],
    });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Mühle! Nimm Lisa einen Stein.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "a4: Stein von Lisa" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "schlagen", feld: A4 });
  });

  it("zeigt die Meldung des Servers wörtlich", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Dieser Punkt ist besetzt."));
    const sicht = muehle({ aktion: "setzen", ziele: [A7] });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "a7" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Dieser Punkt ist besetzt.",
    );
  });

  it("wartet, wenn der andere eine Mühle hat", () => {
    const sicht = muehle({ dran: 2, muss_schlagen: true });
    render(<MuehleSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(
      screen.getByText("Lisa hat eine Mühle und nimmt dir einen Stein."),
    ).toBeInTheDocument();
    for (const punkt of screen.getAllByRole("button")) expect(punkt).toBeDisabled();
  });
});

describe("Mühle auf der Tafel", () => {
  it("zeigt das Brett und die Steine beider", () => {
    const steine = Array<number>(24).fill(0);
    steine[A7] = 1;
    steine[D7] = 2;
    render(
      <MuehleTafel
        sicht={muehle({ steine, zu_setzen: [8, 8], auf_dem_brett: [1, 1] })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    expect(screen.getByText("Aaron: 1 auf dem Brett, 8 zu setzen")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "a7: Stein von Aaron" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "d7: Stein von Lisa" })).toBeInTheDocument();
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });

  it("sagt, wer gerade eine Mühle hat", () => {
    render(
      <MuehleTafel sicht={muehle({ muss_schlagen: true, dran: 2 })} namen={NAMEN} />,
    );
    expect(screen.getByText("Mühle! Lisa nimmt einen Stein.")).toBeInTheDocument();
  });
});
