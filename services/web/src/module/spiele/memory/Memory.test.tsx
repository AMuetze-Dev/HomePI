import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { MemorySicht } from "../api";
import { MemorySpieler, MemoryTafel } from "./MemorySpieler";

const NAMEN = ["Aaron", "Lisa"];

function memory(rest: Partial<MemorySicht> = {}): MemorySicht {
  return {
    spiel: "memory",
    spalten: 4,
    karten: Array<number | null>(16).fill(null),
    besitzer: Array<number>(16).fill(0),
    offen: [],
    dran: 1,
    paare: [0, 0],
    zuege: 0,
    allein: false,
    ...rest,
  };
}

function karten() {
  return within(screen.getByRole("group", { name: "Memory-Karten" }));
}

describe("Memory am Handy", () => {
  it("deckt mit einem Tipp eine Karte auf", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MemorySpieler sicht={memory()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    await userEvent.click(karten().getByRole("button", { name: "Karte 3: verdeckt" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "aufdecken", feld: 2 });
  });

  it("zeigt aufgedeckte und gefundene Bilder - mit Namen für den Vorleser", () => {
    const k = memory().karten.slice();
    k[0] = 0;
    k[1] = 0;
    k[5] = 16;
    const besitzer = memory().besitzer.slice();
    besitzer[0] = besitzer[1] = 2;
    render(
      <MemorySpieler
        sicht={memory({ karten: k, besitzer, offen: [5], paare: [0, 1] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      karten().getByRole("button", { name: "Karte 6: Apfel, aufgedeckt" }),
    ).toBeDisabled();
    expect(
      karten().getByRole("button", { name: "Karte 1: Hund, gefunden von Lisa" }),
    ).toBeDisabled();
    expect(karten().getByRole("button", { name: "Karte 3: verdeckt" })).toBeEnabled();
  });

  it("nach zwei falschen bleiben beide offen, der andere dreht mit seinem Tipp um", () => {
    const k = memory().karten.slice();
    k[0] = 3;
    k[1] = 7;
    render(
      <MemorySpieler
        sicht={memory({ karten: k, offen: [0, 1], dran: 2 })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Passt nicht - merk sie dir.")).toBeInTheDocument();
    expect(
      karten().getByRole("button", { name: "Karte 1: Bär, aufgedeckt" }),
    ).toBeEnabled();
  });

  it("wartet, solange der andere dran ist", () => {
    render(
      <MemorySpieler
        sicht={memory({ dran: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    expect(karten().getByRole("button", { name: "Karte 1: verdeckt" })).toBeDisabled();
  });

  it("zeigt je Spieler die gefundenen Paare als Bilder", () => {
    const k = memory().karten.slice();
    k[0] = k[1] = 1;
    const besitzer = memory().besitzer.slice();
    besitzer[0] = besitzer[1] = 1;
    render(
      <MemorySpieler
        sicht={memory({ karten: k, besitzer, paare: [1, 0] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("list", { name: "Aaron: 1 Paar" })).toHaveTextContent("🐱");
    expect(screen.getByRole("list", { name: "Lisa: 0 Paare" })).toBeInTheDocument();
  });

  it("allein zählt es die Züge statt Paare je Spieler", () => {
    render(
      <MemorySpieler
        sicht={memory({ allein: true, zuege: 7, dran: 3 })}
        sitz={3}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("7 Züge")).toBeInTheDocument();
    expect(screen.queryByText("Du bist dran")).not.toBeInTheDocument();
    expect(karten().getByRole("button", { name: "Karte 1: verdeckt" })).toBeEnabled();
  });
});

describe("Memory auf der Tafel", () => {
  it("zeigt die Karten zum Ansehen", () => {
    render(<MemoryTafel sicht={memory()} namen={NAMEN} />);
    expect(karten().getAllByRole("img")).toHaveLength(16);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
  });
});
