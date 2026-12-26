import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { StichSicht } from "../api";
import { StichSpieler } from "./StichSpieler";
import { StichTafel } from "./StichTafel";

const NAMEN = ["Aaron", "Lisa"];

function stich(rest: Partial<StichSicht> = {}): StichSicht {
  return {
    spiel: "stichauftrag",
    hand: ["rot-2", "rot-9", "gelb-5", "blau-1", "rakete-3"],
    spielbar: ["rot-2", "rot-9"],
    karten: [5, 5],
    phase: "spiel",
    angebot: [],
    auftraege: [{ karte: "gelb-5", sitz: 2, erledigt: false }],
    stich: [],
    letzter_stich: [],
    stiche: [0, 0],
    meldungen: [null, null],
    kommandant: 1,
    dran: 1,
    letztes: null,
    ...rest,
  };
}

function zeige(sicht: StichSicht, ziehe = vi.fn().mockResolvedValue(undefined)) {
  render(<StichSpieler sicht={sicht} sitz={1} namen={NAMEN} ziehe={ziehe} />);
  return ziehe;
}

const hand = () => within(screen.getByRole("group", { name: "Deine Hand" }));

describe("Stichauftrag am Handy", () => {
  it("wählt die Zahl der Aufträge - die Hand ist dabei nur zum Ansehen", async () => {
    const ziehe = zeige(stich({ phase: "stufe", auftraege: [], dran: null }));
    expect(hand().queryAllByRole("button")).toHaveLength(0);
    await userEvent.click(
      within(screen.getByRole("group", { name: "Wie viele Aufträge" })).getByRole(
        "button",
        { name: "3" },
      ),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "stufe", anzahl: 3 });
  });

  it("nimmt einen Auftrag aus dem Angebot, wenn man dran ist", async () => {
    const ziehe = zeige(
      stich({ phase: "auftraege", angebot: ["blau-7", "gruen-2"], auftraege: [] }),
    );
    await userEvent.click(
      within(screen.getByRole("group", { name: "Angebot" })).getByRole("button", {
        name: "Blau 7",
      }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "nehmen", karte: "blau-7" });
  });

  it("nicht dran beim Verteilen: das Angebot ist gesperrt", () => {
    zeige(stich({ phase: "auftraege", angebot: ["blau-7"], auftraege: [], dran: 2 }));
    expect(
      within(screen.getByRole("group", { name: "Angebot" })).getByRole("button", {
        name: "Blau 7",
      }),
    ).toBeDisabled();
    expect(screen.getByText("Lisa nimmt einen Auftrag …")).toBeInTheDocument();
  });

  it("legt nur Karten, die Farbe bedienen", async () => {
    const ziehe = zeige(stich({ stich: [[2, "rot-5"]] }));
    expect(hand().getByRole("button", { name: "Gelb 5" })).toBeDisabled();
    await userEvent.click(hand().getByRole("button", { name: "Rot 9" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "legen", karte: "rot-9" });
  });

  it("meldet eine Karte - auch außer der Reihe, aber keine Rakete", async () => {
    const ziehe = zeige(stich({ dran: 2, spielbar: [] }));
    await userEvent.click(screen.getByRole("button", { name: "Eine Karte melden" }));
    expect(hand().getByRole("button", { name: "Rakete 3" })).toBeDisabled();
    await userEvent.click(hand().getByRole("button", { name: "Gelb 5" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "melden", karte: "gelb-5" });
  });

  it("mitten im Stich und nach der eigenen Meldung gibt es kein Melden", () => {
    zeige(
      stich({
        stich: [[2, "rot-5"]],
        meldungen: [{ karte: "blau-1", art: "einzige" }, null],
      }),
    );
    expect(screen.queryByRole("button", { name: "Eine Karte melden" })).toBeNull();
    expect(screen.getByText("Du meldest: Blau 1 ist meine einzige.")).toBeInTheDocument();
  });

  it("zeigt die Aufträge mit Besitzer und was erledigt ist", () => {
    zeige(
      stich({
        auftraege: [
          { karte: "gelb-5", sitz: 2, erledigt: true },
          { karte: "rot-9", sitz: 1, erledigt: false },
        ],
      }),
    );
    expect(screen.getByLabelText("Gelb 5 gewinnt Lisa - erledigt")).toBeInTheDocument();
    expect(screen.getByLabelText("Rot 9 gewinnt du")).toBeInTheDocument();
  });

  it("eine Ablehnung steht wörtlich da", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Du musst Farbe bedienen."));
    zeige(stich(), ziehe);
    await userEvent.click(hand().getByRole("button", { name: "Rot 2" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Du musst Farbe bedienen.",
    );
  });
});

describe("Stichauftrag auf der Tafel", () => {
  it("zeigt Stich und Aufträge, die Hände nur verdeckt", () => {
    render(
      <StichTafel
        sicht={stich({ hand: null, spielbar: [], stich: [[1, "rot-2"]] })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByRole("img", { name: "Aaron: 5 Karten" })).toBeInTheDocument();
    expect(
      within(screen.getByRole("group", { name: "Stich" })).getByRole("img", {
        name: "Rot 2",
      }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Deine Hand" })).toBeNull();
  });
});
