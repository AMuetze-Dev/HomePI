import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { RateSicht } from "../api";
import { blattpunkt } from "./party";
import { RateSpieler, RateTafel } from "./Raten";

const NAMEN = ["Aaron", "Lisa", "Tom", "Mia"];

function sicht(rest: Partial<RateSicht> = {}): RateSicht {
  return {
    spiel: "begriffe",
    rolle: "erklaeren",
    erklaerer: 1,
    partner: 3,
    begriff: null,
    phase: "bereit",
    frist: null,
    sekunden: 60,
    punkte: [2, 1],
    runde: 2,
    runden: 8,
    diese_runde: [],
    zuletzt: [
      ["Giraffe", true],
      ["Vulkan", false],
    ],
    striche: [],
    team: 1,
    gemeinsam: false,
    ...rest,
  };
}

function laeuft(rest: Partial<RateSicht> = {}): RateSicht {
  return sicht({
    phase: "laeuft",
    frist: new Date(Date.now() + 42_000).toISOString(),
    begriff: "Leuchtturm",
    ...rest,
  });
}

describe("Begriffe", () => {
  it("wer dran ist, startet die Uhr", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<RateSpieler sicht={sicht()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(
      screen.getByText("Du bist dran: Erklär Tom so viele Begriffe wie möglich."),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Aaron & Tom 2 · Lisa & Mia 1 · Runde 3 von 8",
    );
    expect(screen.getByRole("timer", { name: "Restzeit" })).toHaveTextContent("1:00");
    const rueck = within(screen.getByRole("region", { name: "Letzte Runde" }));
    expect(rueck.getByText(/Giraffe/)).toHaveTextContent("erraten");
    await userEvent.click(screen.getByRole("button", { name: "Uhr starten" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "start" });
  });

  it("der Erklärer sieht das Wort und wertet", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<RateSpieler sicht={laeuft()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Leuchtturm")).toBeInTheDocument();
    expect(screen.getByRole("timer")).toHaveTextContent(/0:4[12]/);
    await userEvent.click(screen.getByRole("button", { name: "✓ Richtig" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "richtig" });
    await userEvent.click(screen.getByRole("button", { name: "Passen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "passe" });
  });

  it("wer rät, sieht das Wort nicht und hat keine Knöpfe", () => {
    render(
      <RateSpieler
        sicht={laeuft({ rolle: "raten", begriff: null })}
        sitz={3}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Rate, was Aaron erklärt!")).toBeInTheDocument();
    expect(screen.queryByText("Leuchtturm")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("ist die Zeit um, meldet das Handy es dem Server", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <RateSpieler
        sicht={laeuft({
          rolle: "zuschauen",
          frist: new Date(Date.now() - 1000).toISOString(),
        })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await vi.waitFor(() => expect(ziehe).toHaveBeenCalledWith({ art: "zeit" }));
  });

  it("die Tafel zeigt nie das Wort", () => {
    render(<RateTafel sicht={laeuft({ rolle: null, begriff: null })} namen={NAMEN} />);
    expect(screen.getByText("Aaron erklärt, Tom rät - 0 erraten")).toBeInTheDocument();
    expect(screen.queryByText("Leuchtturm")).toBeNull();
  });

  it("zu zweit zählt alles gemeinsam", () => {
    render(
      <RateSpieler
        sicht={sicht({
          gemeinsam: true,
          partner: 2,
          punkte: [5, 0],
          runden: 6,
          team: null,
        })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("5 erraten · Runde 3 von 6");
  });
});

describe("Zeichnen", () => {
  it("ein Strich geht beim Absetzen an den Server", () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <RateSpieler
        sicht={laeuft({ spiel: "zeichnen" })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    const blatt = screen.getByRole("img", { name: "Malfläche - mit dem Finger malen" });
    fireEvent.pointerDown(blatt);
    fireEvent.pointerUp(blatt);
    expect(ziehe).toHaveBeenCalledWith({
      art: "strich",
      punkte: [
        [0, 0],
        [0, 0],
      ],
    });
  });

  it("wer rät, sieht das Bild, kann aber nicht malen", () => {
    render(
      <RateSpieler
        sicht={laeuft({
          spiel: "zeichnen",
          rolle: "raten",
          begriff: null,
          striche: [
            [
              [0, 0],
              [10, 10],
            ],
          ],
        })}
        sitz={3}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("img", { name: "Zeichnung: 1 Striche" })).toBeInTheDocument();
    expect(screen.getByText("Was malt Aaron? Ruf es laut!")).toBeInTheDocument();
  });

  it("rechnet den Finger in Blattpunkte um", () => {
    const rahmen = { left: 10, top: 20, width: 200, height: 200 };
    expect(blattpunkt(110, 70, rahmen)).toEqual([500, 250]);
    expect(blattpunkt(-50, 999, rahmen)).toEqual([0, 1000]);
    expect(blattpunkt(Number.NaN, 0, { left: 0, top: 0, width: 0, height: 0 })).toEqual([
      0, 0,
    ]);
  });
});
