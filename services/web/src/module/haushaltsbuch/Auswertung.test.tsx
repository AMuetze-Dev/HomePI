import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { mitAnmeldung, TESTBENUTZER } from "../../testhilfen";
import * as api from "./api";
import { HaushaltsbuchSeite } from "./HaushaltsbuchSeite";

/*
 * Was über den einzelnen Monat hinausgeht: Vorschläge für feste Posten,
 * das Jahr nebeneinander und die Statistik - alles im Überblick, Detailliert.
 */

const ESSEN = "44444444-4444-4444-4444-444444444444";
const MIETE = "55555555-5555-5555-5555-555555555555";
const GIRO = "77777777-7777-4777-8777-777777777777";
const GEMEINSAM = "33333333-3333-4333-8333-333333333333";

function zeige(seite: ReactElement) {
  return render(<MemoryRouter>{seite}</MemoryRouter>);
}

function alsNutzer(seite: ReactElement) {
  return render(
    <MemoryRouter>
      {mitAnmeldung(seite, { ...TESTBENUTZER, rechte: { haushaltsbuch: "nutzer" } })}
    </MemoryRouter>,
  );
}

function monatsstand(): api.Monatsstand {
  return {
    jahr: 2026,
    monat: 12,
    tag: 17,
    tage: 31,
    fortschritt: 55,
    hat_buchungen: true,
    zahlen: true,
    einnahmen_ist: "5800.00",
    einnahmen_plan: "5800.00",
    feste_plan: "1240.00",
    feste_gebucht: "1240.00",
    alltag_budget: "700.00",
    alltag_ist: "452.00",
    alltag_prognose: "824.24",
    frei_plan: "3860.00",
    frei_prognose: "3735.76",
    sparquote: "0",
    alltag_anteil: 65,
    kategorien: [],
    feste: [],
    offene_buchungen: 0,
  };
}

function vorschlag(rest: Partial<api.Vorschlag> = {}): api.Vorschlag {
  return {
    schluessel: "neu-abc",
    art: "neu",
    name: "Streamingdienst",
    richtung: "ausgabe",
    intervall_monate: 1,
    faelligkeitsmonat: 1,
    abbuchungstag: 3,
    betrag: "12.99",
    bisher: null,
    monatsrate: null,
    abweichung: null,
    streuung: 0,
    abstand_tage: 31,
    posten_id: null,
    kategorie_id: ESSEN,
    bankkonto_id: GIRO,
    begruendung: "4 Buchungen, monatlich, Betrag weicht höchstens 0 % ab",
    belege: [
      { tag: "2026-09-03", betrag: "-12.99" },
      { tag: "2026-10-03", betrag: "-12.99" },
    ],
    ...rest,
  };
}

const GEAENDERT = vorschlag({
  schluessel: "geaendert-1",
  art: "geaendert",
  name: "Miete",
  betrag: "1260.00",
  bisher: "1200.00",
  abweichung: 5,
  posten_id: MIETE,
  begruendung: "Zuletzt 5 % mehr als im Posten geplant",
});

const ENTFALLEN = vorschlag({
  schluessel: "entfallen-1",
  art: "entfallen",
  name: "Zeitschrift",
  betrag: null,
  bisher: "8.50",
  posten_id: MIETE,
  begruendung: "Seit 120 Tagen keine Buchung mehr, obwohl sie monatlich kommt",
});

function jahresmonat(
  monat: number,
  rest: Partial<api.Jahresmonat> = {},
): api.Jahresmonat {
  return {
    monat,
    hat_buchungen: false,
    einnahmen: null,
    ausgaben: null,
    feste: null,
    alltag: null,
    sparen: null,
    ausgabenquote: null,
    vorjahr_einnahmen: null,
    vorjahr_ausgaben: null,
    ...rest,
  };
}

function jahresstand(rest: Partial<api.Jahresstand> = {}): api.Jahresstand {
  const monate = Array.from({ length: 12 }, (_, i) => jahresmonat(i + 1));
  monate[0] = jahresmonat(1, {
    hat_buchungen: true,
    einnahmen: "3000.00",
    ausgaben: "1580.00",
    feste: "1200.00",
    alltag: "380.00",
    sparen: "300.00",
    ausgabenquote: 53,
    vorjahr_ausgaben: "1400.00",
  });
  monate[1] = jahresmonat(2, {
    hat_buchungen: true,
    einnahmen: "3000.00",
    ausgaben: "3300.00",
    feste: "1200.00",
    alltag: "2100.00",
    sparen: "0.00",
    ausgabenquote: 110,
  });
  return {
    jahr: 2026,
    zahlen: true,
    monate_mit_buchungen: 2,
    einnahmen: "6000.00",
    ausgaben: "4880.00",
    feste: "2400.00",
    sparen: "300.00",
    vorjahr_ausgaben: "1400.00",
    veraenderung_ausgaben: 13,
    sparquote: 5,
    fixkostenquote: 40,
    monate,
    heatmap: [
      {
        kategorie_id: ESSEN,
        name: "Essen",
        budget: "400.00",
        ist: ["300.00", "480.00", ...Array<null>(10).fill(null)],
        anteil: [75, 120, ...Array<null>(10).fill(null)],
      },
    ],
    ...rest,
  };
}

function statistik(rest: Partial<api.Statistik> = {}): api.Statistik {
  return {
    zahlen: true,
    von: "2026-07-01",
    bis: "2026-11-30",
    monate: 5,
    kategorien: [
      {
        kategorie_id: ESSEN,
        name: "Essen",
        monate: 5,
        median: "100.00",
        p90: "300.00",
        maximum: "300.00",
        schwankung: 58,
      },
    ],
    wochentage: [
      "Montag",
      "Dienstag",
      "Mittwoch",
      "Donnerstag",
      "Freitag",
      "Samstag",
      "Sonntag",
    ].map((name, tag) => ({
      tag,
      name,
      anzahl: tag === 5 ? 4 : 1,
      summe: tag === 5 ? "70.00" : "5.00",
      anteil: tag === 5 ? 70 : 5,
    })),
    fixkosten: [
      { jahr: 2026, monat: 10, fixkostenquote: 25 },
      { jahr: 2026, monat: 11, fixkostenquote: null },
    ],
    auffaellig: [
      {
        art: "budget",
        titel: "Essen: über dem Budget",
        regel: "Mehr als 110 % des Monatsbudgets",
        kategorie_id: ESSEN,
        buchung_id: null,
        posten_id: null,
        betrag: "450.00",
        wert: 113,
      },
      {
        art: "posten",
        titel: "Strom: anders als geplant",
        regel: "Gebuchter Betrag weicht mehr als 3 % vom Posten ab",
        kategorie_id: null,
        buchung_id: null,
        posten_id: MIETE,
        betrag: "112.00",
        wert: 12,
      },
    ],
    ...rest,
  };
}

beforeEach(() => {
  vi.spyOn(api, "ladeBankstand").mockResolvedValue({
    app: null,
    hindernis: null,
    zugaenge: [],
  });
  vi.spyOn(api, "ladeUebersicht").mockResolvedValue({
    jahr: 2026,
    monat: 12,
    personen: [],
    gemeinschaft: { einnahmen: "0", ausgaben: "0", bedarf: "0", ohne_aufteilung: [] },
    faellig: [],
    ruecklagen: [],
    ruecklagen_summe: "0",
    alle: [],
    umbuchungen: [],
  });
  vi.spyOn(api, "ladeFlussbild").mockResolvedValue({
    knoten: [],
    fluesse: [],
    ebenen: 0,
  });
  vi.spyOn(api, "ladePersonen").mockResolvedValue([]);
  vi.spyOn(api, "ladeKonten").mockResolvedValue([
    {
      id: GEMEINSAM,
      name: "Gemeinsam",
      art: "verbrauch",
      inhaber_id: null,
      notiz: "",
      reihenfolge: 0,
    },
  ]);
  vi.spyOn(api, "ladeKategorien").mockResolvedValue([
    { id: ESSEN, name: "Essen", zaehlt_als_sparen: false, reihenfolge: 0 },
  ]);
  vi.spyOn(api, "ladePosten").mockResolvedValue([]);
  vi.spyOn(api, "ladeAnsicht").mockResolvedValue({
    ansicht: "detailliert",
    zahlen: true,
  });
  vi.spyOn(api, "setzeAnsicht").mockImplementation((d) =>
    Promise.resolve({ ansicht: "detailliert", zahlen: true, ...d }),
  );
  vi.spyOn(api, "ladeMonat").mockResolvedValue(monatsstand());
  vi.spyOn(api, "ladeBuchungen").mockResolvedValue([]);
  vi.spyOn(api, "ladeVorschlaege").mockResolvedValue([vorschlag(), GEAENDERT, ENTFALLEN]);
  vi.spyOn(api, "nimmVorschlagAn").mockResolvedValue({
    art: "neu",
    posten_id: MIETE,
    neu_zugeordnet: 4,
  });
  vi.spyOn(api, "ignoriereVorschlag").mockResolvedValue(undefined);
  vi.spyOn(api, "ladeJahr").mockResolvedValue(jahresstand());
  vi.spyOn(api, "ladeStatistik").mockResolvedValue(statistik());
});

afterEach(() => {
  vi.restoreAllMocks();
});

async function vorschlagszeile(name: string) {
  const liste = await screen.findByRole("list", { name: "Vorschläge" });
  return within(liste).getByRole("listitem", { name });
}

describe("Vorschläge", () => {
  it("zeigt jeden Vorschlag mit Betrag, Regel und Belegen", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const zeile = await vorschlagszeile("Streamingdienst");
    expect(zeile).toHaveTextContent("neu");
    expect(zeile).toHaveTextContent("12,99 € monatlich");
    expect(zeile).toHaveTextContent("4 Buchungen, monatlich");
    expect(zeile).toHaveTextContent("Belege (2)");
    expect(zeile).toHaveTextContent("Abstand im Median 31 Tage");

    const miete = await vorschlagszeile("Miete");
    expect(miete).toHaveTextContent("bisher 1.200,00 €, zuletzt 1.260,00 € (+5 %)");
  });

  it("legt einen neuen Posten über ein Formular an", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);
    const zeile = await vorschlagszeile("Streamingdienst");

    await userEvent.click(
      within(zeile).getByRole("button", { name: "Als Posten übernehmen" }),
    );
    const name = within(zeile).getByLabelText("Name des Postens");
    await userEvent.clear(name);
    await userEvent.type(name, "Film und Serien");
    await userEvent.selectOptions(within(zeile).getByLabelText("Geht ab von"), GEMEINSAM);
    await userEvent.click(within(zeile).getByRole("button", { name: "Posten anlegen" }));

    expect(api.nimmVorschlagAn).toHaveBeenCalledWith({
      schluessel: "neu-abc",
      name: "Film und Serien",
      konto_id: GEMEINSAM,
      kategorie_id: ESSEN,
    });
    // danach lädt der Überblick neu
    await vi.waitFor(() => expect(api.ladeVorschlaege).toHaveBeenCalledTimes(2));
  });

  it("behält die Eingabe, wenn das Backend ablehnt, und zeigt seine Meldung", async () => {
    vi.spyOn(api, "nimmVorschlagAn").mockRejectedValue(
      new ApiError("Wähle das Konto, von dem es abgeht.", 422),
    );
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);
    const zeile = await vorschlagszeile("Streamingdienst");

    await userEvent.click(
      within(zeile).getByRole("button", { name: "Als Posten übernehmen" }),
    );
    await userEvent.type(within(zeile).getByLabelText("Name des Postens"), " Plus");
    await userEvent.click(within(zeile).getByRole("button", { name: "Posten anlegen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Wähle das Konto, von dem es abgeht.",
    );
    expect(within(zeile).getByLabelText("Name des Postens")).toHaveValue(
      "Streamingdienst Plus",
    );
  });

  it("übernimmt einen geänderten Betrag und legt Entfallenes still", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    await userEvent.click(
      within(await vorschlagszeile("Miete")).getByRole("button", {
        name: "Betrag übernehmen",
      }),
    );
    expect(api.nimmVorschlagAn).toHaveBeenCalledWith({ schluessel: "geaendert-1" });

    await userEvent.click(
      within(await vorschlagszeile("Zeitschrift")).getByRole("button", {
        name: "Posten stilllegen",
      }),
    );
    expect(api.nimmVorschlagAn).toHaveBeenCalledWith({ schluessel: "entfallen-1" });
  });

  it("ignoriert einen Vorschlag", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    await userEvent.click(
      within(await vorschlagszeile("Zeitschrift")).getByRole("button", {
        name: "Ignorieren",
      }),
    );

    expect(api.ignoriereVorschlag).toHaveBeenCalledWith("entfallen-1");
  });

  it("zeigt ohne Zahlen keine Beträge, aber die Regel", async () => {
    vi.spyOn(api, "ladeAnsicht").mockResolvedValue({
      ansicht: "detailliert",
      zahlen: false,
    });
    vi.spyOn(api, "ladeVorschlaege").mockResolvedValue([
      vorschlag({ betrag: null, belege: [{ tag: "2026-10-03", betrag: null }] }),
    ]);
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const zeile = await vorschlagszeile("Streamingdienst");
    expect(zeile).not.toHaveTextContent("€");
    expect(zeile).toHaveTextContent("4 Buchungen, monatlich");
    expect(api.ladeVorschlaege).toHaveBeenCalledWith(false, expect.anything());
  });

  it("lässt wer nur ansehen darf nichts annehmen", async () => {
    alsNutzer(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const zeile = await vorschlagszeile("Streamingdienst");
    expect(within(zeile).queryByRole("button")).not.toBeInTheDocument();
  });

  it("sagt, wenn es nichts vorzuschlagen gibt", async () => {
    vi.spyOn(api, "ladeVorschlaege").mockResolvedValue([]);
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByText(/Neue Vorschläge kommen/)).toBeInTheDocument();
  });

  it("weist in der einfachen Ansicht darauf hin und führt nach Detailliert", async () => {
    vi.spyOn(api, "ladeAnsicht").mockResolvedValue({ ansicht: "einfach", zahlen: true });
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByText(/legen 3 Änderungen/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ansehen" }));

    expect(api.setzeAnsicht).toHaveBeenCalledWith({ ansicht: "detailliert" });
    expect(await screen.findByRole("list", { name: "Vorschläge" })).toBeInTheDocument();
  });
});

describe("Jahr", () => {
  async function zumJahr() {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);
    await userEvent.click(await screen.findByRole("radio", { name: "Jahr" }));
  }

  it("zeigt Kennzahlen, Vorjahr und Quoten", async () => {
    await zumJahr();

    expect(await screen.findByText("6.000,00 €")).toBeInTheDocument();
    expect(screen.getByText("+13 %")).toBeInTheDocument();
    expect(screen.getByText("40 %")).toBeInTheDocument();
    expect(api.ladeJahr).toHaveBeenCalledWith(
      expect.any(Number),
      true,
      expect.anything(),
    );
  });

  it("zeichnet jeden Monat mit Einnahmen und Ausgaben", async () => {
    await zumJahr();

    const monate = await screen.findByRole("list", { name: "Monate" });
    expect(
      within(monate).getByRole("listitem", {
        name: /^Januar: Einnahmen 3\.000,00\s€, Ausgaben 1\.580,00\s€$/,
      }),
    ).toBeInTheDocument();
    expect(
      within(monate).getByRole("listitem", { name: "März: keine Buchungen" }),
    ).toBeInTheDocument();
  });

  it("nennt einen Monat über den Einnahmen - aber nicht, solange keine kamen", async () => {
    const stand = jahresstand();
    stand.monate[2] = jahresmonat(3, {
      hat_buchungen: true,
      einnahmen: "0.00",
      ausgaben: "100.00",
      ausgabenquote: null,
    });
    vi.spyOn(api, "ladeJahr").mockResolvedValue(stand);
    await zumJahr();

    const monate = await screen.findByRole("list", { name: "Monate" });
    expect(
      within(monate).getByRole("listitem", {
        name: /^Februar: .*mehr ausgegeben als eingenommen$/,
      }),
    ).toBeInTheDocument();
    expect(
      within(monate).getByRole("listitem", {
        name: /^März: Einnahmen 0,00\s€, Ausgaben 100,00\s€$/,
      }),
    ).toBeInTheDocument();
  });

  it("zeigt die Ausschöpfung der Budgets als Heatmap", async () => {
    await zumJahr();

    const tabelle = await screen.findByRole("table", { name: "Budgets je Monat" });
    const essen = within(tabelle).getByRole("row", { name: /Essen/ });
    expect(within(essen).getByLabelText("Februar: 120 %")).toBeInTheDocument();
    expect(within(essen).getByLabelText("März: —")).toBeInTheDocument();
  });

  it("zeigt ohne Zahlen die Ausgaben in Prozent der Einnahmen", async () => {
    vi.spyOn(api, "ladeAnsicht").mockResolvedValue({
      ansicht: "detailliert",
      zahlen: false,
    });
    vi.spyOn(api, "ladeJahr").mockResolvedValue(
      jahresstand({ zahlen: false, einnahmen: null, ausgaben: null }),
    );
    await zumJahr();

    expect(
      await screen.findByText("Ausgaben in Prozent der Einnahmen"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("listitem", { name: "Januar: 53 % der Einnahmen" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("6.000,00 €")).not.toBeInTheDocument();
  });

  it("erklärt ein leeres Jahr", async () => {
    vi.spyOn(api, "ladeJahr").mockResolvedValue(jahresstand({ monate_mit_buchungen: 0 }));
    await zumJahr();

    expect(await screen.findByText(/Noch keine Buchungen für/)).toBeInTheDocument();
  });

  it("zeigt die Meldung des Backends", async () => {
    vi.spyOn(api, "ladeJahr").mockRejectedValue(new ApiError("Jahr kaputt", 500));
    await zumJahr();

    expect(await screen.findByRole("alert")).toHaveTextContent("Jahr kaputt");
  });
});

describe("Statistik", () => {
  async function zurStatistik() {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);
    await userEvent.click(await screen.findByRole("radio", { name: "Statistik" }));
  }

  it("nennt jede Auffälligkeit mit ihrer Regel", async () => {
    await zurStatistik();

    const liste = await screen.findByRole("list", { name: "Auffälligkeiten" });
    const budget = within(liste).getByRole("listitem", {
      name: "Essen: über dem Budget",
    });
    expect(budget).toHaveTextContent("Regel: Mehr als 110 % des Monatsbudgets");
    expect(budget).toHaveTextContent("113 % · 450,00 €");
    expect(
      within(liste).getByRole("listitem", { name: "Strom: anders als geplant" }),
    ).toHaveTextContent("+12 %");
  });

  it("zeigt Median, P90 und Schwankung je Kategorie", async () => {
    await zurStatistik();

    const essen = within(
      await screen.findByRole("list", { name: "Kategorien" }),
    ).getByRole("listitem", { name: "Essen" });
    expect(essen).toHaveTextContent("100,00 €");
    expect(essen).toHaveTextContent("300,00 €");
    expect(essen).toHaveTextContent("58 %");
  });

  it("verteilt den Alltag auf Wochentage und zeigt die Fixkostenquote", async () => {
    await zurStatistik();

    const samstag = within(
      await screen.findByRole("list", { name: "Wochentage" }),
    ).getByRole("listitem", { name: "Samstag" });
    expect(samstag).toHaveTextContent("70 % · 4 Buchungen · 70,00 €");
    expect(
      screen.getByRole("listitem", { name: "Oktober 2026: 25 %" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Zuletzt —/)).toBeInTheDocument();
  });

  it("erklärt, wenn es noch keinen vollen Monat gibt", async () => {
    vi.spyOn(api, "ladeStatistik").mockResolvedValue(
      statistik({ monate: 0, von: null, bis: null, kategorien: [], auffaellig: [] }),
    );
    await zurStatistik();

    expect(
      await screen.findByText("Noch zu wenig für eine Statistik"),
    ).toBeInTheDocument();
  });

  it("sagt, wenn nichts auffällt", async () => {
    vi.spyOn(api, "ladeStatistik").mockResolvedValue(statistik({ auffaellig: [] }));
    await zurStatistik();

    expect(
      await screen.findByText("Nichts reißt eine der Schwellen."),
    ).toBeInTheDocument();
  });
});
