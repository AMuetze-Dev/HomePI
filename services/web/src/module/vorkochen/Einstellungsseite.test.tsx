import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
  type MockInstance,
} from "vitest";

import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { VorkochenSeite } from "./VorkochenSeite";

const WERTE: api.Einstellungen = {
  personen: [{ name: "Ich", art: "baukasten", portionen: 10, kcal: 1200, eiweiss: 65 }],
  kochtag: 6,
  geraete: ["ofen", "herd"],
  herdplatten: 4,
  bleche: 2,
  koeche: 1,
  budget_monat: 600,
  zeit_max_min: 150,
  ideen_selbst: true,
  drucker: "",
};

function zeige() {
  render(
    <MemoryRouter>
      {mitAnmeldung(<VorkochenSeite unterseite="einstellungen" />, {
        ...TESTBENUTZER,
        rechte: { vorkochen: "nutzer" },
      })}
    </MemoryRouter>,
  );
}

/** Ein Zahlenfeld auf einen neuen Wert setzen. */
function setze(name: string, wert: string) {
  fireEvent.change(screen.getByLabelText(name), { target: { value: wert } });
}

const speichern = () =>
  userEvent.click(screen.getByRole("button", { name: "Speichern" }));

let gespeichert: MockInstance<typeof api.speichereEinstellungen>;

beforeEach(() => {
  vi.spyOn(api, "ladeEinstellungen").mockResolvedValue(WERTE);
  gespeichert = vi
    .spyOn(api, "speichereEinstellungen")
    .mockImplementation((werte) => Promise.resolve(werte));
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Einstellungen", () => {
  it("speichert Küche, Budget und Drucker so, wie sie eingetragen sind", async () => {
    zeige();
    await screen.findByLabelText("Herdplatten");
    setze("Herdplatten", "3");
    setze("Bleche im Ofen", "1");
    setze("Wer kocht gleichzeitig", "2");
    setze("Höchstens (min)", "90");
    setze("Lebensmittel je Monat (€)", "520");
    setze("Adresse des Druckers", "192.168.0.9");
    await userEvent.click(screen.getByRole("radio", { name: "Mi" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Airfryer" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Ofen" }));
    await userEvent.click(
      screen.getByRole("checkbox", { name: /bei Gemini selbst nachfragen/ }),
    );
    expect(screen.getByText("Das sind etwa 120,00 € die Woche")).toBeInTheDocument();
    await speichern();

    expect(await screen.findByText("Gespeichert")).toBeInTheDocument();
    expect(gespeichert).toHaveBeenCalledWith({
      ...WERTE,
      herdplatten: 3,
      bleche: 1,
      koeche: 2,
      zeit_max_min: 90,
      budget_monat: 520,
      drucker: "192.168.0.9",
      kochtag: 2,
      geraete: ["herd", "airfryer"],
      ideen_selbst: false,
    });
  });

  it("ändert Ziele je Person - ein leeres Feld heißt kein Ziel", async () => {
    zeige();
    await screen.findByLabelText("kcal je Box");
    setze("Boxen je Woche", "8");
    setze("kcal je Box", "1300");
    setze("Eiweiß je Box (g)", "");
    await speichern();

    await screen.findByText("Gespeichert");
    expect(gespeichert.mock.calls[0]![0].personen).toEqual([
      { name: "Ich", art: "baukasten", portionen: 8, kcal: 1300, eiweiss: null },
    ]);
  });

  it("nimmt eine Person dazu und wieder heraus", async () => {
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Person hinzufügen" }),
    );
    const zweite = screen.getByRole("group", { name: "Person 2" });
    await userEvent.type(within(zweite).getByLabelText("Name"), "Du");
    // Fertige Gerichte haben keine Ziele je Box, Boxen schon.
    expect(within(zweite).queryByLabelText("kcal je Box")).not.toBeInTheDocument();
    await userEvent.click(
      within(zweite).getByRole("radio", { name: "Boxen nach Makros" }),
    );
    expect(within(zweite).getByLabelText("kcal je Box")).toBeInTheDocument();

    const erste = screen.getByRole("group", { name: "Person 1" });
    await userEvent.click(within(erste).getByRole("button", { name: "Entfernen" }));
    await speichern();

    await screen.findByText("Gespeichert");
    expect(gespeichert.mock.calls[0]![0].personen).toEqual([
      { name: "Du", art: "baukasten", portionen: 5, kcal: null, eiweiss: null },
    ]);
    // Die letzte Person lässt sich nicht entfernen.
    expect(screen.queryByRole("button", { name: "Entfernen" })).not.toBeInTheDocument();
  });

  it("behält die Eingabe, wenn das Speichern fehlschlägt", async () => {
    gespeichert.mockRejectedValue(new ApiError("Der Drucker hat keine Adresse", 422));
    zeige();
    await screen.findByLabelText("Adresse des Druckers");
    setze("Adresse des Druckers", "??");
    await speichern();

    expect(await screen.findByText("Der Drucker hat keine Adresse")).toBeInTheDocument();
    expect(screen.getByLabelText("Adresse des Druckers")).toHaveValue("??");
    expect(screen.queryByText("Gespeichert")).not.toBeInTheDocument();
  });

  it("nennt den Grund, wenn schon das Laden scheitert", async () => {
    vi.spyOn(api, "ladeEinstellungen").mockRejectedValue(
      new ApiError("Keine Verbindung", 503),
    );
    zeige();
    expect(await screen.findByText("Keine Verbindung")).toBeInTheDocument();
  });
});
