import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { Quittung } from "./Quittung";
import { ABRECHNUNG, SPIEL, STRECKEN, VORGABEN } from "./testdaten";

function letzteEingabe(): api.QuittungEingabe {
  const aufrufe = vi.mocked(api.berechne).mock.calls;
  return aufrufe[aufrufe.length - 1]?.[0] as api.QuittungEingabe;
}

function karte(name: RegExp) {
  return within(screen.getByRole("region", { name }));
}

beforeEach(() => {
  vi.spyOn(api, "ladeVorgaben").mockResolvedValue(VORGABEN);
  vi.spyOn(api, "ladeStrecken").mockResolvedValue(STRECKEN);
  vi.spyOn(api, "berechne").mockResolvedValue(ABRECHNUNG);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Quittung", () => {
  it("wartet nur auf die Vorgaben, nicht auf die Strecken", async () => {
    vi.spyOn(api, "ladeStrecken").mockReturnValue(new Promise(() => {}));
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    expect(
      await screen.findByRole("region", { name: /Schiedsrichter Max Muster/ }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("wird gerechnet …").length).toBeGreaterThan(0);
  });

  it("füllt Fahrpreis und Fahrschein aus der Strecke und rechnet im Backend", async () => {
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    const sr = await screen.findByRole("region", {
      name: /Schiedsrichter Max Muster/,
    });
    await waitFor(() =>
      expect(within(sr).getByLabelText("Fahrpreis hin und zurück (€)")).toHaveValue(
        "7,20",
      ),
    );
    expect(within(sr).getByText(/29 Min. Fahrt, 1 Tarifzone/)).toBeInTheDocument();
    await waitFor(() => expect(letzteEingabe().personen[0]?.oepnv_betrag).toBe("7.20"));
    expect(await screen.findByText("62,20 €")).toBeInTheDocument();
    expect(within(sr).getByText("37,20 €")).toBeInTheDocument();
  });

  it("sagt, wenn die Strecken nicht gerechnet werden konnten", async () => {
    vi.spyOn(api, "ladeStrecken").mockRejectedValue(new ApiError("Interner Fehler", 500));
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    expect(
      await screen.findByText(/Fahrtkosten konnten nicht gerechnet werden/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Interner Fehler/)).toBeInTheDocument();
  });

  it("nimmt Spesen aus der Tabelle", async () => {
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    await screen.findByRole("region", { name: /Assistent 1/ });
    expect(karte(/Assistent 1/).getByLabelText("Spesen (€)")).toHaveValue("25");
    expect(screen.getByText(/Spesen nach SVFD-Tabelle/)).toBeInTheDocument();
  });

  it("warnt, wenn die Spielklasse keinen Spesensatz hat", async () => {
    vi.spyOn(api, "ladeVorgaben").mockResolvedValue({
      ...VORGABEN,
      km_abrechnung: true,
      spesen: null,
    });
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    expect(await screen.findByText(/kein Satz in der SVFD-Tabelle/)).toBeInTheDocument();
    await waitFor(() =>
      expect(
        karte(/Schiedsrichter Max/).getByLabelText("Kilometer hin und zurück"),
      ).toHaveValue("21"),
    );
  });

  it("macht aus dem Assistenten einen Mitfahrer beim Schiedsrichter", async () => {
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    await screen.findByRole("region", { name: /Schiedsrichter Max/ });

    // Ohne Fahrer gibt es niemanden zum Mitfahren.
    await userEvent.click(karte(/Assistent 1/).getByRole("radio", { name: "Mitfahrer" }));
    expect(
      karte(/Assistent 1/).getByText(/Niemand im Gespann fährt selbst/),
    ).toBeInTheDocument();

    await userEvent.click(
      karte(/Schiedsrichter Max/).getByRole("radio", { name: "Pkw" }),
    );
    expect(
      karte(/Schiedsrichter Max/).getByLabelText("Kilometer hin und zurück"),
    ).toHaveValue("21");

    expect(karte(/Assistent 1/).getByRole("radio", { name: "SR" })).toBeChecked();
    await waitFor(() =>
      expect(letzteEingabe().personen[1]).toMatchObject({
        verkehrsmittel: "mitfahrer",
        mitfahrt_bei: "SR",
      }),
    );
  });

  it("überschreibt Fahrtkosten von Hand und kann zurück", async () => {
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    const sr = await screen.findByRole("region", { name: /Schiedsrichter Max/ });
    await screen.findByText("62,20 €");
    const feld = within(sr).getByLabelText("Fahrtkosten (€)");
    await userEvent.clear(feld);
    await userEvent.type(feld, "9,90");
    await waitFor(() =>
      expect(letzteEingabe().personen[0]?.fahrtkosten_von_hand).toBe("9.90"),
    );
    await userEvent.click(
      within(sr).getByRole("button", { name: "Fahrtkosten wieder rechnen lassen" }),
    );
    await waitFor(() =>
      expect(letzteEingabe().personen[0]?.fahrtkosten_von_hand).toBeNull(),
    );
  });

  it("zeigt einen Rechenfehler wörtlich und sperrt das PDF", async () => {
    vi.spyOn(api, "berechne").mockRejectedValue(
      new ApiError("SRA1 fährt mit - aber bei wem?", 422),
    );
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    expect(await screen.findByText("SRA1 fährt mit - aber bei wem?")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "PDF herunterladen" })).toBeDisabled();
  });

  it("lädt das PDF herunter", async () => {
    vi.spyOn(api, "quittungPdf").mockResolvedValue(
      new Blob(["%PDF"], { type: "application/pdf" }),
    );
    const erzeugt = vi.fn(() => "blob:quittung");
    Object.assign(URL, { createObjectURL: erzeugt, revokeObjectURL: vi.fn() });
    const geklickt = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => {});
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    await screen.findByText("62,20 €");

    await userEvent.click(screen.getByRole("button", { name: "PDF herunterladen" }));

    await waitFor(() => expect(geklickt).toHaveBeenCalled());
    expect(api.quittungPdf).toHaveBeenCalledWith(
      expect.objectContaining({
        kopf: expect.objectContaining({ heim: "SG Gebergrund Goppeln" }),
      }),
    );
  });

  it("meldet einen PDF-Fehler wörtlich", async () => {
    vi.spyOn(api, "quittungPdf").mockRejectedValue(
      new ApiError("Der Vordruck hat diese Felder nicht (mehr)", 500),
    );
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    await screen.findByText("62,20 €");
    await userEvent.click(screen.getByRole("button", { name: "PDF herunterladen" }));
    expect(
      await screen.findByText("Der Vordruck hat diese Felder nicht (mehr)"),
    ).toBeInTheDocument();
  });

  it("lässt Kopf, Anschrift und Sätze ändern", async () => {
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    await screen.findByText("62,20 €");
    await userEvent.click(screen.getByText("Weitere Angaben auf der Quittung"));
    await userEvent.clear(screen.getByLabelText("Ort und Datum"));
    await userEvent.type(screen.getByLabelText("Ort und Datum"), "Radebeul, 07.12.2026");
    await userEvent.clear(screen.getByLabelText("Satz Fahrer (€ je km)"));
    await userEvent.type(screen.getByLabelText("Satz Fahrer (€ je km)"), "0,35");
    const sr = karte(/Schiedsrichter Max/);
    await userEvent.click(sr.getByText("Name und Anschrift ändern"));
    await userEvent.type(sr.getByLabelText("Straße"), "a");
    await waitFor(() => {
      const e = letzteEingabe();
      expect(e.kopf.ort_und_datum).toBe("Radebeul, 07.12.2026");
      expect(e.saetze.fahrer_km).toBe("0.35");
      expect(e.personen[0]?.strasse).toBe("A-Str. 1a");
    });
  });

  it("zeigt einen Ladefehler der Vorgaben", async () => {
    vi.spyOn(api, "ladeVorgaben").mockRejectedValue(
      new ApiError("Dieses Spiel gibt es nicht (mehr).", 404),
    );
    render(<Quittung spiel={SPIEL} onZurueck={() => {}} />);
    expect(
      await screen.findByText("Dieses Spiel gibt es nicht (mehr)."),
    ).toBeInTheDocument();
  });
});
