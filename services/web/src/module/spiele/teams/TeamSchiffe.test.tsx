import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { TeamSchiffeSicht } from "../api";
import { flotte, schiffe } from "../testdaten";
import { TeamSchiffeSpieler, TeamSchiffeTafel } from "./TeamSchiffe";
import { teamName } from "./teams";

const NAMEN = ["Aaron", "Lisa", "Tom", "Mia"];

function team(rest: Partial<TeamSchiffeSicht> = {}): TeamSchiffeSicht {
  return {
    spiel: "teamschiffe",
    schiffe: schiffe({
      phase: "gefecht",
      flotten: [flotte({ gesetzt: true }), flotte()],
      bereit: [true, true],
      dran: 1,
    }),
    team: 1,
    schuetze: 1,
    ...rest,
  };
}

function zeige(
  sicht: TeamSchiffeSicht,
  sitz: number,
  ziehe = vi.fn().mockResolvedValue(undefined),
) {
  render(<TeamSchiffeSpieler sicht={sicht} sitz={sitz} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

describe("Schiffe im Team", () => {
  it("nennt Teams über Kreuz", () => {
    expect(teamName(NAMEN, 1)).toBe("Aaron & Tom");
    expect(teamName(NAMEN, 2)).toBe("Lisa & Mia");
    expect(teamName(["Aaron", "Lisa"], 1)).toBe("Aaron");
  });

  it("wer schießt, schießt aufs Feld des anderen Teams", async () => {
    const ziehe = zeige(team(), 1);
    expect(screen.getByText("Du schießt")).toBeInTheDocument();
    const feld = screen.getByRole("group", { name: "Feld von Lisa & Mia" });
    await userEvent.click(within(feld).getByRole("button", { name: "A1" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "schuss", x: 0, y: 0 });
  });

  it("der Partner sieht, dass sein Team dran ist - und kann nicht für ihn schießen", () => {
    zeige(team(), 3);
    expect(screen.getByText("Aaron schießt für euer Team")).toBeInTheDocument();
    const feld = screen.getByRole("group", { name: "Feld von Lisa & Mia" });
    expect(within(feld).getByRole("button", { name: "A1" })).toBeDisabled();
  });

  it("das andere Team wartet", () => {
    zeige(team({ team: 2 }), 4);
    expect(screen.getByText("Aaron schießt")).toBeInTheDocument();
  });

  it("die Tafel nennt die Teams", () => {
    render(<TeamSchiffeTafel sicht={team({ team: null })} namen={NAMEN} />);
    expect(screen.getByRole("region", { name: "Aaron & Tom" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Lisa & Mia" })).toBeInTheDocument();
  });
});
