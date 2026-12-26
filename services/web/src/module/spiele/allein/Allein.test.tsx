import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { MinenSicht, PatienceSicht } from "../api";
import { MinenSpieler, MinenTafel } from "./MinenSpieler";
import { PatienceSpieler } from "./PatienceSpieler";

const NAMEN = ["Aaron", "Lisa"];

function minen(rest: Partial<MinenSicht> = {}): MinenSicht {
  return {
    spiel: "minenfeld",
    seite: 9,
    minen: 10,
    spieler: 1,
    felder: Array(81).fill("") as string[],
    fahnen: 0,
    offen: 0,
    ...rest,
  };
}

function patience(rest: Partial<PatienceSicht> = {}): PatienceSicht {
  return {
    spiel: "patience",
    spieler: 1,
    stapel: 24,
    abfall: ["herz-5"],
    reihen: [
      ["pik-6"],
      [null, "herz-9"],
      [null, null, "kreuz-K"],
      [null, null, null, "kreuz-5"],
      [null, null, null, null, "herz-10"],
      [null, null, null, null, null, "kreuz-10"],
      [],
    ],
    ziele: { herz: [], karo: ["karo-A"], pik: [], kreuz: [] },
    zuege: 3,
    abgelegt: 1,
    ...rest,
  };
}

const feld = (z: number, s: number) =>
  screen.getByRole("button", { name: new RegExp(`^Zeile ${z}, Spalte ${s}\\b`) });

describe("Minenfeld", () => {
  it("der erste Tipp: sagt, dass er sicher ist, und deckt auf", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MinenSpieler sicht={minen()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText(/das erste Feld ist immer sicher/)).toBeInTheDocument();
    await userEvent.click(feld(5, 5));
    expect(ziehe).toHaveBeenCalledWith({ art: "aufdecken", feld: 40 });
  });

  it("setzt im Fahnen-Modus eine Fahne", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MinenSpieler sicht={minen()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("radio", { name: "Fahne" }));
    await userEvent.click(feld(1, 2));
    expect(ziehe).toHaveBeenCalledWith({ art: "fahne", feld: 1 });
  });

  it("unter einer Fahne deckt ein Tipp nicht aus Versehen auf", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const felder = Array(81).fill("") as string[];
    felder[0] = "F";
    felder[1] = "3";
    render(
      <MinenSpieler
        sicht={minen({ felder, fahnen: 1, offen: 1 })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(feld(1, 1)).toHaveAccessibleName(/Fahne/);
    await userEvent.click(feld(1, 1));
    expect(ziehe).not.toHaveBeenCalled();
    expect(feld(1, 2)).toBeDisabled();
    expect(feld(1, 2)).toHaveAccessibleName(/3 Minen daneben/);
    await userEvent.click(screen.getByRole("radio", { name: "Fahne" }));
    await userEvent.click(feld(1, 1));
    expect(ziehe).toHaveBeenCalledWith({ art: "fahne", feld: 0 });
  });

  it("Rechtsklick setzt eine Fahne - ohne oben umzuschalten", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <MinenSpieler sicht={minen({ offen: 3 })} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    await userEvent.pointer({ keys: "[MouseRight]", target: feld(1, 2) });
    expect(ziehe).toHaveBeenCalledWith({ art: "fahne", feld: 1 });
    expect(ziehe).toHaveBeenCalledTimes(1);
    // Der Modus bleibt beim Aufdecken.
    expect(screen.getByRole("radio", { name: "Aufdecken" })).toBeChecked();
  });

  it("Rechtsklick auf eine Fahne nimmt sie weg, das Browsermenü bleibt zu", () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const felder = Array(81).fill("") as string[];
    felder[0] = "F";
    render(
      <MinenSpieler
        sicht={minen({ felder, fahnen: 1, offen: 3 })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    // false heißt: preventDefault - kein Kontextmenü über dem Spielfeld.
    expect(fireEvent.contextMenu(feld(1, 1))).toBe(false);
    expect(ziehe).toHaveBeenCalledWith({ art: "fahne", feld: 0 });
  });

  it("ein offenes Feld nimmt keinen Rechtsklick", () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const felder = Array(81).fill("") as string[];
    felder[1] = "3";
    render(
      <MinenSpieler
        sicht={minen({ felder, offen: 1 })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    fireEvent.contextMenu(feld(1, 2));
    expect(ziehe).not.toHaveBeenCalled();
  });

  it("der Hinweis über dem Feld bleibt stehen - nach dem ersten Tipp erklärt er den Rechtsklick", () => {
    const { rerender } = render(
      <MinenSpieler sicht={minen()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.getByText(/das erste Feld ist immer sicher/)).toBeInTheDocument();
    rerender(
      <MinenSpieler
        sicht={minen({ offen: 12 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.queryByText(/das erste Feld ist immer sicher/)).toBeNull();
    expect(screen.getByText(/Rechtsklick setzt eine Fahne/)).toBeInTheDocument();
  });

  it("nach einer Mine ist alles gesperrt", () => {
    const felder = Array(81).fill("") as string[];
    felder[10] = "X";
    felder[11] = "*";
    render(
      <MinenSpieler
        sicht={minen({ felder, offen: 5 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(feld(2, 2)).toHaveAccessibleName(/getroffen/);
    expect(feld(1, 1)).toBeDisabled();
    expect(screen.queryByRole("radio", { name: "Fahne" })).toBeNull();
  });

  it("die Tafel zeigt das Feld nur zum Ansehen", () => {
    render(<MinenTafel sicht={minen()} />);
    expect(screen.queryByRole("button", { name: /Zeile 1, Spalte 1/ })).toBeNull();
  });
});

describe("Patience", () => {
  it("die Zeile für die Wahl steht immer da - beim Antippen springt nichts", async () => {
    render(<PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    const zeile = screen.getByRole("group", { name: "Gewählte Karte" });
    expect(zeile).toHaveTextContent("Karte antippen");
    expect(within(zeile).getByRole("button", { name: "Aufs Ziel" })).toBeDisabled();
    expect(within(zeile).getByRole("button", { name: "Abbrechen" })).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "Herz-5" }));
    expect(screen.getByRole("group", { name: "Gewählte Karte" })).toBe(zeile);
    expect(zeile).toHaveTextContent("Herz-5 - wohin?");
    expect(within(zeile).getByRole("button", { name: "Aufs Ziel" })).toBeEnabled();
  });

  it("zieht vom Stapel und dreht den leeren Abfall um", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Stapel: 24 Karten/ }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ziehen" });
    rerender(
      <PatienceSpieler
        sicht={patience({ stapel: 0 })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByRole("button", { name: /Abfall umdrehen/ })).toBeEnabled();
    rerender(
      <PatienceSpieler
        sicht={patience({ stapel: 0, abfall: [] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByRole("button", { name: /Abfall umdrehen/ })).toBeDisabled();
  });

  it("wählt eine Karte und legt sie an eine Reihe", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Herz-5" }));
    expect(screen.getByText(/Herz-5 - wohin\?/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Pik-6" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "bewegen",
      von: "abfall",
      karte: "herz-5",
      nach: "reihe-0",
    });
  });

  it("schickt eine Karte aufs Ziel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Kreuz-5" }));
    await userEvent.click(screen.getByRole("button", { name: "Aufs Ziel" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "bewegen",
      von: "reihe-3",
      karte: "kreuz-5",
      nach: "ziel",
    });
  });

  it("eine leere Reihe nimmt eine Karte - der Server prüft, ob es ein König ist", async () => {
    const ziehe = vi
      .fn()
      .mockRejectedValue(new Error("In eine leere Reihe kommt nur ein König."));
    render(<PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const leer = screen.getByRole("button", { name: /Reihe 7: leer/ });
    expect(leer).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Herz-5" }));
    await userEvent.click(leer);
    expect(await screen.findByRole("alert")).toHaveTextContent("nur ein König");
    // Die Wahl bleibt, damit man es woanders versuchen kann.
    expect(screen.getByText(/Herz-5 - wohin\?/)).toBeInTheDocument();
  });

  it("verdeckte Karten sind nicht antippbar, Abbrechen hebt die Wahl auf", async () => {
    render(<PatienceSpieler sicht={patience()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    const reihe = within(screen.getByRole("list", { name: "Reihe 3" }));
    expect(reihe.getAllByRole("img", { name: "verdeckte Karte" })).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: "Herz-10" }));
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));
    expect(screen.queryByText(/wohin\?/)).toBeNull();
    expect(screen.getByRole("group", { name: "Gewählte Karte" })).toHaveTextContent(
      "Karte antippen",
    );
  });

  it("eine andere Karte derselben Reihe wechselt nur die Wahl", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const reihen = patience().reihen;
    reihen[1] = [null, "herz-9", "pik-8"];
    render(
      <PatienceSpieler
        sicht={patience({ reihen })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Pik-8" }));
    await userEvent.click(screen.getByRole("button", { name: "Herz-9" }));
    expect(ziehe).not.toHaveBeenCalled();
    expect(screen.getByText(/Herz-9 - wohin\?/)).toBeInTheDocument();
  });
});

describe("Patience zu zweit", () => {
  it("wer dran ist, legt - der andere schaut mit", () => {
    render(
      <PatienceSpieler
        sicht={patience({ dran: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Stapel/ })).toBeDisabled();
  });

  it("wer dran ist, bekommt den Hinweis aufs Abgeben", () => {
    render(
      <PatienceSpieler
        sicht={patience({ dran: 1 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText(/wer vom Stapel zieht, gibt ab/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Stapel/ })).toBeEnabled();
  });
});
