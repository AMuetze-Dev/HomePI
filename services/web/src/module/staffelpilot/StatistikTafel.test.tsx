import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { StatistikTafel } from "./StatistikTafel";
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
    ohne_befund: 0,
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

function saison(rest: Partial<api.Saison> = {}): api.Saison {
  return {
    spiele: 0,
    mit_ergebnis: 0,
    tore: 0,
    gelb: 0,
    gelbrot: 0,
    rot: 0,
    heimsiege: 0,
    remis: 0,
    auswaertssiege: 0,
    ohne_karte: 0,
    torreichstes: null,
    hoechster_sieg: null,
    monate: [],
    abschnitte: [],
    mannschaften: [],
    staffeln: [],
    ...rest,
  };
}

const PARTIE = { datum: "2026-09-13", heim: "SG Gittersee", gast: "SV Fortschritt" };

const SAISON = saison({
  spiele: 4,
  mit_ergebnis: 4,
  tore: 10,
  gelb: 5,
  gelbrot: 1,
  heimsiege: 2,
  remis: 1,
  auswaertssiege: 1,
  ohne_karte: 1,
  torreichstes: { ...PARTIE, ergebnis: "4:3" },
  hoechster_sieg: { ...PARTIE, ergebnis: "3:0" },
  monate: [
    {
      monat: "2026-09",
      spiele: 4,
      mit_ergebnis: 4,
      tore: 10,
      gelb: 5,
      gelbrot: 1,
      rot: 0,
    },
  ],
  abschnitte: [{ wort: "76-90", gelb: 5, gelbrot: 1, rot: 0 }],
  mannschaften: [{ mannschaft: "SG Gittersee", spiele: 4, tore: 7, gegentore: 3 }],
});

beforeEach(() => {
  vi.spyOn(api, "ladeAlleBefunde").mockResolvedValue([]);
  vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue([]);
  vi.spyOn(api, "ladeSaison").mockResolvedValue(SAISON);
  vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT);
  vi.spyOn(api, "ladeRegeln").mockResolvedValue([]);
});

/** Die Ansichten wechselt man wie Segmente: ein Klick auf das Wort. */
async function ansicht(name: "Karten" | "Spiele" | "Befunde") {
  await userEvent.click(await screen.findByRole("radio", { name }));
}

const KARTEN: api.MannschaftKarten[] = [
  {
    mannschaft: "SG Weixdorf 3",
    gelb: 5,
    gelbrot: 1,
    rot: 0,
    spiele: 4,
    fairness: 8,
    spieler: [
      {
        person: "Lesch, Bastian",
        pass_nr: "P-1",
        gelb: 4,
        gelbrot: 0,
        rot: 0,
        verwarnungen: 4,
        vorwarnung: true,
      },
      {
        person: "Schipp, Tino",
        pass_nr: "P-2",
        gelb: 1,
        gelbrot: 1,
        rot: 0,
        verwarnungen: 0,
        vorwarnung: false,
      },
    ],
  },
];

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Die Statistik", () => {
  it("heißt Statistik und beginnt mit den Karten", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Statistik" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("list", { name: "Karten im Überblick" }),
    ).toBeInTheDocument();
  });

  it("zeigt ohne ein einziges Spiel keine Reihe Nullen", async () => {
    // Vier große Nullen über dem Leerzustand sahen aus wie ein Ergebnis -
    // „null Befunde" ist eine gute Nachricht, „noch nichts gelesen" nicht.
    vi.spyOn(api, "ladeSaison").mockResolvedValue(saison());
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    render(<StatistikTafel staffeln={[staffel()]} />);

    expect(await screen.findByText("Noch nichts ausgewertet")).toBeInTheDocument();
    expect(
      screen.queryByRole("list", { name: "Karten im Überblick" }),
    ).not.toBeInTheDocument();
  });

  it("filtert alle drei Abfragen nach Staffel", async () => {
    const abfragen = [
      vi.spyOn(api, "ladeSaison").mockResolvedValue(SAISON),
      vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue([]),
      vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(GEFUELLT),
    ];
    render(<StatistikTafel staffeln={[staffel(), staffel({ id: "s2", name: "D" })]} />);
    await screen.findByRole("list", { name: "Karten im Überblick" });

    await userEvent.selectOptions(screen.getByLabelText("Staffel"), "s2");

    for (const laden of abfragen) {
      await waitFor(() =>
        expect(laden).toHaveBeenLastCalledWith("s2", expect.anything()),
      );
    }
  });

  it("zeigt einen Ladefehler statt leerer Zahlen", async () => {
    vi.spyOn(api, "ladeSaison").mockRejectedValue(new ApiError("kein Zugriff", 403));
    render(<StatistikTafel staffeln={[staffel()]} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("kein Zugriff");
  });
});

describe("Die Karten", () => {
  beforeEach(() => {
    vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue(KARTEN);
  });

  it("zählt sie zusammen und je Spiel", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);

    const zahlen = await screen.findByRole("list", { name: "Karten im Überblick" });
    expect(within(zahlen).getByLabelText("6 Karten")).toBeInTheDocument();
    expect(within(zahlen).getByLabelText("1,5 je Spiel")).toBeInTheDocument();
    expect(within(zahlen).getByLabelText("1 Platzverweise")).toBeInTheDocument();
  });

  it("sagt zu jeder Zahl, was sie zählt", async () => {
    // Am Telefon fehlt der Spaltenkopf, und „5 · 1 · 0" sagt nichts.
    render(<StatistikTafel staffeln={[staffel()]} />);

    const zeile = await screen.findByRole("button", { name: /SG Weixdorf 3/ });
    expect(zeile).toHaveAccessibleName(/4 Spiele/);
    expect(zeile).toHaveAccessibleName(/5 Gelb/);
    expect(zeile).toHaveAccessibleName(/1 Gelb-Rot/);
    expect(zeile).toHaveAccessibleName(/8 Fairnesspunkte/);
  });

  it("nennt vorn, wer beim nächsten Mal gesperrt ist", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);

    const liste = await screen.findByRole("list", { name: "Nächste Gelbe sperrt" });
    expect(within(liste).getByText("Lesch, Bastian")).toBeInTheDocument();
    expect(within(liste).queryByText("Schipp, Tino")).not.toBeInTheDocument();
  });

  it("klappt bis zum Spieler auf und sagt, wie weit es zur Sperre ist", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);

    await userEvent.click(await screen.findByRole("button", { name: /SG Weixdorf 3/ }));

    const spieler = await screen.findByRole("list", { name: "Karten in SG Weixdorf 3" });
    const lesch = within(spieler).getByText("Lesch, Bastian").closest("li")!;
    expect(within(lesch).getByText("nächste Gelbe")).toBeInTheDocument();
    const schipp = within(spieler).getByText("Schipp, Tino").closest("li")!;
    expect(within(schipp).getByText("noch 5 Gelbe")).toBeInTheDocument();
  });

  it("sortiert auf Wunsch nach Fairness je Spiel", async () => {
    const zeile = KARTEN[0]!;
    vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue([
      zeile,
      { ...zeile, mannschaft: "SV Fair", gelb: 1, gelbrot: 0, fairness: 1 },
    ]);
    render(<StatistikTafel staffeln={[staffel()]} />);
    const liste = await screen.findByRole("list", { name: "Karten je Mannschaft" });
    expect(within(liste).getAllByRole("button")[0]).toHaveAccessibleName(/SG Weixdorf 3/);

    await userEvent.click(screen.getByRole("radio", { name: "Fairste" }));

    expect(within(liste).getAllByRole("button")[0]).toHaveAccessibleName(/SV Fair/);
  });

  it("beginnt eine lange Liste mit den ersten zehn", async () => {
    vi.spyOn(api, "ladeKartenstatistik").mockResolvedValue(
      Array.from({ length: 28 }, (_, i) => ({
        ...KARTEN[0]!,
        mannschaft: `Mannschaft ${i + 1}`,
      })),
    );
    render(<StatistikTafel staffeln={[staffel()]} />);
    const liste = await screen.findByRole("list", { name: "Karten je Mannschaft" });
    expect(within(liste).getAllByRole("button")).toHaveLength(10);

    await userEvent.click(screen.getByRole("button", { name: "Alle 28 zeigen" }));

    expect(within(liste).getAllByRole("button")).toHaveLength(28);
  });

  it("zeigt Monat und Spielminute", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);

    const monate = await screen.findByRole("list", { name: "Karten je Monat" });
    expect(
      within(monate).getByLabelText("September 2026: 5 Gelb, 1 Platzverweise, 4 Spiele"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("list", { name: "Karten nach Spielminute" }),
    ).toBeInTheDocument();
  });

  it("sagt ohne Karten, woher sie kämen", async () => {
    vi.spyOn(api, "ladeSaison").mockResolvedValue(saison({ spiele: 4 }));
    render(<StatistikTafel staffeln={[staffel()]} />);

    expect(await screen.findByText(/Noch keine Karten erfasst/)).toBeInTheDocument();
  });

  it("holt die Karten der Saison nach", async () => {
    // Wer mitten in der Saison umsteigt oder einen Tag Ausfall hatte, verlor
    // die Karten davor (30.11.2026).
    const anfordern = vi
      .spyOn(api, "fordereAuftragAn")
      .mockResolvedValue({ id: "a1" } as api.Auftrag);
    render(<StatistikTafel staffeln={[staffel()]} />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    await waitFor(() => expect(anfordern).toHaveBeenCalledWith("karten", undefined));
    expect(await screen.findByText(/Steht unter „Prüflauf“/)).toBeInTheDocument();
  });

  it("holt nur die gewählte Staffel nach, auch ohne ein Spiel", async () => {
    vi.spyOn(api, "ladeSaison").mockResolvedValue(saison());
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(werte());
    const anfordern = vi
      .spyOn(api, "fordereAuftragAn")
      .mockResolvedValue({ id: "a1" } as api.Auftrag);
    render(<StatistikTafel staffeln={[staffel(), staffel({ id: "s2", name: "D" })]} />);
    await screen.findByText("Noch nichts ausgewertet");
    await userEvent.selectOptions(screen.getByLabelText("Staffel"), "s2");

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    await waitFor(() => expect(anfordern).toHaveBeenCalledWith("karten", "s2"));
  });

  it("zeigt die Meldung, wenn das Anfordern scheitert", async () => {
    vi.spyOn(api, "fordereAuftragAn").mockRejectedValue(
      new ApiError("Es läuft schon ein Auftrag", 409),
    );
    render(<StatistikTafel staffeln={[staffel()]} />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Karten der Saison nachholen" }),
    );

    expect(await screen.findByText("Es läuft schon ein Auftrag")).toBeInTheDocument();
  });
});

describe("Die Spiele", () => {
  it("zeigt Tore, Ausgang und die herausragenden Spiele", async () => {
    render(<StatistikTafel staffeln={[staffel()]} />);
    await screen.findByRole("list", { name: "Karten im Überblick" });
    await ansicht("Spiele");

    const zahlen = screen.getByRole("list", { name: "Spiele im Überblick" });
    expect(within(zahlen).getByLabelText("2,5 Tore je Spiel")).toBeInTheDocument();
    expect(within(zahlen).getByLabelText("4:3 Meiste Tore")).toBeInTheDocument();
    expect(within(zahlen).getByLabelText("3:0 Höchster Sieg")).toBeInTheDocument();

    const ausgang = screen.getByRole("list", { name: "Ausgang der Spiele" });
    const heim = within(ausgang).getByText("Heimsiege").closest("li")!;
    expect(heim).toHaveTextContent("50 %");

    const tore = screen.getByRole("list", { name: "Tore je Mannschaft" });
    expect(within(tore).getByRole("listitem")).toHaveTextContent(/7 Tore.*3 Gegentore/);
  });

  it("vergleicht Staffeln erst, wenn es mehrere sind", async () => {
    const zeile = { ...SAISON.monate[0]!, befunde: 2 };
    render(<StatistikTafel staffeln={[staffel()]} />);
    await screen.findByRole("list", { name: "Karten im Überblick" });
    await ansicht("Spiele");
    expect(
      screen.queryByRole("list", { name: "Staffeln im Vergleich" }),
    ).not.toBeInTheDocument();

    vi.spyOn(api, "ladeSaison").mockResolvedValue({
      ...SAISON,
      staffeln: [
        { ...zeile, staffel: "B" },
        { ...zeile, staffel: "C" },
      ],
    });
    render(<StatistikTafel staffeln={[staffel()]} />);
    const wahl = await screen.findAllByRole("radio", { name: "Spiele" });
    await userEvent.click(wahl[1]!);

    const liste = await screen.findByRole("list", { name: "Staffeln im Vergleich" });
    expect(within(liste).getAllByRole("listitem")).toHaveLength(2);
  });

  it("erfindet ohne Ergebnis keinen Durchschnitt", async () => {
    vi.spyOn(api, "ladeSaison").mockResolvedValue(saison({ spiele: 2 }));
    render(<StatistikTafel staffeln={[staffel()]} />);
    await screen.findByText(/Noch keine Karten erfasst/);
    await ansicht("Spiele");

    expect(screen.getByText("Noch kein Ergebnis")).toBeInTheDocument();
  });
});

describe("Die Befunde", () => {
  async function oeffnen() {
    render(<StatistikTafel staffeln={[staffel()]} />);
    await screen.findByRole("list", { name: "Karten im Überblick" });
    await ansicht("Befunde");
  }

  it("gruppiert nach Schwere, Regel, Mannschaft und Monat", async () => {
    await oeffnen();

    expect(screen.getByRole("list", { name: "Nach Schwere" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Nach Regel" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Nach Mannschaft" })).toBeInTheDocument();
    // "2026-09" liest niemand als September.
    const verlauf = screen.getByRole("list", { name: "Im Verlauf" });
    expect(
      within(verlauf).getByLabelText("September 2026: 5 Befunde, 2 offen"),
    ).toBeInTheDocument();
  });

  it("zeigt auch die Schwere mit null", async () => {
    // „Keine Warnungen" ist eine Aussage. Eine fehlende Zeile ist keine.
    await oeffnen();

    const gruppe = screen.getByRole("list", { name: "Nach Schwere" });
    const warnung = within(gruppe).getByText("Warnung").closest("li")!;
    expect(within(warnung).getByText("0")).toBeInTheDocument();
  });

  it("nennt neben der Zahl, wie viel davon offen ist", async () => {
    await oeffnen();

    const gruppe = screen.getByRole("list", { name: "Nach Mannschaft" });
    expect(within(gruppe).getByText(/2 offen/)).toBeInTheDocument();
  });

  it("nennt die Regel beim Namen statt beim Schlüssel", async () => {
    vi.spyOn(api, "ladeRegeln").mockResolvedValue([
      { schluessel: "spielerfoto_fehlt", name: "Spielerfoto fehlt" } as api.Regel,
    ]);
    await oeffnen();

    const gruppe = screen.getByRole("list", { name: "Nach Regel" });
    expect(await within(gruppe).findByText("Spielerfoto fehlt")).toBeInTheDocument();
    expect(within(gruppe).queryByText("spielerfoto_fehlt")).not.toBeInTheDocument();
  });

  it("macht aus null Befunden eine gute Nachricht", async () => {
    vi.spyOn(api, "ladeErgebnisse").mockResolvedValue(
      werte({ spiele: 4, ohne_befund: 4 }),
    );
    await oeffnen();

    expect(screen.getByText("Keine Befunde")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Nach Schwere" })).not.toBeInTheDocument();
  });
});
