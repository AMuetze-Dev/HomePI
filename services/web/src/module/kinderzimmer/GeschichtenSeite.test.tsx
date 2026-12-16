import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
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

const EINSTELLUNGEN: api.Geschichteneinstellungen = {
  geburtsdatum: "2026-06-10",
  stimme_a: { name: "Fee", google: "Sulafat" },
  stimme_b: { name: "Bär", google: "Charon" },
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
    platz: null,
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
    einstellungen: EINSTELLUNGEN,
    stufe: { alter: "6 Monate", empfehlung: "Kurze Texte.", laenge_min: 1 },
    arten: [
      { id: "fachwissen", titel: "Fachwissen", beschreibung: "Erklärt echte Dinge." },
      { id: "fantasie", titel: "Fantasie", beschreibung: "Erfunden." },
    ],
    stimmenangebot: [
      { google: "Sulafat", geschlecht: "weiblich" },
      { google: "Charon", geschlecht: "männlich" },
    ],
    eingerichtet: true,
    hindernis: null,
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
        einstellungen: { ...EINSTELLUNGEN, geburtsdatum: null },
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
    expect(speichern).toHaveBeenCalledWith(EINSTELLUNGEN);
  });

  it("sagt, wenn der Schlüssel fehlt, und sperrt das Einreihen", async () => {
    vi.spyOn(api, "ladeGeschichten").mockResolvedValue(
      uebersicht({ eingerichtet: false }),
    );
    zeige();

    expect(await screen.findByText(/fehlt der Schlüssel für Gemini/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    expect(screen.getByRole("button", { name: "Einreihen" })).toBeDisabled();
  });

  it("meldet wörtlich, wenn nichts geladen werden kann", async () => {
    vi.spyOn(api, "ladeGeschichten").mockRejectedValue(new ApiError("Gateway weg", 503));
    zeige();
    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });
});

describe("Neue Geschichte", () => {
  it("reiht mit Thema, Art, Länge und Stimme ein", async () => {
    const bestellen = vi
      .spyOn(api, "bestelleGeschichte")
      .mockResolvedValue(geschichte({ zustand: "wartet", platz: 1 }));
    zeige();

    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), " Delfine ");
    await userEvent.selectOptions(screen.getByLabelText("Art"), "Fachwissen");
    await userEvent.selectOptions(screen.getByLabelText("Stimme"), "Bär");
    await userEvent.click(screen.getByRole("button", { name: "Einreihen" }));

    expect(bestellen).toHaveBeenCalledWith({
      thema: "Delfine",
      art: "fachwissen",
      laenge_min: 1,
      stimme: "b",
    });

    // Gleich bereit für die nächste - dafür ist die Warteschlange da.
    expect(await screen.findByText(/„Delfine“ ist eingereiht/)).toBeInTheDocument();
    expect(screen.getByLabelText("Thema")).toHaveValue("");
    expect(screen.getByLabelText("Thema")).toHaveFocus();
    expect(screen.getByLabelText("Stimme")).toHaveValue("b");
    await userEvent.click(screen.getByRole("button", { name: "Schließen" }));
    expect(screen.queryByLabelText("Thema")).not.toBeInTheDocument();
  });

  it("gibt den Auftrag für Copilot heraus und nimmt die Geschichte zurück", async () => {
    const holen = vi
      .spyOn(api, "holeAuftrag")
      .mockResolvedValue({ text: "Du schreibst Gute-Nacht-Geschichten." });
    const bestellen = vi
      .spyOn(api, "bestelleGeschichte")
      .mockResolvedValue(geschichte({ zustand: "wartet", platz: 1 }));
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.selectOptions(screen.getByLabelText("Wer schreibt"), "chat");
    expect(screen.getByRole("button", { name: "Auftrag holen" })).toBeDisabled();

    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    await userEvent.click(screen.getByRole("button", { name: "Auftrag holen" }));
    expect(holen).toHaveBeenCalledWith({ thema: "Mond", art: "fantasie", laenge_min: 1 });
    expect(await screen.findByLabelText("Auftrag für Copilot")).toHaveValue(
      "Du schreibst Gute-Nacht-Geschichten.",
    );
    expect(screen.getByRole("link", { name: "Copilot öffnen" })).toBeInTheDocument();

    expect(screen.getByRole("button", { name: "Einreihen" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/^Geschichte, mit/), "Der Mond");
    await userEvent.click(screen.getByRole("button", { name: "Einreihen" }));
    expect(bestellen).toHaveBeenCalledWith({
      thema: "Mond",
      art: "fantasie",
      laenge_min: 1,
      stimme: "a",
      text: "Der Mond",
    });
  });

  it("nimmt einen alten Auftrag weg, sobald sich der Wunsch ändert", async () => {
    vi.spyOn(api, "holeAuftrag").mockResolvedValue({ text: "Auftrag" });
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.selectOptions(screen.getByLabelText("Wer schreibt"), "chat");
    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    await userEvent.click(screen.getByRole("button", { name: "Auftrag holen" }));
    await screen.findByLabelText("Auftrag für Copilot");
    await userEvent.type(screen.getByLabelText("Thema"), "fisch");
    expect(screen.queryByLabelText("Auftrag für Copilot")).not.toBeInTheDocument();
  });

  it("behält die Eingabe, wenn der Server ablehnt", async () => {
    vi.spyOn(api, "bestelleGeschichte").mockRejectedValue(
      new ApiError("Geht gerade nicht", 503),
    );
    zeige();
    await userEvent.click(await screen.findByRole("button", { name: "Neue Geschichte" }));
    await userEvent.type(screen.getByLabelText("Thema"), "Mond");
    await userEvent.click(screen.getByRole("button", { name: "Einreihen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Geht gerade nicht");
    expect(screen.getByLabelText("Thema")).toHaveValue("Mond");
  });
});

describe("Warteschlange", () => {
  it("zeigt, was gerade entsteht und was als Wievieltes wartet", async () => {
    liste(
      geschichte({ id: "g1", titel: "Eins", zustand: "schreiben" }),
      geschichte({ id: "g2", titel: "Zwei", zustand: "wartet", platz: 1 }),
      geschichte({ id: "g3", titel: "Drei", zustand: "wartet", platz: 2 }),
    );
    zeige();

    const zeile = async (name: RegExp) => screen.findByRole("button", { name });
    expect(await zeile(/Eins/)).toHaveTextContent("wird geschrieben");
    expect(await zeile(/Zwei/)).toHaveTextContent("kommt als Nächste dran");
    expect(await zeile(/Drei/)).toHaveTextContent("Platz 2 in der Warteschlange");
  });

  it("sagt, warum sie steht, und dass es von selbst weitergeht", async () => {
    vi.spyOn(api, "ladeGeschichten").mockResolvedValue(
      uebersicht({
        hindernis: "Das Gratis-Kontingent ist aufgebraucht.",
        geschichten: [geschichte({ zustand: "wartet", platz: 1 })],
      }),
    );
    zeige();
    expect(
      await screen.findByText(/Gratis-Kontingent ist aufgebraucht/),
    ).toHaveTextContent("von selbst weiter");
  });

  it("lässt auch eine wartende Geschichte löschen", async () => {
    liste(geschichte({ zustand: "wartet", platz: 1, text: null, berichte: [] }));
    const loeschen = vi.spyOn(api, "entferneGeschichte").mockResolvedValue();
    zeige();
    await oeffne();
    await userEvent.click(
      await screen.findByRole("button", { name: /Geschichte löschen/ }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Ja, löschen" }));
    expect(loeschen).toHaveBeenCalledWith("g1");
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

  it("zeigt Änderungswünsche auch dann, wenn jeder Punkt in Ordnung heißt", async () => {
    const bericht = {
      ...BERICHT,
      bestanden: false,
      aenderungen: ["Der Mond umkreist die Erde, nicht die Sonne."],
    };
    liste(geschichte({ bestanden: false, berichte: [bericht] }));
    zeige();
    await oeffne();
    expect(await screen.findByText(/Änderungen vorgeschlagen/)).toBeInTheDocument();
    expect(screen.getByText(/umkreist die Erde/)).toBeVisible();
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
    liste(geschichte({ zustand: "gescheitert", fehler: "Die Antwort war unlesbar." }));
    const weiter = vi
      .spyOn(api, "macheWeiter")
      .mockResolvedValue(geschichte({ zustand: "pruefen" }));
    zeige();
    await oeffne();
    expect(await screen.findByText("Die Antwort war unlesbar.")).toBeInTheDocument();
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
  }, 15_000);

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
