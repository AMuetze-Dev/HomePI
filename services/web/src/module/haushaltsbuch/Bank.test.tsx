import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode, type ReactElement } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { Bankverbindung, Freigabehinweis } from "./Bank";
import { NurLesen } from "./nurLesenKontext";

/*
 * Die Bank verbinden: eigene Enable-Banking-App hinterlegen, Bank wählen,
 * zur Bank und zurück, abrufen, erneuern, trennen.
 */

const HERKUNFT = "https://app.homelab";
const APP = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";

function zugang(rest: Partial<api.Bankzugang> = {}): api.Bankzugang {
  return {
    id: "z1",
    bank: "DKB",
    inhaber: "Erika Beispiel",
    eigen: true,
    freigabe: "aktiv",
    gueltig_bis: "2027-03-18T12:00:00Z",
    tage: 89,
    letzter_abruf: "2026-12-18T05:30:00Z",
    letzter_fehler: "",
    konten: ["DKB Girokonto …2051"],
    ...rest,
  };
}

function stand(rest: Partial<api.Bankstand> = {}): api.Bankstand {
  return { app: { app_id: APP }, hindernis: null, zugaenge: [], ...rest };
}

const tun = vi.fn(async (was: () => Promise<unknown>) => {
  await was();
  return true;
});

function Adresse() {
  const ort = useLocation();
  return <output aria-label="Adresse">{ort.pathname + ort.search}</output>;
}

function zeige(
  inhalt: ReactElement,
  { adresse = "/modul/haushaltsbuch/buchungen", nurLesen = false } = {},
) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      <NurLesen.Provider value={nurLesen}>
        <Routes>
          <Route
            path="*"
            element={
              <>
                {inhalt}
                <Adresse />
              </>
            }
          />
        </Routes>
      </NurLesen.Provider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  tun.mockClear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Bankverbindung", () => {
  it("erklärt ohne App, was zu tun ist - samt der Rückkehradresse", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand({ app: null }));
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    expect(await screen.findByText(/enablebanking\.com/)).toBeInTheDocument();
    expect(
      screen.getByText(`${HERKUNFT}/modul/haushaltsbuch/buchungen`),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "App hinterlegen" })).toBeDisabled();
  });

  it("nimmt die App-ID aus dem Dateinamen und schickt den Schlüssel", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand({ app: null }));
    const setzen = vi.spyOn(api, "setzeBankApp").mockResolvedValue({ app_id: APP });
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    const datei = new File(["-----BEGIN PRIVATE KEY-----\nabc\n"], `${APP}.pem`);
    await userEvent.upload(await screen.findByLabelText("Schlüsseldatei (.pem)"), datei);

    // Die Datei wird im Hintergrund gelesen.
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "App-ID" })).toHaveValue(APP),
    );
    await userEvent.click(screen.getByRole("button", { name: "App hinterlegen" }));
    expect(setzen).toHaveBeenCalledWith({
      app_id: APP,
      schluessel: "-----BEGIN PRIVATE KEY-----\nabc\n",
    });
  });

  it("zeigt, warum sich nichts speichern lässt", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(
      stand({ app: null, hindernis: "In der .env fehlt HOMEPI_SCHLUESSEL." }),
    );
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    expect(await screen.findByText(/HOMEPI_SCHLUESSEL/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "App hinterlegen" })).toBeNull();
  });

  it("schickt zur gewählten Bank", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand());
    vi.spyOn(api, "ladeBanken").mockResolvedValue([
      { name: "C24 Bank", land: "DE", beta: true, hoechstdauer: null },
      { name: "DKB", land: "DE", beta: false, hoechstdauer: 15552000 },
    ]);
    const verbinden = vi
      .spyOn(api, "verbindeBank")
      .mockResolvedValue({ adresse: "https://bank.example/login" });
    const weiter = vi.fn();
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} weiterleiten={weiter} />);

    await userEvent.click(await screen.findByRole("button", { name: "Bank hinzufügen" }));
    await userEvent.selectOptions(
      await screen.findByRole("combobox", { name: "Bank" }),
      "DKB",
    );
    await userEvent.click(screen.getByRole("button", { name: "Weiter zur Bank" }));

    expect(verbinden).toHaveBeenCalledWith({
      bank: "DKB",
      land: "DE",
      herkunft: HERKUNFT,
      hoechstdauer: 15552000,
    });
    expect(weiter).toHaveBeenCalledWith("https://bank.example/login");
  });

  it("löst die Freigabe nach der Rückkehr ein und räumt die Adresse auf", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand({ zugaenge: [zugang()] }));
    const einloesen = vi.spyOn(api, "loeseFreigabeEin").mockResolvedValue({
      bank: "DKB",
      konten: ["DKB Girokonto …2051"],
      abruf: [
        {
          bank: "DKB",
          bankkonto_id: "b1",
          bankkonto: "DKB Girokonto …2051",
          neu: 214,
          doppelt: 0,
          offen: 31,
          fehler: "",
        },
      ],
    });
    const nachher = vi.fn();
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} onGeaendert={nachher} />, {
      adresse: "/modul/haushaltsbuch/buchungen?code=c1&state=z1",
    });

    expect(await screen.findByText(/DKB ist verbunden/)).toBeInTheDocument();
    expect(screen.getByText(/214 neue Buchungen/)).toBeInTheDocument();
    expect(einloesen).toHaveBeenCalledWith({ code: "c1", zustand: "z1" });
    expect(screen.getByRole("status", { name: "Adresse" })).toHaveTextContent(
      /^\/modul\/haushaltsbuch\/buchungen$/,
    );
    expect(nachher).toHaveBeenCalled();
  });

  it("löst einen Code nur einmal ein - auch wenn React doppelt einhängt", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand());
    const einloesen = vi
      .spyOn(api, "loeseFreigabeEin")
      .mockResolvedValue({ bank: "DKB", konten: [], abruf: [] });
    render(
      <StrictMode>
        <MemoryRouter
          initialEntries={["/modul/haushaltsbuch/buchungen?code=einmal&state=z"]}
        >
          <Bankverbindung tun={tun} herkunft={HERKUNFT} />
        </MemoryRouter>
      </StrictMode>,
    );

    expect(await screen.findByText(/DKB ist verbunden/)).toBeInTheDocument();
    expect(einloesen).toHaveBeenCalledTimes(1);
  });

  it("nennt den Satz der Bank, wenn sie abgelehnt hat", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand());
    const einloesen = vi.spyOn(api, "loeseFreigabeEin");
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />, {
      adresse:
        "/modul/haushaltsbuch/buchungen?error=access_denied&error_description=Cancelled%20by%20user",
    });

    expect(await screen.findByText(/Cancelled by user/)).toBeInTheDocument();
    expect(einloesen).not.toHaveBeenCalled();
  });

  it("zeigt den Fehler des Backends beim Einlösen wörtlich", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand());
    vi.spyOn(api, "loeseFreigabeEin").mockRejectedValue(
      new ApiError("Diese Rückkehr passt zu keiner Anfrage. Bitte neu verbinden.", 409),
    );
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />, {
      adresse: "/modul/haushaltsbuch/buchungen?code=c2&state=alt",
    });

    expect(await screen.findByText(/Bitte neu verbinden/)).toBeInTheDocument();
  });

  it("listet die Freigaben und erneuert nur die eigenen", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(
      stand({
        zugaenge: [
          zugang({ freigabe: "laeuft_ab", tage: 5 }),
          zugang({
            id: "z2",
            bank: "C24 Bank",
            inhaber: "Max Beispiel",
            eigen: false,
            freigabe: "abgelaufen",
            tage: 0,
            konten: ["C24 …0001"],
          }),
        ],
      }),
    );
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    const liste = await screen.findByRole("list", { name: "Bankverbindungen" });
    const dkb = within(liste).getByRole("listitem", { name: "DKB" });
    expect(within(dkb).getByText("läuft in 5 Tagen ab")).toBeInTheDocument();
    expect(within(dkb).getByRole("button", { name: "Erneuern" })).toBeInTheDocument();

    const c24 = within(liste).getByRole("listitem", { name: "C24 Bank" });
    expect(within(c24).getByText("abgelaufen")).toBeInTheDocument();
    expect(within(c24).queryByRole("button", { name: "Erneuern" })).toBeNull();
    expect(within(c24).getByText(/nur Max Beispiel kann erneuern/)).toBeInTheDocument();
  });

  it("ruft auf Knopfdruck ab und berichtet", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand({ zugaenge: [zugang()] }));
    vi.spyOn(api, "rufeBankenAb").mockResolvedValue([
      {
        bank: "DKB",
        bankkonto_id: "b1",
        bankkonto: "DKB Girokonto …2051",
        neu: 3,
        doppelt: 40,
        offen: 1,
        fehler: "",
      },
      {
        bank: "C24 Bank",
        bankkonto_id: null,
        bankkonto: "",
        neu: 0,
        doppelt: 0,
        offen: 0,
        fehler: "Die Bank lässt gerade keinen Abruf zu.",
      },
    ]);
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    await userEvent.click(await screen.findByRole("button", { name: "Jetzt abrufen" }));
    expect(
      await screen.findByText(/3 neue Buchungen, 1 ohne Kategorie/),
    ).toBeInTheDocument();
    expect(screen.getByText(/keinen Abruf zu/)).toBeInTheDocument();
  });

  it("trennt erst nach Rückfrage", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(stand({ zugaenge: [zugang()] }));
    const trennen = vi.spyOn(api, "trenneBank").mockResolvedValue();
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />);

    await userEvent.click(await screen.findByRole("button", { name: "Trennen" }));
    const frage = screen.getByRole("alertdialog", { name: /trennen\?/ });
    expect(frage).toHaveAccessibleDescription(/Buchungen bleiben/);
    expect(trennen).not.toHaveBeenCalled();

    await userEvent.click(within(frage).getByRole("button", { name: "Trennen" }));
    expect(trennen).toHaveBeenCalledWith("z1");
  });

  it("zeigt Lesenden nur den Stand", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(
      stand({ app: null, zugaenge: [zugang()] }),
    );
    zeige(<Bankverbindung tun={tun} herkunft={HERKUNFT} />, { nurLesen: true });

    expect(await screen.findByRole("listitem", { name: "DKB" })).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByLabelText("Schlüsseldatei (.pem)")).toBeNull();
  });
});

describe("Freigabehinweis", () => {
  it("erinnert, bevor eine Freigabe abläuft", async () => {
    vi.spyOn(api, "ladeBankstand").mockResolvedValue(
      stand({ zugaenge: [zugang({ freigabe: "laeuft_ab", tage: 5 })] }),
    );
    zeige(<Freigabehinweis />);

    expect(
      await screen.findByText(/Freigabe für DKB läuft in 5 Tagen ab/),
    ).toBeInTheDocument();
  });

  it("sagt nichts, solange alles gilt", async () => {
    const laden = vi
      .spyOn(api, "ladeBankstand")
      .mockResolvedValue(stand({ zugaenge: [zugang()] }));
    zeige(<Freigabehinweis />);

    await waitFor(() => expect(laden).toHaveBeenCalled());
    expect(screen.queryByText(/Freigabe/)).toBeNull();
  });
});
