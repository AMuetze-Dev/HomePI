import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { BuntSicht } from "../api";
import { BuntSpieler } from "./BuntSpieler";
import { BuntTafel } from "./BuntTafel";

const NAMEN = ["Aaron", "Lisa"];

function bunt(rest: Partial<BuntSicht> = {}): BuntSicht {
  return {
    spiel: "kunterbunt",
    hand: ["rot-3-1", "rot-plus2-1", "blau-7-2", "bunt-wunsch-1"],
    spielbar: ["rot-3-1", "rot-plus2-1", "bunt-wunsch-1"],
    karten: [4, 6],
    oben: "rot-9-1",
    farbe: "rot",
    strafe: 0,
    stapel: 70,
    dran: 1,
    hat_gezogen: false,
    gezogen: null,
    gerufen: [false, false],
    erwischbar: false,
    letztes: null,
    ...rest,
  };
}

function zeige(sicht: BuntSicht, ziehe = vi.fn().mockResolvedValue(undefined)) {
  render(<BuntSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

const hand = () => within(screen.getByRole("group", { name: "Deine Hand" }));

describe("Kunterbunt am Handy", () => {
  it("legt eine passende Karte, unpassende sind gesperrt", async () => {
    const ziehe = zeige(bunt());
    expect(hand().getByRole("button", { name: "Blau 7" })).toBeDisabled();
    await userEvent.click(hand().getByRole("button", { name: "Rot 3" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "rot-3-1" });
    expect(screen.getByRole("img", { name: "Lisa: 6 Karten" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Rot 9" })).toBeInTheDocument();
  });

  it("fragt bei der bunten Karte nach der Farbe - und lässt sich abbrechen", async () => {
    const ziehe = zeige(bunt());
    await userEvent.click(hand().getByRole("button", { name: "Farbwunsch" }));
    expect(ziehe).not.toHaveBeenCalled();
    // Während der Wahl ist die Hand gesperrt - kein zweiter Zug dazwischen.
    expect(hand().getByRole("button", { name: "Rot 3" })).toBeDisabled();
    const wahl = within(screen.getByRole("group", { name: /Farbe wünschst/ }));
    await userEvent.click(wahl.getByRole("button", { name: "Doch nicht" }));
    expect(screen.queryByRole("group", { name: /Farbe wünschst/ })).toBeNull();
    await userEvent.click(hand().getByRole("button", { name: "Farbwunsch" }));
    await userEvent.click(
      within(screen.getByRole("group", { name: /Farbe wünschst/ })).getByRole("button", {
        name: "◆ Blau",
      }),
    );
    expect(ziehe).toHaveBeenCalledWith({
      art: "legen",
      karte: "bunt-wunsch-1",
      wunsch: "blau",
    });
  });

  it("die Farbwahl bleibt stehen, wenn der Server ablehnt", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Du bist nicht dran."));
    zeige(bunt(), ziehe);
    await userEvent.click(hand().getByRole("button", { name: "Farbwunsch" }));
    await userEvent.click(screen.getByRole("button", { name: "▲ Gelb" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Du bist nicht dran.");
    expect(screen.getByRole("group", { name: /Farbe wünschst/ })).toBeInTheDocument();
  });

  it("zieht eine offene Strafe statt einer Karte", async () => {
    const ziehe = zeige(bunt({ strafe: 4, spielbar: ["rot-plus2-1"] }));
    expect(screen.getByText("4 ziehen")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "4 Karten ziehen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen" });
  });

  it("nach dem Ziehen: die gezogene Karte nennen und weitergeben", async () => {
    const ziehe = zeige(
      bunt({ hat_gezogen: true, gezogen: "gruen-5-1", spielbar: [], dran: 1 }),
    );
    expect(screen.getByText(/Gezogen: Grün 5/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Karte ziehen" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Weitergeben" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "weiter" });
  });

  it("ruft mit der vorletzten Karte „Letzte!“ gleich mit", async () => {
    const ziehe = zeige(bunt({ hand: ["rot-3-1", "blau-7-2"], spielbar: ["rot-3-1"] }));
    const ruf = screen.getByRole("button", { name: /mitrufen/ });
    expect(ruf).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(ruf);
    expect(screen.getByRole("button", { name: /wird gerufen/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await userEvent.click(hand().getByRole("button", { name: "Rot 3" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "rot-3-1", ruf: true });
  });

  it("vergessen? Mit der letzten Karte lässt sich nachrufen - auch außer der Reihe", async () => {
    const ziehe = zeige(bunt({ hand: ["blau-7-2"], spielbar: [], dran: 2 }));
    await userEvent.click(screen.getByRole("button", { name: /„Letzte!“ rufen/ }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ruf" });
  });

  it("wer gerufen hat, bekommt den Knopf nicht noch einmal", () => {
    zeige(bunt({ hand: ["blau-7-2"], gerufen: [true, false], dran: 2 }));
    expect(screen.queryByRole("button", { name: /„Letzte!“ rufen/ })).toBeNull();
  });

  it("erwischt den anderen, wenn er nicht gerufen hat", async () => {
    const ziehe = zeige(bunt({ erwischbar: true, karten: [4, 1], dran: 2 }));
    await userEvent.click(screen.getByRole("button", { name: /Erwischt!/ }));
    expect(ziehe).toHaveBeenCalledWith({ art: "erwischt" });
  });

  it("nicht dran: keine Knöpfe zum Ziehen, die ganze Hand gesperrt", () => {
    zeige(bunt({ dran: 2, spielbar: [] }));
    expect(screen.queryByRole("button", { name: "Karte ziehen" })).toBeNull();
    for (const k of hand().getAllByRole("button")) expect(k).toBeDisabled();
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
  });

  it("zeigt die gewünschte Farbe mit Zeichen, nicht nur als Farbe", () => {
    zeige(bunt({ oben: "bunt-plus4-1", farbe: "gruen" }));
    expect(screen.getByText(/Gewünscht: ■ Grün/)).toBeInTheDocument();
  });
});

describe("Kunterbunt auf der Tafel", () => {
  it("zeigt beide Hände verdeckt, wer gerufen hat und den letzten Zug", () => {
    render(
      <BuntTafel
        sicht={bunt({
          hand: null,
          spielbar: [],
          karten: [1, 5],
          gerufen: [true, false],
          letztes: [1, "legt Rot 3"],
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByRole("img", { name: "Aaron: 1 Karte" })).toBeInTheDocument();
    expect(screen.getByText("„Letzte!“")).toBeInTheDocument();
    expect(screen.getByText("Aaron legt Rot 3.")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).toBeNull();
  });
});

describe("nach dem Ende der Partie", () => {
  it("ist nichts mehr antippbar - auch nach einem Aufgeben", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    zeige(bunt({ dran: null }), ziehe);
    expect(screen.queryByText("Du bist dran")).toBeNull();
    for (const knopf of screen.queryAllByRole("button")) {
      if (/Spielanleitung/.test(knopf.getAttribute("aria-label") ?? "")) continue;
      if (!(knopf as HTMLButtonElement).disabled) await userEvent.click(knopf);
    }
    expect(ziehe).not.toHaveBeenCalled();
  });
});

describe("Kunterbunt im Team", () => {
  const VIER = ["Aaron", "Lisa", "Tom", "Mia"];

  it("zeigt alle drei anderen Hände in der Reihenfolge nach mir - den Partner markiert", () => {
    render(
      <BuntSpieler
        sicht={bunt({ karten: [4, 6, 5, 3], gerufen: [false, false, false, false] })}
        sitz={2}
        namen={VIER}
        ziehe={vi.fn()}
      />,
    );
    const namen = screen
      .getAllByRole("img", { name: /Karten$/ })
      .map((e) => e.getAttribute("aria-label"))
      .filter((n) => !n?.startsWith("Stapel"));
    expect(namen).toEqual([
      "Tom: 5 Karten",
      "Mia (dein Team): 3 Karten",
      "Aaron: 4 Karten",
    ]);
  });

  it("erwischt nur jemanden aus dem anderen Team", () => {
    render(
      <BuntSpieler
        sicht={bunt({
          karten: [4, 1, 5, 1],
          gerufen: [false, false, false, false],
          erwischbar: true,
        })}
        sitz={1}
        namen={VIER}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.getByRole("button", { name: "Erwischt! Lisa hat nicht gerufen" }),
    ).toBeInTheDocument();
  });

  it("die Tafel zeigt vier Hände", () => {
    render(
      <BuntTafel
        sicht={bunt({
          hand: null,
          karten: [4, 6, 5, 3],
          gerufen: [false, true, false, false],
        })}
        namen={VIER}
      />,
    );
    expect(screen.getByRole("img", { name: "Mia: 3 Karten" })).toBeInTheDocument();
  });
});
