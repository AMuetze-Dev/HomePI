import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { DameSicht } from "../api";
import { DameSpieler } from "./DameSpieler";
import { DameTafel } from "./DameTafel";

const NAMEN = ["Aaron", "Lisa"];

/** Feld aus dem Namen: a1 ist unten links aus Sicht von Platz 1. */
function f(name: string): number {
  return (8 - Number(name[1])) * 8 + (name.charCodeAt(0) - 97);
}

function dame(rest: Partial<DameSicht> = {}): DameSicht {
  return {
    spiel: "dame",
    steine: [
      { feld: f("c3"), sitz: 1, dame: false },
      { feld: f("a1"), sitz: 1, dame: true },
      { feld: f("d4"), sitz: 2, dame: false },
      { feld: f("f6"), sitz: 2, dame: false },
    ],
    dran: 1,
    zuege: [[f("c3"), f("e5"), f("g7")]],
    schlagzwang: true,
    letzter: null,
    geschlagen: [],
    anzahl: [2, 2],
    ...rest,
  };
}

describe("Dame am Handy", () => {
  it("springt eine Kette Feld für Feld und schickt sie erst am Ende", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<DameSpieler sicht={dame()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const brett = screen.getByRole("group", { name: "Damebrett" });
    expect(screen.getByText("Du musst schlagen.")).toBeInTheDocument();
    expect(within(brett).getByRole("button", { name: "a1: deine Dame" })).toBeDisabled();
    await userEvent.click(within(brett).getByRole("button", { name: "c3: dein Stein" }));
    await userEvent.click(within(brett).getByRole("button", { name: "e5" }));
    expect(ziehe).not.toHaveBeenCalled();
    await userEvent.click(within(brett).getByRole("button", { name: "g7" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "zug",
      weg: [f("c3"), f("e5"), f("g7")],
    });
  });

  it("dreht das Brett für den zweiten Platz", () => {
    render(
      <DameSpieler
        sicht={dame({ dran: 1, zuege: [] })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    const felder = within(screen.getByRole("group", { name: "Damebrett" })).getAllByRole(
      "button",
    );
    expect(felder[0]).toHaveAccessibleName("h1");
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
  });
});

describe("Dame auf der Tafel", () => {
  it("zeigt Steine mit Namen und den Stand", () => {
    render(<DameTafel sicht={dame()} namen={NAMEN} />);
    expect(screen.getByRole("img", { name: "d4: Stein von Lisa" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "a1: Dame von Aaron" })).toBeInTheDocument();
    expect(screen.getByText("Aaron: 2 Steine")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
