import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/client";
import * as api from "../api/einrichtung";
import { TESTBENUTZER, mitAnmeldung } from "../testhilfen";
import { Einrichtungsmaske } from "./Einrichtungsmaske";

afterEach(() => {
  vi.restoreAllMocks();
});

const TOKEN = "xYz-ein-langes-einrichtungstoken-aus-dem-log";
const PASSWORT = "korrekt-pferd-batterie";

function zeige(onFertig = vi.fn()) {
  render(mitAnmeldung(<Einrichtungsmaske onFertig={onFertig} />, null));
  return onFertig;
}

async function ausfuellen(
  felder: {
    token?: string;
    name?: string;
    passwort?: string;
    wiederholung?: string;
  } = {},
) {
  const benutzer = userEvent.setup();
  await benutzer.type(screen.getByLabelText("Einrichtungstoken"), felder.token ?? TOKEN);
  await benutzer.type(screen.getByLabelText("Benutzername"), felder.name ?? "aaron");
  await benutzer.type(screen.getByLabelText("Passwort"), felder.passwort ?? PASSWORT);
  await benutzer.type(
    screen.getByLabelText("Passwort wiederholen"),
    felder.wiederholung ?? felder.passwort ?? PASSWORT,
  );
  return benutzer;
}

describe("Einrichtungsmaske", () => {
  it("schickt Token, Name und Passwort", async () => {
    const einrichten = vi.spyOn(api, "einrichten").mockResolvedValue(TESTBENUTZER);
    zeige();

    const benutzer = await ausfuellen();
    await benutzer.click(screen.getByRole("button", { name: "Einrichten" }));

    expect(einrichten).toHaveBeenCalledWith({
      token: TOKEN,
      name: "aaron",
      passwort: PASSWORT,
    });
  });

  it("nimmt den Anzeigenamen mit, wenn einer dasteht", async () => {
    const einrichten = vi.spyOn(api, "einrichten").mockResolvedValue(TESTBENUTZER);
    zeige();

    const benutzer = await ausfuellen();
    await benutzer.type(screen.getByLabelText("Anzeigename"), "Aaron M.");
    await benutzer.click(screen.getByRole("button", { name: "Einrichten" }));

    expect(einrichten).toHaveBeenCalledWith(
      expect.objectContaining({ anzeigename: "Aaron M." }),
    );
  });

  it("meldet oben, dass es fertig ist", async () => {
    vi.spyOn(api, "einrichten").mockResolvedValue(TESTBENUTZER);
    const onFertig = zeige();

    const benutzer = await ausfuellen();
    await benutzer.click(screen.getByRole("button", { name: "Einrichten" }));

    expect(onFertig).toHaveBeenCalled();
  });

  it("verlangt das Einrichtungstoken", async () => {
    // Der Kern: 'es gibt noch keinen Verwalter' allein genügt nicht.
    zeige();

    await ausfuellen({ token: " " });

    expect(screen.getByRole("button", { name: "Einrichten" })).toBeDisabled();
  });

  it("lässt sich mit ungleichen Passwörtern nicht absenden", async () => {
    zeige();

    await ausfuellen({ passwort: PASSWORT, wiederholung: "etwas-anderes-langes" });
    // Die Meldung kommt beim Verlassen der Wiederholung, nicht beim Tippen.
    await userEvent.tab();

    expect(screen.getByRole("button", { name: "Einrichten" })).toBeDisabled();
    expect(screen.getByText(/nicht überein/)).toBeInTheDocument();
  });

  it("zeigt die Meldung des Backends, statt sie zu verschlucken", async () => {
    vi.spyOn(api, "einrichten").mockRejectedValue(
      new ApiError("Das Einrichtungstoken stimmt nicht", 401),
    );
    zeige();

    const benutzer = await ausfuellen();
    await benutzer.click(screen.getByRole("button", { name: "Einrichten" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/stimmt nicht/);
  });

  it("lässt Token und Name stehen und leert nur die Passwörter", async () => {
    // Ein 43-Zeichen-Token nach einem Tippfehler erneut abzutippen wäre eine
    // Zumutung.
    vi.spyOn(api, "einrichten").mockRejectedValue(new ApiError("Stimmt nicht", 401));
    zeige();

    const benutzer = await ausfuellen();
    await benutzer.click(screen.getByRole("button", { name: "Einrichten" }));
    await screen.findByRole("alert");

    expect(screen.getByLabelText("Einrichtungstoken")).toHaveValue(TOKEN);
    expect(screen.getByLabelText("Benutzername")).toHaveValue("aaron");
    expect(screen.getByLabelText("Passwort")).toHaveValue("");
  });

  it("sagt, wo das Token steht", async () => {
    zeige();

    expect(await screen.findByText(/docker compose logs gateway/)).toBeInTheDocument();
  });

  it("nennt den Weg über die Kommandozeile", async () => {
    zeige();

    expect(await screen.findByText(/homepi benutzer anlegen/)).toBeInTheDocument();
  });
});

/**
 * Geprüft wird beim Verlassen eines Feldes, nicht beim ersten Tastendruck -
 * und der Knopf sagt, was ihm fehlt. Im Rundgang am 03.12.2026 stand
 * „stimmen nicht überein" schon nach dem ersten Zeichen der Wiederholung,
 * ein Benutzername mit Leerzeichen wurde nicht beanstandet, und „Einrichten"
 * war gesperrt, ohne einen Grund zu nennen.
 */
describe("Prüfen zur rechten Zeit", () => {
  it("beanstandet einen Benutzernamen mit Leerzeichen erst beim Verlassen", async () => {
    zeige();
    const name = screen.getByLabelText("Benutzername");

    await userEvent.type(name, "Betreiber Test");
    expect(name).not.toHaveAttribute("aria-invalid");

    await userEvent.tab();
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(name).toHaveAccessibleDescription(/ohne Leerzeichen/);
  });

  it("sagt erst nach dem Verlassen, dass die Wiederholung nicht passt", async () => {
    zeige();
    await userEvent.type(screen.getByLabelText("Passwort"), "ein-langes-passwort");
    const wiederholung = screen.getByLabelText("Passwort wiederholen");

    await userEvent.type(wiederholung, "ein");
    expect(screen.queryByText(/stimmen nicht überein/)).not.toBeInTheDocument();

    await userEvent.tab();
    expect(wiederholung).toHaveAccessibleDescription(/stimmen nicht überein/);
  });

  it("nennt ein zu kurzes Passwort beim Verlassen", async () => {
    zeige();
    const passwort = screen.getByLabelText("Passwort");

    await userEvent.type(passwort, "kurz");
    await userEvent.tab();

    expect(passwort).toHaveAccessibleDescription(/noch 8 Zeichen/);
  });

  it("sagt am gesperrten Knopf, was noch fehlt", () => {
    zeige();

    const knopf = screen.getByRole("button", { name: "Einrichten" });
    expect(knopf).toBeDisabled();
    expect(knopf.closest("[title]")).toHaveAttribute(
      "title",
      "Erst das Einrichtungstoken eintragen",
    );
  });
});
