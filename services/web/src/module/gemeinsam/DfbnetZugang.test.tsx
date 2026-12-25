import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { DfbnetZugang } from "./DfbnetZugang";

function zeige(rest: Partial<Parameters<typeof DfbnetZugang>[0]> = {}) {
  const onSenden = vi.fn<(benutzer: string, passwort: string) => Promise<void>>();
  onSenden.mockResolvedValue(undefined);
  render(
    <DfbnetZugang
      titel="DFBnet verbinden"
      beschreibung="Es wird nur gelesen."
      knopf="Verbinden"
      onSenden={onSenden}
      {...rest}
    />,
  );
  return onSenden;
}

describe("DFBnet-Zugang (gemeinsam)", () => {
  it("fragt Kennung und Passwort mit denselben Wörtern wie überall", () => {
    zeige();
    expect(screen.getByRole("heading", { name: "DFBnet verbinden" })).toBeInTheDocument();
    expect(screen.getByLabelText("Benutzerkennung")).toBeInTheDocument();
    expect(screen.getByLabelText("Passwort")).toBeInTheDocument();
  });

  it("schickt erst ab, wenn beides da ist, und leert danach das Passwort", async () => {
    const onSenden = zeige({ kennung: "sr-1" });
    const knopf = screen.getByRole("button", { name: "Verbinden" });
    expect(knopf).toBeDisabled();

    await userEvent.type(screen.getByLabelText("Passwort"), "geheim");
    await userEvent.click(knopf);

    expect(onSenden).toHaveBeenCalledWith("sr-1", "geheim");
    expect(screen.getByLabelText("Passwort")).toHaveValue("");
  });

  it("zeigt die Meldung des Backends wörtlich und behält die Kennung", async () => {
    const onSenden = zeige();
    onSenden.mockRejectedValue(new ApiError("Anmeldung bei DFBnet abgelehnt", 400));

    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "sr-1");
    await userEvent.type(screen.getByLabelText("Passwort"), "falsch");
    await userEvent.click(screen.getByRole("button", { name: "Verbinden" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Anmeldung bei DFBnet abgelehnt",
    );
    expect(screen.getByLabelText("Benutzerkennung")).toHaveValue("sr-1");
  });

  it("bietet Abbrechen nur an, wenn es wohin zurück gibt", async () => {
    const onAbbrechen = vi.fn();
    zeige({ onAbbrechen });
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));
    expect(onAbbrechen).toHaveBeenCalled();
  });

  it("lässt sich sperren, etwa ohne Schlüssel zum Verschlüsseln", async () => {
    zeige({ gesperrt: true, kennung: "sr-1" });
    await userEvent.type(screen.getByLabelText("Passwort"), "geheim");
    expect(screen.getByRole("button", { name: "Verbinden" })).toBeDisabled();
  });
});
