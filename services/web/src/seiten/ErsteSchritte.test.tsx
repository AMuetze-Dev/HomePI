import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../api/anmeldung";
import * as verwaltung from "../module/verwaltung/api";
import { mitAnmeldung, TESTBENUTZER } from "../testhilfen";
import { ErsteSchritte } from "./ErsteSchritte";

/**
 * Was der Betreiber nach der Einrichtung als Nächstes tut.
 *
 * Im Rundgang am 03.12.2026 sah er danach nur Quiz, Turnier und Verwaltung -
 * und suchte die übrigen Anwendungen. Dass er sich die Rechte selbst gibt,
 * stand nirgends. Es gibt keinen globalen Administrator, also muss er es tun;
 * aber er soll es erfahren.
 */

const BETREIBER: Benutzer = {
  ...TESTBENUTZER,
  name: "betreiber",
  rechte: { verwaltung: "verwalter" },
};

function konto(name: string): verwaltung.Konto {
  return {
    id: name,
    name,
    anzeigename: name,
    aktiv: true,
    rechte: {},
    angelegt: null,
    verwalter: false,
    passwort_wechseln: false,
  };
}

function zeige(benutzer: Benutzer, konten: verwaltung.Konto[] = [konto("betreiber")]) {
  vi.spyOn(verwaltung, "ladeKonten").mockResolvedValue(konten);
  render(<MemoryRouter>{mitAnmeldung(<ErsteSchritte />, benutzer)}</MemoryRouter>);
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Erste Schritte", () => {
  it("nennt dem frischen Betreiber beide Schritte, keiner erledigt", async () => {
    zeige(BETREIBER);

    const karte = await screen.findByRole("region", { name: "Erste Schritte" });
    const schritte = within(karte).getAllByRole("listitem");
    expect(schritte[0]).toHaveTextContent(/Rechte/);
    expect(schritte[0]).not.toHaveTextContent(/erledigt/);
    expect(schritte[1]).toHaveTextContent(/Konten/);
    expect(within(karte).getAllByRole("link")[0]).toHaveAttribute(
      "href",
      "/modul/verwaltung",
    );
  });

  it("hakt die Rechte ab, sobald er welche für eine Anwendung hat", async () => {
    zeige({
      ...BETREIBER,
      rechte: { verwaltung: "verwalter", haushaltsbuch: "verwalter" },
    });

    const karte = await screen.findByRole("region", { name: "Erste Schritte" });
    expect(within(karte).getAllByRole("listitem")[0]).toHaveTextContent(/erledigt/);
  });

  it("verschwindet, wenn beides getan ist", async () => {
    zeige({ ...BETREIBER, rechte: { verwaltung: "verwalter", quiz: "nutzer" } }, [
      konto("betreiber"),
      konto("mama"),
    ]);

    // Erst warten, bis die Konten da sind - davor steht die Karte ohnehin nicht.
    await vi.waitFor(() => expect(verwaltung.ladeKonten).toHaveBeenCalled());
    expect(
      screen.queryByRole("region", { name: "Erste Schritte" }),
    ).not.toBeInTheDocument();
  });

  it("gibt es nur für den, der die Verwaltung bedient", () => {
    zeige({ ...TESTBENUTZER, rechte: { haushaltsbuch: "nutzer" } });

    expect(
      screen.queryByRole("region", { name: "Erste Schritte" }),
    ).not.toBeInTheDocument();
    expect(verwaltung.ladeKonten).not.toHaveBeenCalled();
  });

  it("lässt sich ausblenden und bleibt es", async () => {
    zeige(BETREIBER);

    await userEvent.click(await screen.findByRole("button", { name: "Ausblenden" }));

    expect(
      screen.queryByRole("region", { name: "Erste Schritte" }),
    ).not.toBeInTheDocument();
    expect(localStorage.getItem("homepi.erste-schritte")).toBe("aus");
  });
});
