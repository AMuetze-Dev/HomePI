import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BombenSicht } from "../api";
import { BombeSpieler } from "./BombeSpieler";
import { BombeTafel } from "./BombeTafel";

const NAMEN = ["Aaron", "Lisa"];

const GERAET: BombenSicht["module"] = [
  {
    art: "draehte",
    geloest: false,
    draehte: ["rot", "blau", "gelb"],
    geschnitten: [],
    wort: null,
    lampe: null,
    stellung: null,
  },
  {
    art: "wort",
    geloest: true,
    draehte: null,
    geschnitten: null,
    wort: "SEITE",
    lampe: null,
    stellung: null,
  },
  {
    art: "schalter",
    geloest: false,
    draehte: null,
    geschnitten: null,
    wort: null,
    lampe: "grün",
    stellung: [true, false, false, true, false],
  },
];

function bombe(rest: Partial<BombenSicht> = {}): BombenSicht {
  return {
    spiel: "entschaerfen",
    rolle: "geraet",
    geraet: 1,
    seriennummer: "KX4T7",
    module: GERAET,
    handbuch: null,
    fehler: 1,
    fehler_max: 3,
    frist: new Date(Date.now() + 200_000).toISOString(),
    sekunden: 300,
    ende: null,
    loesung: null,
    ...rest,
  };
}

afterEach(() => vi.useRealTimers());

describe("Entschärfen am Gerät", () => {
  it("startet die Uhr gemeinsam", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <BombeSpieler
        sicht={bombe({ frist: null })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(
      within(screen.getByRole("region", { name: "Modul 1: Drähte" })).getByRole(
        "button",
        {
          name: "Draht 1: rot schneiden",
        },
      ),
    ).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Uhr starten" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "start" });
  });

  it("schneidet, stellt Schalter und zeigt Zeit und Fehler", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<BombeSpieler sicht={bombe()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("timer", { name: "Restzeit" })).toHaveTextContent("3:20");
    expect(screen.getByRole("img", { name: "Fehler: 1 von 3" })).toBeInTheDocument();
    expect(screen.getByText("KX4T7")).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Draht 2: blau schneiden" }),
    );
    expect(ziehe).toHaveBeenLastCalledWith({ art: "schneiden", modul: 0, draht: 1 });

    const schalter = within(screen.getByRole("region", { name: "Modul 3: Schalter" }));
    expect(schalter.getByText("Lampe: grün")).toBeInTheDocument();
    await userEvent.click(schalter.getByRole("button", { name: "Schalter 2: unten" }));
    await userEvent.click(schalter.getByRole("button", { name: "Schalter übernehmen" }));
    expect(ziehe).toHaveBeenLastCalledWith({
      art: "schalten",
      modul: 2,
      stellung: [true, true, false, true, false],
    });
    expect(
      screen.getByRole("heading", { name: "Wortschloss - entschärft ✓" }),
    ).toBeInTheDocument();
  });

  it("meldet den Ablauf der Zeit selbst", async () => {
    vi.useFakeTimers();
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const frist = new Date(Date.now() + 1000).toISOString();
    render(
      <BombeSpieler sicht={bombe({ frist })} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    for (let i = 0; i < 4; i++) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(500);
      });
    }
    expect(ziehe).toHaveBeenCalledWith({ art: "zeit" });
  });
});

describe("Entschärfen mit dem Handbuch", () => {
  it("zeigt die Regeln, aber nicht das Gerät", () => {
    render(
      <BombeSpieler
        sicht={bombe({
          rolle: "handbuch",
          seriennummer: null,
          module: GERAET.map((m) => ({
            ...m,
            draehte: null,
            geschnitten: null,
            wort: null,
            lampe: null,
            stellung: null,
          })),
          handbuch: {
            draehte: [[3, ["Sonst den ersten."]]],
            woerter: [["SEITE", 4]],
            schalter: [
              { lampe: "grün", gerade: [true, true, false, false, true], ungerade: [] },
            ],
          },
        })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.getByText("Du hast das Handbuch. Aaron beschreibt dir das Gerät."),
    ).toBeVisible();
    expect(screen.getByText("Sonst den ersten.")).toBeInTheDocument();
    expect(screen.getByText("gerade ▲ ▲ ▼ ▼ ▲")).toBeInTheDocument();
    expect(screen.getByText("Wortschloss: entschärft ✓")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /schneiden/ })).not.toBeInTheDocument();
  });
});

describe("Entschärfen auf der Tafel", () => {
  it("zeigt Uhr, Rollen und am Ende die Lösung", () => {
    render(
      <BombeTafel
        sicht={bombe({
          rolle: null,
          seriennummer: null,
          ende: "explodiert",
          loesung: ["Drähte: den 2. schneiden"],
        })}
        namen={NAMEN}
      />,
    );
    expect(
      screen.getByText("Aaron hat das Gerät, Lisa das Handbuch."),
    ).toBeInTheDocument();
    expect(screen.getByText("Drähte: den 2. schneiden")).toBeInTheDocument();
  });
});
