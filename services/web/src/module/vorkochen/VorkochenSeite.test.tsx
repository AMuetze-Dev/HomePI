import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { leseSchritt, leseZutat } from "./eingabe";
import { ablauf, plan, rezept, stand } from "./testdaten";
import { VorkochenSeite } from "./VorkochenSeite";

const NUTZER: Benutzer = { ...TESTBENUTZER, rechte: { vorkochen: "nutzer" } };
const LESER: Benutzer = { ...TESTBENUTZER, rechte: { vorkochen: "leser" } };

function zeige(unterseite = "woche", benutzer: Benutzer = NUTZER, pfad?: string) {
  return render(
    <MemoryRouter>
      {mitAnmeldung(<VorkochenSeite unterseite={unterseite} pfad={pfad} />, benutzer)}
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe("Woche", () => {
  it("zeigt zuerst einen Ladehinweis", () => {
    vi.spyOn(api, "ladeStand").mockReturnValue(new Promise(() => {}));
    zeige();
    expect(
      screen.getByRole("status", { name: "Woche wird geladen" }),
    ).toBeInTheDocument();
  });

  it("sagt im Erstzustand, was zu tun ist", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ eingerichtet: false }));
    zeige();
    expect(await screen.findByText("Noch keine Rezepte")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Einrichten" })).toBeInTheDocument();
  });

  it("setzt die Woche mit einem Tipp auf die Einkaufsliste - ohne Vorrat", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const liste = vi.spyOn(api, "aufDieListe").mockResolvedValue({});
    const status = vi
      .spyOn(api, "setzePlanStatus")
      .mockResolvedValue(plan({ status: "einkauf" }));
    zeige();

    await userEvent.click(
      await screen.findByRole("button", { name: "Auf die Einkaufsliste (2)" }),
    );

    await waitFor(() => expect(status).toHaveBeenCalledWith("p1", "einkauf"));
    expect(liste.mock.calls).toEqual([
      ["Hähnchenbrust 2 kg", 1],
      ["Basmatireis 500 g", 2],
    ]);
  });

  it("trägt nach einem Abbruch beim zweiten Versuch nur den Rest ein", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const liste = vi
      .spyOn(api, "aufDieListe")
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new ApiError("Keine Verbindung", 503))
      .mockResolvedValue({});
    vi.spyOn(api, "setzePlanStatus").mockResolvedValue(plan({ status: "einkauf" }));
    zeige();

    const knopf = await screen.findByRole("button", {
      name: "Auf die Einkaufsliste (2)",
    });
    await userEvent.click(knopf);
    expect(
      await screen.findByText(/1 von 2 Posten stehen schon auf der Liste/),
    ).toBeInTheDocument();

    await userEvent.click(knopf);
    await waitFor(() => expect(liste).toHaveBeenCalledTimes(3));
    expect(liste.mock.calls[2]).toEqual(["Basmatireis 500 g", 2]);
  });

  it("nach dem Einkauf ist Kochen die Handlung", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({ plan: plan({ status: "einkauf" }) }),
    );
    zeige();
    expect(
      await screen.findByRole("button", { name: "Kochen starten" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Einkaufsliste/ }),
    ).not.toBeInTheDocument();
  });

  it("bewertet mit einem Tipp", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({
        bewerten: [{ plan_id: "alt", rezept: rezept({ status: "probe" }), probe: true }],
      }),
    );
    const bewerte = vi
      .spyOn(api, "bewerte")
      .mockResolvedValue(rezept({ status: "bewaehrt" }));
    zeige();

    const abschnitt = (
      await screen.findByRole("heading", { name: "Wie war's?" })
    ).closest("section");
    await userEvent.click(
      within(abschnitt as HTMLElement).getByRole("button", { name: "Gut" }),
    );

    expect(bewerte).toHaveBeenCalledWith("r1", true, "alt");
  });

  it("nimmt eine Idee zum Probieren", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ ideen: [rezept()] }));
    const status = vi
      .spyOn(api, "setzeStatus")
      .mockResolvedValue(rezept({ status: "probe" }));
    zeige();

    await userEvent.click(await screen.findByRole("button", { name: "Probieren" }));

    expect(status).toHaveBeenCalledWith("r1", "probe");
  });

  it("nennt den Grund, warum neue Ideen warten", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({
        hindernis:
          "Neue Ideen warten. Das Gratis-Kontingent ist aufgebraucht. Nächster Versuch um 14:05 Uhr.",
        auftraege: [
          {
            id: "a1",
            wuensche: [{ art: "sosse", anzahl: 2 }],
            freitext: "",
            zustand: "wartet",
            fehler: null,
            selbst: true,
            ergebnis: 0,
            angelegt: "2026-12-17T10:00:00Z",
          },
        ],
      }),
    );
    zeige();
    expect(await screen.findByText(/Nächster Versuch um 14:05 Uhr/)).toBeInTheDocument();
  });

  it("tauscht ein einzelnes Rezept und zeigt gleich die neue Woche", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const neu = plan();
    neu.gerichte[0]!.name = "Chili";
    const tausche = vi.spyOn(api, "tausche").mockResolvedValue(neu);
    zeige();

    const gerichte = await screen.findByRole("region", {
      name: "Gerichte für Geniesserin",
    });
    await userEvent.click(within(gerichte).getByRole("button", { name: "Tauschen" }));
    expect(tausche).toHaveBeenLastCalledWith("p1", "r1");
    expect(await within(gerichte).findByText("Chili")).toBeInTheDocument();

    const boxen = screen.getByRole("region", { name: "Boxen für Kochender" });
    await userEvent.click(within(boxen).getAllByRole("button", { name: "Tauschen" })[1]!);
    expect(tausche).toHaveBeenLastCalledWith("p1", "b1");
  });

  it("behält die Woche, wenn es keine andere Zusammenstellung gibt", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const wuerfle = vi
      .spyOn(api, "wuerfle")
      .mockRejectedValue(new ApiError("Es gibt keine andere Zusammenstellung", 409));
    zeige();

    await userEvent.click(
      await screen.findByRole("button", { name: "Andere Zusammenstellung" }),
    );
    expect(wuerfle).toHaveBeenCalledWith("p1");
    expect(
      await screen.findByText("Es gibt keine andere Zusammenstellung"),
    ).toBeInTheDocument();
    expect(screen.getByText("Linsen-Dal")).toBeInTheDocument();
  });

  it("setzt Vorrat erst auf die Liste, wenn man ihn anhakt", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const liste = vi.spyOn(api, "aufDieListe").mockResolvedValue({});
    vi.spyOn(api, "setzePlanStatus").mockResolvedValue(plan({ status: "einkauf" }));
    zeige();

    await userEvent.click(await screen.findByText(/Einkauf ansehen/));
    await userEvent.click(screen.getByRole("checkbox", { name: /Salz/ }));
    await userEvent.click(screen.getByRole("checkbox", { name: /Hähnchenbrust/ }));
    await userEvent.click(
      screen.getByRole("button", { name: "Auf die Einkaufsliste (2)" }),
    );
    await waitFor(() =>
      expect(liste.mock.calls).toEqual([
        ["Basmatireis 500 g", 2],
        ["Salz 20 g", 1],
      ]),
    );
  });

  it("nimmt den Einkauf zurück", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({ plan: plan({ status: "einkauf" }) }),
    );
    const status = vi.spyOn(api, "setzePlanStatus").mockResolvedValue(plan());
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Einkauf zurücknehmen" }),
    );
    expect(status).toHaveBeenCalledWith("p1", "entwurf");
  });

  it("bestellt Ideen und behält den Wunsch, wenn es nicht klappt", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const bestelle = vi
      .spyOn(api, "bestelle")
      .mockRejectedValueOnce(new ApiError("Keine Verbindung", 503))
      .mockResolvedValue({} as api.Auftrag);
    zeige();

    await userEvent.click(await screen.findByRole("button", { name: "Ideen bestellen" }));
    await userEvent.click(screen.getByRole("radio", { name: "Soße" }));
    await userEvent.type(screen.getByLabelText("Wunsch"), "scharf");
    const senden = screen.getByRole("button", { name: "Zwei Ideen bestellen" });
    await userEvent.click(senden);
    expect(await screen.findByText("Keine Verbindung")).toBeInTheDocument();
    expect(screen.getByLabelText("Wunsch")).toHaveValue("scharf");

    await userEvent.click(senden);
    await waitFor(() => expect(senden).not.toBeInTheDocument());
    expect(bestelle).toHaveBeenLastCalledWith([{ art: "sosse", anzahl: 2 }], "scharf");
  });

  it("versucht einen gescheiterten Auftrag nochmal", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({
        auftraege: [
          {
            id: "a1",
            wuensche: [{ art: "sosse", anzahl: 2 }],
            freitext: "scharf",
            zustand: "gescheitert",
            fehler: "Gemini hat nicht geantwortet",
            selbst: false,
            ergebnis: 0,
            angelegt: "2026-12-17T10:00:00Z",
          },
        ],
      }),
    );
    const nochmal = vi.spyOn(api, "nochmal").mockResolvedValue({} as api.Auftrag);
    zeige();
    expect(await screen.findByText("Gemini hat nicht geantwortet")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nochmal" }));
    expect(nochmal).toHaveBeenCalledWith("a1");
  });

  it.each([
    ["Kenne ich", "bewaehrt"],
    ["Weg", "verworfen"],
    ["Doch nicht", "neu"],
  ])("Probe: „%s“ setzt den Status", async (knopf, erwartet) => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({ proben: [rezept({ status: "probe" })] }),
    );
    const status = vi.spyOn(api, "setzeStatus").mockResolvedValue(rezept());
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: knopf }));
    expect(status).toHaveBeenCalledWith("r1", erwartet);
  });

  it("zeigt Lesern keine Handlungen", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ ideen: [rezept()] }));
    zeige("woche", LESER);
    expect((await screen.findAllByText("Linsen-Dal")).length).toBeGreaterThan(0);
    expect(
      screen.queryByRole("button", { name: /Einkaufsliste/ }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Probieren" })).not.toBeInTheDocument();
  });
});

describe("Kochanzeige", () => {
  function kochbereit() {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({ plan: plan({ status: "einkauf" }) }),
    );
    vi.spyOn(api, "ladeAblauf").mockResolvedValue(ablauf());
    vi.spyOn(api, "merkeSchritt").mockResolvedValue(undefined);
  }

  it("erklärt, dass erst eingekauft wird", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige("kochen");
    expect(await screen.findByText("Noch nichts eingekauft")).toBeInTheDocument();
  });

  it("geht Schritt für Schritt weiter und zurück, auch mit den Pfeiltasten", async () => {
    kochbereit();
    zeige("kochen");

    expect(await screen.findByText("Hähnchen würfeln und würzen.")).toBeInTheDocument();
    expect(screen.getByText("Hähnchenbrust 1,8 kg")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Weiter" }));
    expect(screen.getByText("Backen.")).toBeInTheDocument();
    expect(screen.getByText("200 °C")).toBeInTheDocument();

    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getByText("Hähnchen würfeln und würzen.")).toBeInTheDocument();
  });

  it("startet einen Timer, der neben der Karte weiterläuft", async () => {
    kochbereit();
    zeige("kochen");
    await userEvent.click(await screen.findByRole("button", { name: "Weiter" }));
    await userEvent.click(screen.getByRole("button", { name: "Timer 25 min" }));

    const timer = screen.getByRole("list", { name: "Laufende Timer" });
    expect(within(timer).getByText(/Hähnchen: Ofen/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Zurück" }));
    expect(screen.getByRole("list", { name: "Laufende Timer" })).toBeInTheDocument();
  });

  it("springt über die Übersicht", async () => {
    kochbereit();
    zeige("kochen");
    await userEvent.click(await screen.findByRole("button", { name: "Alle Schritte" }));
    await userEvent.click(screen.getByRole("button", { name: /Packen/ }));
    expect(screen.getByRole("button", { name: "Fertig gekocht" })).toBeInTheDocument();
  });

  it("meldet am Ende fertig gekocht", async () => {
    kochbereit();
    const status = vi
      .spyOn(api, "setzePlanStatus")
      .mockResolvedValue(plan({ status: "gekocht" }));
    zeige("kochen");
    await userEvent.click(await screen.findByRole("button", { name: "Weiter" }));
    await userEvent.click(screen.getByRole("button", { name: "Weiter" }));
    await userEvent.click(screen.getByRole("button", { name: "Fertig gekocht" }));
    expect(status).toHaveBeenCalledWith("p1", "gekocht");
  });

  it("fragt beim Packen nach den Etiketten und druckt sie über den Pi", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(
      stand({ plan: plan({ status: "einkauf" }), drucker: true }),
    );
    vi.spyOn(api, "ladeAblauf").mockResolvedValue(ablauf());
    vi.spyOn(api, "merkeSchritt").mockResolvedValue(undefined);
    const drucke = vi
      .spyOn(api, "druckeWoche")
      .mockResolvedValue({ etiketten: 6, blaetter: 1 });
    zeige("kochen");
    await userEvent.click(await screen.findByRole("button", { name: "Alle Schritte" }));
    await userEvent.click(screen.getByRole("button", { name: /Packen/ }));

    // Eine Box und fünf Portionen Dal.
    expect(screen.getByText(/6 Etiketten · 1 Blatt A4/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Etiketten drucken" }));

    expect(drucke).toHaveBeenCalledWith("p1");
    expect(await screen.findByText(/Ist beim Drucker/)).toBeInTheDocument();
  });

  it("bietet ohne Drucker die Etiketten als PDF an", async () => {
    kochbereit();
    zeige("kochen");
    await userEvent.click(await screen.findByRole("button", { name: "Alle Schritte" }));
    await userEvent.click(screen.getByRole("button", { name: /Packen/ }));

    expect(screen.queryByRole("button", { name: "Etiketten drucken" })).toBeNull();
    expect(screen.getByRole("link", { name: "Als PDF" })).toHaveAttribute(
      "href",
      expect.stringContaining("/vorkochen/plaene/p1/etiketten.pdf"),
    );
  });
});

describe("Adressen aus dem QR-Code", () => {
  it("zeigt eine Box mit Nährwerten und Inhalt", async () => {
    vi.spyOn(api, "ladePlan").mockResolvedValue(plan({ status: "gekocht" }));
    zeige("woche", LESER, "box/p1/1");

    expect(await screen.findByText("1180 kcal · 62 g Eiweiß")).toBeInTheDocument();
    expect(screen.getByText("20 g Fett · 150 g Kohlenhydrate")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Hähnchen" })).toHaveAttribute(
      "href",
      "/modul/vorkochen/rezepte/e1",
    );
  });

  it("sagt, wenn es die Box nicht mehr gibt", async () => {
    vi.spyOn(api, "ladePlan").mockResolvedValue(plan());
    zeige("woche", LESER, "box/p1/9");

    expect(await screen.findByText("Diese Box gibt es nicht mehr")).toBeInTheDocument();
  });

  it("zeigt ein Rezept unter seiner eigenen Adresse samt Etiketten", async () => {
    vi.spyOn(api, "ladeRezept").mockResolvedValue(rezept());
    vi.spyOn(api, "ladeEinstellungen").mockRejectedValue(new Error("egal"));
    zeige("rezepte", NUTZER, "r1");

    expect(
      await screen.findByRole("heading", { name: "Linsen-Dal" }),
    ).toBeInTheDocument();
    // Ein Gericht: so viele Etiketten wie Portionen.
    expect(screen.getByText(/4 Etiketten/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Als PDF" })).toHaveAttribute(
      "href",
      expect.stringContaining("/vorkochen/rezepte/r1/etiketten.pdf?anzahl=4"),
    );
  });

  it("löscht ein Rezept erst nach Rückfrage", async () => {
    vi.spyOn(api, "ladeRezept").mockResolvedValue(rezept());
    vi.spyOn(api, "ladeEinstellungen").mockRejectedValue(new Error("egal"));
    vi.spyOn(api, "ladeRezepte").mockResolvedValue([]);
    const loeschen = vi.spyOn(api, "loescheRezept").mockResolvedValue(undefined);
    zeige("rezepte", NUTZER, "r1");

    await userEvent.click(await screen.findByRole("button", { name: "Löschen" }));
    const rueckfrage = screen.getByRole("alertdialog", { name: "„Linsen-Dal“ löschen?" });
    expect(loeschen).not.toHaveBeenCalled();
    await userEvent.click(within(rueckfrage).getByRole("button", { name: "Löschen" }));
    expect(loeschen).toHaveBeenCalledWith("r1");
  });

  it("ändert ein Rezept und behält Zutaten und Gerät", async () => {
    vi.spyOn(api, "ladeRezept").mockResolvedValue(rezept());
    vi.spyOn(api, "ladeEinstellungen").mockRejectedValue(new Error("egal"));
    const aendere = vi.spyOn(api, "aendereRezept").mockResolvedValue(rezept());
    zeige("rezepte", NUTZER, "r1");

    await userEvent.click(await screen.findByRole("button", { name: "Ändern" }));
    const formular = screen.getByRole("form", { name: "Rezept" });
    const portionen = within(formular).getByLabelText("Portionen");
    await userEvent.clear(portionen);
    await userEvent.type(portionen, "6");
    await userEvent.click(within(formular).getByRole("button", { name: "Speichern" }));

    await waitFor(() => expect(formular).not.toBeInTheDocument());
    expect(aendere).toHaveBeenCalledWith(
      "r1",
      expect.objectContaining({
        name: "Linsen-Dal",
        portionen: 6,
        zutaten: [{ name: "Linsen", gramm: 500 }],
        schritte: [expect.objectContaining({ text: "Kochen.", geraet: "herd" })],
      }),
    );
  });

  it("druckt so viele Etiketten, wie eingetragen sind", async () => {
    vi.spyOn(api, "ladeRezept").mockResolvedValue(rezept());
    vi.spyOn(api, "ladeEinstellungen").mockResolvedValue({
      drucker: "192.168.0.9",
    } as api.Einstellungen);
    const drucke = vi
      .spyOn(api, "druckeRezept")
      .mockResolvedValue({ etiketten: 7, blaetter: 1 });
    zeige("rezepte", NUTZER, "r1");

    await userEvent.type(await screen.findByLabelText("Wie viele"), "7");
    await userEvent.click(
      await screen.findByRole("button", { name: "Etiketten drucken" }),
    );
    expect(drucke).toHaveBeenCalledWith("r1", 7);
  });

  it.each([
    ["Kenne ich", "bewaehrt"],
    ["Probieren", "probe"],
    ["Weg", "verworfen"],
  ])("Rezept: „%s“ setzt den Status", async (knopf, erwartet) => {
    vi.spyOn(api, "ladeRezept").mockResolvedValue(rezept());
    vi.spyOn(api, "ladeEinstellungen").mockRejectedValue(new Error("egal"));
    const status = vi.spyOn(api, "setzeStatus").mockResolvedValue(rezept());
    zeige("rezepte", NUTZER, "r1");
    await userEvent.click(await screen.findByRole("button", { name: knopf }));
    expect(status).toHaveBeenCalledWith("r1", erwartet);
  });

  it("führt aus der Liste zur Adresse des Rezepts", async () => {
    vi.spyOn(api, "ladeRezepte").mockResolvedValue([rezept({ status: "bewaehrt" })]);
    zeige("rezepte");

    expect(await screen.findByRole("link", { name: "Linsen-Dal" })).toHaveAttribute(
      "href",
      "/modul/vorkochen/rezepte/r1",
    );
  });
});

describe("Rezepte", () => {
  it("liest Zutatenzeilen", () => {
    expect(leseZutat("Hähnchenbrust 1,5 kg")).toEqual({
      name: "Hähnchenbrust",
      gramm: 1500,
    });
    expect(leseZutat("Reis 600 g")).toEqual({ name: "Reis", gramm: 600 });
    expect(leseZutat("Salz")).toBeNull();
  });

  it("liest Schritte mit Gerät, Temperatur und Zeit", () => {
    expect(leseSchritt("Ofen 200 °C 25 min: Backen.")).toEqual({
      text: "Backen.",
      geraet: "ofen",
      aktiv_min: 2,
      passiv_min: 25,
      temperatur: 200,
    });
    expect(leseSchritt("Hähnchen würfeln.")).toMatchObject({
      geraet: "hand",
      aktiv_min: 5,
    });
  });

  it("behält die Eingabe, wenn das Anlegen fehlschlägt", async () => {
    vi.spyOn(api, "ladeRezepte").mockResolvedValue([]);
    vi.spyOn(api, "legeRezeptAn").mockRejectedValue(
      new ApiError("Name ist zu lang", 422),
    );
    zeige("rezepte");

    await userEvent.click(await screen.findByRole("button", { name: "Rezept anlegen" }));
    const formular = screen.getByRole("form", { name: "Rezept" });
    await userEvent.type(within(formular).getByLabelText("Name"), "Chili");
    await userEvent.type(within(formular).getByLabelText(/Zutaten/), "Bohnen 400 g");
    await userEvent.type(within(formular).getByLabelText(/Schritte/), "Kochen.");
    await userEvent.click(within(formular).getByRole("button", { name: "Anlegen" }));

    expect(await screen.findByText("Name ist zu lang")).toBeInTheDocument();
    expect(within(formular).getByLabelText("Name")).toHaveValue("Chili");
  });
});

describe("Drucker", () => {
  const WERTE: api.Einstellungen = {
    personen: [{ name: "Ich", art: "baukasten", portionen: 10, kcal: 1200, eiweiss: 65 }],
    kochtag: 4,
    geraete: ["ofen", "herd"],
    herdplatten: 4,
    bleche: 2,
    koeche: 1,
    budget_monat: 600,
    zeit_max_min: 150,
    ideen_selbst: true,
    drucker: "192.168.0.114",
  };

  it.each([
    ["application/pdf", /HP OfficeJet antwortet und druckt die Etiketten als PDF/],
    [
      "image/pwg-raster",
      /HP OfficeJet antwortet und druckt die Etiketten als Rasterbild/,
    ],
  ])("sagt, wie gedruckt wird (%s)", async (format, text) => {
    vi.spyOn(api, "ladeEinstellungen").mockResolvedValue(WERTE);
    vi.spyOn(api, "pruefeDrucker").mockResolvedValue({ modell: "HP OfficeJet", format });
    zeige("einstellungen");

    await userEvent.click(await screen.findByRole("button", { name: "Drucker prüfen" }));

    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it("warnt, wenn der Drucker nichts Passendes annimmt", async () => {
    vi.spyOn(api, "ladeEinstellungen").mockResolvedValue(WERTE);
    vi.spyOn(api, "pruefeDrucker").mockResolvedValue({
      modell: "Billigdrucker",
      format: null,
    });
    zeige("einstellungen");

    await userEvent.click(await screen.findByRole("button", { name: "Drucker prüfen" }));

    expect(
      await screen.findByText(
        /Billigdrucker antwortet, nimmt aber weder PDF noch PWG-Raster an/,
      ),
    ).toBeInTheDocument();
  });
});
