import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { StaffelpilotSeite } from "./StaffelpilotSeite";

const HEIM = "SG Gittersee";
const GAST = "SV Fortschritt";

function auftrag(rest: Partial<api.Auftrag> = {}): api.Auftrag {
  return {
    id: "a1",
    art: "einsaetze",
    staffel_id: null,
    referenz: "m1:gast",
    zustand: "angefordert",
    schritt: "",
    fortschritt: 0,
    gepruefte: 0,
    befunde: 0,
    meldung: "",
    gestartet_am: null,
    beendet_am: null,
    angelegt: "2026-12-10T10:00:00Z",
    protokoll: [],
    vor_dir: 0,
    pruefdienst: "bereit",
    ...rest,
  };
}

beforeEach(() => {
  vi.spyOn(api, "ladeStaffeln").mockResolvedValue([
    {
      id: "s1",
      name: "Stadtliga C",
      altersklasse: "maenner",
      spielklasse: "3.Kreisliga (C)",
      saison: "26/27",
      spieltage: 0,
      sportgericht: "",
      aktiv: true,
    },
  ]);
  vi.spyOn(api, "ladeWarteschlange").mockResolvedValue([
    {
      id: "m1",
      dfbnet_id: "M-1",
      datum: "2026-09-13",
      heim: HEIM,
      gast: GAST,
      ergebnis: "2 : 1",
      abgehakt: false,
      offene_befunde: 0,
      kritische_befunde: 0,
      faellig: true,
    },
  ]);
  vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue({
    spiele: 1,
    offen: 1,
    abgehakt: 0,
    befunde_offen: 0,
    befunde_kritisch: 0,
    staffeln_aktiv: 1,
    vorgaenge_entwurf: 0,
  });
  vi.spyOn(api, "ladeEinrichtung").mockResolvedValue({
    schritt: "fertig",
    zugang: true,
    staffeln: 1,
    erledigt: true,
    schluessel_vorhanden: true,
  });
  vi.spyOn(api, "ladeEinsatzuebersichten").mockResolvedValue([]);
  vi.spyOn(api, "fordereEinsatzuebersichtAn").mockResolvedValue(auftrag());
  vi.spyOn(api, "ladeAuftrag").mockResolvedValue(auftrag());
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

async function reihe(): Promise<HTMLElement> {
  render(
    <MemoryRouter initialEntries={["/modul/staffelpilot/spiele"]}>
      <StaffelpilotSeite unterseite="spiele" />
    </MemoryRouter>,
  );
  return screen.findByRole("button", { name: new RegExp(`${HEIM} – ${GAST}`) });
}

async function rechtsklick(): Promise<HTMLElement> {
  fireEvent.contextMenu(await reihe(), { clientX: 40, clientY: 60 });
  return screen.findByRole("group", { name: `Einsatzübersicht zu ${HEIM} – ${GAST}` });
}

describe("Das Menü zum Spiel", () => {
  it("steht nicht da, solange niemand danach fragt", async () => {
    await reihe();

    expect(screen.queryByText(/einsatzübersicht/i)).not.toBeInTheDocument();
  });

  it("geht mit einem Rechtsklick auf und nennt beide Mannschaften", async () => {
    const menue = await rechtsklick();

    expect(
      within(menue).getByRole("button", { name: `Für ${HEIM} erstellen` }),
    ).toBeInTheDocument();
    expect(
      within(menue).getByRole("button", { name: `Für ${GAST} erstellen` }),
    ).toBeInTheDocument();
  });

  it("ersetzt das Menü des Browsers und klappt die Reihe nicht auf", async () => {
    const ziel = await reihe();
    const lade = vi.spyOn(api, "ladeSpiel");

    // false: preventDefault wurde gerufen.
    expect(fireEvent.contextMenu(ziel)).toBe(false);
    expect(lade).not.toHaveBeenCalled();
  });

  it("nimmt den Fokus und gibt ihn mit Escape zurück", async () => {
    const menue = await rechtsklick();
    expect(
      within(menue).getByRole("button", { name: `Für ${HEIM} erstellen` }),
    ).toHaveFocus();

    await userEvent.keyboard("{Escape}");

    expect(menue).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: new RegExp(`${HEIM} – ${GAST}`) }),
    ).toHaveFocus();
  });

  it("geht bei einem Klick daneben zu", async () => {
    const menue = await rechtsklick();

    await userEvent.click(document.body);

    expect(menue).not.toBeInTheDocument();
  });

  it("bietet ein vorhandenes PDF zum Öffnen an", async () => {
    vi.spyOn(api, "ladeEinsatzuebersichten").mockResolvedValue([
      { seite: "gast", mannschaft: GAST, erstellt: "2026-12-09T09:00:00Z" },
    ]);
    const menue = await rechtsklick();

    const verweis = await within(menue).findByRole("link", {
      name: `Für ${GAST} öffnen (Stand 09.12.2026)`,
    });

    expect(verweis).toHaveAttribute(
      "href",
      expect.stringContaining("/spiele/m1/einsatzuebersicht/gast.pdf"),
    );
    expect(
      within(menue).getByRole("button", { name: `Für ${GAST} neu erstellen` }),
    ).toBeInTheDocument();
  });

  it("funktioniert auch, wenn die Nachfrage nach vorhandenen scheitert", async () => {
    vi.spyOn(api, "ladeEinsatzuebersichten").mockRejectedValue(new Error("weg"));

    const menue = await rechtsklick();

    expect(within(menue).getAllByRole("button")).toHaveLength(2);
  });
});

describe("Eine Einsatzübersicht erstellen", () => {
  async function erstellen() {
    const menue = await rechtsklick();
    await userEvent.click(
      within(menue).getByRole("button", { name: `Für ${GAST} erstellen` }),
    );
  }

  it("fordert sie für die gewählte Mannschaft an und schließt das Menü", async () => {
    await erstellen();

    expect(api.fordereEinsatzuebersichtAn).toHaveBeenCalledWith("m1", "gast");
    expect(screen.queryByRole("group", { name: /Einsatzübersicht zu/ })).toBeNull();
  });

  it("zeigt, wie weit sie ist", async () => {
    vi.spyOn(api, "fordereEinsatzuebersichtAn").mockResolvedValue(
      auftrag({
        zustand: "laeuft",
        fortschritt: 45,
        schritt: "Lese die Einsätze: 7 von 16 Spielern",
      }),
    );

    await erstellen();

    const stand = await screen.findByRole("status", { name: "Einsatzübersicht" });
    expect(stand).toHaveTextContent(GAST);
    expect(stand).toHaveTextContent("45 %");
    expect(stand).toHaveTextContent("7 von 16 Spielern");
  });

  it("sagt, wenn der Prüfdienst nicht da ist", async () => {
    vi.spyOn(api, "fordereEinsatzuebersichtAn").mockResolvedValue(
      auftrag({ pruefdienst: "still" }),
    );

    await erstellen();

    expect(await screen.findByText(/meldet sich nicht/)).toBeInTheDocument();
  });

  it("bietet das fertige PDF an", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
      auftrag({ zustand: "fertig", meldung: `Einsatzübersicht ${GAST} erstellt` }),
    );
    const bediener = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const menue = await rechtsklick();
    await bediener.click(
      within(menue).getByRole("button", { name: `Für ${GAST} erstellen` }),
    );

    await act(() => vi.advanceTimersByTimeAsync(2500));

    const verweis = await screen.findByRole("link", { name: "PDF öffnen" });
    expect(verweis).toHaveAttribute(
      "href",
      expect.stringContaining("/spiele/m1/einsatzuebersicht/gast.pdf"),
    );
    expect(verweis).toHaveAttribute("target", "_blank");
    expect(screen.getByText(`Einsatzübersicht ${GAST} erstellt`)).toBeInTheDocument();

    // Fertig heisst fertig: danach fragt niemand mehr nach.
    const rufe = vi.mocked(api.ladeAuftrag).mock.calls.length;
    await act(() => vi.advanceTimersByTimeAsync(6000));
    expect(api.ladeAuftrag).toHaveBeenCalledTimes(rufe);
  });

  it("nennt den Grund, wenn sie scheitert, und lässt es noch einmal versuchen", async () => {
    vi.spyOn(api, "fordereEinsatzuebersichtAn").mockResolvedValue(
      auftrag({ zustand: "gescheitert", meldung: "Das Spiel steht nicht in DFBnet" }),
    );

    await erstellen();

    expect(await screen.findByText(/steht nicht in DFBnet/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Noch einmal" }));
    await waitFor(() => {
      expect(api.fordereEinsatzuebersichtAn).toHaveBeenCalledTimes(2);
    });
  });

  it("zeigt eine Absage des Servers wörtlich", async () => {
    vi.spyOn(api, "fordereEinsatzuebersichtAn").mockRejectedValue(
      new ApiError("Es läuft schon ein Auftrag", 409),
    );

    await erstellen();

    expect(await screen.findByText("Es läuft schon ein Auftrag")).toBeInTheDocument();
  });

  it("lässt sich wegklicken", async () => {
    await erstellen();

    await userEvent.click(await screen.findByRole("button", { name: "Ausblenden" }));

    expect(screen.queryByRole("status", { name: "Einsatzübersicht" })).toBeNull();
  });
});
