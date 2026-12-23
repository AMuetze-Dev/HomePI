import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as api from "../api/anmeldung";
import { ApiError } from "../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../testhilfen";
import { Anmeldeformular } from "./Anmeldeformular";

afterEach(() => {
  vi.restoreAllMocks();
});

function zeige() {
  return render(mitAnmeldung(<Anmeldeformular />, null));
}

async function ausfuellen(name: string, passwort: string) {
  const benutzer = userEvent.setup();
  await benutzer.type(screen.getByLabelText("Benutzername"), name);
  await benutzer.type(screen.getByLabelText("Passwort"), passwort);
  return benutzer;
}

describe("Anmeldeformular", () => {
  it("meldet an und gibt Name und Passwort weiter", async () => {
    const anmelden = vi.spyOn(api, "anmelden").mockResolvedValue(TESTBENUTZER);
    zeige();

    const benutzer = await ausfuellen("pruefer", "korrekt-pferd-batterie");
    await benutzer.click(screen.getByRole("button", { name: "Anmelden" }));

    expect(anmelden).toHaveBeenCalledWith("pruefer", "korrekt-pferd-batterie");
  });

  it("schneidet Leerzeichen um den Namen ab", async () => {
    // Beim Tippen auf dem Handy haengt schnell eines dran.
    const anmelden = vi.spyOn(api, "anmelden").mockResolvedValue(TESTBENUTZER);
    zeige();

    const benutzer = await ausfuellen("  pruefer ", "korrekt-pferd-batterie");
    await benutzer.click(screen.getByRole("button", { name: "Anmelden" }));

    expect(anmelden).toHaveBeenCalledWith("pruefer", "korrekt-pferd-batterie");
  });

  it("zeigt die Meldung des Backends, statt sie zu verschlucken", async () => {
    vi.spyOn(api, "anmelden").mockRejectedValue(
      new ApiError("Benutzername oder Passwort stimmt nicht", 401),
    );
    zeige();

    const benutzer = await ausfuellen("pruefer", "falsch-aber-lang-genug");
    await benutzer.click(screen.getByRole("button", { name: "Anmelden" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/stimmt nicht/);
  });

  it("lässt den Namen stehen und leert nur das Passwort", async () => {
    // Bei einem Tippfehler im Passwort spart das das erneute Eintippen.
    vi.spyOn(api, "anmelden").mockRejectedValue(new ApiError("Stimmt nicht", 401));
    zeige();
    // Erst einmal leer abgeschickt - danach prüfen die Felder sich selbst.
    await userEvent.click(await screen.findByRole("button", { name: "Anmelden" }));

    const benutzer = await ausfuellen("pruefer", "falsch-aber-lang-genug");
    await benutzer.click(screen.getByRole("button", { name: "Anmelden" }));
    await screen.findByText("Stimmt nicht");

    expect(screen.getByLabelText("Benutzername")).toHaveValue("pruefer");
    expect(screen.getByLabelText("Passwort")).toHaveValue("");
    // Nur die Meldung des Backends, nicht zusätzlich „Bitte das Passwort
    // eintragen" am geleerten Feld.
    expect(screen.getByLabelText("Passwort")).not.toHaveAttribute("aria-invalid");
  });

  it("schickt leer nichts ab, sagt aber am Feld, was fehlt", async () => {
    // Ein gesperrter Knopf erklärte sich nur beim Darüberfahren - auf dem
    // Telefon also gar nicht. Jetzt ist er bedienbar und benennt die Lücke.
    const anmelden = vi.spyOn(api, "anmelden").mockResolvedValue(TESTBENUTZER);
    zeige();
    const knopf = await screen.findByRole("button", { name: "Anmelden" });

    expect(knopf).toBeEnabled();
    await userEvent.click(knopf);

    expect(anmelden).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Benutzername")).toHaveAccessibleDescription(
      "Bitte den Benutzernamen eintragen",
    );
    expect(screen.getByLabelText("Benutzername")).toHaveFocus();
    expect(screen.getByLabelText("Passwort")).toHaveAccessibleDescription(
      "Bitte das Passwort eintragen",
    );
  });

  it("nimmt den Hinweis am Feld zurück, sobald etwas darin steht", async () => {
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: "Anmelden" }));
    await userEvent.type(screen.getByLabelText("Benutzername"), "p");

    expect(screen.getByLabelText("Benutzername")).not.toHaveAttribute("aria-invalid");
  });

  it("sagt in einem Satz, an wen man sich ohne Konto oder Passwort wendet", async () => {
    // Einen Knopf „Passwort vergessen" ohne E-Mail-Versand gibt es bewusst
    // nicht - und auch keine Selbstregistrierung. Ein Satz genügt dafür.
    zeige();

    expect(
      await screen.findByText(
        "Kein Konto oder Passwort vergessen? Frag, wer dir das Konto gegeben hat.",
      ),
    ).toBeInTheDocument();
  });

  it("steht ohne Erklärsatz unter dem Titel", async () => {
    zeige();

    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByText(/wofür du berechtigt bist/)).not.toBeInTheDocument();
  });

  it("nimmt einen eigenen Titel für den Fall 'Anmeldung nötig'", async () => {
    render(mitAnmeldung(<Anmeldeformular titel="Anmeldung nötig" />, null));

    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent(
      "Anmeldung nötig",
    );
  });
});
