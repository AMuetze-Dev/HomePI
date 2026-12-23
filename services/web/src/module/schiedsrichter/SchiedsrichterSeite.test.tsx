import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { SchiedsrichterSeite } from "./SchiedsrichterSeite";
import { ABRECHNUNG, STRECKEN, VORGABEN, auftrag, ueberblick } from "./testdaten";

beforeEach(() => {
  vi.spyOn(api, "ladeVorgaben").mockResolvedValue(VORGABEN);
  vi.spyOn(api, "ladeStrecken").mockResolvedValue(STRECKEN);
  vi.spyOn(api, "berechne").mockResolvedValue(ABRECHNUNG);
  vi.spyOn(api, "holeSpiele").mockResolvedValue(auftrag());
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Schiri-Quittung", () => {
  it("zeigt zuerst einen Ladehinweis", () => {
    vi.spyOn(api, "ladeUeberblick").mockReturnValue(new Promise(() => {}));
    render(<SchiedsrichterSeite />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("zeigt einen Ladefehler wörtlich", async () => {
    vi.spyOn(api, "ladeUeberblick").mockRejectedValue(new ApiError("Nicht erlaubt", 403));
    render(<SchiedsrichterSeite />);
    expect(await screen.findByText("Nicht erlaubt")).toBeInTheDocument();
  });

  it("bittet ohne Zugang um die DFBnet-Kennung", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ zugang: null, spiele: [] }),
    );
    render(<SchiedsrichterSeite />);
    expect(
      await screen.findByRole("heading", { name: "DFBnet verbinden" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Verbinden und Spiele holen" }),
    ).toBeDisabled();
  });

  it("verbindet und zeigt danach den Abruf", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ zugang: null, spiele: [] }),
    );
    vi.spyOn(api, "setzeZugang").mockResolvedValue(
      ueberblick({
        spiele: [],
        spiele_geholt: null,
        auftrag: auftrag({ zustand: "angefordert", fortschritt: 0 }),
      }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SchiedsrichterSeite />);

    await userEvent.type(await screen.findByLabelText("Benutzerkennung"), "sr-123");
    await userEvent.type(screen.getByLabelText("Passwort"), "geheim");
    await userEvent.click(
      screen.getByRole("button", { name: "Verbinden und Spiele holen" }),
    );

    expect(api.setzeZugang).toHaveBeenCalledWith("sr-123", "geheim");
    expect(await screen.findByRole("list", { name: "Ablauf" })).toBeInTheDocument();
    expect(screen.getByText("Bei DFBnet anmelden")).toBeInTheDocument();
  });

  it("behält die Eingabe, wenn der Zugang abgelehnt wird", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ zugang: null, spiele: [] }),
    );
    vi.spyOn(api, "setzeZugang").mockRejectedValue(
      new ApiError("SCHIEDSRICHTER_SCHLUESSEL ist nicht gesetzt.", 503),
    );
    render(<SchiedsrichterSeite />);

    await userEvent.type(await screen.findByLabelText("Benutzerkennung"), "sr-123");
    await userEvent.type(screen.getByLabelText("Passwort"), "geheim");
    await userEvent.click(
      screen.getByRole("button", { name: "Verbinden und Spiele holen" }),
    );

    expect(
      await screen.findByText("SCHIEDSRICHTER_SCHLUESSEL ist nicht gesetzt."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Benutzerkennung")).toHaveValue("sr-123");
  });

  it("listet die Spiele mit Gespann", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    render(<SchiedsrichterSeite />);
    expect(
      await screen.findByRole("button", {
        name: /Quittung für SG Gebergrund Goppeln gegen Dresdner SC 1898 2/,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("SR Max Muster · SRA1 Paul Probe")).toBeInTheDocument();
    expect(screen.getByText(/Stand DFBnet: gerade eben/)).toBeInTheDocument();
    expect(api.holeSpiele).not.toHaveBeenCalled();
  });

  it("holt eine alte Liste beim Öffnen von selbst neu", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ spiele_geholt: "2026-01-01T10:00:00Z" }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SchiedsrichterSeite />);
    expect(await screen.findByText("Hole die Spiele aus DFBnet …")).toBeInTheDocument();
    expect(api.holeSpiele).toHaveBeenCalledTimes(1);
    // Die alte Liste bleibt zu sehen, während geholt wird.
    expect(screen.getByRole("list", { name: "Spiele" })).toBeInTheDocument();
  });

  it("erklärt den Erstzustand ohne Spiele", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick({ spiele: [] }));
    render(<SchiedsrichterSeite />);
    expect(await screen.findByText("Keine Spiele")).toBeInTheDocument();
  });

  it("zeigt einen gescheiterten Abruf mit Grund", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        auftrag: auftrag({ zustand: "gescheitert", meldung: "Passwort falsch" }),
      }),
    );
    render(<SchiedsrichterSeite />);
    expect(
      await screen.findByText("Abruf gescheitert: Passwort falsch"),
    ).toBeInTheDocument();
  });

  it("warnt, wenn der Prüfdienst nicht abholt", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        pruefdienst: "still",
        auftrag: auftrag({ zustand: "angefordert", fortschritt: 0 }),
      }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SchiedsrichterSeite />);
    expect(await screen.findByText(/nicht gemeldet/)).toBeInTheDocument();
  });

  it("lädt nach dem Abruf die Liste neu", async () => {
    vi.spyOn(api, "ladeUeberblick")
      .mockResolvedValueOnce(ueberblick({ auftrag: auftrag() }))
      .mockResolvedValue(
        ueberblick({ auftrag: auftrag({ zustand: "fertig", fortschritt: 100 }) }),
      );
    vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
      auftrag({ zustand: "fertig", fortschritt: 100 }),
    );
    render(<SchiedsrichterSeite />);
    expect(await screen.findByRole("button", { name: "Läuft …" })).toBeDisabled();
    expect(
      await screen.findByRole("button", { name: "Neu holen" }, { timeout: 3000 }),
    ).toBeEnabled();
  });

  it("fordert auf Knopfdruck neu an und meldet Fehler wörtlich", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "holeSpiele").mockRejectedValue(
      new ApiError("Zuerst den DFBnet-Zugang hinterlegen.", 409),
    );
    render(<SchiedsrichterSeite />);
    await userEvent.click(await screen.findByRole("button", { name: "Neu holen" }));
    expect(
      await screen.findByText("Zuerst den DFBnet-Zugang hinterlegen."),
    ).toBeInTheDocument();
  });

  it("entfernt den Zugang erst nach Rückfrage", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "loescheZugang").mockResolvedValue(undefined);
    render(<SchiedsrichterSeite />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Zugang entfernen" }),
    );
    const rueckfrage = screen.getByRole("alertdialog", {
      name: "DFBnet-Zugang löschen?",
    });
    await userEvent.click(within(rueckfrage).getByRole("button", { name: "Abbrechen" }));
    expect(api.loescheZugang).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Zugang entfernen" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", {
        name: "Zugang löschen",
      }),
    );
    expect(api.loescheZugang).toHaveBeenCalledTimes(1);
  });

  it("ändert den Zugang mit vorgegebener Kennung und behält die Liste", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick({ zugang: "sr-123" }));
    vi.spyOn(api, "loescheZugang");
    vi.spyOn(api, "setzeZugang").mockResolvedValue(
      ueberblick({
        zugang: "sr-123",
        auftrag: auftrag({ zustand: "angefordert", fortschritt: 0 }),
      }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SchiedsrichterSeite />);

    await userEvent.click(await screen.findByRole("button", { name: "Zugang ändern" }));
    expect(
      screen.getByRole("heading", { name: "DFBnet-Zugang ändern" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Benutzerkennung")).toHaveValue("sr-123");
    expect(screen.getByLabelText("Passwort")).toHaveValue("");

    await userEvent.type(screen.getByLabelText("Passwort"), "neu-geheim");
    await userEvent.click(
      screen.getByRole("button", { name: "Speichern und Spiele holen" }),
    );

    expect(api.setzeZugang).toHaveBeenCalledWith("sr-123", "neu-geheim");
    expect(await screen.findByRole("list", { name: "Spiele" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Ablauf" })).toBeInTheDocument();
    expect(api.loescheZugang).not.toHaveBeenCalled();
  });

  it("bricht das Ändern ab, ohne etwas zu speichern", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "setzeZugang");
    render(<SchiedsrichterSeite />);

    await userEvent.click(await screen.findByRole("button", { name: "Zugang ändern" }));
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));

    expect(await screen.findByRole("list", { name: "Spiele" })).toBeInTheDocument();
    expect(api.setzeZugang).not.toHaveBeenCalled();
  });

  it("öffnet die Quittung und kommt zurück", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    render(<SchiedsrichterSeite />);
    await userEvent.click(
      await screen.findByRole("button", { name: /Quittung für SG Gebergrund/ }),
    );
    expect(
      await screen.findByRole("heading", {
        name: "SG Gebergrund Goppeln – Dresdner SC 1898 2",
      }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "← Alle Spiele" }));
    expect(await screen.findByRole("list", { name: "Spiele" })).toBeInTheDocument();
  });
});
