import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { ErgebnisseTafel } from "./ErgebnisseTafel";
import * as api from "./api";

function staffel(rest: Partial<api.Staffel> = {}): api.Staffel {
  return {
    id: "s1",
    name: "Stadtliga C",
    altersklasse: "maenner",
    spielklasse: "3.Kreisliga (C)",
    saison: "26/27",
    spieltage: 0,
    sportgericht: "",
    aktiv: true,
    ...rest,
  };
}

function werte(rest: Partial<api.Auswertung> = {}): api.Auswertung {
  return {
    befunde: 0,
    offen: 0,
    spiele: 0,
    abgehakt: 0,
    vorgaenge: 0,
    nach_schwere: [],
    nach_regel: [],
    nach_mannschaft: [],
    nach_monat: [],
    ...rest,
  };
}

const GEFUELLT = werte({
  befunde: 5,
  offen: 2,
  spiele: 3,
  abgehakt: 1,
  nach_schwere: [
    { name: "kritisch", anzahl: 1, offen: 1 },
    { name: "warnung", anzahl: 0, offen: 0 },
    { name: "hinweis", anzahl: 4, offen: 1 },
  ],
  nach_regel: [{ name: "spielerfoto_fehlt", anzahl: 4, offen: 1 }],
  nach_mannschaft: [{ name: "SG Gittersee", anzahl: 3, offen: 2 }],
  nach_monat: [{ name: "2026-09", anzahl: 5, offen: 2 }],
});

beforeEach(() => {
  vi.spyOn(api, "ladeAlleBefunde").mockResolvedValue([]);
  vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue([]);
});

const KARTEN: api.MannschaftKarten[] = [
  {
    mannschaft: "SG Weixdorf 3",
    gelb: 5,
    gelbrot: 1,
    rot: 0,
    spieler: [
      {
        person: "Lesch, Bastian",
        pass_nr: "P-1",
        gelb: 4,
        gelbrot: 0,
        rot: 0,
        vorwarnung: true,
      },
      {
        person: "Schipp, Tino",
        pass_nr: "P-2",
        gelb: 1,
        gelbrot: 1,
        rot: 0,
        vorwarnung: false,
      },
    ],
  },
];

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Die Statistik", () => {
  it("zeigt die Bilanz der Saison", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    const bilanz = await screen.findByRole("list", { name: "Bilanz" });
    expect(within(bilanz).getByText("Spiele")).toBeInTheDocument();
    expect(within(bilanz).getByText("noch offen")).toBeInTheDocument();
  });

  it("sagt beim leeren Stand, woher die Zahlen kämen", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    expect(await screen.findByText("Noch nichts ausgewertet")).toBeInTheDocument();
  });

  it("zeigt ohne ein einziges Spiel keine Reihe Nullen", async () => {
    // Vier große Nullen über dem Leerzustand sahen aus wie ein Ergebnis -
    // „null Befunde" ist eine gute Nachricht, „noch nichts gelesen" nicht.
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    await screen.findByText("Noch nichts ausgewertet");
    expect(screen.queryByRole("list", { name: "Bilanz" })).not.toBeInTheDocument();
  });

  it("gruppiert nach Schwere, Regel, Mannschaft und Monat", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    expect(await screen.findByRole("list", { name: "Nach Schwere" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Nach Regel" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Nach Mannschaft" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Im Verlauf" })).toBeInTheDocument();
  });

  it("zeigt auch die Schwere mit null", async () => {
    // „Keine Warnungen" ist eine Aussage. Eine fehlende Zeile ist keine.
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    const gruppe = await screen.findByRole("list", { name: "Nach Schwere" });
    const warnung = within(gruppe).getByText("Warnung").closest("li")!;
    expect(within(warnung).getByText("0")).toBeInTheDocument();
  });

  it("nennt neben der Zahl, wie viel davon offen ist", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    const gruppe = await screen.findByRole("list", { name: "Nach Mannschaft" });
    expect(within(gruppe).getByText(/\(2 offen\)/)).toBeInTheDocument();
  });

  it("schreibt den Monat aus", async () => {
    // "2026-09" liest niemand als September.
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    const verlauf = await screen.findByRole("list", { name: "Im Verlauf" });
    expect(within(verlauf).getByText("September 2026")).toBeInTheDocument();
  });

  it("filtert nach Staffel", async () => {
    const laden = vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    render(<ErgebnisseTafel staffeln={[staffel(), staffel({ id: "s2", name: "D" })]} />);
    await screen.findByText("Noch nichts ausgewertet");

    await userEvent.selectOptions(screen.getByLabelText("Staffel"), "s2");

    await waitFor(() => expect(laden).toHaveBeenLastCalledWith("s2", expect.anything()));
  });

  it("heißt Statistik", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Statistik" }),
    ).toBeInTheDocument();
  });

  it("zählt die Karten je Mannschaft", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue(KARTEN);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    const liste = await screen.findByRole("list", { name: "Karten je Mannschaft" });
    const zeile = within(liste).getByRole("button", { name: /SG Weixdorf 3/ });
    expect(within(zeile).getByText("5")).toBeInTheDocument();
  });

  it("klappt bis zum Spieler auf und warnt vor der fünften Gelben", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue(KARTEN);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    await userEvent.click(await screen.findByRole("button", { name: /SG Weixdorf 3/ }));

    const spieler = await screen.findByRole("list", { name: "Karten in SG Weixdorf 3" });
    const lesch = within(spieler).getByText("Lesch, Bastian").closest("li");
    expect(lesch).not.toBeNull();
    expect(within(lesch!).getByText("nächste Gelbe sperrt")).toBeInTheDocument();
  });

  it("sagt ohne Karten, woher sie kämen", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    expect(await screen.findByText(/Noch keine Karten erfasst/)).toBeInTheDocument();
  });

  it("holt die Karten der Saison nach", async () => {
    // Wer mitten in der Saison umsteigt oder einen Tag Ausfall hatte, verlor
    // die Karten davor (30.11.2026).
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    const anfordern = vi
      .spyOn(api, "fordereAuftragAn")
      .mockResolvedValue({ id: "a1" } as api.Auftrag);
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    await waitFor(() => expect(anfordern).toHaveBeenCalledWith("karten", undefined));
    expect(await screen.findByText(/Steht unter „Prüflauf“/)).toBeInTheDocument();
  });

  it("holt nur die gewählte Staffel nach", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    const anfordern = vi
      .spyOn(api, "fordereAuftragAn")
      .mockResolvedValue({ id: "a1" } as api.Auftrag);
    render(<ErgebnisseTafel staffeln={[staffel(), staffel({ id: "s2", name: "D" })]} />);
    await screen.findByText("Noch nichts ausgewertet");
    await userEvent.selectOptions(screen.getByLabelText("Staffel"), "s2");

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    await waitFor(() => expect(anfordern).toHaveBeenCalledWith("karten", "s2"));
  });

  it("zeigt die Meldung, wenn das Anfordern scheitert", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
    vi.spyOn(api, "fordereAuftragAn").mockRejectedValue(
      new ApiError("Es läuft schon ein Auftrag", 409),
    );
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    expect(await screen.findByText("Es läuft schon ein Auftrag")).toBeInTheDocument();
  });

  it("zeigt einen Ladefehler statt leerer Zahlen", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockRejectedValue(new ApiError("kein Zugriff", 403));
    render(<ErgebnisseTafel staffeln={[staffel()]} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("kein Zugriff");
  });
});
