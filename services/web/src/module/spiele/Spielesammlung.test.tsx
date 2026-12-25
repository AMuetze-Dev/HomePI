import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SpielInfo } from "./api";
import { Spielesammlung } from "./Spielesammlung";

function spiel(kennung: string, rest: Partial<SpielInfo>): SpielInfo {
  return {
    kennung,
    titel: kennung,
    beschreibung: `Worum es bei ${kennung} geht.`,
    ziel: "Gewinnen.",
    ablauf: ["Ziehen.", "Gewinnen."],
    gemeinsam: false,
    modus: "duell",
    familie: "brett",
    ...rest,
  };
}

const SPIELE = [
  spiel("Schach", {}),
  spiel("Mau-Mau", { familie: "karten" }),
  spiel("Wortduell", { familie: "raten" }),
  spiel("Sudoku", { modus: "gemeinsam", gemeinsam: true, familie: "raten" }),
];

beforeEach(() => sessionStorage.clear());

describe("Spielesammlung", () => {
  it("zeigt zuerst die Duelle, nach Familien gruppiert", () => {
    render(<Spielesammlung spiele={SPIELE} onWahl={vi.fn()} />);
    expect(screen.getByRole("radio", { name: "Duell" })).toBeChecked();
    const brett = within(screen.getByRole("region", { name: /Brettspiele/ }));
    expect(brett.getByRole("button", { name: /^Schach/ })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /Karten & Würfel/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Sudoku/ })).not.toBeInTheDocument();
  });

  it("wechselt zu Teamwork und merkt sich die Wahl", async () => {
    const onWahl = vi.fn();
    const { unmount } = render(<Spielesammlung spiele={SPIELE} onWahl={onWahl} />);
    await userEvent.click(screen.getByRole("radio", { name: "Teamwork" }));
    await userEvent.click(screen.getByRole("button", { name: /^Sudoku/ }));
    expect(onWahl).toHaveBeenCalledWith("Sudoku");
    unmount();
    render(<Spielesammlung spiele={SPIELE} onWahl={onWahl} />);
    expect(screen.getByRole("radio", { name: "Teamwork" })).toBeChecked();
  });

  it("zeigt nur Spielarten, für die es Spiele gibt", () => {
    render(<Spielesammlung spiele={SPIELE} onWahl={vi.fn()} />);
    expect(screen.queryByRole("radio", { name: "Allein" })).not.toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: "2 gegen 2" })).not.toBeInTheDocument();
  });

  it("nimmt Einzelspiele und Teamspiele auf, sobald es sie gibt", () => {
    render(
      <Spielesammlung
        spiele={[
          ...SPIELE,
          spiel("Solitär", { modus: "einzel", familie: "karten" }),
          spiel("Flotten", { modus: "teams" }),
        ]}
        onWahl={vi.fn()}
      />,
    );
    expect(screen.getByRole("radio", { name: "Allein" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "2 gegen 2" })).toBeInTheDocument();
  });

  it("ohne Tisch nur zum Ansehen - das i geht trotzdem", async () => {
    render(<Spielesammlung spiele={SPIELE} />);
    expect(screen.queryByRole("button", { name: /^Schach/ })).not.toBeInTheDocument();
    expect(screen.getByText("Schach")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Spielanleitung: Schach" }));
    expect(screen.getByRole("dialog", { name: "Schach" })).toBeInTheDocument();
  });
});
