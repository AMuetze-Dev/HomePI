import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { TeamBrettSicht, VierSicht } from "../api";
import { SpielerAnsicht, TafelAnsicht } from "../katalog";

const NAMEN = ["Aaron", "Lisa", "Tom", "Mia"];

function vier(rest: Partial<TeamBrettSicht> = {}): TeamBrettSicht {
  const innen: VierSicht = {
    spiel: "vier",
    breite: 7,
    hoehe: 6,
    brett: Array.from({ length: 6 }, () => Array<number>(7).fill(0)),
    dran: 1,
    letzter: null,
    gewinnreihe: [],
  };
  return { spiel: "teambrett", innen, team: 1, zieher: 1, ...rest };
}

describe("Brettspiel im Team", () => {
  it("wer dran ist, zieht für sein Team", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SpielerAnsicht sicht={vier()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "In Spalte 2 einwerfen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "einwurf", spalte: 1 });
  });

  it("der Partner wartet, obwohl sein Team dran ist", () => {
    render(<SpielerAnsicht sicht={vier()} sitz={3} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByText("Aaron zieht für euer Team")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "In Spalte 1 einwerfen" })).toBeDisabled();
  });

  it("beim anderen Team steht, wer dort zieht", () => {
    render(
      <SpielerAnsicht
        sicht={vier({ team: 2, zieher: 1 })}
        sitz={4}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "In Spalte 1 einwerfen" })).toBeDisabled();
  });

  it("die Tafel nennt die Teams", () => {
    render(<TafelAnsicht sicht={vier({ team: null })} namen={NAMEN} />);
    expect(screen.getByText("Aaron & Tom ist dran")).toBeInTheDocument();
  });
});
