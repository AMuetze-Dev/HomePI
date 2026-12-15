import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./geschichtenApi";
import { GeschichtenSeite } from "./GeschichtenSeite";
import { NACHFRAGE_MS } from "./texte";

const BERICHT: api.Bericht = {
  pruefer: "Gemini",
  zeit: "2026-12-15T10:01:00Z",
  kriterien: [{ id: "fakten", titel: "Fakten", ok: true, anmerkung: "Stimmt." }],
  aenderungen: [],
  fazit: "Ein ruhiger Text.",
  bestanden: true,
};

function geschichte(rest: Partial<api.Geschichte> = {}): api.Geschichte {
  return {
    id: "g1",
    thema: "Delfine",
    art: "fachwissen",
    laenge_min: 1,
    stimme: "a",
    alter: "6 Monate",
    titel: "Der leise Delfin",
    zustand: "entwurf",
    fehler: null,
    bestanden: true,
    dauer_ms: null,
    angelegt: "2026-12-15T10:00:00Z",
    text: "Es ist Abend.\n\nDer Delfin atmet leise.",
    botschaft: "Ruhe.",
    tatsachen: ["Delfine atmen Luft."],
    berichte: [BERICHT],
    ueberarbeitungen: 0,
    von_hand: false,
    geprueft: true,
    ...rest,
  };
}

function uebersicht(
  rest: Partial<api.Geschichtenuebersicht> = {},
): api.Geschichtenuebersicht {
  return {
    einstellungen: {
      geburtsdatum: "2026-06-10",
      stimme_a: { name: "Wolke", google: "Sulafat" },
      stimme_b: { name: "Bär", google: "Charon" },
    },
    stufe: { alter: "6 Monate", empfehlung: "Kurze Texte.", laenge_min: 1 },
    arten: [
      { id: "fachwissen", titel: "Fachwissen", beschreibung: "Erklärt echte Dinge." },
      { id: "fantasie", titel: "Fantasie", beschreibung: "Erfunden." },
    ],
    stimmenangebot: [
      { google: "Sulafat", geschlecht: "weiblich" },
      { google: "Charon", geschlecht: "männlich" },
    ],
    fehlende_zugaenge: [],
    geschichten: [],
    ...rest,
  };
}

function liste(...geschichten: api.Geschichte[]) {
  vi.spyOn(api, "ladeGeschichten").mockResolvedValue(uebersicht({ geschichten }));
  for (const g of geschichten) vi.spyOn(api, "ladeGeschichte").mockResolvedValue(g);
}

function zeige(darfAendern = true) {
  return render(
    <MemoryRouter>
      <GeschichtenSeite darfAendern={darfAendern} />
    </MemoryRouter>,
  );
}

async function oeffne() {
  await userEvent.click(await screen.findByRole("button", { name: /Der leise Delfin/ }));
}

beforeEach(() => liste());
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Erster Besuch", () => {
  it("fragt zuerst nach dem Geburtsdatum und sagt, wozu", async () => {
    vi.spyOn(api, "ladeGeschichten").mockResolvedValue(
      uebersicht({
        stufe: null,
        einstellungen: { ...uebersicht().einstellungen, geburtsdatum: null },
      }),
    );
    const speichern = vi
      .spyOn(api, "speichereGeschichteneinstellungen")
      .mockImplementation((w) => Promise.resolve(w));
    zeige();

    const datum = await screen.findByLabelText("Geburtsdatum");
    expect(screen.getByText(/bleibt auf dem Pi/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Neue Geschichte" }),
    ).not.toBeInTheDocument();

    await userEvent.type(datum, "2026-06-10");
    await userEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(speichern).toHaveBeenCalledWith(
      expect.objectContaining({ geburtsdatum: "2026-06-10" }),
    );
  });

  it("nennt die fehlenden Schlüssel und sperrt das Schreiben", async () => {
    vi.spyOn(api, "ladeGeschichten").mockResolvedValue(
      uebersicht({ fehlende_zugaenge: ["KINDERZIMMER_CLAUDE_SCHLUESSEL"] }),
    );
    zeige();

    expect(await screen.findByText(/fehlt der Schlüssel für Claude/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Schlüssel & Dienste" })).toHaveAttribute(
      "href",
      "/modul/verwaltung/dienste",
    );
    await userEvent.click(screen.getByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    expect(screen.getByRole("button", { name: "Schreiben lassen" })).toBeDisabled();
  });

  it("schickt ohne Recht auf die Verwaltung niemanden dorthin", async () => {
    vi.spyOn(api, "ladeGeschichten").mockResolvedValue(
      uebersicht({
        fehlende_zugaenge: [
          "KINDERZIMMER_CLAUDE_SCHLUESSEL",
          "KINDERZIMMER_GEMINI_SCHLUESSEL",
        ],
      }),
    );
    render(
      <MemoryRouter>
        {mitAnmeldung(<GeschichtenSeite darfAendern={true} />)}
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/fehlen die Schlüssel für Claude und Gemini/),
    ).toHaveTextContent("wer die Verwaltung bedient");
    expect(screen.queryByRole("link", { name: "Schlüssel & Dienste" })).toBeNull();
  });

  it("meldet wörtlich, wenn nichts geladen werden kann", async () => {
    vi.spyOn(api, "ladeGeschichten").mockRejectedValue(new ApiError("Gateway weg", 503));
    zeige();
    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });
});

describe("Neue Geschichte", () => {
  it("bestellt mit Thema, Art, Länge und Stimme", async () => {
    const bestellen = vi
      .spyOn(api, "bestelleGeschichte")
      .mockResolvedValue(geschichte({ zustand: "schreiben" }));
    zeige();

    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), " Delfine ");
    await userEvent.selectOptions(screen.getByLabelText("Art"), "Fachwissen");
    await userEvent.selectOptions(screen.getByLabelText("Stimme"), "Bär");
    await userEvent.click(screen.getByRole("button", { name: "Schreiben lassen" }));

    expect(bestellen).toHaveBeenCalledWith({
      thema: "Delfine",
      art: "fachwissen",
      laenge_min: 1,
      stimme: "b",
    });
    await waitFor(() => expect(screen.queryByLabelText("Thema")).not.toBeInTheDocument());
  });

  it("behält die Eingabe, wenn der Server ablehnt", async () => {
    vi.spyOn(api, "bestelleGeschichte").mockRejectedValue(
      new ApiError("Geht gerade nicht", 503),
    );
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    await userEvent.click(screen.getByRole("button", { name: "Schreiben lassen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Geht gerade nicht");
    expect(screen.getByLabelText("Thema")).toHaveValue("Mond");
  });
});

describe("Entwurf", () => {
  it("zeigt Text, Urteil und Tatsachen und vertont erst nach der Freigabe", async () => {
    liste(geschichte());
    const freigeben = vi
      .spyOn(api, "gibFrei")
      .mockResolvedValue(geschichte({ zustand: "vertonen" }));
    zeige();
    await oeffne();

    expect(await screen.findByText("Der Delfin atmet leise.")).toBeInTheDocument();
    expect(screen.getByText(/nichts zu beanstanden/)).toBeInTheDocument();
    expect(screen.getByText("Delfine atmen Luft.")).toBeInTheDocument();
    expect(screen.queryByLabelText(/anhören/)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Freigeben und vertonen" }));
    expect(freigeben).toHaveBeenCalledWith("g1", "a");
    expect(await screen.findByText("Die Geschichte wird vertont.")).toBeInTheDocument();
  });

  it("zeigt offene Punkte aufgeklappt", async () => {
    liste(
      geschichte({
        bestanden: false,
        ueberarbeitungen: 2,
        berichte: [
          {
            ...BERICHT,
            bestanden: false,
            kriterien: [
              ...BERICHT.kriterien,
              {
                id: "alter",
                titel: "Passt zum Alter",
                ok: false,
                anmerkung: "Zu schwer.",
              },
            ],
          },
        ],
      }),
    );
    zeige();
    await oeffne();

    expect(await screen.findByText(/1 von 2 Punkten offen/)).toBeInTheDocument();
    const punkte = screen.getByRole("list", { name: "Prüfpunkte" });
    expect(within(punkte).getByText("Zu schwer.")).toBeVisible();
    expect(screen.getByText(/zweimal überarbeitet/)).toBeInTheDocument();
  });

  it("lässt den Text ändern und sagt, dass das Urteil nicht mehr dazu gehört", async () => {
    liste(geschichte());
    const aendern = vi
      .spyOn(api, "aendereGeschichte")
      .mockResolvedValue(geschichte({ text: "Neu.", geprueft: false, von_hand: true }));
    zeige();
    await oeffne();

    await userEvent.click(await screen.findByRole("button", { name: "Text ändern" }));
    const feld = screen.getByLabelText("Text");
    await userEvent.clear(feld);
    await userEvent.type(feld, "Neu.");
    await userEvent.click(screen.getByRole("button", { name: "Speichern" }));

    expect(aendern).toHaveBeenCalledWith("g1", {
      titel: "Der leise Delfin",
      text: "Neu.",
    });
    expect(await screen.findByText(/gilt für die vorige Fassung/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Noch einmal gegenlesen" }),
    ).toBeInTheDocument();
  });
});

describe("Danach", () => {
  it("spielt die fertige Geschichte ab", async () => {
    liste(geschichte({ zustand: "fertig", dauer_ms: 84_000 }));
    zeige();
    expect(await screen.findByText("1:24 min")).toBeInTheDocument();
    await oeffne();
    expect(await screen.findByLabelText("Der leise Delfin anhören")).toHaveAttribute(
      "src",
      expect.stringContaining("/kinderzimmer/geschichten/g1/datei"),
    );
  });

  it("zeigt den Fehler und macht dort weiter", async () => {
    liste(geschichte({ zustand: "gescheitert", fehler: "Claude ist ausgelastet." }));
    const weiter = vi
      .spyOn(api, "macheWeiter")
      .mockResolvedValue(geschichte({ zustand: "pruefen" }));
    zeige();
    await oeffne();
    expect(await screen.findByText("Claude ist ausgelastet.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Dort weitermachen" }));
    expect(weiter).toHaveBeenCalledWith("g1");
  });

  it("fragt nach, solange daran gearbeitet wird, und hört danach auf", async () => {
    vi.useFakeTimers();
    const laden = vi
      .spyOn(api, "ladeGeschichten")
      .mockResolvedValueOnce(
        uebersicht({ geschichten: [geschichte({ zustand: "schreiben" })] }),
      )
      .mockResolvedValue(uebersicht({ geschichten: [geschichte()] }));
    zeige();
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(screen.getByText("wird geschrieben")).toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(NACHFRAGE_MS));
    expect(screen.getByText("wartet auf eure Freigabe")).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(NACHFRAGE_MS * 3));
    expect(laden).toHaveBeenCalledTimes(2);
  });

  it("bleibt nicht hängen, wenn ein Schritt schneller ist als die Nachfrage", async () => {
    // Die Liste sieht davor und danach "entwurf" und merkt nichts.
    liste(geschichte({ geprueft: false }));
    vi.spyOn(api, "lasseGegenlesen").mockResolvedValue(
      geschichte({ zustand: "pruefen", geprueft: false }),
    );
    zeige();
    await oeffne();
    const knopf = await screen.findByRole("button", { name: "Noch einmal gegenlesen" });
    vi.spyOn(api, "ladeGeschichte").mockResolvedValue(geschichte());
    await userEvent.click(knopf);

    expect(await screen.findByText("Gemini liest gegen.")).toBeInTheDocument();
    await waitFor(
      () => expect(screen.queryByText("Gemini liest gegen.")).not.toBeInTheDocument(),
      { timeout: NACHFRAGE_MS + 1500 },
    );
  }, 10_000);

  it("fragt vor dem Löschen", async () => {
    liste(geschichte());
    const loeschen = vi.spyOn(api, "entferneGeschichte").mockResolvedValue();
    zeige();
    await oeffne();
    await userEvent.click(
      await screen.findByRole("button", { name: /Geschichte löschen/ }),
    );
    expect(loeschen).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Ja, löschen" }));
    expect(loeschen).toHaveBeenCalledWith("g1");
  });

  it("zeigt Lesern die Geschichte ohne Knöpfe zum Ändern", async () => {
    liste(geschichte());
    zeige(false);
    await oeffne();
    expect(await screen.findByText("Der Delfin atmet leise.")).toBeInTheDocument();
    for (const name of [/Neue Geschichte/, /Freigeben/, /Text ändern/, /löschen/]) {
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
    }
  });
});
