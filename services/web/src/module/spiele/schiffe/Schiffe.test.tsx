import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../../api/client";
import type { SchiffeSicht } from "../api";
import { flotte, schiffe } from "../testdaten";
import { SchiffeSpieler } from "./SchiffeSpieler";
import { SchiffeTafel } from "./SchiffeTafel";

const NAMEN = ["Aaron", "Lisa"] as const;

function spieler(
  sicht: SchiffeSicht,
  ziehe = vi.fn().mockResolvedValue(undefined),
  sitz = 1,
) {
  render(<SchiffeSpieler sicht={sicht} sitz={sitz} namen={[...NAMEN]} ziehe={ziehe} />);
  return ziehe;
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Schiffe versenken am Handy - Aufstellen", () => {
  it("stellt zufällig auf", async () => {
    const ziehe = spieler(schiffe());
    await userEvent.click(screen.getByRole("button", { name: "Zufällig aufstellen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zufall" });
  });

  it("setzt das gewählte Schiff mit einem Tipp aufs eigene Feld, gedreht auf Wunsch", async () => {
    const ziehe = spieler(schiffe());
    const eigenes = screen.getByRole("group", { name: "Dein Feld" });
    await userEvent.click(within(eigenes).getByRole("button", { name: "C4" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "setzen",
      schiff: 0,
      x: 2,
      y: 3,
      waagrecht: true,
    });

    await userEvent.click(screen.getByRole("button", { name: /Zerstörer/ }));
    await userEvent.click(screen.getByRole("button", { name: "Senkrecht" }));
    await userEvent.click(within(eigenes).getByRole("button", { name: "A1" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "setzen",
      schiff: 4,
      x: 0,
      y: 0,
      waagrecht: false,
    });
  });

  it("meldet bereit erst, wenn alle Schiffe stehen", () => {
    const ohne = spieler(schiffe());
    expect(screen.getByRole("button", { name: "Bereit" })).toBeDisabled();
    expect(ohne).not.toHaveBeenCalled();
  });

  it("meldet bereit und kann es zurücknehmen", async () => {
    const sicht = schiffe({ flotten: [flotte({ gesetzt: true }), flotte()] });
    const ziehe = spieler(sicht);
    await userEvent.click(screen.getByRole("button", { name: "Bereit" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "bereit" });
  });

  it("wartet nach dem Bereitmelden auf den anderen", async () => {
    const ziehe = spieler(
      schiffe({ bereit: [true, false], flotten: [flotte({ gesetzt: true }), flotte()] }),
    );
    expect(screen.getByText("Warte auf Lisa …")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Doch noch ändern" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "zurueck" });
  });

  it("zeigt einen abgelehnten Zug wörtlich", async () => {
    spieler(
      schiffe(),
      vi.fn().mockRejectedValue(new ApiError("Das Schiff ragt aus dem Feld.", 409)),
    );
    const eigenes = screen.getByRole("group", { name: "Dein Feld" });
    await userEvent.click(within(eigenes).getByRole("button", { name: "J1" }));
    expect(await screen.findByText("Das Schiff ragt aus dem Feld.")).toBeInTheDocument();
  });
});

describe("Schiffe versenken am Handy - Gefecht", () => {
  const gefecht = (dran: number, rest: Partial<SchiffeSicht> = {}) =>
    schiffe({ phase: "gefecht", bereit: [true, true], dran, ...rest });

  it("schießt mit einem Tipp aufs gegnerische Feld", async () => {
    const ziehe = spieler(gefecht(1));
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    const ziel = screen.getByRole("group", { name: "Feld von Lisa" });
    await userEvent.click(within(ziel).getByRole("button", { name: "E5" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "schuss", x: 4, y: 4 });
  });

  it("lässt nicht schießen, wenn der andere dran ist", () => {
    spieler(gefecht(2));
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    const ziel = screen.getByRole("group", { name: "Feld von Lisa" });
    expect(within(ziel).getByRole("button", { name: "E5" })).toBeDisabled();
  });

  it("ein Feld, auf das schon geschossen wurde, sagt was dort war", () => {
    spieler(
      gefecht(1, {
        felder: [
          { schiffe: [], schuesse: [] },
          {
            schiffe: [],
            schuesse: [
              { x: 0, y: 0, ergebnis: "wasser" },
              { x: 1, y: 1, ergebnis: "treffer" },
            ],
          },
        ],
      }),
    );
    const ziel = screen.getByRole("group", { name: "Feld von Lisa" });
    expect(within(ziel).getByRole("button", { name: "A1: Wasser" })).toBeDisabled();
    expect(within(ziel).getByRole("button", { name: "B2: Treffer" })).toBeDisabled();
  });

  it("zeigt die eigene Flotte mit den Treffern des Gegners", () => {
    spieler(
      gefecht(2, {
        felder: [
          {
            schiffe: [{ name: "Zerstörer", laenge: 2, x: 0, y: 0, waagrecht: true }],
            schuesse: [{ x: 0, y: 0, ergebnis: "treffer" }],
          },
          { schiffe: [], schuesse: [] },
        ],
      }),
    );
    const eigenes = screen.getByRole("group", { name: "Dein Feld" });
    // Im Gefecht ist das eigene Feld nur noch zum Ansehen.
    expect(within(eigenes).getByRole("img", { name: "A1: Treffer" })).toBeInTheDocument();
    expect(within(eigenes).getByRole("img", { name: "B1: Schiff" })).toBeInTheDocument();
    expect(within(eigenes).queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("Schiffe versenken auf der Tafel", () => {
  it("zeigt beide Felder mit Namen, ohne verdeckte Schiffe zu kennen", () => {
    render(
      <SchiffeTafel
        sicht={schiffe({
          phase: "gefecht",
          bereit: [true, true],
          dran: 1,
          felder: [
            { schiffe: [], schuesse: [{ x: 2, y: 2, ergebnis: "wasser" }] },
            { schiffe: [], schuesse: [] },
          ],
        })}
        namen={[...NAMEN]}
      />,
    );
    expect(screen.getByRole("group", { name: "Feld von Aaron" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Feld von Lisa" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "C3: Wasser" })).toBeInTheDocument();
    // Auf der Tafel tippt niemand.
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("zeigt beim Aufstellen, wer schon bereit ist", () => {
    render(
      <SchiffeTafel sicht={schiffe({ bereit: [true, false] })} namen={[...NAMEN]} />,
    );
    expect(screen.getByText("Aaron ist bereit")).toBeInTheDocument();
    expect(screen.getByText("Lisa stellt auf …")).toBeInTheDocument();
  });
});
