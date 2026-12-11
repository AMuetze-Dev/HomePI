import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import type { Planer, Simulation } from "./api";
import { SpielrechtSeite } from "./SpielrechtSeite";
import { auftrag, planer, simulation } from "./testdaten";

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 11, 9, 12, 0));
  vi.spyOn(api, "verwerfeSimulation").mockResolvedValue();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

function zeige(daten: Planer = planer(), ergebnis: Simulation = simulation()) {
  vi.spyOn(api, "ladePlaner").mockResolvedValue(daten);
  vi.spyOn(api, "starteSimulation").mockResolvedValue(
    auftrag({ id: "x1", art: "simulation", zustand: "angefordert" }),
  );
  vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
    auftrag({ id: "x1", art: "simulation", zustand: "fertig" }),
  );
  vi.spyOn(api, "ladeSimulation").mockResolvedValue(ergebnis);
  render(
    <MemoryRouter>
      <SpielrechtSeite unterseite="kaderplaner" />
    </MemoryRouter>,
  );
}

async function waehle(name: string) {
  await userEvent.selectOptions(await screen.findByLabelText("Spieler"), name);
}

describe("Kaderplaner", () => {
  it("zeigt einen Ladefehler wörtlich", async () => {
    vi.spyOn(api, "ladePlaner").mockRejectedValue(new ApiError("Nicht erlaubt", 403));
    render(
      <MemoryRouter>
        <SpielrechtSeite unterseite="kaderplaner" />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Nicht erlaubt")).toBeInTheDocument();
  });

  it("schickt ohne DFBnet-Zugang zur Prüfung", async () => {
    zeige(planer({ zugang: false, mannschaften: [], spieler: [], spiele: [] }));
    expect(await screen.findByText("Zuerst DFBnet verbinden")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Zur Prüfung" })).toBeInTheDocument();
  });

  it("schickt ohne Mannschaft zur Prüfung", async () => {
    zeige(planer({ mannschaften: [], spieler: [], spiele: [] }));
    expect(await screen.findByText("Noch keine Mannschaft")).toBeInTheDocument();
  });

  it("holt zuerst die Spielerliste", async () => {
    const ohne = planer({
      mannschaften: planer().mannschaften.map((m) => ({ ...m, kader: null })),
      spieler: [],
    });
    zeige(ohne);
    vi.spyOn(api, "holeSpielerlisten").mockResolvedValue({
      ...ohne,
      mannschaften: ohne.mannschaften.map((m) => ({
        ...m,
        auftrag: auftrag({ art: "kader", mannschaft_id: m.id }),
      })),
    });

    await userEvent.click(
      await screen.findByRole("button", { name: "Spielerliste holen" }),
    );

    expect(await screen.findAllByRole("progressbar")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Spielerliste holen" })).toBeNull();
  });

  it("zeigt nach dem Holen die Spieler", async () => {
    const laeuft = planer({
      spieler: [],
      mannschaften: planer().mannschaften.map((m) => ({
        ...m,
        kader: null,
        auftrag: auftrag({ art: "kader", mannschaft_id: m.id }),
      })),
    });
    vi.spyOn(api, "ladePlaner").mockResolvedValueOnce(laeuft).mockResolvedValue(planer());
    render(
      <MemoryRouter>
        <SpielrechtSeite unterseite="kaderplaner" />
      </MemoryRouter>,
    );

    expect(
      await screen.findByLabelText("Spieler", {}, { timeout: 4000 }),
    ).toBeInTheDocument();
  });

  it("nennt den Grund, wenn das Holen scheitert", async () => {
    const [eine, andere] = planer().mannschaften;
    zeige(
      planer({
        mannschaften: [
          eine!,
          {
            ...andere!,
            auftrag: auftrag({
              art: "kader",
              zustand: "gescheitert",
              meldung: "Kein Zugriff.",
            }),
          },
        ],
      }),
    );
    expect(
      await screen.findByText(/SV Musterstadt II.*Kein Zugriff\./),
    ).toBeInTheDocument();
  });

  it("sagt, was zu tun ist, bevor ein Spieler gewählt ist", async () => {
    zeige();
    expect(await screen.findByText(/Wähl einen Spieler/)).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(api.starteSimulation).not.toHaveBeenCalled();
  });

  it("zeigt die Spiele aller Mannschaften und rechnet sofort", async () => {
    zeige();
    await waehle("Krüger, Tom");

    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    expect(
      screen.getByRole("checkbox", {
        name: /Sa 12\.12\.2026.*SV Musterstadt – TSV Probe/,
      }),
    ).not.toBeChecked();
    await waitFor(() => expect(api.starteSimulation).toHaveBeenCalledWith("0101", []));
  });

  it("angehakt: was darf er, warum nicht, ab wann wieder", async () => {
    zeige();
    await waehle("Krüger, Tom");
    await userEvent.click(
      screen.getByRole("checkbox", { name: /SV Musterstadt – TSV Probe/ }),
    );

    await waitFor(() =>
      expect(api.starteSimulation).toHaveBeenLastCalledWith("0101", ["s0"]),
    );
    const unten = (await screen.findByText("darf nicht")).closest("li")!;
    expect(within(unten).getByText(/Spielte am 12\.12\.2026/)).toBeInTheDocument();
    expect(within(unten).getByText(/Frei ab Fr 18\.12\.2026/)).toBeInTheDocument();
    expect(within(unten).getByText(/Stammspieler bei/)).toBeInTheDocument();
    expect(screen.getByText("darf spielen")).toBeInTheDocument();
  });

  it("sagt je Mannschaft, ab wann er frei ist", async () => {
    zeige();
    await waehle("Krüger, Tom");

    const liste = await screen.findByRole("list", { name: "Frei ab" });
    const [oben, unten] = within(liste).getAllByRole("listitem");
    expect(oben).toHaveTextContent(/SV Musterstadt\s*keine Sperre/);
    expect(unten).toHaveTextContent(/SV Musterstadt II\s*ab Fr 18\.12\.2026/);
  });

  it("nicht absehbar heißt nicht absehbar", async () => {
    const fertig = simulation();
    zeige(
      planer(),
      simulation({
        spiele: fertig.spiele.map((s) => ({ ...s, frei_ab: null })),
        mannschaften: [{ mannschaft_id: "m1", frei_ab: null }],
      }),
    );
    await waehle("Krüger, Tom");

    const liste = await screen.findByRole("list", { name: "Frei ab" });
    expect(liste).toHaveTextContent(/in den nächsten zwei Wochen nicht/);
  });

  it("kennzeichnet U23", async () => {
    zeige(planer(), simulation({ u23: true }));
    await waehle("Krüger, Tom");
    expect(await screen.findByText("U23")).toBeInTheDocument();
  });

  it("ein anderer Spieler fängt von vorn an", async () => {
    zeige();
    await waehle("Krüger, Tom");
    await userEvent.click(screen.getByRole("checkbox", { name: /TSV Probe/ }));
    await waehle("Wolf, Jan");

    for (const haken of screen.getAllByRole("checkbox")) expect(haken).not.toBeChecked();
    await waitFor(() =>
      expect(api.starteSimulation).toHaveBeenLastCalledWith("0102", []),
    );
  });

  it("verwirft die Simulation, sobald sie gelesen ist", async () => {
    zeige();
    await waehle("Krüger, Tom");
    await waitFor(() => expect(api.verwerfeSimulation).toHaveBeenCalledWith("x1"));
  });

  it("sagt, warum das Rechnen scheiterte", async () => {
    zeige();
    vi.spyOn(api, "ladeAuftrag").mockResolvedValue(
      auftrag({ art: "simulation", zustand: "gescheitert", meldung: "Regel kaputt." }),
    );
    await waehle("Krüger, Tom");
    expect(await screen.findByText("Regel kaputt.")).toBeInTheDocument();
  });

  it("ohne Prüfdienst steht es da", async () => {
    zeige(planer({ pruefdienst: "still" }));
    expect(await screen.findByText(/Prüfdienst hat sich/)).toBeInTheDocument();
  });

  it("gibt die Hinweise weiter", async () => {
    zeige(planer({ hinweise: ["SV Musterstadt II: noch nicht bestätigt."] }));
    expect(await screen.findByText(/noch nicht bestätigt/)).toBeInTheDocument();
  });

  it("warnt, wenn seit dem Holen gespielt wurde", async () => {
    const [eine, andere] = planer().mannschaften;
    zeige(
      planer({
        mannschaften: [{ ...eine!, kader: { ...eine!.kader!, veraltet: true } }, andere!],
      }),
    );
    expect(await screen.findByText(/seitdem wurde gespielt/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Spielerliste neu holen" }),
    ).toBeInTheDocument();
  });

  it("ohne kommende Spiele steht es da", async () => {
    zeige(planer({ spiele: [] }));
    expect(await screen.findByText("Kein kommendes Spiel")).toBeInTheDocument();
  });
});
