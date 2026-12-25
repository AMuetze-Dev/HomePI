import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Anteile, Saeulen } from "./Saeulen";

describe("Saeulen", () => {
  const reihen = [
    { name: "Gelb", farbe: "gelb" },
    { name: "Platzverweise", farbe: "platzverweis" },
  ] as const;

  it("liest jede Säule als ganzen Satz vor", () => {
    render(
      <Saeulen
        beschriftung="Karten je Monat"
        reihen={reihen}
        saeulen={[
          { kurz: "Sep", wort: "September", werte: [12, 1], zusatz: "9 Spiele" },
          { kurz: "Okt", wort: "Oktober", werte: [0, 0] },
        ]}
      />,
    );

    const liste = screen.getByRole("list", { name: "Karten je Monat" });
    expect(within(liste).getAllByRole("listitem")).toHaveLength(2);
    expect(
      screen.getByLabelText("September: 12 Gelb, 1 Platzverweise, 9 Spiele"),
    ).toBeInTheDocument();
    // Ein Monat ohne Karte bleibt stehen - sonst sähe der Verlauf lückenlos aus.
    expect(screen.getByLabelText("Oktober: 0 Gelb, 0 Platzverweise")).toHaveTextContent(
      "0",
    );
  });

  it("schreibt die Summe über die Säule, im gewünschten Format", () => {
    render(
      <Saeulen
        beschriftung="Tore"
        reihen={[{ name: "Tore je Spiel", farbe: "akzent" }]}
        format={(wert) => wert.toFixed(1).replace(".", ",")}
        saeulen={[{ kurz: "Sep", wort: "September", werte: [2.5] }]}
      />,
    );

    expect(screen.getByText("2,5")).toBeInTheDocument();
  });

  it("teilt ohne einen einzigen Wert nicht durch null", () => {
    const { container } = render(
      <Saeulen
        beschriftung="Karten"
        reihen={reihen}
        saeulen={[{ kurz: "Sep", wort: "September", werte: [0, 0] }]}
      />,
    );

    expect(container.innerHTML).not.toContain("NaN");
  });
});

describe("Anteile", () => {
  it("nennt zu jedem Stück Anteil und Zahl", () => {
    render(
      <Anteile
        beschriftung="Ausgang"
        stuecke={[
          { name: "Heimsiege", wert: 3, farbe: "eins" },
          { name: "Auswärtssiege", wert: 1, farbe: "zwei" },
        ]}
      />,
    );

    const heim = screen.getByText("Heimsiege").closest("li")!;
    expect(heim).toHaveTextContent("75 %");
    expect(heim).toHaveTextContent("3");
  });

  it("bleibt ohne Werte bei null Prozent", () => {
    render(
      <Anteile
        beschriftung="Ausgang"
        stuecke={[{ name: "Heimsiege", wert: 0, farbe: "eins" }]}
      />,
    );

    expect(screen.getByText("0 %")).toBeInTheDocument();
  });
});
