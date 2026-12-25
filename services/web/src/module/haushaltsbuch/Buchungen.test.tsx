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
 * Die beiden Flächen, die mit echten Umsätzen arbeiten: der Überblick
 * (einfach für den kurzen Blick, detailliert für die Planung) und die
 * Buchungen (Auszug einlesen, Offenes zuordnen, Budgets).
 */

const ESSEN = "44444444-4444-4444-4444-444444444444";
const FREIZEIT = "66666666-6666-4666-8666-666666666666";
const MIETE = "55555555-5555-5555-5555-555555555555";
const GIRO = "77777777-7777-4777-8777-777777777777";
const KINO = "88888888-8888-4888-8888-888888888888";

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

function stand(rest: Partial<api.Monatsstand> = {}): api.Monatsstand {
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
    feste_plan: "1740.00",
    feste_gebucht: "1240.00",
    alltag_budget: "900.00",
    alltag_ist: "708.00",
    alltag_prognose: "1291.06",
    frei_plan: "3160.00",
    frei_prognose: "2768.94",
    sparquote: "8.6",
    alltag_anteil: 79,
    kategorien: [
      {
        kategorie_id: ESSEN,
        name: "Essen",
        budget: "700.00",
        ist: "452.00",
        anteil: 65,
        prognose: "824.24",
        status: "zuegig",
        buchungen: 9,
      },
      {
        kategorie_id: FREIZEIT,
        name: "Freizeit",
        budget: "200.00",
        ist: "236.00",
        anteil: 118,
        prognose: "430.35",
        status: "drueber",
        buchungen: 3,
      },
    ],
    feste: [
      {
        posten_id: MIETE,
        name: "Miete",
        plan: "1240.00",
        gebucht: "1240.00",
        tag: 1,
        status: "gebucht",
      },
      {
        posten_id: "99999999-9999-4999-8999-999999999999",
        name: "Sparplan",
        plan: "500.00",
        gebucht: null,
        tag: 2,
        status: "offen",
      },
    ],
    offene_buchungen: 1,
    ...rest,
  };
}

function ohneZahlen(): api.Monatsstand {
  const s = stand();
  return {
    ...s,
    zahlen: false,
    einnahmen_ist: null,
    einnahmen_plan: null,
    feste_plan: null,
    feste_gebucht: null,
    alltag_budget: null,
    alltag_ist: null,
    alltag_prognose: null,
    frei_plan: null,
    frei_prognose: null,
    kategorien: s.kategorien.map((k) => ({
      ...k,
      budget: null,
      ist: null,
      prognose: null,
    })),
    feste: s.feste.map((f) => ({ ...f, plan: null, gebucht: null })),
  };
}

function buchung(rest: Partial<api.Buchung> = {}): api.Buchung {
  return {
    id: KINO,
    bankkonto_id: GIRO,
    tag: "2026-12-12",
    betrag: "-38.00",
    name: "Kino am Markt",
    iban: "",
    zweck: "Film",
    glaeubiger_id: "",
    mandat: "",
    kategorie_id: null,
    posten_id: null,
    zuordnung: "offen",
    ...rest,
  };
}

function bankkonto(rest: Partial<api.Bankkonto> = {}): api.Bankkonto {
  return {
    id: GIRO,
    name: "DKB Giro",
    bank: "DKB",
    iban: "DE02120300000000202051",
    konto_id: null,
    saldo: "2345.67",
    saldo_am: "2026-12-17",
    buchungen: 42,
    letzte_buchung: "2026-12-16",
    ...rest,
  };
}

beforeEach(() => {
  vi.spyOn(api, "ladeBankstand").mockResolvedValue({
    app: null,
    hindernis: null,
    zugaenge: [],
  });
  vi.spyOn(api, "ladeUebersicht").mockReturnValue(new Promise(() => {}));
  vi.spyOn(api, "ladeFlussbild").mockResolvedValue({
    knoten: [],
    fluesse: [],
    ebenen: 0,
  });
  vi.spyOn(api, "ladePersonen").mockResolvedValue([]);
  vi.spyOn(api, "ladeKonten").mockResolvedValue([]);
  vi.spyOn(api, "ladeKategorien").mockResolvedValue([
    { id: ESSEN, name: "Essen", zaehlt_als_sparen: false, reihenfolge: 0 },
    { id: FREIZEIT, name: "Freizeit", zaehlt_als_sparen: false, reihenfolge: 1 },
  ]);
  vi.spyOn(api, "ladePosten").mockResolvedValue([]);
  vi.spyOn(api, "ladeAnsicht").mockResolvedValue({ ansicht: "einfach", zahlen: true });
  vi.spyOn(api, "setzeAnsicht").mockImplementation((d) =>
    Promise.resolve({ ansicht: "einfach", zahlen: true, ...d }),
  );
  vi.spyOn(api, "ladeMonat").mockImplementation((_z, zahlen) =>
    Promise.resolve(zahlen ? stand() : ohneZahlen()),
  );
  vi.spyOn(api, "ladeBuchungen").mockResolvedValue([buchung()]);
  vi.spyOn(api, "ladeVorschlaege").mockResolvedValue([]);
  vi.spyOn(api, "ladeOffeneBuchungen").mockResolvedValue([buchung()]);
  vi.spyOn(api, "ladeBankkonten").mockResolvedValue([bankkonto()]);
  vi.spyOn(api, "ladeRegeln").mockResolvedValue([]);
  vi.spyOn(api, "ladeBudgets").mockResolvedValue([
    { kategorie_id: ESSEN, betrag: "700.00" },
  ]);
});

afterEach(() => {
  vi.restoreAllMocks();
});

// Die Shell lädt ihre Daten noch - für den Überblick braucht es die nicht.
function ladenFertig() {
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
}

describe("Überblick, einfach", () => {
  beforeEach(ladenFertig);

  it("ist die Startfläche, wenn kein Bereich gewählt ist", async () => {
    zeige(<HaushaltsbuchSeite />);

    await screen.findByText(/für den Alltag/);
    expect(screen.getByRole("heading", { name: /^Überblick/ })).toBeInTheDocument();
  });

  it("sagt in einem Satz, wie viel vom Alltag schon weg ist", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const satz = await screen.findByText(/von 900,00 € für den Alltag/);
    expect(satz).toHaveTextContent("708,00 €");
  });

  it("nennt eine Kategorie, die drüber ist, in Worten", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const freizeit = await screen.findByRole("listitem", { name: /Freizeit/ });
    expect(freizeit).toHaveTextContent("drüber");
    expect(freizeit).toHaveTextContent("118 %");
  });

  it("zählt die festen Posten als abgebucht und noch offen", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(
      await screen.findByText(/1 von 2 festen Posten abgebucht/),
    ).toBeInTheDocument();
  });

  it("blendet die Zahlen aus und merkt sich das", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);
    await screen.findByText(/von 900,00 €/);

    await userEvent.click(screen.getByRole("checkbox", { name: "Zahlen ausblenden" }));

    expect(api.setzeAnsicht).toHaveBeenCalledWith({ zahlen: false });
    expect(await screen.findByText(/des Alltagsbudgets ausgegeben/)).toHaveTextContent(
      "79 %",
    );
    expect(screen.queryByText(/708,00/)).not.toBeInTheDocument();
    expect(api.ladeMonat).toHaveBeenLastCalledWith(
      expect.anything(),
      false,
      expect.anything(),
    );
  });

  it("erklärt im Erstzustand, woher die Buchungen kommen", async () => {
    vi.spyOn(api, "ladeMonat").mockResolvedValue(
      stand({ hat_buchungen: false, kategorien: [], offene_buchungen: 0 }),
    );

    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByText(/Noch keine Buchungen/)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Kontoauszug einlesen" }),
    ).toBeInTheDocument();
  });

  it("zeigt die Meldung des Backends wörtlich", async () => {
    vi.spyOn(api, "ladeMonat").mockRejectedValue(new ApiError("Datenbank schläft", 503));

    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Datenbank schläft");
  });
});

describe("Überblick, detailliert", () => {
  beforeEach(() => {
    ladenFertig();
    vi.spyOn(api, "ladeAnsicht").mockResolvedValue({
      ansicht: "detailliert",
      zahlen: true,
    });
  });

  it("öffnet in der gemerkten Ansicht", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByRole("radio", { name: "Detailliert" })).toBeChecked();
  });

  it("stellt jede Kategorie mit Budget, Hochrechnung und Zustand dar", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const budgets = await screen.findByRole("list", { name: "Budgets im Monat" });
    const essen = within(budgets).getByRole("listitem", { name: /Essen/ });
    expect(essen).toHaveTextContent("452,00 €");
    expect(essen).toHaveTextContent("700,00 €");
    expect(essen).toHaveTextContent("824,24 €");
    expect(essen).toHaveTextContent("zügig");
  });

  it("nennt Sparquote und was frei bleibt", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    expect(await screen.findByText("8,6 %")).toBeInTheDocument();
    expect(screen.getByText("3.160,00 €")).toBeInTheDocument();
  });

  it("listet die Buchungen des Monats mit dem Grund der Zuordnung", async () => {
    vi.spyOn(api, "ladeBuchungen").mockResolvedValue([
      buchung({ kategorie_id: ESSEN, zuordnung: "haendler", name: "REWE Markt" }),
    ]);

    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    const liste = await screen.findByRole("list", { name: "Buchungen im Monat" });
    const rewe = within(liste).getByRole("listitem", { name: /REWE Markt/ });
    expect(rewe).toHaveTextContent("Essen");
    expect(rewe).toHaveTextContent("Händlerliste");
  });

  it("wechselt zurück auf einfach und merkt sich das", async () => {
    zeige(<HaushaltsbuchSeite unterseite="ueberblick" />);

    await userEvent.click(await screen.findByRole("radio", { name: "Einfach" }));

    expect(api.setzeAnsicht).toHaveBeenCalledWith({ ansicht: "einfach" });
  });
});

describe("Buchungen", () => {
  beforeEach(ladenFertig);

  it("liest eine Datei ein und sagt, was dabei herauskam", async () => {
    vi.spyOn(api, "liesAuszugEin").mockResolvedValue({
      bankkonto_id: GIRO,
      bankkonto: "DKB Giro",
      format: "csv",
      neu: 40,
      doppelt: 2,
      uebersprungen: 1,
      zugeordnet: 31,
      offen: 9,
      von: "2026-11-01",
      bis: "2026-12-16",
    });
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const datei = new File(["Datum;Betrag\n"], "auszug.csv", { type: "text/csv" });
    // Das Formular steht nicht dauernd offen - einmal im Monat, auf Knopfdruck.
    const oeffnen = await screen.findByRole("button", { name: "Kontoauszug einlesen" });
    expect(oeffnen).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(oeffnen);
    await userEvent.upload(screen.getByLabelText("Kontoauszug"), datei);
    await userEvent.click(screen.getByRole("button", { name: "Einlesen" }));

    expect(api.liesAuszugEin).toHaveBeenCalledWith({
      dateiname: "auszug.csv",
      inhalt: btoa("Datum;Betrag\n"),
      bankkonto_id: null,
    });
    const bericht = await screen.findByRole("status", { name: "Ergebnis des Einlesens" });
    expect(bericht).toHaveTextContent("40 neu");
    expect(bericht).toHaveTextContent("2 schon vorhanden");
    expect(bericht).toHaveTextContent("9 offen");
  });

  it("zeigt eine Ablehnung des Backends wörtlich und behält die Datei", async () => {
    vi.spyOn(api, "liesAuszugEin").mockRejectedValue(
      new ApiError(
        "Die Datei nennt keine IBAN. Wähle das Konto, zu dem sie gehört.",
        422,
      ),
    );
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const datei = new File(["x"], "auszug.csv", { type: "text/csv" });
    await userEvent.click(
      await screen.findByRole("button", { name: "Kontoauszug einlesen" }),
    );
    await userEvent.upload(screen.getByLabelText("Kontoauszug"), datei);
    await userEvent.click(screen.getByRole("button", { name: "Einlesen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Die Datei nennt keine IBAN",
    );
    expect(screen.getByRole("button", { name: "Einlesen" })).toBeEnabled();
    expect(screen.getByText("auszug.csv")).toBeInTheDocument();
  });

  it("stellt das Tägliche vor die Einrichtung", async () => {
    // Zuordnen ist, was man jede Woche tut; Bank und Auszug richtet man
    // einmal ein. Vorher stand beides oben und die offenen Buchungen
    // unter dem Rand.
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const offen = await screen.findByRole("list", { name: "Offene Buchungen" });
    const bank = screen.getByRole("heading", { name: "Bank" });
    expect(
      offen.compareDocumentPosition(bank) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("ordnet eine offene Buchung zu und merkt sich den Namen als Regel", async () => {
    vi.spyOn(api, "ordneBuchungZu").mockResolvedValue(
      buchung({ kategorie_id: FREIZEIT, zuordnung: "hand" }),
    );
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const offen = await screen.findByRole("list", { name: "Offene Buchungen" });
    await userEvent.click(within(offen).getByRole("button", { name: /Kino am Markt/ }));
    await userEvent.selectOptions(screen.getByLabelText("Kategorie"), FREIZEIT);
    await userEvent.selectOptions(screen.getByLabelText("Künftig genauso"), "text");
    await userEvent.click(screen.getByRole("button", { name: "Zuordnen" }));

    expect(api.ordneBuchungZu).toHaveBeenCalledWith(KINO, {
      kategorie_id: FREIZEIT,
      posten_id: null,
      merken: "text",
    });
  });

  it("setzt ein Budget mit Komma", async () => {
    vi.spyOn(api, "setzeBudget").mockResolvedValue({
      kategorie_id: FREIZEIT,
      betrag: "150.50",
    });
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const feld = await screen.findByLabelText("Budget für Freizeit");
    await userEvent.type(feld, "150,50");
    await userEvent.click(screen.getByRole("button", { name: "Budgets speichern" }));

    expect(api.setzeBudget).toHaveBeenCalledWith(FREIZEIT, "150.50");
  });

  it("zeigt Bankkonten mit Stand und Anzahl", async () => {
    zeige(<HaushaltsbuchSeite unterseite="buchungen" />);

    const konto = await screen.findByRole("listitem", { name: /DKB Giro/ });
    expect(konto).toHaveTextContent("2.345,67 €");
    expect(konto).toHaveTextContent("42 Buchungen");
  });

  it("lässt nur ansehen, wer nicht verwalten darf", async () => {
    alsNutzer(<HaushaltsbuchSeite unterseite="buchungen" />);

    expect(await screen.findByRole("listitem", { name: /DKB Giro/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Kontoauszug einlesen" }),
    ).not.toBeInTheDocument();
  });
});
