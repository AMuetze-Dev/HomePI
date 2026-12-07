import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { SpielrechtSeite } from "./SpielrechtSeite";
import { ERGEBNIS, auftrag, mannschaft, spiel, ueberblick } from "./testdaten";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Spielrechtsprüfung", () => {
  it("zeigt zuerst einen Ladehinweis", () => {
    vi.spyOn(api, "ladeUeberblick").mockReturnValue(new Promise(() => {}));
    render(<SpielrechtSeite />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("zeigt einen Ladefehler wörtlich", async () => {
    vi.spyOn(api, "ladeUeberblick").mockRejectedValue(new ApiError("Nicht erlaubt", 403));
    render(<SpielrechtSeite />);
    expect(await screen.findByText("Nicht erlaubt")).toBeInTheDocument();
  });

  it("erklärt beim ersten Besuch die drei Schritte und fragt nach dem Zugang", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ zugang: null, mannschaften: [], spiele: [], naechste: {} }),
    );
    render(<SpielrechtSeite />);
    expect(
      await screen.findByRole("heading", { name: "DFBnet verbinden" }),
    ).toBeInTheDocument();
    const schritte = screen.getByRole("list", { name: "So geht es" });
    expect(within(schritte).getAllByRole("listitem")).toHaveLength(3);
    expect(screen.getByRole("button", { name: "Zugang speichern" })).toBeDisabled();
  });

  it("behält die Eingabe, wenn der Zugang abgelehnt wird", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ zugang: null, mannschaften: [], spiele: [] }),
    );
    vi.spyOn(api, "setzeZugang").mockRejectedValue(
      new ApiError("SPIELRECHT_SCHLUESSEL ist nicht gesetzt.", 503),
    );
    render(<SpielrechtSeite />);
    await userEvent.type(await screen.findByLabelText("Benutzerkennung"), "verein-1");
    await userEvent.type(screen.getByLabelText("Passwort"), "geheim");
    await userEvent.click(screen.getByRole("button", { name: "Zugang speichern" }));

    expect(api.setzeZugang).toHaveBeenCalledWith("verein-1", "geheim");
    expect(
      await screen.findByText("SPIELRECHT_SCHLUESSEL ist nicht gesetzt."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Benutzerkennung")).toHaveValue("verein-1");
  });

  it("bittet ohne Mannschaft darum, eine anzulegen - Jugend ist noch gesperrt", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ mannschaften: [], spiele: [], naechste: {} }),
    );
    vi.spyOn(api, "legeMannschaftAn").mockResolvedValue(mannschaft());
    render(<SpielrechtSeite />);

    expect(await screen.findByText("Noch keine Mannschaft")).toBeInTheDocument();
    await userEvent.click(
      screen.getAllByRole("button", { name: "Mannschaft anlegen" })[0]!,
    );
    expect(screen.getByRole("option", { name: /A-Junioren/ })).toBeDisabled();

    await userEvent.type(
      screen.getByLabelText("Name, genau wie in DFBnet"),
      "SV Musterstadt II",
    );
    await userEvent.type(screen.getByLabelText("Spieltage der Saison"), "26");
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(api.legeMannschaftAn).toHaveBeenCalledWith({
      name: "SV Musterstadt II",
      altersklasse: "herren",
      spieltage: 26,
    });
  });

  it("behält die Eingabe, wenn die Mannschaft abgelehnt wird", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ mannschaften: [], spiele: [], naechste: {} }),
    );
    vi.spyOn(api, "legeMannschaftAn").mockRejectedValue(
      new ApiError("Diese Mannschaft gibt es hier schon.", 409),
    );
    render(<SpielrechtSeite />);
    await userEvent.click(
      (await screen.findAllByRole("button", { name: "Mannschaft anlegen" }))[0]!,
    );
    await userEvent.type(screen.getByLabelText("Name, genau wie in DFBnet"), "SV M");
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));
    expect(
      await screen.findByText("Diese Mannschaft gibt es hier schon."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Name, genau wie in DFBnet")).toHaveValue("SV M");
  });

  it("trennt mehrere Mannschaften: jede zeigt nur ihre Spiele", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        mannschaften: [
          mannschaft(),
          mannschaft({ id: "m2", name: "SV Musterstadt Ü32" }),
        ],
        spiele: [
          spiel(),
          spiel({
            id: "s2",
            mannschaft_id: "m2",
            heim: "SV Musterstadt Ü32",
            gast: "TSV Alt",
          }),
        ],
        naechste: { m1: "s1", m2: "s2" },
      }),
    );
    render(<SpielrechtSeite />);

    const wahl = await screen.findByRole("radiogroup", { name: "Mannschaft" });
    expect(screen.getByText(/FC Beispiel/)).toBeInTheDocument();
    expect(screen.queryByText(/TSV Alt/)).not.toBeInTheDocument();

    await userEvent.click(within(wahl).getByLabelText("SV Musterstadt Ü32"));
    expect(screen.getByText(/TSV Alt/)).toBeInTheDocument();
    expect(screen.queryByText(/FC Beispiel/)).not.toBeInTheDocument();
  });

  it("lässt die höheren Mannschaften bestätigen, bevor sie zählen", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        mannschaften: [
          mannschaft({
            hoehere: [],
            hoehere_bestaetigt: false,
            vorschlag: ["SV Musterstadt"],
          }),
        ],
      }),
    );
    vi.spyOn(api, "aendereMannschaft").mockResolvedValue(mannschaft());
    render(<SpielrechtSeite />);

    expect(
      await screen.findByRole("heading", { name: "Höhere Mannschaften bestätigen" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Höhere Mannschaften" })).toHaveTextContent(
      "SV Musterstadt",
    );
    await userEvent.type(
      screen.getByLabelText("Weitere höhere Mannschaft"),
      "SV Musterstadt III",
    );
    await userEvent.click(screen.getByRole("button", { name: "Hinzufügen" }));
    await userEvent.click(screen.getByRole("button", { name: "So stimmt es" }));

    expect(api.aendereMannschaft).toHaveBeenCalledWith("m1", {
      hoehere: ["SV Musterstadt", "SV Musterstadt III"],
      hoehere_bestaetigt: true,
    });
  });

  it("übernimmt den Vorschlag der ersten Prüfung in die Bestätigung", async () => {
    const ohne = mannschaft({ hoehere: [], hoehere_bestaetigt: false, vorschlag: [] });
    vi.spyOn(api, "ladeUeberblick")
      .mockResolvedValueOnce(ueberblick({ mannschaften: [ohne], auftraege: [auftrag()] }))
      .mockResolvedValue(
        ueberblick({
          mannschaften: [{ ...ohne, vorschlag: ["SV Musterstadt"] }],
          auftraege: [auftrag({ zustand: "fertig", fortschritt: 100 })],
        }),
      );
    vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
      auftrag({ zustand: "fertig", fortschritt: 100 }),
    );
    render(<SpielrechtSeite />);
    expect(await screen.findByText("Noch keine eingetragen.")).toBeInTheDocument();
    expect(
      await screen.findByRole("list", { name: "Höhere Mannschaften" }, { timeout: 3000 }),
    ).toHaveTextContent("SV Musterstadt");
  });

  it("öffnet das nächste Spiel und prüft es auf Knopfdruck mit sichtbarem Fortschritt", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "pruefeSpiel").mockResolvedValue(auftrag({ zustand: "angefordert" }));
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SpielrechtSeite />);

    expect(await screen.findByText("Nächstes Spiel")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Aufstellung prüfen" }));

    expect(api.pruefeSpiel).toHaveBeenCalledWith("s1");
    const ablauf = await screen.findByRole("list", { name: "Ablauf" });
    expect(within(ablauf).getByText("Aufstellung aus DFBnet holen")).toBeInTheDocument();
  });

  it("zeigt den laufenden Schritt des Prüfdienstes", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        auftraege: [auftrag({ schritt: "Einsätze der Saison lesen", fortschritt: 60 })],
      }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SpielrechtSeite />);
    expect(await screen.findByText("Einsätze der Saison lesen")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "60");
    expect(screen.getByRole("button", { name: "Prüfung läuft …" })).toBeDisabled();
  });

  it("lädt nach dem Ende der Prüfung neu und zeigt das Ergebnis", async () => {
    vi.spyOn(api, "ladeUeberblick")
      .mockResolvedValueOnce(ueberblick({ auftraege: [auftrag()] }))
      .mockResolvedValue(
        ueberblick({
          spiele: [spiel({ pruefung: ERGEBNIS })],
          auftraege: [auftrag({ zustand: "fertig", fortschritt: 100 })],
        }),
      );
    vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
      auftrag({ zustand: "fertig", fortschritt: 100 }),
    );
    render(<SpielrechtSeite />);
    expect(
      await screen.findByText(ERGEBNIS.zusammenfassung, {}, { timeout: 3000 }),
    ).toBeInTheDocument();
  });

  it("zeigt eine gescheiterte Prüfung mit dem Grund wörtlich", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        auftraege: [
          auftrag({
            zustand: "gescheitert",
            meldung: "DFBnet hat die Anmeldung nicht angenommen.",
          }),
        ],
      }),
    );
    render(<SpielrechtSeite />);
    expect(
      await screen.findByText(/DFBnet hat die Anmeldung nicht angenommen\./),
    ).toBeInTheDocument();
  });

  it("warnt, wenn der Prüfdienst nicht abholt", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        pruefdienst: "still",
        auftraege: [auftrag({ zustand: "angefordert" })],
      }),
    );
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SpielrechtSeite />);
    expect(await screen.findByText(/nicht gemeldet/)).toBeInTheDocument();
  });

  it("fügt ein Spiel über seinen Link hinzu und behält ihn bei einem Fehler", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "fuegeSpielHinzu").mockRejectedValue(
      new ApiError("In diesem Link steht keine Spielkennung.", 422),
    );
    render(<SpielrechtSeite />);
    await userEvent.click(
      await screen.findByRole("button", { name: "Spiel per Link hinzufügen" }),
    );
    await userEvent.type(
      screen.getByLabelText("Link aus der Spielbericht-App"),
      "quatsch",
    );
    await userEvent.click(screen.getByRole("button", { name: "Hinzufügen" }));

    expect(api.fuegeSpielHinzu).toHaveBeenCalledWith("m1", "quatsch");
    expect(
      await screen.findByText("In diesem Link steht keine Spielkennung."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Link aus der Spielbericht-App")).toHaveValue("quatsch");
  });

  it("holt die Spiele der Mannschaft und meldet Fehler wörtlich", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "holeSpiele").mockRejectedValue(
      new ApiError("Zuerst den DFBnet-Zugang hinterlegen.", 409),
    );
    render(<SpielrechtSeite />);
    await userEvent.click(
      await screen.findByRole("button", { name: "Spiele aus DFBnet holen" }),
    );
    expect(api.holeSpiele).toHaveBeenCalledWith("m1");
    expect(
      await screen.findByText("Zuerst den DFBnet-Zugang hinterlegen."),
    ).toBeInTheDocument();
  });

  it("erklärt den Erstzustand ohne Spiele", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ spiele: [], naechste: {} }),
    );
    render(<SpielrechtSeite />);
    expect(await screen.findByText("Noch kein Spiel")).toBeInTheDocument();
  });

  it("entfernt den Zugang erst nach Rückfrage", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "loescheZugang").mockResolvedValue(undefined);
    vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<SpielrechtSeite />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Zugang entfernen" }),
    );
    expect(api.loescheZugang).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Zugang entfernen" }));
    expect(api.loescheZugang).toHaveBeenCalledTimes(1);
  });
});
