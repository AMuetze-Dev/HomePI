import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import type { EigeneAntwort, OeffentlicheFrage, Rundenstand } from "./api";
import { QuizSeite } from "./QuizSeite";
import { oeffentlicheFrage, rundenstand } from "./testdaten";

/**
 * Was am Familienabend schiefgeht: Es wird getippt und nicht abgeschickt,
 * auf die Kopfleiste geraten, das Netz ist kurz weg. Nichts davon darf eine
 * Antwort kosten.
 */

function handy(adresse = "/modul/quiz/spielen?code=ABC234") {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(<QuizSeite unterseite="spielen" />, null)}
    </MemoryRouter>,
  );
}

function stand(
  frage: Partial<OeffentlicheFrage>,
  antwort: Partial<EigeneAntwort> | null = null,
  mehr: Partial<Rundenstand> = {},
): Rundenstand {
  return rundenstand({
    frage: oeffentlicheFrage(frage),
    ich: {
      ...rundenstand().ich!,
      antwort: antwort && {
        wert: {},
        anzeige: "",
        eingeloggt: false,
        punkte: null,
        richtig: null,
        ...antwort,
      },
    },
    ...mehr,
  });
}

/**
 * Ein Server, der behält, was man ihm schickt.
 *
 * Die Seite fragt alle anderthalb Sekunden nach dem Stand. Vergisst die
 * Attrappe die Antwort, nimmt der nächste Abruf "Gemerkt" wieder weg - und
 * fallen beide unter Last zusammen, stand es nie da.
 */
function server(vorher: Rundenstand, nachher: Rundenstand) {
  const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(vorher);
  const antworte = vi.spyOn(api, "antworte").mockImplementation(() => {
    laden.mockResolvedValue(nachher);
    return Promise.resolve(nachher);
  });
  return { laden, antworte };
}

beforeEach(() => {
  window.localStorage.clear();
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue(null);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Getippt, aber nicht abgeschickt", () => {
  it("merkt sich der Server als Entwurf", async () => {
    const { antworte } = server(
      stand({ typ: "freitext" }),
      stand({ typ: "freitext" }, { wert: { text: "Paris" } }),
    );
    handy();

    await userEvent.type(await screen.findByLabelText("Deine Antwort"), "Paris");
    await waitFor(() =>
      expect(antworte).toHaveBeenCalledWith("ABC234", {
        text: "Paris",
        eingeloggt: false,
      }),
    );
    expect(await screen.findByText(/zählt auch so/)).toBeInTheDocument();
    expect(screen.queryByText("Abgegeben")).not.toBeInTheDocument();
  });

  it("nimmt eine Abgabe nicht mit einem späten Entwurf zurück", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(stand({ typ: "freitext" }));
    let fertig: (s: Rundenstand) => void = () => undefined;
    const antworte = vi
      .spyOn(api, "antworte")
      .mockReturnValue(new Promise((weiter) => (fertig = weiter)));
    handy();
    await userEvent.type(await screen.findByLabelText("Deine Antwort"), "Paris");
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    await new Promise((weiter) => window.setTimeout(weiter, 900));
    const da = stand({ typ: "freitext" }, { wert: { text: "Paris" }, eingeloggt: true });
    laden.mockResolvedValue(da);
    act(() => fertig(da));
    expect(await screen.findByText("Abgegeben")).toBeInTheDocument();
    expect(antworte).toHaveBeenCalledTimes(1);
    expect(antworte).toHaveBeenCalledWith("ABC234", { text: "Paris", eingeloggt: true });
  });

  it("nennt nur gemerkt, was wirklich beim Server liegt", async () => {
    server(
      stand({ typ: "freitext" }),
      stand({ typ: "freitext" }, { wert: { text: "Pa" }, eingeloggt: false }),
    );
    handy();
    const feld = await screen.findByLabelText("Deine Antwort");
    await userEvent.type(feld, "Pa");
    expect(await screen.findByText(/zählt auch so/)).toBeInTheDocument();
    await userEvent.type(feld, "ris");
    expect(screen.queryByText(/zählt auch so/)).not.toBeInTheDocument();
    expect(await screen.findByText(/zählt auch so/)).toBeInTheDocument();
  });

  it("nennt eine geänderte Antwort nicht mehr abgegeben", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ typ: "freitext" }, { wert: { text: "Paris" }, eingeloggt: true }),
    );
    vi.spyOn(api, "antworte").mockReturnValue(new Promise(() => undefined));
    handy();
    expect(await screen.findByText("Abgegeben")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Deine Antwort"), "x");
    expect(screen.queryByText("Abgegeben")).not.toBeInTheDocument();
  });

  it("schickt einen unberührten Regler nicht von selbst", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ typ: "schaetzung", minimum: 0, maximum: 10, schritt: 1 }),
    );
    const antworte = vi.spyOn(api, "antworte").mockResolvedValue(stand({}));
    handy();
    await screen.findByRole("slider");
    await new Promise((weiter) => window.setTimeout(weiter, 900));
    expect(antworte).not.toHaveBeenCalled();
  });
});

describe("Die Zeit ist um", () => {
  it("sperrt das Feld und sagt es", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ typ: "freitext" }, null, {
        jetzt: "2026-11-28T20:00:10Z",
        frist: "2026-11-28T20:00:00Z",
      }),
    );
    handy();
    expect(await screen.findByText("Die Zeit ist um.")).toBeInTheDocument();
    expect(screen.getByLabelText("Deine Antwort")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Antwort abgeben" })).toBeDisabled();
  });
});

describe("Zahlen, wie man sie schreibt", () => {
  it.each([
    ["1.800", 1800],
    ["24 Türchen", 24],
    ["3,5", 3.5],
    [" 1 800 ", 1800],
  ])("%s", async (getippt, zahl) => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand({ typ: "zahl" }));
    const antworte = vi.spyOn(api, "antworte").mockResolvedValue(stand({ typ: "zahl" }));
    handy();
    await userEvent.type(await screen.findByLabelText("Deine Zahl"), getippt);
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    await waitFor(() =>
      expect(antworte).toHaveBeenLastCalledWith("ABC234", { zahl, eingeloggt: true }),
    );
  });

  it("erklärt, warum ein Wort nicht geht", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand({ typ: "zahl" }));
    handy();
    await userEvent.type(await screen.findByLabelText("Deine Zahl"), "vier");
    expect(screen.getByText(/in Ziffern/)).toBeInTheDocument();
  });
});

describe("Aus der Runde gefallen", () => {
  it("bietet ohne Code die laufende Runde wieder an", async () => {
    const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand({}));
    const { unmount } = handy();
    await screen.findByText(/Frage 1 von/);
    unmount();
    laden.mockClear();

    handy("/modul/quiz/spielen");
    await userEvent.click(
      await screen.findByRole("button", { name: "Zurück ins Spiel" }),
    );
    expect(await screen.findByText(/Frage 1 von/)).toBeInTheDocument();
  });

  it("vergisst eine beendete Runde", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({}, null, { status: "beendet" }),
    );
    const { unmount } = handy();
    await screen.findByText(/danke fürs Mitspielen/);
    unmount();
    handy("/modul/quiz/spielen");
    expect(await screen.findByLabelText("Rundencode")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Zurück ins Spiel" })).toBeNull();
  });

  it("sagt am Codefeld, was noch fehlt - ein Finger hat keinen Mauszeiger", async () => {
    handy("/modul/quiz/spielen");
    await userEvent.type(await screen.findByLabelText("Rundencode"), "ABC2");
    expect(screen.getByText(/Noch 2 Zeichen/)).toBeInTheDocument();
  });
});

describe("Kein Netz beim Abgeben", () => {
  it("schickt die Antwort nach, sobald wieder ein Stand kommt", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(stand({ typ: "freitext" }));
    const antworte = vi
      .spyOn(api, "antworte")
      .mockRejectedValue(new TypeError("Failed to fetch"));
    handy();
    await userEvent.type(await screen.findByLabelText("Deine Antwort"), "Rom");
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    expect(await screen.findByText(/automatisch gesendet/)).toBeInTheDocument();

    const da = stand({ typ: "freitext" }, { wert: { text: "Rom" }, eingeloggt: true });
    antworte.mockClear();
    antworte.mockImplementation(() => {
      laden.mockResolvedValue(da);
      return Promise.resolve(da);
    });
    laden.mockResolvedValue(
      stand({ typ: "freitext" }, null, { jetzt: "2026-11-28T20:00:05Z" }),
    );
    act(() => void window.dispatchEvent(new Event("online")));
    expect(await screen.findByText("Abgegeben")).toBeInTheDocument();
    expect(antworte).toHaveBeenCalledWith("ABC234", { text: "Rom", eingeloggt: true });
    expect(screen.queryByText(/automatisch gesendet/)).not.toBeInTheDocument();
  });
});

describe("Nach dem Auflösen", () => {
  it("steht da, was man selbst geantwortet hat", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand(
        {
          typ: "freitext",
          loesung: {
            anzeige: "Paris",
            texte: ["Paris"],
            zahl: null,
            toleranz: null,
            optionen: [],
            ziele: [],
            reihenfolge: [],
            zuordnung: {},
          },
        },
        {
          wert: { text: "Rom" },
          anzeige: "Rom",
          eingeloggt: true,
          richtig: false,
          punkte: 0,
        },
        { phase: "aufgeloest" },
      ),
    );
    handy();
    expect(await screen.findByText("Deine Antwort")).toBeInTheDocument();
    expect(screen.getByText("Rom")).toBeInTheDocument();
  });

  it("zeigt die gesuchte Stelle im Bild und nicht nur den Satz dazu", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand(
        {
          typ: "hotspot",
          hat_bild: true,
          loesung: {
            anzeige: "Die markierte Stelle im Bild",
            texte: [],
            zahl: null,
            toleranz: null,
            optionen: [],
            ziele: [{ x: 30, y: 70, radius: 10 }],
            reihenfolge: [],
            zuordnung: {},
          },
        },
        { wert: { x: 50, y: 50 }, eingeloggt: true, richtig: false, punkte: 0 },
        { phase: "aufgeloest", bild_sichtbar: true },
      ),
    );
    handy();
    expect(
      await screen.findByRole("img", { name: "Bild zur Frage" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("zielkreis")).toHaveStyle({ left: "30%", top: "70%" });
  });

  it("listet Paare untereinander und hakt die eigenen ab", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand(
        {
          typ: "zuordnen",
          links: ["Italien", "Spanien"],
          rechts: [
            { kennung: "ra", text: "Befana" },
            { kennung: "rb", text: "Könige" },
          ],
          loesung: {
            anzeige: "Italien → Befana, Spanien → Könige",
            texte: [],
            zahl: null,
            toleranz: null,
            optionen: [],
            ziele: [],
            reihenfolge: [],
            zuordnung: { "0": "ra", "1": "rb" },
          },
        },
        {
          wert: { zuordnung: { "0": "ra" } },
          eingeloggt: false,
          richtig: false,
          punkte: 1,
        },
        { phase: "aufgeloest" },
      ),
    );
    handy();
    const zeilen = await screen.findByRole("list", { name: "Lösung" });
    expect(zeilen.children).toHaveLength(2);
    expect(zeilen.children[0]).toHaveTextContent("Italien → Befana");
    expect(zeilen.children[0]).toHaveTextContent("richtig");
    expect(zeilen.children[1]).toHaveTextContent("daneben");
  });
});
