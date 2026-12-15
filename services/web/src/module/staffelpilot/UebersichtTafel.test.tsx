import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { UebersichtTafel } from "./UebersichtTafel";
import * as api from "./api";

function uebersicht(rest: Partial<api.Zusammenfassung> = {}): api.Zusammenfassung {
  return {
    spiele: 3,
    offen: 2,
    abgehakt: 1,
    befunde_offen: 4,
    befunde_kritisch: 1,
    staffeln_aktiv: 1,
    vorgaenge_entwurf: 0,
    ...rest,
  };
}

function stand(rest: Partial<api.UebertragungStand> = {}): api.UebertragungStand {
  return {
    pausiert: true,
    offen: 0,
    laeuft: 0,
    fertig: 0,
    fehler: 0,
    selbst: 0,
    fehlerhafte: [],
    ...rest,
  };
}

beforeEach(() => {
  vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue(uebersicht());
  vi.spyOn(api, "ladeOffenenAuftrag").mockResolvedValue(null);
  vi.spyOn(api, "ladeUebertragung").mockResolvedValue(stand());
});

afterEach(() => {
  vi.restoreAllMocks();
});

/**
 * Seit dem 30.11.2026 eine Startseite und keine zweite Spielprüfung:
 * gearbeitet wird in der Spielprüfung, gezählt in der Statistik. Hier steht,
 * wohin es geht -- und in einer Zeile, ob etwas wartet.
 */
describe("Die Übersicht als Startseite", () => {
  it("trägt den Namen des Artefakts als Überschrift", async () => {
    render(<UebersichtTafel onWechsel={() => {}} />);

    expect(
      await screen.findByRole("heading", { level: 1, name: "StaffelPilot" }),
    ).toBeInTheDocument();
  });

  it.each([
    ["Spielprüfung", "spiele"],
    ["Prüflauf", "prueflauf"],
    ["Statistik", "statistik"],
    ["Vorgänge", "vorgaenge"],
    ["Regeln", "regeln"],
    ["Leitfaden", "leitfaden"],
  ])("führt zu %s", async (wort, ziel) => {
    const gehe = vi.fn();
    render(<UebersichtTafel onWechsel={gehe} />);

    const wege = await screen.findByRole("list", { name: "Wohin" });
    await userEvent.click(
      Array.from(wege.querySelectorAll("button")).find((b) =>
        b.textContent?.startsWith(wort),
      )!,
    );

    expect(gehe).toHaveBeenCalledWith(ziel);
  });

  it("sagt in einer Zeile, was wartet", async () => {
    const gehe = vi.fn();
    render(<UebersichtTafel onWechsel={gehe} />);

    await userEvent.click(
      await screen.findByRole("button", { name: /2 Spielberichte warten auf dich/ }),
    );

    expect(gehe).toHaveBeenCalledWith("spiele");
  });

  it("sagt es auch, wenn nichts wartet", async () => {
    vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue(uebersicht({ offen: 0 }));
    render(<UebersichtTafel onWechsel={() => {}} />);

    expect(await screen.findByText(/Nichts zu prüfen/)).toBeInTheDocument();
  });

  it("zeigt nicht mehr die Zahlenreihe der Spielprüfung", async () => {
    render(<UebersichtTafel onWechsel={() => {}} />);
    await screen.findByRole("list", { name: "Wohin" });

    expect(screen.queryByRole("list", { name: "Überblick" })).toBeNull();
    expect(screen.queryByRole("list", { name: "Als Nächstes" })).toBeNull();
  });

  it("nennt einen laufenden Auftrag", async () => {
    vi.spyOn(api, "ladeOffenenAuftrag").mockResolvedValue({
      id: "a1",
      art: "pruflauf",
      staffel_id: null,
      referenz: "",
      zustand: "laeuft",
      schritt: "Prüfe M-1",
      fortschritt: 40,
      gepruefte: 3,
      befunde: 1,
      meldung: "",
      protokoll: [],
      vor_dir: 0,
      pruefdienst: "bereit",
      gestartet_am: "2026-09-19T10:00:00Z",
      beendet_am: null,
      angelegt: "2026-09-19T10:00:00Z",
    });
    render(<UebersichtTafel onWechsel={() => {}} />);

    expect(await screen.findByText(/Prüflauf läuft · 40 %/)).toBeInTheDocument();
  });

  it("sagt es, wenn eine Übertragung festhängt", async () => {
    vi.spyOn(api, "ladeUebertragung").mockResolvedValue(stand({ fehler: 2 }));
    render(<UebersichtTafel onWechsel={() => {}} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(/2 Übertragungen sind/);
  });

  it("sagt ohne Staffel, was zuerst zu tun ist, und bietet den Leitfaden an", async () => {
    vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue(
      uebersicht({ staffeln_aktiv: 0 }),
    );
    const gehe = vi.fn();
    render(<UebersichtTafel onWechsel={gehe} />);

    expect(await screen.findByText("Keine aktive Staffel")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Leitfaden lesen" }));
    expect(gehe).toHaveBeenCalledWith("leitfaden");
  });

  it("zeigt einen Ladefehler", async () => {
    vi.spyOn(api, "ladeZusammenfassung").mockRejectedValue(
      new ApiError("kein Zugriff", 403),
    );
    render(<UebersichtTafel onWechsel={() => {}} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("kein Zugriff");
  });
});
