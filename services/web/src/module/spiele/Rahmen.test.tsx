import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { SpieleSeite } from "./SpieleSeite";
import { schiffe, SPIELE, tisch } from "./testdaten";

function Adresse() {
  const ort = useLocation();
  return <output aria-label="Adresse">{ort.pathname + ort.search}</output>;
}

function zeige(adresse: string, unterseite: string) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      <Routes>
        <Route
          path="*"
          element={
            <>
              {mitAnmeldung(<SpieleSeite unterseite={unterseite} />, null)}
              <Adresse />
            </>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue("https://haus.example");
  vi.spyOn(api, "ladeSpiele").mockResolvedValue({ spiele: SPIELE });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Start", () => {
  it("macht mit Namen einen Tisch auf und setzt sich", async () => {
    const lege = vi.spyOn(api, "legeTischAn").mockResolvedValue(tisch());
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    zeige("/modul/spiele/start", "start");

    await userEvent.type(
      within(screen.getByRole("form", { name: "Neuer Tisch" })).getByLabelText(
        "Dein Name",
      ),
      "Aaron",
    );
    await userEvent.click(screen.getByRole("button", { name: "Tisch aufmachen" }));

    expect(lege).toHaveBeenCalledWith("Aaron");
    expect(await screen.findByLabelText("Adresse")).toHaveTextContent(
      "/modul/spiele/tisch?code=ABC23",
    );
  });

  it("setzt sich mit Code an einen Tisch - so wie er getippt wird", async () => {
    const setze = vi.spyOn(api, "setzeDich").mockResolvedValue(tisch({ mein_sitz: 2 }));
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: 2 }));
    zeige("/modul/spiele/start", "start");

    await userEvent.type(screen.getByLabelText("Code"), "abc-23");
    await userEvent.type(
      within(screen.getByRole("form", { name: "Mitspielen" })).getByLabelText(
        "Dein Name",
      ),
      "Lisa",
    );
    await userEvent.click(screen.getByRole("button", { name: "Platz nehmen" }));

    expect(setze).toHaveBeenCalledWith("ABC23", "Lisa");
  });

  it("zeigt die Meldung des Backends wörtlich und behält die Eingabe", async () => {
    vi.spyOn(api, "setzeDich").mockRejectedValue(
      new ApiError("An diesem Tisch sitzen schon zwei.", 409),
    );
    zeige("/modul/spiele/start", "start");

    await userEvent.type(screen.getByLabelText("Code"), "ABC23");
    await userEvent.type(
      within(screen.getByRole("form", { name: "Mitspielen" })).getByLabelText(
        "Dein Name",
      ),
      "Tom",
    );
    await userEvent.click(screen.getByRole("button", { name: "Platz nehmen" }));

    expect(
      await screen.findByText("An diesem Tisch sitzen schon zwei."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Code")).toHaveValue("ABC23");
  });
});

describe("Am Tisch", () => {
  it("wartet auf den zweiten und zeigt dafür Code und QR", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        sitze: [
          { nummer: 1, name: "Aaron", verbunden: true },
          { nummer: 2, name: null, verbunden: false },
        ],
      }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText(/Warte auf/)).toBeInTheDocument();
    expect(screen.getAllByText("ABC23").length).toBeGreaterThan(0);
    expect(
      await screen.findByRole("img", {
        name: "QR-Code für https://haus.example/modul/spiele/tisch?code=ABC23",
      }),
    ).toBeInTheDocument();
  });

  it("lässt zu zweit ein Spiel wählen", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    const waehle = vi
      .spyOn(api, "waehleSpiel")
      .mockResolvedValue(
        tisch({ spiel: "schiffe", partie_nummer: 1, partie: schiffe(), am_zug: [1, 2] }),
      );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(
      await screen.findByRole("button", { name: /^Schiffe versenken/ }),
    );
    expect(waehle).toHaveBeenCalledWith("ABC23", "schiffe");
    expect(
      await screen.findByRole("button", { name: "Zufällig aufstellen" }),
    ).toBeInTheDocument();
  });

  it("erklärt jedes Spiel hinter dem i - vor der Wahl", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    const waehle = vi.spyOn(api, "waehleSpiel");
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(
      await screen.findByRole("button", { name: "Spielanleitung: Schiffe versenken" }),
    );
    const dialog = screen.getByRole("dialog", { name: "Schiffe versenken" });
    expect(
      within(dialog).getByText("Die ganze Flotte des anderen versenken."),
    ).toBeVisible();
    expect(within(dialog).getByText("Wer trifft, darf noch einmal.")).toBeVisible();
    expect(waehle).not.toHaveBeenCalled();
  });

  it("erklärt das laufende Spiel auch mittendrin", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({ spiel: "schiffe", partie_nummer: 1, partie: schiffe(), am_zug: [1, 2] }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(
      await screen.findByRole("button", { name: "Spielanleitung: Schiffe versenken" }),
    );
    expect(screen.getByRole("dialog", { name: "Schiffe versenken" })).toBeVisible();
  });

  it("zeigt das Ergebnis aus eigener Sicht und bietet Revanche", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        spiel: "schiffe",
        partie_nummer: 1,
        partie: schiffe({ phase: "ende", bereit: [true, true] }),
        ergebnis: {
          gewinner: 2,
          grund: "Ganze Flotte versenkt",
          gemeinsam: false,
          geschafft: false,
        },
        bilanz: { siege: [0, 1], remis: 0, partien: 1 },
      }),
    );
    const waehle = vi.spyOn(api, "waehleSpiel").mockResolvedValue(tisch());
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText("Lisa gewinnt")).toBeInTheDocument();
    expect(screen.getByText("Ganze Flotte versenkt")).toBeInTheDocument();
    expect(screen.getByText("Aaron 0 : 1 Lisa")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Revanche" }));
    expect(waehle).toHaveBeenCalledWith("ABC23", "schiffe");
  });

  it("fragt vor dem Aufgeben nach", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({ spiel: "schiffe", partie_nummer: 1, partie: schiffe(), am_zug: [1, 2] }),
    );
    const gib = vi.spyOn(api, "gibAuf").mockResolvedValue(tisch());
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: "Aufgeben" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Partie aufgeben?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Aufgeben" }));
    expect(gib).toHaveBeenCalledWith("ABC23");
  });

  it("verlässt den Tisch nach Rückfrage", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    const geh = vi
      .spyOn(api, "verlasseTisch")
      .mockResolvedValue(tisch({ mein_sitz: null }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: "Tisch verlassen" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Tisch verlassen?" });
    expect(dialog).toHaveTextContent("Dein Platz wird frei.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Verlassen" }));
    expect(geh).toHaveBeenCalledWith("ABC23");
  });

  it("zeigt eine abgelehnte Spielwahl wörtlich", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    vi.spyOn(api, "waehleSpiel").mockRejectedValue(
      new ApiError("Es läuft schon eine Partie.", 409),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(
      await screen.findByRole("button", { name: /^Schiffe versenken/ }),
    );
    expect(await screen.findByText("Es läuft schon eine Partie.")).toBeInTheDocument();
  });

  it("ein unbekannter Tisch führt zurück zum Aufmachen", async () => {
    vi.spyOn(api, "ladeTisch").mockRejectedValue(new ApiError("Tisch unbekannt", 404));
    zeige("/modul/spiele/tisch?code=ZZZZZ", "tisch");

    expect(
      await screen.findByText("Diesen Tisch gibt es nicht (mehr)"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Neuen Tisch aufmachen" }),
    ).toBeInTheDocument();
  });

  it("ohne Code geht es zum Start", async () => {
    zeige("/modul/spiele/tisch", "tisch");
    expect(await screen.findByLabelText("Adresse")).toHaveTextContent(
      "/modul/spiele/start",
    );
  });

  it("an einem vollen Tisch lässt sich ein Platz übernehmen", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null }));
    const setze = vi.spyOn(api, "setzeDich").mockResolvedValue(tisch({ mein_sitz: 2 }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(
      await screen.findByRole("button", { name: "Als Lisa weiterspielen" }),
    );
    expect(setze).toHaveBeenCalledWith("ABC23", "", 2);
  });

  it("ohne Platz am Tisch geht es zum Platznehmen", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText(/sitzen schon zwei/)).toBeInTheDocument();
  });
});

describe("Tafel", () => {
  it("macht für den Fernseher einen Tisch auf, ohne sich zu setzen", async () => {
    const lege = vi
      .spyOn(api, "legeTischAn")
      .mockResolvedValue(tisch({ mein_sitz: null }));
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null }));
    zeige("/modul/spiele/tafel", "tafel");

    await userEvent.click(
      await screen.findByRole("button", { name: "Neuen Tisch aufmachen" }),
    );
    expect(lege).toHaveBeenCalledWith(null);
    expect(screen.getByLabelText("Adresse")).toHaveTextContent(
      "/modul/spiele/tafel?code=ABC23",
    );
  });

  it("zeigt einen vorhandenen Tisch über seinen Code", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null }));
    zeige("/modul/spiele/tafel", "tafel");

    await userEvent.type(await screen.findByLabelText("Code"), "abc-23");
    await userEvent.click(screen.getByRole("button", { name: "Zeigen" }));
    expect(screen.getByLabelText("Adresse")).toHaveTextContent(
      "/modul/spiele/tafel?code=ABC23",
    );
  });

  it("zeigt am leeren Tisch den Code zum Beitreten", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        mein_sitz: null,
        sitze: [
          { nummer: 1, name: null, verbunden: false },
          { nummer: 2, name: null, verbunden: false },
        ],
      }),
    );
    zeige("/modul/spiele/tafel?code=ABC23", "tafel");

    expect((await screen.findAllByText("ABC23")).length).toBeGreaterThan(0);
  });

  it("ein unbekannter Tisch auf der Tafel", async () => {
    vi.spyOn(api, "ladeTisch").mockRejectedValue(new ApiError("Tisch unbekannt", 404));
    zeige("/modul/spiele/tafel?code=ZZZZZ", "tafel");

    expect(
      await screen.findByText("Diesen Tisch gibt es nicht (mehr)"),
    ).toBeInTheDocument();
  });

  it("zeigt Namen, Bilanz und wer dran ist", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        mein_sitz: null,
        spiel: "schiffe",
        partie_nummer: 3,
        partie: schiffe({ phase: "gefecht", bereit: [true, true], dran: 2 }),
        am_zug: [2],
        bilanz: { siege: [2, 1], remis: 0, partien: 3 },
      }),
    );
    zeige("/modul/spiele/tafel?code=ABC23", "tafel");

    expect(await screen.findByText("Aaron 2 : 1 Lisa")).toBeInTheDocument();
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    // Auch vom Handy eines Spielers aus: die Tafel fragt nach der Tafelsicht.
    expect(api.ladeTisch).toHaveBeenCalledWith("ABC23", { tafel: true });
    await userEvent.click(
      screen.getByRole("button", { name: "Spielanleitung: Schiffe versenken" }),
    );
    expect(screen.getByRole("dialog", { name: "Schiffe versenken" })).toBeVisible();
  });
});
