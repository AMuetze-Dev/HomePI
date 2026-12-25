import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { katalogVergessen } from "./jokerkatalog";
import { TON_SCHLUESSEL, useTafelKlang, type Klang } from "./klang";
import { QuizSeite } from "./QuizSeite";
import { REAKTION_PAUSE } from "./reaktionen";
import {
  bewirkt,
  JOKERKATALOG,
  oeffentlicheFrage,
  rundenstand,
  steuerung,
} from "./testdaten";

const KLATSCHEN = "\u{1F44F}";
const AUSWAHL = ["\u{1F44F}", "\u{1F602}", "\u{1F62E}", "\u{1F525}", "\u{1F914}"];

function zeige(unterseite: string, adresse: string) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(<QuizSeite unterseite={unterseite} />, null)}
    </MemoryRouter>,
  );
}

function bilanz(mehr: Partial<api.Zusammenfassung> = {}): api.Zusammenfassung {
  return {
    platz: 2,
    von: 5,
    punkte: 7,
    richtig: 3,
    gespielt: 4,
    serie: 2,
    beste_kategorie: "Erdkunde",
    verlauf: ["richtig", "richtig", "falsch", "richtig"],
    joker: 1,
    team: null,
    ...mehr,
  };
}

/** Ein EventSource zum Anfassen - der Test schickt Ereignisse von Hand. */
class FalscheQuelle {
  static alle: FalscheQuelle[] = [];
  readonly url: string;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  private hoerer = new Map<string, ((e: { data: string }) => void)[]>();

  constructor(url: string) {
    this.url = url;
    FalscheQuelle.alle.push(this);
  }

  addEventListener(art: string, hoerer: (e: { data: string }) => void) {
    this.hoerer.set(art, [...(this.hoerer.get(art) ?? []), hoerer]);
  }

  close() {}

  schicke(art: string, data = "") {
    for (const hoerer of this.hoerer.get(art) ?? []) hoerer({ data });
  }
}

beforeEach(() => {
  katalogVergessen();
  FalscheQuelle.alle = [];
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue(null);
  vi.spyOn(api, "ladeJokerKatalog").mockResolvedValue(JOKERKATALOG);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  window.localStorage.clear();
});

// ================================================================ Handy

describe("Abschluss - Handy", () => {
  it("zeigt am Ende den eigenen Abend", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        status: "beendet",
        frage: null,
        ich: { ...rundenstand().ich!, zusammenfassung: bilanz() },
      }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    const karte = await screen.findByRole("region", { name: "Dein Abend" });
    expect(karte).toHaveTextContent("Platz 2 von 5");
    expect(karte).toHaveTextContent("3 von 4");
    expect(karte).toHaveTextContent("75 %");
    expect(karte).toHaveTextContent("2 am Stück");
    expect(karte).toHaveTextContent("Erdkunde");
    expect(karte).toHaveTextContent("1 eingesetzt");
    expect(screen.getByRole("list", { name: "Verlauf" }).children).toHaveLength(4);
  });

  it("lässt weg, was nichts sagt", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        status: "beendet",
        frage: null,
        ich: {
          ...rundenstand().ich!,
          zusammenfassung: bilanz({ serie: 1, beste_kategorie: null, joker: 0 }),
        },
      }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    const karte = await screen.findByRole("region", { name: "Dein Abend" });
    expect(karte).not.toHaveTextContent("Serie");
    expect(karte).not.toHaveTextContent("Kategorie");
    expect(karte).not.toHaveTextContent("Joker");
  });

  it("nennt mit Teams Platz und Team", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        status: "beendet",
        frage: null,
        ich: {
          ...rundenstand().ich!,
          zusammenfassung: bilanz({ platz: 1, von: 2, team: "Eulen" }),
        },
      }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    const karte = await screen.findByRole("region", { name: "Dein Abend" });
    expect(karte).toHaveTextContent("Platz 1 von 2 · Team Eulen");
  });

  it("schickt eine Reaktion und wartet dann kurz", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ phase: "aufgeloest", reaktionen: AUSWAHL, reaktionen_an: true }),
    );
    const reagieren = vi.spyOn(api, "reagiere").mockResolvedValue(undefined);
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    const leiste = await screen.findByRole("group", { name: "Reaktion an die Tafel" });
    const applaus = screen.getByRole("button", { name: "Applaus" });
    expect(leiste).toContainElement(applaus);

    vi.useFakeTimers({ shouldAdvanceTime: true });
    await userEvent.click(applaus);
    expect(reagieren).toHaveBeenCalledWith("ABC234", KLATSCHEN);
    expect(screen.getByRole("button", { name: "Lachen" })).toBeDisabled();
    act(() => {
      vi.advanceTimersByTime(REAKTION_PAUSE);
    });
    expect(screen.getByRole("button", { name: "Lachen" })).toBeEnabled();
  });

  it("bleibt still, solange eine Frage läuft", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ phase: "offen", reaktionen: AUSWAHL, reaktionen_an: true }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    await screen.findByText(/Hauptstadt/);
    expect(screen.queryByRole("group", { name: "Reaktion an die Tafel" })).toBeNull();
  });

  it("bietet nichts an, wenn die Leitung sie abgeschaltet hat", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ phase: "aufgeloest", reaktionen: AUSWAHL, reaktionen_an: false }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    await screen.findByText(/Hauptstadt/);
    expect(screen.queryByRole("group", { name: "Reaktion an die Tafel" })).toBeNull();
  });

  it("meldet eine abgelehnte Reaktion wörtlich", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ phase: "aufgeloest", reaktionen: AUSWAHL, reaktionen_an: true }),
    );
    vi.spyOn(api, "reagiere").mockRejectedValue(
      new client.ApiError("Reaktionen sind in dieser Runde ausgeschaltet.", 409),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    await userEvent.click(await screen.findByRole("button", { name: "Staunen" }));
    expect(
      await screen.findByText("Reaktionen sind in dieser Runde ausgeschaltet."),
    ).toBeInTheDocument();
  });
});

// ================================================================ Tafel

describe("Abschluss - Tafel", () => {
  it("lässt Reaktionen aus dem Stream kurz aufsteigen - ohne nachzuladen", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(rundenstand({ phase: "aufgeloest", reaktionen_an: true }));
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    await screen.findByRole("heading", { name: "Kneipenquiz" });
    const quelle = FalscheQuelle.alle[0]!;
    expect(quelle.url).toContain("reaktionen=1");
    const vorher = laden.mock.calls.length;

    act(() => quelle.schicke("reaktion", KLATSCHEN));
    const flaeche = await screen.findByTestId("reaktionen");
    expect(flaeche).toHaveTextContent(KLATSCHEN);
    expect(flaeche).toHaveAttribute("aria-hidden", "true");
    expect(laden.mock.calls.length).toBe(vorher);
  });

  it("zeigt keine Reaktionen, wenn die Leitung sie abgeschaltet hat", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ phase: "aufgeloest", reaktionen_an: false }),
    );
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    await screen.findByRole("heading", { name: "Kneipenquiz" });
    act(() => FalscheQuelle.alle[0]!.schicke("reaktion", KLATSCHEN));
    expect(screen.queryByTestId("reaktionen")).toBeNull();
  });

  it("schaltet den Ton um und merkt es sich", async () => {
    vi.stubGlobal(
      "AudioContext",
      class {
        state = "running";
        resume() {
          return Promise.resolve();
        }
      },
    );
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand());
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    const knopf = await screen.findByRole("button", { name: "Ton einschalten" });
    expect(knopf).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(knopf);
    expect(screen.getByRole("button", { name: "Ton ausschalten" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(window.localStorage.getItem(TON_SCHLUESSEL)).toBe("an");
  });

  it("bietet keinen Ton an, wo der Browser keinen kann", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand());
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    await screen.findByRole("heading", { name: "Kneipenquiz" });
    expect(screen.queryByRole("button", { name: /Ton/ })).toBeNull();
  });
});

describe("Abschluss - Klänge", () => {
  function klingt(an = true) {
    const gespielt: Klang[] = [];
    const hook = renderHook(
      ({ stand }: { stand: api.Rundenstand }) =>
        useTafelKlang(stand, 0, an, (k) => gespielt.push(k)),
      { initialProps: { stand: rundenstand({ phase: "keine" }) } },
    );
    return { gespielt, ...hook };
  }

  it("klingt nicht beim Öffnen, nur bei Änderungen", () => {
    const { gespielt, rerender } = klingt();
    expect(gespielt).toEqual([]);
    rerender({ stand: rundenstand({ phase: "offen" }) });
    rerender({ stand: rundenstand({ phase: "gesperrt" }) });
    rerender({ stand: rundenstand({ phase: "aufgeloest" }) });
    rerender({ stand: rundenstand({ status: "beendet", phase: "keine" }) });
    expect(gespielt).toEqual(["frage", "aufloesung", "ende"]);
  });

  it("die nächste Frage klingt wieder", () => {
    const { gespielt, rerender } = klingt();
    rerender({ stand: rundenstand({ phase: "offen" }) });
    rerender({
      stand: rundenstand({
        phase: "offen",
        frage: oeffentlicheFrage({ nummer: 2 }),
      }),
    });
    expect(gespielt).toEqual(["frage", "frage"]);
  });

  it("schweigt, wenn der Ton aus ist", () => {
    const { gespielt, rerender } = klingt(false);
    rerender({ stand: rundenstand({ phase: "offen" }) });
    expect(gespielt).toEqual([]);
  });

  it("tickt in den letzten fünf Sekunden", () => {
    vi.useFakeTimers();
    const jetzt = Date.now();
    const { gespielt, rerender } = klingt();
    rerender({
      stand: rundenstand({
        phase: "offen",
        frist: new Date(jetzt + 8_000).toISOString(),
      }),
    });
    gespielt.length = 0;
    act(() => {
      vi.advanceTimersByTime(8_000);
    });
    expect(gespielt.filter((k) => k === "tick")).toHaveLength(5);
  });
});

// ================================================================ Leitung

describe("Abschluss - Leitung", () => {
  it("schaltet Reaktionen ab und wieder an", async () => {
    const laden = vi
      .spyOn(api, "ladeSteuerung")
      .mockResolvedValue(steuerung({ reaktionen_an: true }));
    const schalten = vi.spyOn(api, "schalteReaktionen");
    bewirkt(laden, schalten, steuerung({ reaktionen_an: false }));
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    const knopf = await screen.findByRole("button", { name: "Reaktionen abschalten" });
    expect(knopf).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(knopf);
    expect(schalten).toHaveBeenCalledWith("r1", false);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Reaktionen zulassen" })).toHaveAttribute(
        "aria-pressed",
        "false",
      ),
    );
  });

  it("schickt Reaktion und Schalter an die richtigen Pfade", async () => {
    const aufrufe: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init: RequestInit) => {
        aufrufe.push(`${init.method ?? "GET"} ${url} ${init.body as string}`);
        return Promise.resolve(
          new Response(init.method === "POST" ? null : "{}", {
            status: init.method === "POST" ? 204 : 200,
          }),
        );
      }),
    );
    await api.reagiere("ABC234", KLATSCHEN);
    await api.schalteReaktionen("r1", false);
    expect(aufrufe).toEqual([
      `POST /quiz/runden/ABC234/reaktion {"zeichen":"${KLATSCHEN}"}`,
      'PUT /quiz/leitung/r1/reaktionen {"an":false}',
    ]);
    expect(api.rundenEreignisAdresse("ABC234", { reaktionen: true })).toMatch(
      /\/quiz\/runden\/ABC234\/ereignisse\?reaktionen=1$/,
    );
  });
});

describe("Abschluss - Urkunde", () => {
  it("bietet am Ende die eigene Urkunde als PDF an", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        status: "beendet",
        frage: null,
        ich: { ...rundenstand().ich!, zusammenfassung: bilanz() },
      }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    const link = await screen.findByRole("link", { name: /Urkunde als PDF/ });
    expect(link).toHaveAttribute(
      "href",
      expect.stringMatching(/\/quiz\/runden\/ABC234\/urkunde\.pdf$/),
    );
    expect(link).toHaveAttribute("download");
  });

  it("gibt der Leitung alle Urkunden - erst, wenn die Runde vorbei ist", async () => {
    vi.spyOn(api, "ladeAuswertung").mockResolvedValue([]);
    const laden = vi
      .spyOn(api, "ladeSteuerung")
      .mockResolvedValue(
        steuerung({ runde: { ...steuerung().runde, status: "laeuft" } }),
      );
    const { unmount } = zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(await screen.findByRole("button", { name: "Auswertung" }));
    expect(await screen.findByText(/Urkunden gibt es am Ende/)).toBeInTheDocument();
    unmount();

    laden.mockResolvedValue(
      steuerung({ runde: { ...steuerung().runde, status: "beendet" } }),
    );
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(await screen.findByRole("button", { name: "Auswertung" }));
    expect(await screen.findByRole("link", { name: /Alle Urkunden/ })).toHaveAttribute(
      "href",
      expect.stringMatching(/\/quiz\/leitung\/r1\/urkunden\.pdf$/),
    );
  });
});
