import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as api from "../api/anmeldung";
import { AnmeldungProvider } from "../anmeldung/AnmeldungProvider";
import { TESTBENUTZER, mitAnmeldung } from "../testhilfen";
import { Benutzerleiste } from "./Benutzerleiste";

afterEach(() => {
  vi.restoreAllMocks();
});

function zeige(benutzer: api.Benutzer | null, pfad = "/") {
  render(
    <MemoryRouter initialEntries={[pfad]}>
      {mitAnmeldung(<Benutzerleiste />, benutzer)}
    </MemoryRouter>,
  );
}

describe("Benutzerleiste", () => {
  it("öffnet am Kürzel ein Kontomenü mit Name, Einstellungen und Abmelden", async () => {
    // Im Rundgang am 03.12.2026 führte das Kürzel geradewegs in die
    // Einstellungen, und Abmelden stand nur in der Navigationsfläche. Auf
    // einem Familien-Tablet blieb so angemeldet, wer zuletzt dran war.
    zeige(TESTBENUTZER);
    const abmelden = vi.spyOn(api, "abmelden").mockResolvedValue(undefined);

    const knopf = await screen.findByRole("button", { name: /Konto von Prüfer/ });
    expect(knopf).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(knopf);

    expect(knopf).toHaveAttribute("aria-expanded", "true");
    const menue = screen.getByRole("group", { name: "Konto" });
    expect(menue).toHaveTextContent(/Angemeldet als Prüfer/);
    expect(within(menue).getByRole("link", { name: "Einstellungen" })).toHaveAttribute(
      "href",
      "/einstellungen",
    );

    await userEvent.click(within(menue).getByRole("button", { name: "Abmelden" }));
    expect(abmelden).toHaveBeenCalled();
  });

  it("schließt das Kontomenü mit Escape", async () => {
    zeige(TESTBENUTZER);
    const knopf = await screen.findByRole("button", { name: /Konto von Prüfer/ });
    await userEvent.click(knopf);

    await userEvent.keyboard("{Escape}");

    expect(knopf).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("group", { name: "Konto" })).not.toBeInTheDocument();
  });

  it("bietet den Weg hinein, wenn niemand angemeldet ist", async () => {
    zeige(null);

    expect(await screen.findByRole("link", { name: "Anmelden" })).toHaveAttribute(
      "href",
      "/anmelden",
    );
  });

  it("führt auch ohne Konto zu den Einstellungen", async () => {
    // Das Farbschema gehört dem Gerät, nicht dem Konto. Wer noch keins hat,
    // soll trotzdem in den Dunkelmodus wechseln können.
    zeige(null);

    expect(await screen.findByRole("link", { name: "Einstellungen" })).toHaveAttribute(
      "href",
      "/einstellungen",
    );
  });

  it("führt auch von der Anmeldeseite zu den Einstellungen", async () => {
    // Gerade dort sitzt man nachts vor einem hellen Formular.
    zeige(null, "/anmelden");

    expect(
      await screen.findByRole("link", { name: "Einstellungen" }),
    ).toBeInTheDocument();
  });

  it("nennt die Einstellungen nicht ein zweites Mal, wenn man schon dort ist", async () => {
    // Der Pfad links sagt bereits "HomePI / Einstellungen". Am Telefon
    // stand das Wort sonst zweimal in einer Zeile.
    zeige(null, "/einstellungen");

    expect(await screen.findByRole("link", { name: "Anmelden" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Einstellungen" })).not.toBeInTheDocument();
  });

  it("wirbt auf der Anmeldeseite nicht für die Anmeldeseite", async () => {
    zeige(null, "/anmelden");

    await waitFor(() =>
      expect(screen.queryByRole("link", { name: "Anmelden" })).not.toBeInTheDocument(),
    );
  });

  it("zeigt nichts, solange unklar ist, wer angemeldet ist", () => {
    // Sonst blitzt bei jedem Seitenaufruf kurz "Anmelden" auf.
    vi.spyOn(api, "holeIch").mockReturnValue(new Promise(() => {}));
    render(
      <MemoryRouter>
        <AnmeldungProvider>
          <Benutzerleiste />
        </AnmeldungProvider>
      </MemoryRouter>,
    );

    expect(screen.queryByRole("link", { name: "Anmelden" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Konto von Prüfer/ }),
    ).not.toBeInTheDocument();
  });

  it("trägt das Abmelden nicht dauerhaft in der Kopfzeile", async () => {
    // Es ist die seltenste Handlung dieser Oberflaeche und stand als Knopf
    // dauerhaft neben einer, die man staendig braucht. Jetzt liegt es im
    // Kontomenü - einen Klick entfernt, aber nicht im Weg.
    zeige(TESTBENUTZER);
    await screen.findByRole("button", { name: /Konto von Prüfer/ });

    expect(screen.queryByRole("button", { name: "Abmelden" })).not.toBeInTheDocument();
  });
});
