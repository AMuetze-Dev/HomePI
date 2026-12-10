import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { BestellungenSeite } from "./BestellungenSeite";
import { SPERRE } from "./tippen";

vi.mock("./PdfBlatt", () => ({
  PdfBlatt: ({ url }: { url: string }) => <div data-testid="pdf">{url}</div>,
}));

const SPERRE_ECHT = { ...SPERRE };

function verkaeufer(rest: Partial<api.Verkaeufer> = {}): api.Verkaeufer {
  return {
    id: "v1",
    name: "Hofladen",
    kundennummer: "4711",
    telefon: "",
    produkte: [
      { id: "p1", name: "Salz", packung: "Kilo", menge: 0 },
      { id: "p2", name: "Milch", packung: "Kiste", menge: 2 },
    ],
    ...rest,
  };
}

const BESTELLUNG: api.Bestellung = {
  id: "b1",
  verkaeufer_id: "v1",
  verkaeufer: "Hofladen",
  datum: "2026-12-10",
  anzahl: 1,
  offen: true,
  verkaeufer_aktiv: true,
};

const STAND: api.Mengenstand = { mengen: { p2: 2 }, bestellung_id: "b1" };

let stand: api.Ueberblick;

beforeEach(() => {
  Object.assign(SPERRE, { zaehlen: 0, sonst: 0, wechsel: 0 });
  stand = { verkaeufer: [verkaeufer()], zugang_fehler: "", eingefuehrt: true };
  vi.spyOn(api, "ladeUeberblick").mockImplementation(() => Promise.resolve(stand));
  vi.spyOn(api, "setzeMenge").mockResolvedValue(undefined);
  vi.spyOn(api, "bestelle").mockResolvedValue(BESTELLUNG);
  vi.spyOn(api, "ladeBestellung").mockResolvedValue(BESTELLUNG);
  vi.spyOn(api, "setzeZurueck").mockResolvedValue(STAND);
  vi.spyOn(api, "stelleMengenHer").mockResolvedValue(undefined);
});

afterEach(async () => {
  // Was noch nicht gespeichert ist, geht beim Verlassen hinaus - in DIESEM Test.
  vi.mocked(api.setzeMenge).mockResolvedValue(undefined);
  cleanup();
  await new Promise((weiter) => setTimeout(weiter));
  vi.restoreAllMocks();
  Object.assign(SPERRE, SPERRE_ECHT);
});

function Adresse() {
  return <output aria-label="Adresse">{useLocation().search}</output>;
}

function zeige(suche = "") {
  render(
    <MemoryRouter initialEntries={[`/modul/bestellungen${suche}`]}>
      <BestellungenSeite />
      <Adresse />
    </MemoryRouter>,
  );
  return userEvent.setup();
}

const knopf = (name: string | RegExp) => screen.findByRole("button", { name });
const tippe = async (nutzer: ReturnType<typeof userEvent.setup>, name: string | RegExp) =>
  nutzer.click(await knopf(name));
const LISTE = "?verkaeufer=v1";

describe("Verkäufer wählen", () => {
  it("zeigt zuerst einen Ladehinweis, dann die Verkäufer", async () => {
    zeige();
    expect(screen.getByRole("status", { name: "Wird geladen" })).toBeInTheDocument();
    expect(await knopf(/Hofladen.*1 Produkt ausgewählt/)).toBeInTheDocument();
  });

  it("zeigt die Meldung des Backends und lässt es noch einmal versuchen", async () => {
    vi.mocked(api.ladeUeberblick).mockRejectedValueOnce(new ApiError("Geht nicht", 503));
    const nutzer = zeige();
    expect(await screen.findByRole("alert")).toHaveTextContent("Geht nicht");
    await tippe(nutzer, "Noch einmal versuchen");
    expect(await knopf(/Hofladen/)).toBeInTheDocument();
  });

  it("erklärt am Anfang, was zu tun ist", async () => {
    stand = { ...stand, verkaeufer: [] };
    zeige();
    expect(await screen.findByText("Noch kein Verkäufer")).toBeInTheDocument();
    expect(await knopf("Excel-Liste einlesen")).toBeInTheDocument();
  });

  it("sagt, warum Kundennummern fehlen", async () => {
    stand = { ...stand, zugang_fehler: "Auf dem Server fehlt der Schlüssel." };
    zeige();
    expect(await screen.findByText(/fehlt der Schlüssel/)).toBeInTheDocument();
  });

  it("legt einen Verkäufer an und öffnet ihn", async () => {
    const neu = verkaeufer({ id: "v2", name: "Neuer", produkte: [], kundennummer: "" });
    vi.spyOn(api, "legeVerkaeuferAn").mockImplementation(() => {
      stand = { ...stand, verkaeufer: [...stand.verkaeufer, neu] };
      return Promise.resolve(neu);
    });
    const nutzer = zeige();
    await tippe(nutzer, "+ Verkäufer");
    expect(await knopf("Speichern")).toBeDisabled();
    await nutzer.type(screen.getByLabelText("Name"), "Neuer");
    await nutzer.type(screen.getByLabelText(/Kundennummer/), "9");
    await tippe(nutzer, "Speichern");

    expect(api.legeVerkaeuferAn).toHaveBeenCalledWith({
      name: "Neuer",
      kundennummer: "9",
    });
    expect(await screen.findByRole("heading", { name: "Neuer" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText("Hier ist noch kein Produkt.")).toBeInTheDocument();
  });

  it("behält die Eingabe, wenn das Speichern scheitert", async () => {
    vi.spyOn(api, "legeVerkaeuferAn").mockRejectedValue(
      new ApiError("Den Verkäufer gibt es schon.", 409),
    );
    const nutzer = zeige();
    await tippe(nutzer, "+ Verkäufer");
    await nutzer.type(screen.getByLabelText("Name"), "Hofladen");
    await tippe(nutzer, "Speichern");
    expect(await screen.findByRole("alert")).toHaveTextContent("gibt es schon");
    expect(screen.getByLabelText("Name")).toHaveValue("Hofladen");
    await tippe(nutzer, "Abbrechen");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

describe("Mengen", () => {
  it("zählt sofort und speichert nur den letzten Stand", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Salz mehr");
    await tippe(nutzer, "Salz mehr");
    await tippe(nutzer, "Salz mehr");
    await tippe(nutzer, "Salz weniger");
    expect(await knopf("Salz: 2, Menge eintippen")).toHaveTextContent("2");
    await waitFor(() => expect(api.setzeMenge).toHaveBeenCalled());
    expect(vi.mocked(api.setzeMenge).mock.calls).toEqual([["p1", 2]]);
  });

  it("geht nicht unter null", async () => {
    zeige(LISTE);
    expect(await knopf("Salz weniger")).toBeDisabled();
  });

  it("nimmt eine Zahl vom Ziffernfeld, auch mit Komma", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Milch: 2, Menge eintippen");
    const fenster = await screen.findByRole("dialog", { name: "Milch · Kiste" });
    for (const taste of ["1", "0", "Komma", "5", "7", "9"]) {
      await nutzer.click(within(fenster).getByRole("button", { name: taste }));
    }
    expect(within(fenster).getByLabelText("Menge")).toHaveTextContent("10,57");
    await nutzer.click(
      within(fenster).getByRole("button", { name: "Letzte Ziffer löschen" }),
    );
    await tippe(nutzer, "Fertig");
    expect(await knopf("Milch: 10,5, Menge eintippen")).toBeInTheDocument();
  });

  it("lässt die Menge beim Abbrechen stehen", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Milch: 2, Menge eintippen");
    await tippe(nutzer, "9");
    await tippe(nutzer, "Abbrechen");
    expect(await knopf("Milch: 2, Menge eintippen")).toBeInTheDocument();
  });

  it("schließt das Ziffernfeld mit der Zurück-Geste des Tablets", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Milch: 2, Menge eintippen");
    fireEvent(
      await screen.findByRole("dialog"),
      new Event("cancel", { cancelable: true }),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("meldet, wenn das Speichern abgelehnt wird, und zeigt den echten Stand", async () => {
    vi.mocked(api.setzeMenge).mockRejectedValue(new ApiError("Gibt es nicht.", 404));
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Salz mehr");
    expect(await screen.findByText("Gibt es nicht.")).toBeInTheDocument();
    expect(await knopf("Salz: 0, Menge eintippen")).toBeInTheDocument();
  });

  it("speichert sofort, wenn das Tablet zugeklappt wird", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Salz mehr");
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    await waitFor(() => expect(api.setzeMenge).toHaveBeenCalledWith("p1", 1), {
      timeout: 200,
    });
  });

  it("lädt neu, wenn das Tablet wieder aufgeklappt wird", async () => {
    zeige(LISTE);
    await knopf("Salz mehr");
    stand = { ...stand, verkaeufer: [verkaeufer({ name: "Umbenannt" })] };
    document.dispatchEvent(new Event("visibilitychange"));
    expect(await screen.findByRole("heading", { name: "Umbenannt" })).toBeInTheDocument();
  });
});

describe("Bestellen", () => {
  it("speichert erst die Menge und zeigt dann das PDF", async () => {
    const folge: string[] = [];
    vi.mocked(api.setzeMenge).mockImplementation(() => {
      folge.push("menge");
      return Promise.resolve();
    });
    vi.mocked(api.bestelle).mockImplementation(() => {
      folge.push("bestellung");
      return Promise.resolve(BESTELLUNG);
    });
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Salz mehr");
    await tippe(nutzer, "Bestellung als PDF");
    expect(await screen.findByTestId("pdf")).toHaveTextContent("/archiv/b1/pdf");
    expect(folge).toEqual(["menge", "bestellung"]);
    expect(screen.getByText("Hofladen, 10.12.2026")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Speichern / Drucken" })).toHaveAttribute(
      "href",
      expect.stringContaining("/archiv/b1/pdf"),
    );
  });

  it("macht kein PDF, wenn die Mengen nicht angekommen sind", async () => {
    vi.mocked(api.setzeMenge).mockRejectedValue(new TypeError("Failed to fetch"));
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Salz mehr");
    await tippe(nutzer, "Bestellung als PDF");
    expect(await screen.findByRole("alert")).toHaveTextContent("Keine Verbindung");
    expect(api.bestelle).not.toHaveBeenCalled();
    expect(await knopf("Salz: 1, Menge eintippen")).toBeInTheDocument();
  });

  it("geht ohne Auswahl nicht", async () => {
    stand = {
      ...stand,
      verkaeufer: [
        verkaeufer({ produkte: [{ id: "p1", name: "Salz", packung: "", menge: 0 }] }),
      ],
    };
    zeige(LISTE);
    expect(await knopf("Bestellung als PDF")).toBeDisabled();
    expect(await knopf("Zurücksetzen")).toBeDisabled();
  });

  it("geht vom PDF zurück in die Liste", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Bestellung als PDF");
    await tippe(nutzer, "Noch etwas ändern");
    expect(await knopf("Salz mehr")).toBeInTheDocument();
    expect(screen.getByLabelText("Adresse")).toHaveTextContent(LISTE);
  });

  it("setzt nach der Bestellung zurück - und wieder her", async () => {
    vi.mocked(api.setzeZurueck).mockImplementation(() => {
      stand = {
        ...stand,
        verkaeufer: [
          verkaeufer({
            produkte: [{ id: "p2", name: "Milch", packung: "Kiste", menge: 0 }],
          }),
        ],
      };
      return Promise.resolve(STAND);
    });
    const nutzer = zeige("?bestellung=b1");
    await tippe(nutzer, "Bestellt, zurücksetzen");
    await tippe(nutzer, "Nein, zurück");
    expect(api.setzeZurueck).not.toHaveBeenCalled();
    await tippe(nutzer, "Bestellt, zurücksetzen");
    await tippe(nutzer, "Ja, zurücksetzen");

    expect(await screen.findByText("Alle Mengen stehen auf 0.")).toBeInTheDocument();
    expect(await knopf("Milch: 0, Menge eintippen")).toBeInTheDocument();
    stand = { ...stand, verkaeufer: [verkaeufer()] };
    await tippe(nutzer, "Rückgängig");
    expect(api.stelleMengenHer).toHaveBeenCalledWith("v1", STAND);
    expect(await knopf("Milch: 2, Menge eintippen")).toBeInTheDocument();
    expect(screen.queryByText("Alle Mengen stehen auf 0.")).not.toBeInTheDocument();
  });

  it("bietet Rückgängig nicht mehr an, sobald weitergezählt wird", async () => {
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Zurücksetzen");
    await tippe(nutzer, "Ja, zurücksetzen");
    await knopf("Rückgängig");
    await tippe(nutzer, "Salz mehr");
    expect(screen.queryByRole("button", { name: "Rückgängig" })).not.toBeInTheDocument();
  });

  it("sagt, wenn es die Bestellung nicht gibt", async () => {
    vi.mocked(api.ladeBestellung).mockRejectedValue(new ApiError("Gibt es nicht.", 404));
    const nutzer = zeige("?bestellung=weg");
    expect(await screen.findByRole("alert")).toHaveTextContent("Gibt es nicht.");
    await tippe(nutzer, /Zurück/);
    expect(await screen.findByText("Bei wem bestellen?")).toBeInTheDocument();
  });
});

describe("Letzte Bestellungen", () => {
  it("öffnet eine alte und übernimmt ihre Mengen", async () => {
    vi.spyOn(api, "ladeArchiv").mockResolvedValue([
      { ...BESTELLUNG, anzahl: 3 },
      { ...BESTELLUNG, id: "b0", datum: "2026-12-01" },
    ]);
    vi.mocked(api.ladeBestellung).mockResolvedValue({ ...BESTELLUNG, offen: false });
    vi.spyOn(api, "uebernimmBestellung").mockResolvedValue(STAND);
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Letzte Bestellungen");
    expect(await knopf("01.12.2026 1 Produkt")).toBeInTheDocument();
    await tippe(nutzer, "10.12.2026 3 Produkte");
    await tippe(nutzer, "Mengen übernehmen");
    expect(
      await screen.findByText("Mengen vom 10.12.2026 übernommen."),
    ).toBeInTheDocument();
    await tippe(nutzer, "Rückgängig");
    expect(api.stelleMengenHer).toHaveBeenCalledWith("v1", STAND);
  });

  it("bietet bei einem entfernten Verkäufer nichts zum Übernehmen an", async () => {
    vi.mocked(api.ladeBestellung).mockResolvedValue({
      ...BESTELLUNG,
      offen: false,
      verkaeufer_aktiv: false,
    });
    zeige("?bestellung=b1");
    await screen.findByTestId("pdf");
    expect(screen.queryByRole("button", { name: /übernehmen|ändern/ })).toBeNull();
  });

  it("erklärt, wenn es noch keine gibt - oder keine zu laden sind", async () => {
    vi.spyOn(api, "ladeArchiv").mockResolvedValueOnce([]);
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Letzte Bestellungen");
    expect(await screen.findByText(/Noch keine/)).toBeInTheDocument();
    await tippe(nutzer, /Zurück/);
    vi.mocked(api.ladeArchiv).mockRejectedValueOnce(new ApiError("Kaputt", 500));
    await tippe(nutzer, "Letzte Bestellungen");
    expect(await screen.findByRole("alert")).toHaveTextContent("Kaputt");
  });
});

describe("Liste bearbeiten", () => {
  it("fügt ein Produkt hinzu, die Packung angetippt statt getippt", async () => {
    vi.spyOn(api, "legeProduktAn").mockResolvedValue({
      id: "p3",
      name: "Dill",
      packung: "Kiste",
      menge: 0,
    });
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "+ Produkt");
    await nutzer.type(screen.getByLabelText("Produkt"), "Dill");
    await tippe(nutzer, "Kiste");
    await tippe(nutzer, "Speichern");
    expect(api.legeProduktAn).toHaveBeenCalledWith("v1", {
      name: "Dill",
      packung: "Kiste",
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("ändert ein Produkt", async () => {
    vi.spyOn(api, "aendereProdukt").mockResolvedValue(undefined);
    const nutzer = zeige(`${LISTE}&ansicht=bearbeiten`);
    await tippe(nutzer, "Salz ändern");
    const feld = screen.getByLabelText("Produkt");
    await nutzer.clear(feld);
    await nutzer.type(feld, "Meersalz{Enter}");
    expect(api.aendereProdukt).toHaveBeenCalledWith("p1", {
      name: "Meersalz",
      packung: "Kilo",
    });
  });

  it("entfernt ein Produkt und holt es zurück", async () => {
    vi.spyOn(api, "entferneProdukt").mockResolvedValue(undefined);
    vi.spyOn(api, "holeProduktZurueck").mockResolvedValue(undefined);
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Liste bearbeiten");
    await tippe(nutzer, "Salz entfernen");
    expect(await screen.findByText("Salz ist entfernt.")).toBeInTheDocument();
    await tippe(nutzer, "Rückgängig");
    expect(api.holeProduktZurueck).toHaveBeenCalledWith("p1");
  });

  it("benennt den Verkäufer um", async () => {
    vi.spyOn(api, "benenneVerkaeuferUm").mockResolvedValue(undefined);
    const nutzer = zeige(`${LISTE}&ansicht=bearbeiten`);
    await tippe(nutzer, "Verkäufer umbenennen");
    await nutzer.type(screen.getByLabelText("Name"), " Süd");
    await tippe(nutzer, "Speichern");
    expect(api.benenneVerkaeuferUm).toHaveBeenCalledWith("v1", "Hofladen Süd");
  });

  it("entfernt den Verkäufer erst nach der Rückfrage", async () => {
    vi.spyOn(api, "entferneVerkaeufer").mockResolvedValue(undefined);
    vi.spyOn(api, "holeVerkaeuferZurueck").mockResolvedValue(undefined);
    const nutzer = zeige(`${LISTE}&ansicht=bearbeiten`);
    await tippe(nutzer, "Verkäufer entfernen");
    await tippe(nutzer, "Nein, zurück");
    expect(api.entferneVerkaeufer).not.toHaveBeenCalled();
    await tippe(nutzer, "Verkäufer entfernen");
    await tippe(nutzer, "Ja, entfernen");
    expect(await screen.findByText("Hofladen ist entfernt.")).toBeInTheDocument();
    await tippe(nutzer, "Rückgängig");
    expect(api.holeVerkaeuferZurueck).toHaveBeenCalledWith("v1");
  });

  it("zeigt einen Fehler beim Entfernen", async () => {
    vi.spyOn(api, "entferneProdukt").mockRejectedValue(
      new ApiError("Nicht erlaubt", 403),
    );
    const nutzer = zeige(`${LISTE}&ansicht=bearbeiten`);
    await tippe(nutzer, "Salz entfernen");
    expect(await screen.findByRole("alert")).toHaveTextContent("Nicht erlaubt");
  });
});

describe("Zugangsdaten", () => {
  const LEER: api.Zugangsdaten = {
    kundennummer: "",
    telefon: "",
    benutzername: "",
    passwort: "",
    webadresse: "",
    notiz: "",
  };

  it("zeigt sie lesbar und kopiert sie", async () => {
    vi.spyOn(api, "ladeZugang").mockResolvedValue({
      ...LEER,
      passwort: "geheim",
      webadresse: "example.org",
    });
    const nutzer = zeige(LISTE);
    await tippe(nutzer, "Zugangsdaten");
    expect(await screen.findByText("geheim")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Öffnen" })).toHaveAttribute(
      "href",
      "https://example.org",
    );
    expect(screen.queryByText("Telefon")).not.toBeInTheDocument();

    await tippe(nutzer, "Passwort kopieren");
    expect(await navigator.clipboard.readText()).toBe("geheim");
    expect(await screen.findByText("Kopiert")).toBeInTheDocument();

    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("nein"));
    await tippe(nutzer, "Passwort kopieren");
    expect(await screen.findByRole("alert")).toHaveTextContent("Kopieren erlaubt");
  });

  it("trägt sie ein", async () => {
    vi.spyOn(api, "ladeZugang")
      .mockResolvedValueOnce(LEER)
      .mockResolvedValue({ ...LEER, kundennummer: "77" });
    vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    const nutzer = zeige(`${LISTE}&ansicht=zugang`);
    await tippe(nutzer, "Zugangsdaten eintragen");
    await nutzer.type(screen.getByLabelText("Kundennummer"), "77");
    await nutzer.type(screen.getByLabelText("Notiz"), "a{Enter}b");
    await tippe(nutzer, "Speichern");
    expect(api.speichereZugang).toHaveBeenCalledWith("v1", {
      ...LEER,
      kundennummer: "77",
      notiz: "a\nb",
    });
    expect(await screen.findByText("77")).toBeInTheDocument();
    await tippe(nutzer, "Ändern");
    expect(screen.getByLabelText("Kundennummer")).toHaveValue("77");
  });

  it("sagt, was fehlt", async () => {
    vi.spyOn(api, "ladeZugang").mockRejectedValue(new ApiError("Schlüssel fehlt", 503));
    zeige(`${LISTE}&ansicht=zugang`);
    expect(await screen.findByRole("alert")).toHaveTextContent("Schlüssel fehlt");
  });
});

describe("Excel-Liste einlesen", () => {
  const BLATT: api.ImportBlatt = {
    blatt: "Müller KG",
    verkaeufer: "Müller KG",
    neu: true,
    kundennummer: true,
    produkte_neu: [
      { name: "Salz", packung: "Kilo" },
      { name: "Dill", packung: "" },
    ],
    produkte_wieder: 0,
    produkte_vorhanden: 0,
    hinweise: ["Angaben daneben werden nicht übernommen."],
  };
  const ZWEITES = {
    ...BLATT,
    blatt: "Hof",
    verkaeufer: "Hof",
    neu: false,
    kundennummer: false,
    produkte_neu: [],
    produkte_wieder: 1,
    produkte_vorhanden: 2,
    hinweise: [],
  };
  const datei = new File(["x"], "liste.xlsx");

  it("zeigt erst, was passiert, und liest dann nur das Gewählte ein", async () => {
    vi.spyOn(api, "pruefeExcel").mockResolvedValue([BLATT, ZWEITES]);
    vi.spyOn(api, "liesExcelEin").mockResolvedValue([BLATT]);
    const nutzer = zeige();
    await tippe(nutzer, "Excel-Liste einlesen");
    await nutzer.upload(await screen.findByLabelText("Datei auswählen"), datei);

    expect(
      await screen.findByText("neuer Verkäufer, 2 neue Produkte, mit Kundennummer"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "gibt es schon, 1 Produkt kommt wieder dazu, 2 Produkte sind schon da",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Salz, Kilo")).toBeInTheDocument();
    expect(screen.getByText(/daneben/)).toBeInTheDocument();

    const haken = screen.getByRole("checkbox", { name: "Hof einlesen" });
    await nutzer.click(haken);
    await nutzer.click(haken);
    await nutzer.click(haken);
    await tippe(nutzer, "Einlesen");
    expect(await screen.findByText("Die Liste ist eingelesen")).toBeInTheDocument();
    expect(api.liesExcelEin).toHaveBeenCalledWith(datei, ["Müller KG"]);
    await tippe(nutzer, "Zu den Verkäufern");
    expect(await screen.findByText("Bei wem bestellen?")).toBeInTheDocument();
  });

  it("sagt, was an der Datei nicht stimmt, und nimmt eine andere", async () => {
    vi.spyOn(api, "pruefeExcel")
      .mockRejectedValueOnce(new ApiError("Das ist keine Excel-Datei.", 422))
      .mockResolvedValue([ZWEITES]);
    const nutzer = zeige("?ansicht=einlesen");
    await nutzer.upload(await screen.findByLabelText("Datei auswählen"), datei);
    expect(await screen.findByRole("alert")).toHaveTextContent("keine Excel-Datei");
    await nutzer.upload(await screen.findByLabelText("Datei auswählen"), datei);
    await tippe(nutzer, "Andere Datei");
    expect(await screen.findByLabelText("Datei auswählen")).toBeInTheDocument();
  });
});

describe("Einführung", () => {
  const HIER = "Einführung";

  async function durchklicken(nutzer: ReturnType<typeof userEvent.setup>) {
    await tippe(nutzer, "Los geht’s");
    await tippe(nutzer, /Beispiel-Verkäufer/);
    await tippe(nutzer, "Äpfel mehr");
    await tippe(nutzer, "Äpfel mehr");
    await tippe(nutzer, "Äpfel weniger");
    await tippe(nutzer, /Kartoffeln.*eintippen/);
    await tippe(nutzer, "1");
    await tippe(nutzer, "0");
    await tippe(nutzer, "Fertig");
    await tippe(nutzer, "Bestellung als PDF");
    expect(await screen.findByTestId("pdf")).toHaveTextContent("/einfuehrung/zettel");
    await tippe(nutzer, "Bestellt, zurücksetzen");
    await tippe(nutzer, "Ja, zurücksetzen");
    expect(await knopf("Kartoffeln: 0, Menge eintippen")).toBeInTheDocument();
    await tippe(nutzer, "Rückgängig");
    expect(await screen.findByText("Geschafft!")).toBeInTheDocument();
    await tippe(nutzer, "Fertig");
  }

  it("kommt beim ersten Mal von selbst und merkt sich, dass sie durch ist", async () => {
    stand = { ...stand, eingefuehrt: false };
    vi.spyOn(api, "merkeEinfuehrung").mockRejectedValue(new Error("egal"));
    const nutzer = zeige();
    await knopf("Los geht’s");
    expect(screen.queryByRole("button", { name: "Beenden" })).not.toBeInTheDocument();
    await durchklicken(nutzer);

    expect(await screen.findByText("Bei wem bestellen?")).toBeInTheDocument();
    expect(api.merkeEinfuehrung).toHaveBeenCalledOnce();
    expect(api.setzeMenge).not.toHaveBeenCalled();
    expect(api.bestelle).not.toHaveBeenCalled();
    expect(api.setzeZurueck).not.toHaveBeenCalled();
  });

  it("lässt nur das Gezeigte zu", async () => {
    stand = { ...stand, eingefuehrt: false };
    const nutzer = zeige();
    await tippe(nutzer, "Los geht’s");
    await tippe(nutzer, /Noch ein Verkäufer/);
    expect(
      await screen.findByText(/Tippe auf das umrandete Feld\. Hier stehen/),
    ).toBeInTheDocument();
    await tippe(nutzer, /Beispiel-Verkäufer/);
    await tippe(nutzer, "Kartoffeln mehr");
    expect(await knopf("Kartoffeln: 0, Menge eintippen")).toBeInTheDocument();
    await tippe(nutzer, "Äpfel mehr");
    expect(await knopf("Äpfel: 1, Menge eintippen")).toBeInTheDocument();
  });

  it("lässt sich unterwegs nicht mit der Zurück-Geste verklemmen", async () => {
    stand = { ...stand, eingefuehrt: false };
    const nutzer = zeige();
    await tippe(nutzer, "Los geht’s");
    await tippe(nutzer, /Beispiel-Verkäufer/);
    await tippe(nutzer, "Äpfel mehr");
    await tippe(nutzer, "Äpfel mehr");
    await tippe(nutzer, "Äpfel weniger");
    await tippe(nutzer, /Kartoffeln.*eintippen/);
    const fenster = await screen.findByRole("dialog");
    expect(fenster).toHaveTextContent("Tippe auf die 1.");
    fireEvent(fenster, new Event("cancel", { cancelable: true }));
    fenster.removeAttribute("open");
    fireEvent(fenster, new Event("close"));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("lässt sich wiederholen und dann auch beenden", async () => {
    vi.spyOn(api, "merkeEinfuehrung").mockResolvedValue(undefined);
    const nutzer = zeige();
    await tippe(nutzer, "Anleitung");
    expect(await screen.findByRole("region", { name: HIER })).toBeInTheDocument();
    await tippe(nutzer, "Los geht’s");
    await tippe(nutzer, "Beenden");
    expect(await screen.findByText("Bei wem bestellen?")).toBeInTheDocument();

    await tippe(nutzer, "Anleitung");
    await durchklicken(nutzer);
    expect(await screen.findByText("Bei wem bestellen?")).toBeInTheDocument();
    expect(api.merkeEinfuehrung).not.toHaveBeenCalled();
  });
});

describe("Eine unsichere Hand", () => {
  beforeEach(() => {
    Object.assign(SPERRE, SPERRE_ECHT);
  });

  it("zählt einen Doppeltipp aus Versehen nur einmal", async () => {
    Object.assign(SPERRE, { wechsel: 0, zaehlen: 10_000 });
    zeige(LISTE);
    const plus = await knopf("Salz mehr");
    fireEvent.click(plus);
    fireEvent.click(plus);
    expect(await knopf("Salz: 1, Menge eintippen")).toBeInTheDocument();
  });

  it("sperrt beim Zählen kaum merklich", () => {
    expect(SPERRE.zaehlen).toBeLessThanOrEqual(100);
  });

  it("nimmt gleich nach dem Wechsel der Ansicht nichts an", async () => {
    Object.assign(SPERRE, { wechsel: 10_000 });
    zeige(LISTE);
    fireEvent.click(await knopf("Salz mehr"));
    expect(await knopf("Salz: 0, Menge eintippen")).toBeInTheDocument();
    // Die Sperre überlebt sonst diesen Test.
    Object.assign(SPERRE, { wechsel: 0 });
    const { wechselMelden } = await import("./tippen");
    wechselMelden();
  });
});
