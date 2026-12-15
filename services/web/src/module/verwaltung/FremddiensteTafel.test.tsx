import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import type { Fremddienst, Fremdwert } from "./api";
import { FremddiensteTafel } from "./FremddiensteTafel";

afterEach(() => {
  vi.restoreAllMocks();
});

function wert(rest: Partial<Fremdwert> = {}): Fremdwert {
  return {
    name: "HAUS_TOKEN",
    titel: "Token",
    hinweis: "Aus dem Profil.",
    geheim: true,
    quelle: "fehlt",
    anzeige: "",
    geaendert: null,
    geaendert_von: "",
    ...rest,
  };
}

const ADRESSE = wert({
  name: "HAUS_URL",
  titel: "Adresse",
  hinweis: "",
  geheim: false,
  quelle: "umgebung",
  anzeige: "http://ha:8123",
});

function dienst(werte: Fremdwert[] = [ADRESSE, wert()]): Fremddienst {
  return {
    artefakt: "einkaufsliste",
    artefakt_titel: "Einkaufsliste",
    id: "ha",
    titel: "Home Assistant",
    beschreibung: "Gleicht die Liste ab.",
    werte,
  };
}

const GESETZT = wert({
  quelle: "oberflaeche",
  anzeige: "…9876",
  geaendert: "2026-12-15T10:00:00Z",
  geaendert_von: "chefin",
});

function zeige(dienste: Fremddienst[] = [dienst()], hindernis: string | null = null) {
  vi.spyOn(api, "ladeFremddienste").mockResolvedValue({ hindernis, dienste });
  render(<FremddiensteTafel />);
}

async function oeffnen() {
  await userEvent.click(await screen.findByRole("button", { name: /^Home Assistant/ }));
}

describe("Schlüssel & Dienste", () => {
  it("sagt je Dienst, ob er eingetragen ist", async () => {
    zeige([
      dienst(),
      { ...dienst([GESETZT]), id: "b", titel: "Claude" },
      { ...dienst([wert()]), id: "c", titel: "Gemini" },
      { ...dienst([wert({ quelle: "unlesbar" })]), id: "d", titel: "Stimmen" },
    ]);

    expect(await screen.findByText("unvollständig")).toBeInTheDocument();
    expect(screen.getByText("eingetragen")).toBeInTheDocument();
    expect(screen.getByText("nicht eingetragen")).toBeInTheDocument();
    expect(screen.getByText("unlesbar")).toBeInTheDocument();
  });

  it("zeigt von einem Schlüssel nur das Ende und wer ihn zuletzt geändert hat", async () => {
    zeige([dienst([ADRESSE, GESETZT])]);
    await oeffnen();

    expect(screen.getByLabelText("Token")).toHaveValue("");
    expect(screen.getByText(/…9876/)).toHaveTextContent("chefin");
    expect(screen.getByLabelText("Adresse")).toHaveValue("http://ha:8123");
  });

  it("schickt nur Geändertes, prüft danach von selbst und leert die Felder", async () => {
    const setzen = vi
      .spyOn(api, "setzeFremddienst")
      .mockResolvedValue(dienst([ADRESSE, GESETZT]));
    const pruefen = vi
      .spyOn(api, "pruefeFremddienst")
      .mockResolvedValue({ ok: true, meldung: "12 Artikel." });
    zeige();
    await oeffnen();

    await userEvent.type(screen.getByLabelText("Token"), "neu");
    await userEvent.type(screen.getByLabelText("Dein Passwort"), "geheim");
    await userEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));

    expect(await screen.findByText(/12 Artikel/)).toBeInTheDocument();
    expect(setzen).toHaveBeenCalledWith("einkaufsliste", "ha", "geheim", {
      HAUS_TOKEN: "neu",
    });
    expect(pruefen).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Token")).toHaveValue("");
    expect(screen.getByLabelText("Dein Passwort")).toHaveValue("");
  });

  it("sagt, was fehlt, bevor es etwas abschickt", async () => {
    const setzen = vi.spyOn(api, "setzeFremddienst");
    zeige();
    await oeffnen();

    await userEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));
    expect(screen.getByRole("alert")).toHaveTextContent("nichts geändert");

    await userEvent.type(screen.getByLabelText("Token"), "neu");
    await userEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Passwort");
    expect(setzen).not.toHaveBeenCalled();
  });

  it("behält die Eingabe und zeigt die Ablehnung wörtlich", async () => {
    vi.spyOn(api, "setzeFremddienst").mockRejectedValue(
      new ApiError("Das Passwort stimmt nicht.", 403),
    );
    zeige();
    await oeffnen();
    await userEvent.type(screen.getByLabelText("Token"), "neu");
    await userEvent.type(screen.getByLabelText("Dein Passwort"), "falsch");
    await userEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Das Passwort stimmt nicht.",
    );
    expect(screen.getByLabelText("Token")).toHaveValue("neu");
  });

  it("sagt, dass gespeichert ist, auch wenn der Dienst den Schlüssel ablehnt", async () => {
    vi.spyOn(api, "setzeFremddienst").mockResolvedValue(dienst([ADRESSE, GESETZT]));
    vi.spyOn(api, "pruefeFremddienst").mockResolvedValue({
      ok: false,
      meldung: "Token abgelehnt.",
    });
    zeige();
    await oeffnen();
    await userEvent.type(screen.getByLabelText("Token"), "neu");
    await userEvent.type(screen.getByLabelText("Dein Passwort"), "geheim");
    await userEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));

    const hinweis = await screen.findByText(/Token abgelehnt/);
    expect(hinweis).toHaveTextContent("Gespeichert");
  });

  it("prüft auf Wunsch, ohne etwas zu ändern", async () => {
    vi.spyOn(api, "pruefeFremddienst").mockResolvedValue({ ok: true, meldung: "Gilt." });
    zeige([dienst([ADRESSE, GESETZT])]);
    await oeffnen();
    await userEvent.click(screen.getByRole("button", { name: "Nur prüfen" }));
    expect(await screen.findByText("Gilt.")).toBeInTheDocument();
  });

  it("entfernt nur, was hier eingetragen wurde", async () => {
    const setzen = vi.spyOn(api, "setzeFremddienst").mockResolvedValue(dienst());
    zeige([dienst([ADRESSE, GESETZT])]);
    await oeffnen();
    await userEvent.type(screen.getByLabelText("Dein Passwort"), "geheim");
    await userEvent.click(screen.getByRole("button", { name: "Einträge entfernen" }));

    await waitFor(() =>
      expect(setzen).toHaveBeenCalledWith("einkaufsliste", "ha", "geheim", {
        HAUS_TOKEN: null,
      }),
    );
  });

  it("bietet das Entfernen nicht an, wenn alles aus der .env kommt", async () => {
    zeige();
    await oeffnen();
    expect(screen.queryByRole("button", { name: "Einträge entfernen" })).toBeNull();
  });

  it("nennt das Hindernis und sperrt das Speichern", async () => {
    zeige([dienst()], "In der .env fehlt HOMEPI_SCHLUESSEL.");
    expect(await screen.findByText(/HOMEPI_SCHLUESSEL/)).toBeInTheDocument();
    await oeffnen();
    expect(screen.getByRole("button", { name: "Speichern und prüfen" })).toBeDisabled();
  });

  it("erklärt sich, wenn kein Artefakt einen Dienst braucht", async () => {
    zeige([]);
    expect(await screen.findByText("Keine Dienste")).toBeInTheDocument();
  });

  it("meldet, wenn nichts geladen werden kann", async () => {
    vi.spyOn(api, "ladeFremddienste").mockRejectedValue(new ApiError("Gateway weg", 503));
    render(<FremddiensteTafel />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });
});
