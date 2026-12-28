import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type {
  BasarSicht,
  MaexSicht,
  SchockSicht,
  SeilSicht,
  TaktSicht,
  ZankSicht,
} from "../api";
import { BasarSpieler } from "./Basar";
import { TaktSpieler, TaktTafel } from "./Gleichtakt";
import { MaexSpieler, MaexTafel } from "./Maexchen";
import { SchockSpieler } from "./Schocken";
import { SeilSpieler, SeilTafel } from "./Seilschaft";
import { ZankSpieler } from "./Zankstapel";

const NAMEN = ["Aaron", "Lisa"];

function seil(rest: Partial<SeilSicht> = {}): SeilSicht {
  return {
    spiel: "seilschaft",
    etappe: 2,
    etappen: 7,
    abschnitt: "Geröllfeld",
    hoehe: 3,
    ziel: 18,
    seile: 3,
    haken: 3,
    aufgaben: [
      { text: "Summe genau 7", sicherung: true, wuerfel: [null, 4], erfuellt: null },
      {
        text: "Pasch - beide gleich",
        sicherung: false,
        wuerfel: [null, null],
        erfuellt: null,
      },
    ],
    meine: [3, null, 6, 1],
    offen: [3, 3],
    dran: 1,
    phase: "legen",
    letztes: { wer: 2, satz: "legt eine 4 an „Summe genau 7“" },
    am_zug: [1],
    ...rest,
  };
}

describe("Seilschaft", () => {
  it("Würfel wählen, dann an eine Aufgabe legen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SeilSpieler sicht={seil()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Lisa legt eine 4 an „Summe genau 7“")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Dein Würfel: 3" }));
    await userEvent.click(
      screen.getByRole("button", { name: "3 an Summe genau 7 legen" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", wuerfel: 0, aufgabe: 0 });
  });

  it("ein Haken dreht den gewählten Würfel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SeilSpieler sicht={seil()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Dein Würfel: 6" }));
    expect(screen.getByRole("button", { name: "Haken: eins mehr" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Haken: eins weniger" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "haken", wuerfel: 2, um: -1 });
  });

  it("wer nicht dran ist, legt nicht - und die Tafel zeigt keine verdeckten Würfel", () => {
    render(
      <SeilSpieler
        sicht={seil({ dran: 2, am_zug: [2] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Lisa legt - kein Wort!")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Dein Würfel: 3" })).toBeDisabled();
    render(<SeilTafel sicht={seil({ meine: null })} namen={NAMEN} />);
    expect(screen.getAllByText(/Noch in der Hand/)).toHaveLength(1);
  });
});

function takt(rest: Partial<TaktSicht> = {}): TaktSicht {
  return {
    spiel: "gleichtakt",
    stufe: 2,
    stufen: 8,
    leben: 3,
    meine: [17, 64],
    karten: [2, 2],
    ablage: [],
    bereit: [false, false],
    phase: "bereit",
    fehler: null,
    geschafft: 1,
    am_zug: [1, 2],
    ...rest,
  };
}

describe("Gleichtakt", () => {
  it("erst bereit, dann die kleinste legen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <TaktSpieler sicht={takt()} sitz={1} namen={NAMEN} ziehe={ziehe} />,
    );
    expect(screen.getByText("Stufe 1 geschafft!")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Bereit" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "bereit" });
    rerender(
      <TaktSpieler
        sicht={takt({ phase: "spielen" })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "17 legen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "legen" });
  });

  it("ein Fehler steht auf der Tafel", () => {
    const fehler = { wer: 2, karte: 50, verworfen: [20] };
    render(
      <TaktTafel
        sicht={takt({ phase: "spielen", fehler, ablage: [50] })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText(/Zu früh! Lisa legte 50/)).toBeInTheDocument();
  });
});

function maex(rest: Partial<MaexSicht> = {}): MaexSicht {
  return {
    spiel: "maexchen",
    leben: [5, 4],
    dran: 1,
    phase: "ansagen",
    ansage: null,
    ansager: null,
    mein_wurf: [5, 3],
    moeglich: [53, 54, 11, 21],
    letzte: null,
    am_zug: [1],
    ...rest,
  };
}

describe("Mäxchen", () => {
  it("unter den Becher schauen und ansagen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<MaexSpieler sicht={maex()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const becher = screen.getByRole("region", { name: "Unter deinem Becher" });
    expect(becher).toHaveTextContent("53");
    await userEvent.click(screen.getByRole("button", { name: "Mäxchen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "ansagen", wert: 21 });
  });

  it("glauben oder aufdecken - die Tafel sieht den Becher nicht", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht = maex({
      dran: 2,
      phase: "entscheiden",
      ansage: 54,
      ansager: 1,
      mein_wurf: null,
      moeglich: [],
      am_zug: [2],
    });
    render(<MaexSpieler sicht={sicht} sitz={2} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Aaron sagt 54.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Aufdecken" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "aufdecken" });
    render(<MaexTafel sicht={sicht} namen={NAMEN} />);
    expect(
      screen.queryByRole("group", { name: "Unter deinem Becher" }),
    ).not.toBeInTheDocument();
  });
});

describe("Schocken", () => {
  it("Würfel liegen lassen und nochmal werfen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht: SchockSicht = {
      spiel: "schocken",
      mitte: 13,
      deckel: [0, 0],
      vorlage: 1,
      dran: 1,
      wuerfel: [1, 4, 1],
      wuerfe: 1,
      grenze: 3,
      name: "Schock 4",
      erste: null,
      erste_name: null,
      letzte: null,
      am_zug: [1],
    };
    render(<SchockSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Schock 4")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Würfel 1: 1" }));
    await userEvent.click(screen.getByRole("button", { name: "Würfel 3: 1" }));
    await userEvent.click(screen.getByRole("button", { name: "Würfeln (noch 2)" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "wuerfeln", halten: [0, 2] });
    await userEvent.click(screen.getByRole("button", { name: "Fertig" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "fertig" });
  });
});

describe("Zankstapel", () => {
  it("Handkarte an einen Baustapel - oder auf eine Ablage", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const leer = { oben: null, anzahl: 0 };
    const sicht: ZankSicht = {
      spiel: "zankstapel",
      hand: ["herz-A", "pik-9", "pik-9"],
      karten: [3, 5],
      vorrat_oben: ["karo-4", "kreuz-D"],
      vorrat: [15, 15],
      ablagen: [
        [leer, leer, leer, leer],
        [leer, leer, leer, leer],
      ],
      bau: [
        { oben: null, wert: 0 },
        { oben: "herz-3", wert: 3 },
        { oben: null, wert: 0 },
        { oben: null, wert: 0 },
      ],
      stapel: 60,
      dran: 1,
      letztes: null,
      am_zug: [1],
    };
    render(<ZankSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("als Nächstes 4")).toBeInTheDocument();
    const hand = screen.getByRole("region", { name: "Deine Hand" });
    await userEvent.click(within(hand).getByRole("button", { name: "Herz-Ass" }));
    await userEvent.click(screen.getByRole("button", { name: "An Baustapel 1 legen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", von: "hand", index: 0, ziel: 0 });
    // Zwei gleiche Karten aus zwei Blättern - jede ist eine eigene.
    await userEvent.click(within(hand).getAllByRole("button", { name: "Pik-9" })[1]!);
    await userEvent.click(
      screen.getByRole("button", { name: "Auf Ablage 2 legen und Zug beenden" }),
    );
    expect(ziehe).toHaveBeenLastCalledWith({ art: "abwerfen", index: 2, ablage: 1 });
  });
});

describe("Basar", () => {
  it("nehmen, tauschen, verkaufen", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const sicht: BasarSicht = {
      spiel: "basar",
      markt: ["safran", "tee", "salz", "wolle", "seide"],
      hand: ["tee", "tee", "tee", "wolle", "safran"],
      karten: [5, 5],
      muenzen: [0, 0],
      preise: {
        safran: [8, 6, 5, 4],
        seide: [6, 5, 4, 3, 2],
        tee: [5, 4, 3, 3, 2, 1],
        salz: [4, 3, 3, 2, 2, 1, 1],
        wolle: [3, 3, 2, 2, 1, 1, 1, 1],
      },
      stapel: 25,
      dran: 1,
      letztes: null,
      am_zug: [1],
    };
    render(<BasarSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    // Safran allein lässt sich nicht verkaufen.
    expect(
      screen.queryByRole("button", { name: /Safran verkaufen/ }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "3 Tee verkaufen (+14)" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "verkaufen", ware: "tee", anzahl: 3 });

    const markt = screen.getByRole("region", { name: "Markt" });
    await userEvent.click(within(markt).getByRole("button", { name: "Salz" }));
    await userEvent.click(screen.getByRole("button", { name: "Salz nehmen" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "nehmen", index: 2 });
  });
});
