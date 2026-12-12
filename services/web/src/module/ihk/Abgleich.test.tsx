import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { IhkSeite } from "./IhkSeite";
import { KATALOG, pruefling } from "./testdaten";

async function zeige(p: api.Pruefling) {
  vi.spyOn(api, "ladePruefling").mockResolvedValue(p);
  render(
    <MemoryRouter initialEntries={["/modul/ihk?pruefling=p1"]}>
      <IhkSeite />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { name: "Muster, Max" });
}

/** Umfang: ich 1, der andere 0. Gliederung: beide 1. */
function mitAbweichung(): api.Pruefling {
  const p = pruefling();
  p.bewertung.doku = { "doku.1.1": 1, "doku.1.2": 1 };
  p.bewertung.doku_andere = { "doku.1.1": 0, "doku.1.2": 1 };
  p.auswertung.abgleich_doku.abweichend = ["doku.1.1"];
  p.auswertung.abgleich_doku.offen = ["doku.1.1"];
  return p;
}

beforeEach(() => {
  vi.spyOn(api, "ladeKatalog").mockResolvedValue(KATALOG);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Abgleich mit dem anderen Prüfer", () => {
  it("trägt die Punktzahl des anderen Prüfers ein", async () => {
    vi.spyOn(api, "aendereBewertung").mockResolvedValue(mitAbweichung());
    await zeige(pruefling());

    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Umfang: anderer Prüfer" }),
      "0",
    );

    expect(api.aendereBewertung).toHaveBeenCalledWith("p1", {
      doku_andere: { "doku.1.1": 0 },
    });
    expect(await screen.findByText("Abweichung −1")).toBeInTheDocument();
  });

  it("hält die endgültige Punktzahl fest und nimmt sie wieder zurück", async () => {
    const p = mitAbweichung();
    p.bewertung.doku_endgueltig = { "doku.1.1": 1 };
    p.auswertung.abgleich_doku.offen = [];
    vi.spyOn(api, "aendereBewertung").mockResolvedValue(p);
    await zeige(p);

    expect(screen.getByText("Abweichung −1 · geklärt")).toBeInTheDocument();
    const feld = screen.getByRole("combobox", { name: "Umfang: endgültig" });
    expect(feld).toHaveValue("1");
    await userEvent.selectOptions(feld, "");
    expect(api.aendereBewertung).toHaveBeenCalledWith("p1", {
      doku_endgueltig: { "doku.1.1": null },
    });
  });

  it("verlangt nichts, wo beide dasselbe geben", async () => {
    await zeige(mitAbweichung());
    const feld = screen.getByRole("combobox", { name: "Gliederung: endgültig" });
    expect(feld).toHaveValue("");
    expect(within(feld).getByRole("option", { name: "1 (einig)" })).toBeInTheDocument();
  });

  it("stellt die drei Ergebnisse nebeneinander", async () => {
    const p = mitAbweichung();
    p.auswertung.abgleich_doku.eigene = {
      ...p.auswertung.abgleich_doku.eigene,
      gesamt: 84,
      note: 2.2,
      fehlend: [],
    };
    p.auswertung.abgleich_doku.andere = {
      ...p.auswertung.abgleich_doku.andere,
      fehlend: ["doku.5.1.1", "doku.5.5"],
    };
    await zeige(p);

    const tabelle = screen.getByRole("table", { name: "Abgleich Dokumentation" });
    expect(within(tabelle).getByRole("row", { name: /Meine/ })).toHaveTextContent(
      /84 P.*2,2/,
    );
    expect(within(tabelle).getByRole("row", { name: /Anderer/ })).toHaveTextContent(
      "2 von 4",
    );
    expect(screen.getByText(/1 Abweichung, davon 1 noch offen/)).toBeInTheDocument();
  });

  it("zeigt auf Wunsch nur die Abweichungen", async () => {
    await zeige(mitAbweichung());
    await userEvent.click(screen.getByRole("button", { name: "Nur Abweichungen" }));

    expect(screen.getByRole("group", { name: /Umfang/ })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: /Gliederung/ })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: /5\. Umsetzung/ }),
    ).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Alles zeigen" }));
    expect(screen.getByRole("group", { name: /Gliederung/ })).toBeInTheDocument();
  });

  it("blendet die Spalten aus, auch für den anderen Reiter", async () => {
    await zeige(mitAbweichung());
    await userEvent.click(screen.getByRole("button", { name: "Spalten ausblenden" }));
    expect(
      screen.queryByRole("combobox", { name: "Umfang: anderer Prüfer" }),
    ).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("radio", { name: "Präsentation" }));
    expect(
      screen.queryByRole("spinbutton", { name: "Aufbau: anderer Prüfer" }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Spalten einblenden" }));
    expect(
      screen.getByRole("spinbutton", { name: "Aufbau: anderer Prüfer" }),
    ).toBeInTheDocument();
  });

  it("gleicht die Präsentation je Sektion ab", async () => {
    const p = pruefling();
    p.bewertung.praesi_punkte = { "praesi.1": 8 };
    p.bewertung.praesi_andere = { "praesi.1": 6 };
    p.auswertung.abgleich_praesentation.abweichend = ["praesi.1"];
    p.auswertung.abgleich_praesentation.offen = ["praesi.1"];
    vi.spyOn(api, "aendereBewertung").mockResolvedValue(p);
    await zeige(p);
    await userEvent.click(screen.getByRole("radio", { name: "Präsentation" }));

    expect(screen.getByText("Abweichung −2")).toBeInTheDocument();
    const feld = screen.getByRole("spinbutton", { name: "Aufbau: endgültig" });
    await userEvent.type(feld, "7{Enter}");
    expect(api.aendereBewertung).toHaveBeenCalledWith("p1", {
      praesi_endgueltig: { "praesi.1": 7 },
    });
    expect(api.aendereBewertung).toHaveBeenCalledTimes(1);
  });

  it("stellt die Auswahl zurück, wenn das Speichern fehlschlägt", async () => {
    vi.spyOn(api, "aendereBewertung").mockRejectedValue(new ApiError("Geht nicht", 500));
    await zeige(pruefling());

    const feld = screen.getByRole("combobox", { name: "Umfang: anderer Prüfer" });
    await userEvent.selectOptions(feld, "1");
    expect(await screen.findByRole("alert")).toHaveTextContent("Geht nicht");
    expect(feld).toHaveValue("");
  });

  it("schickt schnelle Eingaben nacheinander, damit keine verloren geht", async () => {
    let fertig: (p: api.Pruefling) => void = () => {};
    const senden = vi
      .spyOn(api, "aendereBewertung")
      .mockReturnValueOnce(new Promise((gut) => (fertig = gut)))
      .mockResolvedValue(pruefling());
    await zeige(pruefling());

    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Umfang: anderer Prüfer" }),
      "1",
    );
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Gliederung: anderer Prüfer" }),
      "1",
    );
    expect(senden).toHaveBeenCalledTimes(1);
    // Die Eingabe steht trotzdem schon da, statt zurückzuspringen.
    expect(
      screen.getByRole("combobox", { name: "Gliederung: anderer Prüfer" }),
    ).toHaveValue("1");

    fertig(pruefling());
    await vi.waitFor(() => expect(senden).toHaveBeenCalledTimes(2));
  });
});
