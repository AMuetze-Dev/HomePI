import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Feld } from "./Feld";

describe("Feld", () => {
  it("lässt ein Passwort zum Nachsehen anzeigen", async () => {
    // Ein Startpasswort wird vom Zettel abgetippt. Wer nicht sieht, was er
    // getippt hat, findet den Fehler nicht - im Rundgang am 03.12.2026
    // scheiterte die erste Anmeldung genau so.
    render(<Feld beschriftung="Passwort" type="password" defaultValue="geheim" />);
    const feld = screen.getByLabelText("Passwort");
    const zeigen = screen.getByRole("button", { name: "Eingabe anzeigen" });

    expect(feld).toHaveAttribute("type", "password");
    await userEvent.click(zeigen);

    expect(feld).toHaveAttribute("type", "text");
    expect(zeigen).toHaveAttribute("aria-pressed", "true");
  });

  it("hat ohne Passwort keinen solchen Knopf", () => {
    render(<Feld beschriftung="Name" />);

    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("nennt einen Fehler am Feld selbst und verbindet ihn damit", () => {
    render(<Feld beschriftung="Benutzername" fehler="Ohne Leerzeichen" />);
    const feld = screen.getByLabelText("Benutzername");

    expect(feld).toHaveAttribute("aria-invalid", "true");
    expect(feld).toHaveAccessibleDescription(/Ohne Leerzeichen/);
  });

  it("zeigt den Fehler statt des Hinweises, nicht beides", () => {
    render(
      <Feld beschriftung="Name" hinweis="Klein geschrieben" fehler="Ohne Leerzeichen" />,
    );

    expect(screen.queryByText("Klein geschrieben")).not.toBeInTheDocument();
    expect(screen.getByText("Ohne Leerzeichen")).toBeInTheDocument();
  });
});
