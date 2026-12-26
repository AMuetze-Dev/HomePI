import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { RennSicht, WortRennSicht } from "../api";
import { RennSpieler } from "./RennSpieler";
import { RennTafel } from "./RennTafel";
import { WortRennSpieler } from "./WortRennSpieler";
import { WortRennTafel } from "./WortRennTafel";

const NAMEN = ["Aaron", "Lisa"];

function renn(rest: Partial<RennSicht> = {}): RennSicht {
  const vorgabe = Array(81).fill(0) as number[];
  vorgabe[0] = 5;
  return {
    spiel: "sudokurennen",
    vorgabe,
    eintraege: Array(81).fill(0) as number[],
    fortschritt: [3, 10],
    offen: 80,
    konflikte: [],
    loesung: null,
    ...rest,
  };
}

function wort(rest: Partial<WortRennSicht> = {}): WortRennSicht {
  return {
    spiel: "wortrennen",
    laenge: 5,
    hoechstens: 6,
    versuche: [
      [{ wort: "BAUER", wertung: ["nicht", "richtig", "nicht", "anderswo", "nicht"] }],
      [],
    ],
    anzahl: [1, 3],
    erraten: [],
    fertig: [false, false],
    wort: null,
    tageswort: false,
    ...rest,
  };
}

describe("Sudoku-Rennen am Handy", () => {
  it("erst ein Feld, dann die Zahl - vorher ist das Zahlenfeld gesperrt", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<RennSpieler sicht={renn()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const zahlen = within(screen.getByRole("group", { name: "Zahlen" }));
    expect(zahlen.getByRole("button", { name: "7" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: /Zeile 1, Spalte 2/ }));
    await userEvent.click(zahlen.getByRole("button", { name: "7" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "eintragen", feld: 1, zahl: 7 });
    await userEvent.click(zahlen.getByRole("button", { name: "Löschen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "eintragen", feld: 1, zahl: 0 });
  });

  it("zeigt den Stand beider - vom anderen nur die Zahl", () => {
    render(<RennSpieler sicht={renn()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(screen.getByLabelText("Du: 3 von 80 Feldern")).toBeInTheDocument();
    expect(screen.getByLabelText("Lisa: 10 von 80 Feldern")).toBeInTheDocument();
  });

  it("alles voll, aber falsch: sagt es, statt still zu warten", async () => {
    render(
      <RennSpieler
        sicht={renn({ fortschritt: [80, 10], konflikte: [3, 4] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Zeile 1, Spalte 2/ }));
    expect(screen.getByText(/rote Zahlen sind doppelt/)).toBeInTheDocument();
  });

  it("vorbei: keine Zahlen mehr, die Lösung steht da", () => {
    const loesung = Array(81).fill(1) as number[];
    render(
      <RennSpieler sicht={renn({ loesung })} sitz={1} namen={NAMEN} ziehe={vi.fn()} />,
    );
    expect(screen.queryByRole("group", { name: "Zahlen" })).toBeNull();
    expect(screen.getByText("Die Lösung steht im Gitter.")).toBeInTheDocument();
  });

  it("die Tafel zeigt den Stand, aber keine Felder zum Antippen", () => {
    render(<RennTafel sicht={renn()} namen={NAMEN} />);
    expect(screen.getByLabelText("Aaron: 3 von 80 Feldern")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Zeile 1/ })).toBeNull();
  });
});

describe("Wortrennen am Handy", () => {
  it("rät ein Wort und zeigt vom anderen nur die Zahl der Versuche", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<WortRennSpieler sicht={wort()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(
      screen.getByRole("img", { name: "Lisa: 3 von 6 Versuchen" }),
    ).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(/Dein Versuch/), "hallo");
    await userEvent.click(screen.getByRole("button", { name: "Raten" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "raten", wort: "HALLO" });
  });

  it("ein zu kurzes Wort lässt sich nicht abschicken", async () => {
    render(<WortRennSpieler sicht={wort()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    await userEvent.type(screen.getByLabelText(/Dein Versuch/), "hal");
    expect(screen.getByRole("button", { name: "Raten" })).toBeDisabled();
  });

  it("eine Ablehnung steht wörtlich da und die Eingabe bleibt", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Du hast keine Versuche mehr."));
    render(<WortRennSpieler sicht={wort()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.type(screen.getByLabelText(/Dein Versuch/), "Hallo");
    await userEvent.click(screen.getByRole("button", { name: "Raten" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("keine Versuche mehr");
    expect(screen.getByLabelText(/Dein Versuch/)).toHaveValue("Hallo");
  });

  it("erraten: keine Eingabe mehr, Warten auf den anderen", () => {
    render(
      <WortRennSpieler
        sicht={wort({ erraten: [1], fertig: [true, false], anzahl: [1, 3] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button", { name: "Raten" })).toBeNull();
    expect(screen.getByText(/Geschafft in 1 Versuch - warte/)).toBeInTheDocument();
  });

  it("das Tageswort sagt, dass es heute für alle gilt", () => {
    render(
      <WortRennSpieler
        sicht={wort({ tageswort: true })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText(/heute für alle dasselbe/)).toBeInTheDocument();
  });

  it("die Tafel verrät während des Rennens keine Buchstaben", () => {
    render(<WortRennTafel sicht={wort({ versuche: [[], []] })} namen={NAMEN} />);
    expect(screen.queryByRole("list", { name: /Versuche von/ })).toBeNull();
    expect(
      screen.getByRole("img", { name: "Aaron: 1 von 6 Versuchen" }),
    ).toBeInTheDocument();
  });

  it("am Ende zeigt die Tafel das Wort und beide Raster", () => {
    render(
      <WortRennTafel
        sicht={wort({ wort: "BAUER", erraten: [2], fertig: [true, true] })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Das Wort war BAUER.")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Versuche von Lisa" })).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Lisa: erraten im 3. Versuch" }),
    ).toBeInTheDocument();
  });
});
