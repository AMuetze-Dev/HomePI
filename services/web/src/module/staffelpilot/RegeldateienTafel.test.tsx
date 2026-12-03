import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import { mitAnmeldung, TESTBENUTZER } from "../../testhilfen";
import * as api from "./api";
import { RegeldateienTafel } from "./RegeldateienTafel";

/**
 * Regeldateien sind Programmcode, der im Prüfdienst läuft. Wer sie schreibt,
 * kommt an die DFBnet-Zugänge aller Staffelleiter (Sicherheitsprüfung am
 * 03.12.2026). Schreiben darf deshalb nur, wer auch die Verwaltung bedient -
 * und wer das nicht darf, bekommt kein Formular, das dann scheitert.
 */

const DATEI: api.Regeldatei = {
  id: "d1",
  name: "10_alter.py",
  aktiv: true,
  zeilen: 3,
} as api.Regeldatei;

function als(rechte: Benutzer["rechte"]) {
  vi.spyOn(api, "ladeRegeldateien").mockResolvedValue([DATEI]);
  vi.spyOn(api, "ladeRegeldatei").mockResolvedValue({
    ...DATEI,
    inhalt: "def pruefe():\n    pass\n",
  });
  render(mitAnmeldung(<RegeldateienTafel />, { ...TESTBENUTZER, rechte }));
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Regeldateien", () => {
  it("lässt den Staffelleiter mit Verwalterrecht nur lesen", async () => {
    als({ staffelpilot: "verwalter" });

    await userEvent.click(await screen.findByRole("button", { name: /10_alter\.py/ }));

    expect(await screen.findByText(/def pruefe/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Datei hochladen")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Speichern" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Entfernen" })).not.toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Nur ansehen" })).toHaveTextContent(
      /wer auch die Verwaltung bedient/,
    );
  });

  it("lässt den Betreiber schreiben", async () => {
    als({ staffelpilot: "verwalter", verwaltung: "verwalter" });

    await userEvent.click(await screen.findByRole("button", { name: /10_alter\.py/ }));

    expect(await screen.findByRole("button", { name: "Speichern" })).toBeInTheDocument();
    expect(screen.getByLabelText("Datei hochladen")).toBeInTheDocument();
  });
});
