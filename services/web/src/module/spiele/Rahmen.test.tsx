import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as client from "../../api/client";
import type { Benutzer } from "../../api/anmeldung";
import { mitAnmeldung, TESTBENUTZER } from "../../testhilfen";
import * as api from "./api";
import type { Sitz } from "./api";
import { SpieleSeite } from "./SpieleSeite";
import { schiffe, SPIELE, tisch } from "./testdaten";

function Adresse() {
  const ort = useLocation();
  return <output aria-label="Adresse">{ort.pathname + ort.search}</output>;
}

function zeige(adresse: string, unterseite: string, benutzer: Benutzer | null = null) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      <Routes>
        <Route
          path="*"
          element={
            <>
              {mitAnmeldung(<SpieleSeite unterseite={unterseite} />, benutzer)}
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

describe("Mit Konto", () => {
  const konto = { ...TESTBENUTZER, anzeigename: "Aaron Mütze" };

  it("steht der Anzeigename schon in beiden Namensfeldern", async () => {
    const lege = vi.spyOn(api, "legeTischAn").mockResolvedValue(tisch());
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    zeige("/modul/spiele/start", "start", konto);

    const neu = within(screen.getByRole("form", { name: "Neuer Tisch" })).getByLabelText(
      "Dein Name",
    );
    await vi.waitFor(() => expect(neu).toHaveValue("Aaron Mütze"));
    expect(
      within(screen.getByRole("form", { name: "Mitspielen" })).getByLabelText(
        "Dein Name",
      ),
    ).toHaveValue("Aaron Mütze");

    await userEvent.click(screen.getByRole("button", { name: "Tisch aufmachen" }));
    expect(lege).toHaveBeenCalledWith("Aaron Mütze");
  });

  it("der Name bleibt änderbar - auch geleert bleibt er leer", async () => {
    vi.spyOn(api, "legeTischAn").mockResolvedValue(tisch());
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    zeige("/modul/spiele/start", "start", konto);

    const neu = within(screen.getByRole("form", { name: "Neuer Tisch" })).getByLabelText(
      "Dein Name",
    );
    await vi.waitFor(() => expect(neu).toHaveValue("Aaron Mütze"));
    await userEvent.clear(neu);
    expect(neu).toHaveValue("");
    await userEvent.type(neu, "Schatz");
    expect(neu).toHaveValue("Schatz");
  });

  it("am Tisch ohne Platz ebenso", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null }));
    const setze = vi.spyOn(api, "setzeDich").mockResolvedValue(tisch({ mein_sitz: 2 }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch", konto);

    const form = await screen.findByRole("form", { name: "Platz nehmen" });
    await vi.waitFor(() =>
      expect(within(form).getByLabelText("Dein Name")).toHaveValue("Aaron Mütze"),
    );
    await userEvent.click(within(form).getByRole("button", { name: "Platz nehmen" }));
    expect(setze).toHaveBeenCalledWith("ABC23", "Aaron Mütze", null);
  });

  it("ein langer Anzeigename wird auf 30 Zeichen gekürzt", async () => {
    zeige("/modul/spiele/start", "start", { ...konto, anzeigename: "A".repeat(40) });
    const neu = within(screen.getByRole("form", { name: "Neuer Tisch" })).getByLabelText(
      "Dein Name",
    );
    await vi.waitFor(() => expect(neu).toHaveValue("A".repeat(30)));
  });

  it("ohne Konto bleibt das Feld leer", async () => {
    zeige("/modul/spiele/start", "start");
    await screen.findByRole("heading", { name: "Die Spiele" });
    expect(
      within(screen.getByRole("form", { name: "Neuer Tisch" })).getByLabelText(
        "Dein Name",
      ),
    ).toHaveValue("");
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
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null, sitze: VIER }));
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

    expect(await screen.findByRole("form", { name: "Platz nehmen" })).toBeInTheDocument();
  });

  it("erst bei vier ist der Tisch voll - mit Übernehmen nur für besetzte Plätze", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ mein_sitz: null, sitze: VIER }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText(/sitzen schon vier/)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /weiterspielen$/ })).toHaveLength(4);
  });
});

const VIER: Sitz[] = [
  { nummer: 1, name: "Aaron", verbunden: true },
  { nummer: 2, name: "Lisa", verbunden: true },
  { nummer: 3, name: "Tom", verbunden: true },
  { nummer: 4, name: "Mia", verbunden: true },
];

const MEMORY_TAG: api.SpielInfo = {
  kennung: "memorytag",
  titel: "Memory des Tages",
  beschreibung: "Zwölf Paare, dieselben für beide.",
  ziel: "Schneller sein als der andere.",
  ablauf: ["Spiel, wann du willst.", "Abends vergleicht ihr."],
  gemeinsam: false,
  modus: "duell",
  familie: "raten",
  tagesgebunden: true,
};

const ALLEIN: Sitz[] = [
  { nummer: 1, name: "Aaron", verbunden: true },
  { nummer: 2, name: null, verbunden: false },
  { nummer: 3, name: null, verbunden: false },
  { nummer: 4, name: null, verbunden: false },
];

describe("Allein, zu viert und als Zuschauer", () => {
  beforeEach(() => sessionStorage.clear());

  it("allein: ein Einzelspiel geht, ein Duell sagt warum nicht", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ sitze: ALLEIN }));
    const waehle = vi
      .spyOn(api, "waehleSpiel")
      .mockResolvedValue(tisch({ sitze: ALLEIN }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    // Allein öffnet die Übersicht bei den Einzelspielen.
    await userEvent.click(await screen.findByRole("button", { name: /^Minenfeld/ }));
    expect(waehle).toHaveBeenCalledWith("ABC23", "minenfeld");
    await userEvent.click(screen.getByRole("radio", { name: "Duell" }));
    const duell = screen.getByRole("button", { name: /^Schiffe versenken/ });
    expect(duell).toBeDisabled();
    expect(duell).toHaveTextContent("zwei am Tisch");
    // Die Einladung bleibt dabei sichtbar.
    expect(screen.getByText(/oder spiel solange allein/)).toBeInTheDocument();
  });

  it("allein: ein Spiel des Tages geht auch ohne den zweiten", async () => {
    vi.spyOn(api, "ladeSpiele").mockResolvedValue({ spiele: [...SPIELE, MEMORY_TAG] });
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ sitze: ALLEIN }));
    const waehle = vi
      .spyOn(api, "waehleSpiel")
      .mockResolvedValue(tisch({ sitze: ALLEIN }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    // Schon unter „Allein" steht es oben - und lässt sich wählen.
    const tagesspiele = await screen.findByRole("region", { name: /Spiele des Tages/ });
    await userEvent.click(
      within(tagesspiele).getByRole("button", { name: /^Memory des Tages/ }),
    );
    expect(waehle).toHaveBeenCalledWith("ABC23", "memorytag");
    await userEvent.click(screen.getByRole("radio", { name: "Duell" }));
    expect(screen.getByRole("button", { name: /^Memory des Tages/ })).toBeEnabled();
  });

  it("ein Spiel des Tages hält den Tisch nicht fest und gibt man nicht auf", async () => {
    vi.spyOn(api, "ladeSpiele").mockResolvedValue({ spiele: [...SPIELE, MEMORY_TAG] });
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        sitze: ALLEIN,
        spiel: "memorytag",
        modus: "duell",
        spieler: [1, 2],
        am_zug: [2],
        partie: {
          spiel: "tagesduell",
          kennung: "memorytag",
          innen: null,
          start: "2026-12-28T12:00:00+00:00",
          gestartet: [true, false],
          fertig: [true, false],
          geschafft: [true, null],
          dauer: [95, null],
          zuege: [24, null],
        },
      }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText(/Dein Ergebnis ist aufgehoben/)).toBeInTheDocument();
    // Der Vergleich mit allen, auch ohne gemeinsamen Tisch.
    expect(screen.getByRole("link", { name: "Rangliste des Tages" })).toHaveAttribute(
      "href",
      "/modul/spiele/heute",
    );
    expect(screen.queryByRole("button", { name: "Aufgeben" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Revanche" })).toBeNull();
    // Weiter mit einem anderen Spiel - ohne aufzugeben.
    expect(screen.getByRole("heading", { name: "Anderes Spiel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Minenfeld/ })).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: "Tisch verlassen" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Tisch verlassen?" });
    expect(dialog).toHaveTextContent("Dein Platz wird frei.");
  });

  it("2 gegen 2 sagt, wie viele noch fehlen", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("radio", { name: "2 gegen 2" }));
    expect(screen.getByRole("button", { name: /^Schiffe im Team/ })).toHaveTextContent(
      "fehlen noch 2 Personen",
    );
    expect(screen.getByRole("button", { name: "Zufallsspiel" })).toBeDisabled();
  });

  it("das Zufallsspiel wählt aus dem, was geht", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch());
    const waehle = vi.spyOn(api, "waehleSpiel").mockResolvedValue(tisch());
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: "Zufallsspiel" }));
    expect(waehle).toHaveBeenCalledWith("ABC23", "schiffe");
  });

  it("wer bei einem Duell dritter ist, schaut zu - ohne Aufgeben und ohne Spielwahl", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        sitze: VIER.slice(0, 3).concat([{ nummer: 4, name: null, verbunden: false }]),
        mein_sitz: 3,
        spiel: "schiffe",
        partie: schiffe(),
        am_zug: [1, 2],
      }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(
      await screen.findByText(/Du schaust zu - diese Partie spielen Aaron und Lisa/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aufgeben" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Zufällig aufstellen" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Minenfeld/ })).toBeNull();
    expect(screen.getByText("schaut zu")).toBeInTheDocument();
  });

  it("als Zuschauer kostet Verlassen nichts", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({ mein_sitz: 3, sitze: VIER, spiel: "schiffe", partie: schiffe() }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: "Tisch verlassen" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Tisch verlassen?" });
    expect(dialog).toHaveTextContent("Dein Platz wird frei.");
  });

  it("allein beenden heißt nicht aufgeben", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        sitze: ALLEIN,
        spiel: "minenfeld",
        modus: "einzel",
        spieler: [1],
        partie: {
          spiel: "minenfeld",
          seite: 9,
          minen: 10,
          spieler: 1,
          felder: Array(81).fill("") as string[],
          fahnen: 0,
          offen: 0,
        },
      }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: "Spiel beenden" }));
    expect(
      await screen.findByRole("alertdialog", { name: "Spiel beenden?" }),
    ).toHaveTextContent("nicht geschafft");
  });

  it("bei 2 gegen 2 gewinnt ein Team", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        sitze: VIER,
        mein_sitz: 3,
        spiel: "teamschiffe",
        modus: "teams",
        spieler: [1, 2, 3, 4],
        partie: {
          spiel: "teamschiffe",
          schiffe: schiffe({ phase: "ende" }),
          team: 1,
          schuetze: null,
        },
        ergebnis: {
          gewinner: 1,
          grund: "Ganze Flotte versenkt",
          gemeinsam: false,
          geschafft: false,
        },
      }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");
    expect(await screen.findByText("Dein Team gewinnt!")).toBeInTheDocument();
  });

  it("zeigt den Stand des Abends", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({ abend: { siege: [2, 1], remis: 0, partien: 3 } }),
    );
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");
    expect(await screen.findByText("Heute: Aaron 2 : 1 Lisa")).toBeInTheDocument();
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

const MINEN_MIT_STUFEN: api.SpielInfo = {
  kennung: "minenfeld",
  titel: "Minenfeld",
  beschreibung: "Alle Felder aufdecken, ohne eine Mine zu treffen.",
  ziel: "Jedes Feld ohne Mine aufdecken.",
  ablauf: ["Tipp ein Feld an."],
  gemeinsam: false,
  modus: "einzel",
  familie: "raten",
  stufen: [
    { wert: "leicht", text: "8 mal 8 Felder, 8 Minen." },
    { wert: "mittel", text: "9 mal 9 Felder, 10 Minen." },
    { wert: "schwer", text: "12 mal 12 Felder, 25 Minen." },
  ],
};

describe("Wie schwer", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    vi.spyOn(api, "ladeSpiele").mockResolvedValue({
      spiele: [...SPIELE.filter((s) => s.kennung !== "minenfeld"), MINEN_MIT_STUFEN],
    });
  });

  it("fragt bei einem Rätsel mit Stufen, wie schwer es sein soll", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ sitze: ALLEIN }));
    const waehle = vi
      .spyOn(api, "waehleSpiel")
      .mockResolvedValue(tisch({ sitze: ALLEIN }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: /^Minenfeld/ }));
    const dialog = screen.getByRole("dialog", { name: "Minenfeld - wie schwer?" });
    expect(waehle).not.toHaveBeenCalled();
    expect(within(dialog).getByText("12 mal 12 Felder, 25 Minen.")).toBeVisible();
    await userEvent.click(within(dialog).getByRole("button", { name: /^Schwer/ }));
    expect(waehle).toHaveBeenCalledWith("ABC23", "minenfeld", "schwer");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("schließen heißt: doch nicht spielen", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ sitze: ALLEIN }));
    const waehle = vi.spyOn(api, "waehleSpiel");
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: /^Minenfeld/ }));
    await userEvent.click(screen.getByRole("button", { name: "Schließen" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(waehle).not.toHaveBeenCalled();
  });

  it("merkt sich die letzte Stufe je Spiel und bietet sie zuerst an", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(tisch({ sitze: ALLEIN }));
    vi.spyOn(api, "waehleSpiel").mockResolvedValue(tisch({ sitze: ALLEIN }));
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    await userEvent.click(await screen.findByRole("button", { name: /^Minenfeld/ }));
    await userEvent.click(screen.getByRole("button", { name: /^Leicht/ }));
    await userEvent.click(screen.getByRole("button", { name: /^Minenfeld/ }));
    const dialog = screen.getByRole("dialog", { name: "Minenfeld - wie schwer?" });
    expect(within(dialog).getByRole("button", { name: /^Leicht/ })).toHaveFocus();
    expect(within(dialog).getByRole("button", { name: /^Leicht/ })).toHaveTextContent(
      "zuletzt",
    );
  });

  it("zeigt, wie schwer die laufende Partie ist, und die Revanche bleibt so schwer", async () => {
    vi.spyOn(api, "ladeTisch").mockResolvedValue(
      tisch({
        spiel: "schiffe",
        stufe: "schwer",
        partie_nummer: 1,
        partie: schiffe({ phase: "ende", bereit: [true, true] }),
        ergebnis: {
          gewinner: 2,
          grund: "Ganze Flotte versenkt",
          gemeinsam: false,
          geschafft: false,
        },
      }),
    );
    const waehle = vi.spyOn(api, "waehleSpiel").mockResolvedValue(tisch());
    zeige("/modul/spiele/tisch?code=ABC23", "tisch");

    expect(await screen.findByText("Schwierigkeit: schwer")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Revanche" }));
    expect(waehle).toHaveBeenCalledWith("ABC23", "schiffe", "schwer");
  });
});
