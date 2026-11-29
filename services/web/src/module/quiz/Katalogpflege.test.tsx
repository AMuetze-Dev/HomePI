import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import * as client from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import { frage, katalog } from "./testdaten";

const LEITUNG: Benutzer = { ...TESTBENUTZER, rechte: { quiz: "verwalter" } };

const FRAGEN = [
  frage({ id: "f1", text: "Hauptstadt von Frankreich?", kategorie: "Erdkunde" }),
  frage({
    id: "f2",
    text: "Wer malte die Mona Lisa?",
    kategorie: "Kunst",
    daten: { typ: "buzzer", loesung: "Leonardo" },
  }),
  frage({ id: "f3", text: "Längster Fluss?", kategorie: "Erdkunde" }),
  frage({ id: "f4", text: "Lieblingsfarbe?", kategorie: "" }),
];

function zeige(adresse = "/modul/quiz/kataloge?katalog=k1") {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(<QuizSeite unterseite="kataloge" />, LEITUNG)}
    </MemoryRouter>,
  );
}

function zeilen() {
  return within(screen.getByRole("list", { name: "Fragen" }))
    .getAllByRole("listitem")
    .map((li) => li.textContent ?? "");
}

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue(null);
  vi.spyOn(api, "ladeKatalog").mockResolvedValue({ ...katalog(), fragen: FRAGEN });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Fragen duplizieren", () => {
  it("kopiert eine Frage samt Medien direkt dahinter", async () => {
    const kopieren = vi.spyOn(api, "dupliziereFrage").mockResolvedValue(frage());
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Frage 1 duplizieren" }),
    );
    expect(kopieren).toHaveBeenCalledWith("f1");
    await waitFor(() => expect(api.ladeKatalog).toHaveBeenCalledTimes(2));
  });
});

describe("Fragen suchen und filtern", () => {
  it("sucht über Text und Lösung und nennt, wie viele passen", async () => {
    zeige();
    const suche = await screen.findByRole("searchbox", { name: "Fragen durchsuchen" });
    await userEvent.type(suche, "leonardo");
    expect(zeilen()).toHaveLength(1);
    expect(zeilen()[0]).toContain("Mona Lisa");
    expect(screen.getByText("1 von 4 Fragen")).toBeInTheDocument();
    // Die Nummer bleibt die im Katalog.
    expect(
      screen.getByRole("button", { name: "Frage 2 bearbeiten" }),
    ).toBeInTheDocument();
  });

  it("filtert nach Kategorie, auch nach Fragen ohne", async () => {
    zeige();
    const filter = await screen.findByRole("combobox", { name: "Kategorie" });
    expect(
      within(filter)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Alle Kategorien", "Erdkunde", "Kunst", "Ohne Kategorie"]);
    await userEvent.selectOptions(filter, "Erdkunde");
    expect(zeilen()).toHaveLength(2);
    await userEvent.selectOptions(filter, "Ohne Kategorie");
    expect(zeilen()).toHaveLength(1);
    expect(zeilen()[0]).toContain("Lieblingsfarbe");
  });

  it("sortiert nicht, solange gefiltert ist - und hilft, wenn nichts passt", async () => {
    zeige();
    const suche = await screen.findByRole("searchbox", { name: "Fragen durchsuchen" });
    await userEvent.type(suche, "fluss");
    expect(screen.getByRole("button", { name: "Frage 3 nach oben" })).toBeDisabled();

    await userEvent.clear(suche);
    await userEvent.type(suche, "gibtsnicht");
    expect(screen.getByText("Keine Frage passt")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Filter zurücksetzen" }));
    expect(suche).toHaveValue("");
    expect(zeilen()).toHaveLength(4);
  });
});

describe("Bilder mit Strg+V", () => {
  const bild = new File(["x"], "kopiert.png", { type: "image/png" });

  it("lädt ein eingefügtes Bild in die geöffnete Frage", async () => {
    const hochladen = vi.spyOn(api, "ladeBildHoch").mockResolvedValue(frage());
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Frage 1 bearbeiten" }),
    );
    const ziel = screen.getByRole("group", { name: /Bild der Frage/ });
    expect(ziel).toHaveTextContent("Strg+V");
    fireEvent.paste(ziel, { clipboardData: { files: [bild] } });
    await waitFor(() => expect(hochladen).toHaveBeenCalledWith("f1", bild));
  });

  it("nimmt ein Bild auch an, wenn nichts Bestimmtes ausgewählt ist", async () => {
    const hochladen = vi.spyOn(api, "ladeBildHoch").mockResolvedValue(frage());
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Frage 1 bearbeiten" }),
    );
    fireEvent.paste(document.body, { clipboardData: { files: [bild] } });
    await waitFor(() => expect(hochladen).toHaveBeenCalledWith("f1", bild));
  });

  it("füllt ein Antwortbild der Bildauswahl", async () => {
    vi.mocked(api.ladeKatalog).mockResolvedValue({
      ...katalog(),
      fragen: [
        frage({
          id: "f9",
          daten: {
            typ: "bildauswahl",
            optionen: [
              { text: "Karte A", richtig: true },
              { text: "Karte B", richtig: false },
            ],
          },
        }),
      ],
    });
    const medium = vi.spyOn(api, "ladeMediumHoch").mockResolvedValue(frage());
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Frage 1 bearbeiten" }),
    );
    fireEvent.paste(screen.getByRole("group", { name: /Bild zu Antwort 2/ }), {
      clipboardData: { files: [bild] },
    });
    await waitFor(() => expect(medium).toHaveBeenCalledWith("f9", "option-1", bild));
  });

  it("lässt eingefügten Text in Ruhe", async () => {
    const hochladen = vi.spyOn(api, "ladeBildHoch");
    zeige();
    await userEvent.click(
      await screen.findByRole("button", { name: "Frage 1 bearbeiten" }),
    );
    fireEvent.paste(screen.getByLabelText("Frage"), {
      clipboardData: { files: [bild] },
    });
    fireEvent.paste(document.body, { clipboardData: { files: [] } });
    expect(hochladen).not.toHaveBeenCalled();
  });
});

describe("CSV-Import", () => {
  it("übernimmt eine Tabelle mit dem Dateinamen als Titel und bietet die Vorlage an", async () => {
    vi.spyOn(api, "ladeKataloge").mockResolvedValue([]);
    const importieren = vi.spyOn(api, "importiereKatalog").mockResolvedValue({
      katalog: { ...katalog({ id: "neu", titel: "Abendquiz" }), fragen: [] },
      hinweise: ["Zeile 4: nicht übernommen (die Lösung ist keine Zahl)."],
    });
    zeige("/modul/quiz/kataloge");

    expect(
      await screen.findByRole("link", { name: "Vorlage für Tabellen (CSV)" }),
    ).toHaveAttribute("href", "/quiz/kataloge/vorlage.csv");
    const tabelle = new File(["typ;frage"], "Abendquiz.csv", { type: "text/csv" });
    await userEvent.upload(screen.getByLabelText(/Quiz übernehmen/), tabelle);
    expect(importieren).toHaveBeenCalledWith(tabelle);
    expect(await screen.findByText(/Zeile 4/)).toBeInTheDocument();
  });
});

describe("API für die Katalogpflege", () => {
  it("schickt Kopie und Titel an die richtigen Pfade", async () => {
    const aufrufe: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init: RequestInit) => {
        aufrufe.push(`${init.method ?? "GET"} ${url}`);
        return Promise.resolve(new Response("{}", { status: 200 }));
      }),
    );
    await api.dupliziereFrage("f1");
    await api.importiereKatalog(new File(["x"], "Mein Quiz.csv", { type: "text/csv" }));
    await api.starteEigenes(new File(["x"], "gast.zip"));
    await api.importiereKatalog(new Blob(["x"]));
    vi.unstubAllGlobals();
    expect(aufrufe).toEqual([
      "POST /quiz/fragen/f1/kopie",
      "POST /quiz/kataloge/import?titel=Mein%20Quiz",
      "POST /quiz/starten/eigenes?titel=gast",
      "POST /quiz/kataloge/import",
    ]);
    expect(api.csvVorlageAdresse()).toBe("/quiz/kataloge/vorlage.csv");
  });
});
