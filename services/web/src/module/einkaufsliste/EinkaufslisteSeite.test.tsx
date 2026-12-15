import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { EinkaufslisteSeite } from "./EinkaufslisteSeite";
import { fach, speicherAblage, type Ablage } from "./offline";
import { TAG, eintrag, stand } from "./testdaten";
import { AUFFRISCHEN_MS, nimmAblage } from "./useEinkauf";

const VERWALTER: Benutzer = { ...TESTBENUTZER, rechte: { einkaufsliste: "verwalter" } };
const NUTZER: Benutzer = { ...TESTBENUTZER, rechte: { einkaufsliste: "nutzer" } };
const LESER: Benutzer = { ...TESTBENUTZER, rechte: { einkaufsliste: "leser" } };

let ablage: Ablage;

beforeEach(() => {
  // Feste Uhr ohne Timer-Attrappe: der Einkaufstag ist dann der 17.12.
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-17T08:00:00Z"));
  ablage = speicherAblage();
  nimmAblage(ablage);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  nimmAblage(null);
});

function zeige(unterseite = "liste", benutzer: Benutzer = VERWALTER) {
  return render(mitAnmeldung(<EinkaufslisteSeite unterseite={unterseite} />, benutzer));
}

async function geladen() {
  return screen.findByRole("heading", { name: "Wo einkaufen?" });
}

describe("Liste und Empfehlung", () => {
  it("zeigt die Liste, die Empfehlung mit Grund und Penny daneben", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();

    expect(api.ladeStand).toHaveBeenCalledWith(TAG, expect.anything());
    expect(screen.getByText("2 offen".replace("2", "3"))).toBeInTheDocument();
    const liste = screen.getByRole("list", { name: "Einkaufsliste" });
    expect(within(liste).getByText("Milch")).toBeInTheDocument();
    expect(within(liste).getByText("2×")).toBeInTheDocument();

    // Kaufland: 7,50 + 0,60 = 8,10 EUR, Aldi 0,54 EUR.
    expect(
      screen.getByText(/spart 8,10 € bei 2 Artikeln - 7,56 € mehr als Aldi Nord/),
    ).toBeInTheDocument();
    expect(screen.getByText("Empfehlung")).toBeInTheDocument();
    expect(screen.getByText("Kein Angebot für: Nutella")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Penny" })).toBeInTheDocument();
    expect(screen.getByText("BÄRENMARKE Milch")).toBeInTheDocument();
  });

  it("klappt die Treffer einer Kette auf", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: /Aldi Nord/ }));

    const link = screen.getByRole("link", { name: "Frische Milch" });
    expect(link).toHaveAttribute("href", "https://www.aldi-nord.de/produkt/milch.html");
    expect(screen.getByText("statt 1,49 €")).toBeInTheDocument();
  });

  it("zeigt Kartenpreise mit ihrer Bedingung", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: /Kaufland/ }));

    expect(screen.getByText("Kaufland Card")).toBeInTheDocument();
    expect(screen.getByText("spart 7,50 €")).toBeInTheDocument();
  });

  it("erklaert die leere Liste", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ eintraege: [] }));
    zeige();

    expect(await screen.findByText("Die Liste ist leer")).toBeInTheDocument();
    expect(screen.getByText("Nichts zu vergleichen")).toBeInTheDocument();
  });

  it("bietet den ersten Abruf an, solange keine Kette abgerufen ist", async () => {
    const leer = stand();
    leer.abrufe = leer.abrufe.map((a) => ({ ...a, letzter_erfolg: null }));
    vi.spyOn(api, "ladeStand").mockResolvedValue(leer);
    const abruf = vi.spyOn(api, "rufeNeuAb").mockResolvedValue([]);
    zeige();

    await userEvent.click(await screen.findByRole("button", { name: "Jetzt abrufen" }));

    expect(abruf).toHaveBeenCalled();
  });

  it("sagt, wenn keine Kette etwas spart", async () => {
    const ohne = stand();
    ohne.empfehlung = { ...ohne.empfehlung, empfohlen: null };
    vi.spyOn(api, "ladeStand").mockResolvedValue(ohne);
    zeige();

    expect(
      await screen.findByText(/Keine Kette spart diesmal etwas/),
    ).toBeInTheDocument();
  });

  it("laedt fuer einen anderen Einkaufstag neu", async () => {
    const laden = vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();

    // Ein Datumsfeld tippt man in jsdom nicht - es wird gesetzt.
    fireEvent.change(screen.getByLabelText("Einkaufstag"), {
      target: { value: "2026-12-19" },
    });

    await waitFor(() =>
      expect(laden).toHaveBeenCalledWith("2026-12-19", expect.anything()),
    );
  });

  it("zeigt den Abrufstatus je Kette samt Fehler", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const abruf = vi.spyOn(api, "rufeNeuAb").mockResolvedValue([]);
    zeige();
    await geladen();

    expect(screen.getByText(/Letzter Versuch: .*Antwort 503/)).toBeInTheDocument();
    expect(screen.getByText("noch nicht abgerufen")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Neu abrufen" }));
    expect(abruf).toHaveBeenCalled();
  });

  it("zeigt den Fehler des Backends woertlich", async () => {
    vi.spyOn(api, "ladeStand").mockRejectedValue(new ApiError("Kaputt im Backend", 500));
    zeige();

    expect(await screen.findByRole("alert")).toHaveTextContent("Kaputt im Backend");
  });
});

describe("Eintragen und aendern", () => {
  it("traegt mit Anzahl ein und leert danach das Formular", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const anlegen = vi.spyOn(api, "legeEintragAn").mockResolvedValue(eintrag("Butter"));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    const formular = screen.getByRole("form", { name: "Eintragen" });
    await userEvent.type(within(formular).getByLabelText("Was?"), "Butter");
    const anzahl = within(formular).getByLabelText("Anzahl");
    await userEvent.clear(anzahl);
    await userEvent.type(anzahl, "3");
    await userEvent.click(within(formular).getByRole("button", { name: "Eintragen" }));

    expect(anlegen).toHaveBeenCalledWith("Butter", 3);
    await waitFor(() => expect(within(formular).getByLabelText("Was?")).toHaveValue(""));
    await userEvent.click(within(formular).getByRole("button", { name: "Fertig" }));
    expect(screen.queryByRole("form", { name: "Eintragen" })).not.toBeInTheDocument();
  });

  it("traegt sofort ein, bevor der Server antwortet", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    vi.spyOn(api, "legeEintragAn").mockReturnValue(new Promise(() => {}));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    const formular = screen.getByRole("form", { name: "Eintragen" });
    await userEvent.type(within(formular).getByLabelText("Was?"), "Butter");
    await userEvent.click(within(formular).getByRole("button", { name: "Eintragen" }));

    expect(screen.getByRole("checkbox", { name: "Butter" })).toBeInTheDocument();
    expect(within(formular).getByLabelText("Was?")).toHaveValue("");
  });

  it("behaelt die Eingabe, wenn das Eintragen scheitert", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    vi.spyOn(api, "legeEintragAn").mockRejectedValue(new TypeError("Failed to fetch"));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    const formular = screen.getByRole("form", { name: "Eintragen" });
    await userEvent.type(within(formular).getByLabelText("Was?"), "Butter");
    await userEvent.click(within(formular).getByRole("button", { name: "Eintragen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Keine Verbindung");
    expect(within(formular).getByLabelText("Was?")).toHaveValue("Butter");
  });

  it("zaehlt sofort und sendet nach einer Pause nur den letzten Wert", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    // Der Server antwortet nie - die Anzeige wartet trotzdem nicht.
    const anzahl = vi.spyOn(api, "aendereAnzahl").mockReturnValue(new Promise(() => {}));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Milch ändern" }));
    const mehr = screen.getByRole("button", { name: "Milch: eins mehr" });
    await userEvent.click(mehr);
    await userEvent.click(mehr);
    await userEvent.click(mehr);
    await userEvent.click(screen.getByRole("button", { name: "Milch: eins weniger" }));

    expect(screen.getByText("4×")).toBeInTheDocument();
    expect(anzahl).not.toHaveBeenCalled();
    await waitFor(() => expect(anzahl).toHaveBeenCalledWith("id-Milch", 4));
    expect(anzahl).toHaveBeenCalledTimes(1);
  });

  it("nimmt die Anzahl zurueck, wenn der Server ablehnt", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    vi.spyOn(api, "aendereAnzahl").mockRejectedValue(
      new ApiError("Diesen Eintrag gibt es nicht mehr.", 404),
    );
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Milch ändern" }));
    await userEvent.click(screen.getByRole("button", { name: "Milch: eins mehr" }));
    expect(screen.getByText("3×")).toBeInTheDocument();

    expect(await screen.findByRole("alert")).toHaveTextContent("gibt es nicht mehr");
    expect(screen.getByText("2×")).toBeInTheDocument();
  });

  it("entfernt sofort, bevor der Server antwortet", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const entfernen = vi
      .spyOn(api, "entferneEintrag")
      .mockReturnValue(new Promise(() => {}));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Milch ändern" }));
    await userEvent.click(screen.getByRole("button", { name: "Milch entfernen" }));

    expect(entfernen).toHaveBeenCalledWith("id-Milch");
    expect(screen.queryByRole("checkbox", { name: "Milch" })).not.toBeInTheDocument();
  });

  it("holt einen Eintrag zurueck, den der Server nicht entfernt", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    vi.spyOn(api, "entferneEintrag").mockRejectedValue(new TypeError("Failed to fetch"));
    zeige();
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: "Milch ändern" }));
    await userEvent.click(screen.getByRole("button", { name: "Milch entfernen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Keine Verbindung");
    expect(screen.getByRole("checkbox", { name: "Milch" })).toBeInTheDocument();
  });

  it("entfernt die Erledigten", async () => {
    const mitErledigt = stand({
      eintraege: [eintrag("Milch", { erledigt: true }), eintrag("Bier")],
    });
    vi.spyOn(api, "ladeStand").mockResolvedValue(mitErledigt);
    const entfernen = vi
      .spyOn(api, "entferneErledigte")
      .mockResolvedValue({ entfernt: 1 });
    zeige();
    await geladen();

    expect(screen.getByText("1 erledigt")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Erledigte entfernen" }));
    expect(entfernen).toHaveBeenCalled();
  });

  it("ein Leser sieht alles, aendert aber nichts", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige("liste", LESER);
    await geladen();

    expect(screen.queryByRole("button", { name: "Eintragen" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Neu abrufen" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Milch ändern" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Milch" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: /passt nicht/ })).not.toBeInTheDocument();
  });
});

describe("Abhaken und Melden - auch offline", () => {
  it("hakt ab und sendet die Uhrzeit des Geraets mit", async () => {
    const erledigt = stand();
    erledigt.eintraege[0] = { ...erledigt.eintraege[0]!, erledigt: true };
    vi.spyOn(api, "ladeStand").mockResolvedValueOnce(stand()).mockResolvedValue(erledigt);
    const abhaken = vi.spyOn(api, "hakeAb").mockResolvedValue(eintrag("Milch"));
    zeige("liste", NUTZER);
    await geladen();

    await userEvent.click(screen.getByRole("checkbox", { name: "Milch" }));

    await waitFor(() =>
      expect(abhaken).toHaveBeenCalledWith("id-Milch", {
        erledigt: true,
        geaendert_am: "2026-12-17T08:00:00.000Z",
      }),
    );
    await waitFor(() =>
      expect(screen.getByRole("checkbox", { name: "Milch" })).toBeChecked(),
    );
    expect(screen.queryByText(/wartet/)).not.toBeInTheDocument();
  });

  it("zeigt offline den abgelegten Stand und reiht Abgehaktes ein", async () => {
    await fach(ablage, TESTBENUTZER.id).merkeStand(
      stand(),
      new Date("2026-12-17T07:30:00Z"),
    );
    const laden = vi
      .spyOn(api, "ladeStand")
      .mockRejectedValue(new TypeError("Failed to fetch"));
    const abhaken = vi
      .spyOn(api, "hakeAb")
      .mockRejectedValue(new TypeError("Failed to fetch"));
    zeige("liste", NUTZER);

    expect(
      await screen.findByText(/Offline - du siehst den Stand vom 17\.12\., \d\d:30/),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("checkbox", { name: "Milch" }));

    expect(await screen.findByText(/1 Änderung wartet/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Milch" })).toBeChecked();
    expect(abhaken).toHaveBeenCalledTimes(1);

    // Wieder Netz: die Schlange geht hinaus, dann kommt der frische Stand.
    const erledigt = stand();
    erledigt.eintraege[0] = { ...erledigt.eintraege[0]!, erledigt: true };
    abhaken.mockResolvedValue(eintrag("Milch", { erledigt: true }));
    laden.mockResolvedValue(erledigt);
    act(() => {
      window.dispatchEvent(new Event("online"));
    });

    await waitFor(() => expect(screen.queryByText(/Offline/)).not.toBeInTheDocument());
    expect(abhaken).toHaveBeenCalledTimes(2);
    expect(await fach(ablage, TESTBENUTZER.id).warteschlange()).toEqual([]);
    expect(screen.getByRole("checkbox", { name: "Milch" })).toBeChecked();
  });

  it("zeigt den abgelegten Stand sofort, ohne sich offline zu nennen", async () => {
    // In der Vorschau aufgefallen: /stand braucht dort 0,7 s, auf dem Pi
    // laenger - so lange stand bei jedem Abhaken "Offline" da.
    await fach(ablage, TESTBENUTZER.id).merkeStand(stand(), new Date());
    vi.spyOn(api, "ladeStand").mockReturnValue(new Promise(() => {}));
    zeige("liste", NUTZER);

    expect(await screen.findByRole("checkbox", { name: "Milch" })).toBeInTheDocument();
    expect(screen.queryByText(/Offline/)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Einkaufstag")).toBeEnabled();
  });

  it("meldet eine falsche Zuordnung", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    const melden = vi.spyOn(api, "melde").mockResolvedValue({} as api.Meldung);
    zeige("liste", NUTZER);
    await geladen();

    await userEvent.click(screen.getByRole("button", { name: /Kaufland/ }));
    await userEvent.click(
      screen.getByRole("button", { name: "Weihenstephan H-Milch passt nicht zu Milch" }),
    );

    await waitFor(() =>
      expect(melden).toHaveBeenCalledWith({
        begriff: "Milch",
        produkt: "Weihenstephan H-Milch",
        kette: "kaufland",
      }),
    );
  });

  it("ohne Netz und ohne abgelegten Stand sagt es das", async () => {
    vi.spyOn(api, "ladeStand").mockRejectedValue(new TypeError("Failed to fetch"));
    zeige();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "noch kein Stand abgelegt",
    );
  });

  it("ein anderer Benutzer sieht den abgelegten Stand nicht", async () => {
    await fach(ablage, "jemand-anders").merkeStand(stand(), new Date());
    vi.spyOn(api, "ladeStand").mockRejectedValue(new TypeError("Failed to fetch"));
    zeige();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "noch kein Stand abgelegt",
    );
  });
});

describe("Alexa", () => {
  const ALEXA: api.Alexa = {
    letzter_versuch: "2026-12-17T07:58:00Z",
    letzter_erfolg: "2026-12-17T07:58:00Z",
    fehler: null,
    gestoert: false,
  };

  it("zeigt nichts davon, solange sie nicht angebunden ist", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();

    expect(screen.queryByText(/Alexa/)).not.toBeInTheDocument();
  });

  it("nennt den letzten Abgleich und gleicht auf Knopfdruck ab", async () => {
    const laden = vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ alexa: ALEXA }));
    const abgleich = vi.spyOn(api, "gleicheAlexaAb").mockResolvedValue(ALEXA);
    zeige();
    await geladen();

    expect(screen.getByText(/Mit Alexa abgeglichen: /)).toBeInTheDocument();
    const vorher = laden.mock.calls.length;
    await userEvent.click(screen.getByRole("button", { name: "Alexa abgleichen" }));

    expect(abgleich).toHaveBeenCalled();
    await waitFor(() => expect(laden.mock.calls.length).toBeGreaterThan(vorher));
  });

  it("nennt einen gescheiterten Versuch leise, eine Störung deutlich", async () => {
    const fehler = "Home Assistant ist nicht erreichbar (ConnectError).";
    const laden = vi
      .spyOn(api, "ladeStand")
      .mockResolvedValue(stand({ alexa: { ...ALEXA, fehler } }));
    const { unmount } = zeige();
    await geladen();
    expect(screen.getByText(`Letzter Versuch: ${fehler}`)).toBeInTheDocument();
    expect(screen.queryByText(/kommt gerade nicht an/)).not.toBeInTheDocument();
    unmount();

    laden.mockResolvedValue(stand({ alexa: { ...ALEXA, fehler, gestoert: true } }));
    zeige();
    expect(await screen.findByText(/kommt gerade nicht an/)).toBeInTheDocument();
  });

  it("ein Leser sieht den Stand, aber keinen Knopf", async () => {
    vi.spyOn(api, "ladeStand").mockResolvedValue(stand({ alexa: ALEXA }));
    zeige("liste", LESER);
    await geladen();

    expect(screen.getByText(/Mit Alexa abgeglichen: /)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Alexa abgleichen" }),
    ).not.toBeInTheDocument();
  });
});

describe("Von selbst aktuell", () => {
  function sichtbarkeit(zustand: DocumentVisibilityState) {
    vi.spyOn(document, "visibilityState", "get").mockReturnValue(zustand);
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
  }

  it("laedt neu, wenn man zur Seite zurueckkehrt - beim Verlassen nicht", async () => {
    const laden = vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();
    const vorher = laden.mock.calls.length;

    sichtbarkeit("hidden");
    expect(laden.mock.calls.length).toBe(vorher);

    laden.mockResolvedValue(stand({ eintraege: [eintrag("Angesagt")] }));
    sichtbarkeit("visible");
    expect(await screen.findByText("Angesagt")).toBeInTheDocument();
  });

  it("laedt einmal in der Minute neu, aber nur, solange sie zu sehen ist", async () => {
    // beforeEach hat schon eine Uhr gestellt, und eine zweite greift nicht.
    vi.useRealTimers();
    vi.useFakeTimers({
      toFake: ["Date", "setInterval", "clearInterval"],
      now: new Date("2026-12-17T08:00:00Z"),
    });
    const laden = vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();
    const vorher = laden.mock.calls.length;

    // Kein waitFor: das fragt selbst mit setInterval nach, und das steht hier still.
    await act(() => vi.advanceTimersByTimeAsync(AUFFRISCHEN_MS));
    expect(laden.mock.calls.length).toBe(vorher + 1);

    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    await act(() => vi.advanceTimersByTimeAsync(3 * AUFFRISCHEN_MS));
    expect(laden.mock.calls.length).toBe(vorher + 1);
  });

  it("ein Serverfehler beim Auffrischen raeumt die Seite nicht weg", async () => {
    const laden = vi.spyOn(api, "ladeStand").mockResolvedValue(stand());
    zeige();
    await geladen();
    await userEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    await userEvent.type(screen.getByLabelText("Was?"), "Halb getippt");

    laden.mockRejectedValue(new ApiError("Kaputt", 500));
    const vorher = laden.mock.calls.length;
    sichtbarkeit("visible");
    await waitFor(() => expect(laden.mock.calls.length).toBeGreaterThan(vorher));
    await act(async () => {});

    expect(screen.getByLabelText("Was?")).toHaveValue("Halb getippt");
  });
});

describe("Meldungen", () => {
  const meldung: api.Meldung = {
    id: "m1",
    begriff: "Milch",
    produkt: "Vollmilch Joghurt",
    kette: "aldi_nord",
    status: "offen",
    gemeldet_von: "Anna",
    gemeldet_am: "2026-12-16T18:00:00Z",
    entschieden_von: null,
    entschieden_am: null,
  };

  it("ein Verwalter bestaetigt", async () => {
    const laden = vi
      .spyOn(api, "ladeMeldungen")
      .mockResolvedValueOnce([meldung])
      .mockResolvedValue([]);
    const entscheiden = vi.spyOn(api, "entscheide").mockResolvedValue(meldung);
    zeige("meldungen");

    await userEvent.click(
      await screen.findByRole("button", {
        name: "Vollmilch Joghurt bei Milch aussortieren",
      }),
    );

    expect(entscheiden).toHaveBeenCalledWith("m1", "bestaetigen");
    expect(await screen.findByText("Nichts zu prüfen")).toBeInTheDocument();
    expect(laden).toHaveBeenCalledWith("offen", expect.anything());
  });

  it("ein Verwalter lehnt ab, der Fehler steht da", async () => {
    vi.spyOn(api, "ladeMeldungen").mockResolvedValue([meldung]);
    vi.spyOn(api, "entscheide").mockRejectedValue(
      new ApiError("Diese Meldung ist schon bestaetigt.", 409),
    );
    zeige("meldungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Vollmilch Joghurt bei Milch behalten" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("schon bestaetigt");
  });

  it("ein Nutzer sieht die Meldungen ohne Knoepfe und wechselt den Status", async () => {
    const laden = vi.spyOn(api, "ladeMeldungen").mockResolvedValue([meldung]);
    zeige("meldungen", NUTZER);

    expect(await screen.findByText("Vollmilch Joghurt")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /aussortieren/ }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Bestätigt"));
    await waitFor(() =>
      expect(laden).toHaveBeenCalledWith("bestaetigt", expect.anything()),
    );
  });
});

describe("Begriffe", () => {
  const milch: api.Begriff = {
    id: "b1",
    name: "Milch",
    unterbegriffe: ["H-Milch", "Vollmilch"],
    ausschluesse: ["Buttermilch"],
  };

  it("ein Verwalter legt an, mit Komma getrennt", async () => {
    vi.spyOn(api, "ladeBegriffe").mockResolvedValue([milch]);
    const anlegen = vi.spyOn(api, "legeBegriffAn").mockResolvedValue(milch);
    zeige("begriffe");

    await userEvent.click(await screen.findByRole("button", { name: "Begriff anlegen" }));
    const formular = screen.getByRole("form", { name: "Begriff anlegen" });
    await userEvent.type(within(formular).getByLabelText("Begriff"), "Senf");
    await userEvent.type(
      within(formular).getByLabelText("Unterbegriffe"),
      "Dijonsenf, , Mostrich",
    );
    await userEvent.click(within(formular).getByRole("button", { name: "Speichern" }));

    expect(anlegen).toHaveBeenCalledWith({
      name: "Senf",
      unterbegriffe: ["Dijonsenf", "Mostrich"],
      ausschluesse: [],
    });
    await waitFor(() =>
      expect(
        screen.queryByRole("form", { name: "Begriff anlegen" }),
      ).not.toBeInTheDocument(),
    );
  });

  it("ein Verwalter aendert und entfernt", async () => {
    vi.spyOn(api, "ladeBegriffe").mockResolvedValue([milch]);
    const aendern = vi.spyOn(api, "aendereBegriff").mockResolvedValue(milch);
    const entfernen = vi.spyOn(api, "entferneBegriff").mockResolvedValue();
    zeige("begriffe");

    await userEvent.click(await screen.findByRole("button", { name: /Milch/ }));
    const formular = screen.getByRole("form", { name: "Milch bearbeiten" });
    const aus = within(formular).getByLabelText("Ausschlüsse");
    await userEvent.type(aus, ", Kokosmilch");
    await userEvent.click(within(formular).getByRole("button", { name: "Speichern" }));
    expect(aendern).toHaveBeenCalledWith("b1", {
      name: "Milch",
      unterbegriffe: ["H-Milch", "Vollmilch"],
      ausschluesse: ["Buttermilch", "Kokosmilch"],
    });

    await userEvent.click(screen.getByRole("button", { name: /Milch/ }));
    await userEvent.click(screen.getByRole("button", { name: "Entfernen" }));
    expect(entfernen).toHaveBeenCalledWith("b1");
  });

  it("ein Nutzer liest nur", async () => {
    vi.spyOn(api, "ladeBegriffe").mockResolvedValue([milch]);
    zeige("begriffe", NUTZER);

    expect(await screen.findByText("H-Milch, Vollmilch")).toBeInTheDocument();
    expect(screen.getByText("nicht: Buttermilch")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Begriff anlegen" }),
    ).not.toBeInTheDocument();
  });

  it("zeigt den Fehler beim Anlegen", async () => {
    vi.spyOn(api, "ladeBegriffe").mockResolvedValue([]);
    vi.spyOn(api, "legeBegriffAn").mockRejectedValue(
      new ApiError("Den Begriff „Senf“ gibt es schon.", 409),
    );
    zeige("begriffe");

    await userEvent.click(await screen.findByRole("button", { name: "Begriff anlegen" }));
    await userEvent.type(screen.getByLabelText("Begriff"), "Senf");
    await userEvent.click(screen.getByRole("button", { name: "Speichern" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("gibt es schon");
    expect(screen.getByLabelText("Begriff")).toHaveValue("Senf");
  });
});
