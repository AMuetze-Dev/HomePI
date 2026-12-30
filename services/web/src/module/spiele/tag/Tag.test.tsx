import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { MemorySicht, SpielInfo, TagesSicht } from "../api";
import { SpielerAnsicht, TafelAnsicht } from "../katalog";
import { Spielesammlung } from "../Spielesammlung";
import { SPIELE } from "../testdaten";

const NAMEN = ["Aaron", "Lisa"];

function memory(): MemorySicht {
  return {
    spiel: "memory",
    spalten: 4,
    karten: Array.from({ length: 24 }, () => null),
    besitzer: Array.from({ length: 24 }, () => 0),
    offen: [],
    dran: 1,
    paare: [0, 0],
    zuege: 0,
    allein: true,
  };
}

function tag(rest: Partial<TagesSicht> = {}): TagesSicht {
  return {
    spiel: "tagesduell",
    kennung: "memorytag",
    innen: null,
    start: null,
    gestartet: [false, false],
    fertig: [false, false],
    geschafft: [null, null],
    dauer: [null, null],
    zuege: [null, null],
    ...rest,
  };
}

describe("Spiel des Tages", () => {
  it("vor dem Los: was der andere vorgelegt hat, und der Knopf", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SpielerAnsicht
        sicht={tag({
          gestartet: [true, false],
          fertig: [true, false],
          geschafft: [true, null],
          dauer: [100, null],
          zuege: [14, null],
        })}
        sitz={2}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Aaron hat 14 Züge · 1:40 vorgelegt.")).toBeInTheDocument();
    expect(screen.getByText(/Weniger Züge gewinnen/)).toBeInTheDocument();
    const heute = within(screen.getByRole("list", { name: "Heute" }));
    expect(heute.getByText("✓ 14 Züge · 1:40")).toBeInTheDocument();
    expect(heute.getByText("noch nicht gespielt")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Memory-Karten" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Los" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "los" });
  });

  it("nach dem Los: das eigene Rätsel und die laufende Uhr", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SpielerAnsicht
        sicht={tag({
          innen: memory(),
          start: new Date(Date.now() - 65_000).toISOString(),
          gestartet: [true, true],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByRole("timer")).toHaveTextContent(/1:0[56]/);
    expect(screen.getByText("spielt gerade")).toBeInTheDocument();
    const karten = within(screen.getByRole("group", { name: "Memory-Karten" }));
    await userEvent.click(karten.getByRole("button", { name: "Karte 1: verdeckt" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "aufdecken", feld: 0 });
  });

  it("erst die Züge, dann die Zeit - und wer es nicht schafft", () => {
    render(
      <TafelAnsicht
        sicht={tag({
          kennung: "codetag",
          gestartet: [true, true],
          fertig: [true, true],
          geschafft: [false, true],
          zuege: [10, 4],
          dauer: [300, 90],
        })}
        namen={NAMEN}
      />,
    );
    const heute = within(screen.getByRole("list", { name: "Heute" }));
    expect(heute.getByText("nicht geschafft")).toBeInTheDocument();
    expect(heute.getByText("✓ 4 Züge · 1:30")).toBeInTheDocument();
  });

  it("steht in der Übersicht zuerst, als eigener Abschnitt", () => {
    const heute: SpielInfo = {
      kennung: "memorytag",
      titel: "Memory des Tages",
      beschreibung: "Zwölf Paare, dieselben für beide.",
      ziel: "Schneller sein.",
      ablauf: ["Los tippen.", "Paare finden."],
      gemeinsam: false,
      modus: "duell",
      familie: "raten",
      tagesgebunden: true,
    };
    render(
      <Spielesammlung spiele={[...SPIELE, heute]} onWahl={vi.fn()} vorschlag="duell" />,
    );
    const [erster] = screen.getAllByRole("heading", { level: 3 });
    expect(erster).toHaveTextContent("Spiele des Tages");
    const abschnitt = within(screen.getByRole("region", { name: /Spiele des Tages/ }));
    expect(abschnitt.getByText("Memory des Tages")).toBeInTheDocument();
  });
});
