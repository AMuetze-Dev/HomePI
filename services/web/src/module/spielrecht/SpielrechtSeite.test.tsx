import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { SpielrechtSeite } from "./SpielrechtSeite";
import { ERGEBNIS, GEGNER, auftrag, mannschaft, spiel, ueberblick } from "./testdaten";

// Fester Tag, sonst wandert das Beispielspiel mit dem Kalender zu den früheren.
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 11, 9, 12, 0));
});

afterEach(() => {
  vi.useRealTimers();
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
    vi.spyOn(api, "holeSpiele").mockResolvedValue(auftrag({ art: "spiele" }));
    vi.spyOn(api, "ladeAuftrag").mockReturnValue(new Promise(() => {}));
    render(<SpielrechtSeite />);
    expect(await screen.findByText("Noch kein Spiel")).toBeInTheDocument();
    expect(
      screen.getByText(/Hol die Spiele deiner Mannschaft aus DFBnet/),
    ).toBeInTheDocument();
    // Holen ist der Weg, einmal und als Hauptknopf - der Link ist der Ausweg.
    const holen = screen.getAllByRole("button", { name: "Spiele aus DFBnet holen" });
    expect(holen).toHaveLength(1);
    await userEvent.click(holen[0]!);
    expect(api.holeSpiele).toHaveBeenCalledWith("m1");
    expect(
      screen.getByRole("button", { name: "Spiel per Link hinzufügen" }),
    ).toBeInTheDocument();
  });

  it("entfernt den Zugang erst nach Rückfrage", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    vi.spyOn(api, "loescheZugang").mockResolvedValue(undefined);
    render(<SpielrechtSeite />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Zugang entfernen" }),
    );
    const rueckfrage = screen.getByRole("alertdialog", {
      name: "DFBnet-Zugang löschen?",
    });
    expect(rueckfrage).toHaveTextContent("Mannschaften und Spiele bleiben.");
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

  it("nennt in der Spielliste, wie viele nicht spielen dürfen", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ spiele: [spiel({ pruefung: ERGEBNIS })] }),
    );
    render(<SpielrechtSeite />);
    expect(await screen.findByText("1 nicht spielberechtigt")).toBeInTheDocument();
  });

  it("führt nach einem Verstoß zurück zum Spielbericht in DFBnet", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({ spiele: [spiel({ pruefung: ERGEBNIS })] }),
    );
    render(<SpielrechtSeite />);
    const link = await screen.findByRole("link", { name: /In DFBnet öffnen/ });
    expect(link).toHaveAttribute(
      "href",
      "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/02ABCDEFGH000000VS5489B3VUJG7ER9",
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", expect.stringContaining("noopener"));
    expect(
      screen.getByText("Aufstellung in DFBnet ändern, dann neu prüfen."),
    ).toBeInTheDocument();
  });

  it("legt vergangene Spiele zusammen und eingeklappt ans Ende", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
      ueberblick({
        spiele: [spiel({ id: "s0", datum: "2026-12-02", gast: "TSV Alt" }), spiel()],
      }),
    );
    render(<SpielrechtSeite />);
    const frueher = await screen.findByText("Frühere Spiele (1)");
    expect(screen.getByText(/FC Beispiel/)).toBeVisible();
    expect(screen.getByText(/TSV Alt/)).not.toBeVisible();
    await userEvent.click(frueher);
    expect(screen.getByText(/TSV Alt/)).toBeVisible();
  });

  describe("Gegenprüfung", () => {
    const GESPIELT = spiel({ datum: "2026-12-06" });

    async function oeffneGespieltes(mehr: Parameters<typeof ueberblick>[0] = {}) {
      vi.spyOn(api, "ladeUeberblick").mockResolvedValue(
        ueberblick({ spiele: [GESPIELT], naechste: {}, ...mehr }),
      );
      render(<SpielrechtSeite />);
      await userEvent.click(await screen.findByText("Frühere Spiele (1)"));
      await userEvent.click(screen.getByText(/FC Beispiel/));
    }

    it("gibt es nicht vor dem Spiel", async () => {
      vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
      render(<SpielrechtSeite />);
      expect(
        await screen.findByRole("button", { name: "Aufstellung prüfen" }),
      ).toBeInTheDocument();
      expect(
        screen.queryByRole("button", { name: "Gegner prüfen" }),
      ).not.toBeInTheDocument();
    });

    it("startet nach dem Spiel auf Knopfdruck und zeigt den Fortschritt", async () => {
      vi.spyOn(api, "pruefeGegner").mockResolvedValue(
        auftrag({ art: "gegner", schritt: "Einsätze der Saison lesen" }),
      );
      await oeffneGespieltes();
      await userEvent.click(screen.getByRole("button", { name: "Gegner prüfen" }));

      expect(api.pruefeGegner).toHaveBeenCalledWith("s1");
      expect(await screen.findByText("Einsätze der Saison lesen")).toBeInTheDocument();
      // Die eigene Prüfung läuft nicht.
      expect(screen.getByRole("button", { name: "Aufstellung prüfen" })).toBeEnabled();
    });

    it("zeigt das Ergebnis getrennt von der eigenen Prüfung", async () => {
      await oeffneGespieltes({
        spiele: [{ ...GESPIELT, pruefung: ERGEBNIS, gegner: GEGNER }],
      });
      const gegner = screen.getByRole("region", { name: "Gegner" });
      expect(within(gegner).getByText("Uwe Fremd")).toBeInTheDocument();
      expect(within(gegner).queryByText("Tom Krüger")).not.toBeInTheDocument();
      expect(
        within(gegner).getByRole("button", { name: "Gegner neu prüfen" }),
      ).toBeInTheDocument();
    });

    it("zeigt den Grund wörtlich, wenn sie scheitert", async () => {
      await oeffneGespieltes({
        auftraege: [
          auftrag({
            art: "gegner",
            zustand: "gescheitert",
            meldung: "DFBnet gibt die Aufstellung des Gegners nicht frei.",
          }),
        ],
      });
      expect(
        screen.getByText(/DFBnet gibt die Aufstellung des Gegners nicht frei\./),
      ).toBeInTheDocument();
    });
  });

  it("legt eine weitere Mannschaft von unten an, nicht aus dem Kopf", async () => {
    vi.spyOn(api, "ladeUeberblick").mockResolvedValue(ueberblick());
    render(<SpielrechtSeite />);
    await userEvent.click(
      await screen.findByRole("button", { name: "Weitere Mannschaft anlegen" }),
    );
    expect(
      screen.getByRole("heading", { name: "Mannschaft anlegen" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Weitere Mannschaft anlegen" }),
    ).not.toBeInTheDocument();
  });
});
