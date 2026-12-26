import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import { oeffentlicheFrage, rundenstand } from "./testdaten";

function tafel() {
  return render(
    <MemoryRouter initialEntries={["/modul/quiz/tafel?code=ABC234"]}>
      {mitAnmeldung(<QuizSeite unterseite="tafel" />, null)}
    </MemoryRouter>,
  );
}

const AUFGELOEST = rundenstand({
  phase: "aufgeloest",
  frage: oeffentlicheFrage({
    typ: "auswahl",
    optionen: ["Rot", "Blau", "Grün"],
    verteilung: [2, 0, 1],
    loesung: {
      anzeige: "Rot",
      texte: [],
      zahl: null,
      toleranz: null,
      optionen: [0],
      ziele: [],
      reihenfolge: [],
      zuordnung: {},
    },
  }),
});

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue("https://quiz.example");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Anzeigetafel - nach dem Auflösen", () => {
  it("zeigt je Option, wie viele sie gewählt haben", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(AUFGELOEST);
    tafel();
    const optionen = await screen.findByRole("list", { name: "Antworten" });
    const rot = within(optionen).getByText("Rot").closest("li")!;
    expect(rot).toHaveTextContent("2");
    expect(rot).toHaveAttribute("data-richtig", "true");
    expect(within(optionen).getByText("Blau").closest("li")).toHaveTextContent("0");
    expect(within(optionen).getByLabelText("Rot: 2 Stimmen")).toBeInTheDocument();
  });

  it("zeigt vor dem Auflösen keine Zahlen", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "auswahl", optionen: ["Rot", "Blau"] }),
      }),
    );
    tafel();
    const optionen = await screen.findByRole("list", { name: "Antworten" });
    expect(within(optionen).queryByLabelText(/Stimmen/)).not.toBeInTheDocument();
  });
});

describe("Anzeigetafel - Vollbild", () => {
  it("schaltet mit Knopf und Taste F ins Vollbild", async () => {
    const vollbild = vi.fn(() => Promise.resolve());
    Object.defineProperty(HTMLElement.prototype, "requestFullscreen", {
      configurable: true,
      value: vollbild,
    });
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(AUFGELOEST);
    tafel();

    await userEvent.click(await screen.findByRole("button", { name: "Vollbild" }));
    expect(vollbild).toHaveBeenCalledTimes(1);
    await userEvent.keyboard("f");
    expect(vollbild).toHaveBeenCalledTimes(2);
    delete (HTMLElement.prototype as { requestFullscreen?: unknown }).requestFullscreen;
  });

  it("bietet kein Vollbild an, wo der Browser keines kann", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(AUFGELOEST);
    tafel();
    await screen.findByRole("list", { name: "Antworten" });
    expect(screen.queryByRole("button", { name: "Vollbild" })).not.toBeInTheDocument();
  });
});

describe("Anzeigetafel - Verbindung", () => {
  it("zeigt leise, wenn die Verbindung weg ist, und behält den letzten Stand", async () => {
    vi.spyOn(api, "ladeRundenstand")
      .mockResolvedValueOnce(AUFGELOEST)
      .mockRejectedValue(new TypeError("Failed to fetch"));
    tafel();
    expect(await screen.findByRole("list", { name: "Antworten" })).toBeInTheDocument();
    expect(
      await screen.findByText(/Verbindung unterbrochen/, undefined, { timeout: 3000 }),
    ).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Antworten" })).toBeInTheDocument();
  });

  it("kennt die Adressen der Streams", () => {
    expect(api.rundenEreignisAdresse("ABC234")).toBe("/quiz/runden/ABC234/ereignisse");
    expect(api.leitungsEreignisAdresse("r1")).toBe("/quiz/leitung/r1/ereignisse");
  });
});

describe("Anzeigetafel - schlechtes Netz", () => {
  it("zeigt das Bild erst klein und lädt die scharfe Fassung dahinter", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "bild", hat_bild: true }),
        bild_sichtbar: true,
      }),
    );
    tafel();
    const bild = await screen.findByRole("img", { name: "Bild zur Frage" });
    expect(bild.getAttribute("src")).toContain("groesse=klein");
  });

  it("sagt, wann der Buzzer frei ist - und vorher, dass er es noch nicht ist", async () => {
    const buzzerfrage = oeffentlicheFrage({ typ: "buzzer", optionen: [] });
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage, buzzer_frei_seit: null }));
    const { unmount } = tafel();
    expect(
      await screen.findByText("Gleich geht’s los - der Buzzer ist noch zu."),
    ).toBeInTheDocument();
    unmount();
    laden.mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    tafel();
    expect(await screen.findByText("Buzzer frei - wer weiß es?")).toBeInTheDocument();
  });

  it("sagt, dass gedrückt wurde, solange ausgewertet wird", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "buzzer", optionen: [] }),
        buzzer_wertet: true,
      }),
    );
    tafel();
    expect(await screen.findByText("Gedrückt! Wer war zuerst …")).toBeInTheDocument();
  });
});

describe("Anzeigetafel - QR-Code", () => {
  const QR = { name: "QR-Code für https://quiz.example/modul/quiz/spielen?code=ABC234" };
  const lobby = (mehr: Partial<api.Rundenstand> = {}) =>
    rundenstand({ status: "lobby", phase: "keine", frage: null, ...mehr });

  it("zeigt ihn in der Lobby und blendet ihn aus, wenn alle da sind", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(lobby());
    tafel();
    expect(await screen.findByRole("img", QR)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "QR-Code ausblenden" }));
    expect(screen.queryByRole("img", QR)).not.toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Mitspieler" })).toHaveTextContent("Ben");
    await userEvent.click(screen.getByRole("button", { name: "QR-Code einblenden" }));
    expect(await screen.findByRole("img", QR)).toBeInTheDocument();
  });

  it("nimmt mitten im Spiel den Platz der Frage ein - auch mit der Taste Q", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand());
    tafel();
    const frage = { name: "Hauptstadt von Frankreich?" };
    expect(await screen.findByRole("heading", frage)).toBeInTheDocument();
    await userEvent.keyboard("q");
    expect(await screen.findByRole("img", QR)).toBeInTheDocument();
    expect(screen.queryByRole("heading", frage)).not.toBeInTheDocument();
    await userEvent.keyboard("q");
    expect(screen.getByRole("heading", frage)).toBeInTheDocument();
  });

  it("folgt der Leitung und lässt sich hier trotzdem ausblenden", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand({ tafel: "qr" }));
    tafel();
    expect(await screen.findByRole("img", QR)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Live" }));
    expect(screen.queryByRole("img", QR)).not.toBeInTheDocument();
  });

  it("bleibt weg, wenn die Leitung ihn in der Lobby ausgeblendet hat", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(lobby({ tafel: "ohne_qr" }));
    tafel();
    expect(await screen.findByRole("list", { name: "Mitspieler" })).toBeInTheDocument();
    expect(screen.queryByRole("img", QR)).not.toBeInTheDocument();
  });

  it("bietet ihn nicht an, wenn der Beitritt zu ist", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(lobby({ beitritt_offen: false }));
    tafel();
    expect(await screen.findByText("Der Beitritt ist geschlossen.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /QR-Code/ })).not.toBeInTheDocument();
  });
});

describe("Ein Gerät direkt als Anzeigetafel", () => {
  function mitspielen(adresse: string) {
    render(
      <MemoryRouter initialEntries={[adresse]}>
        {mitAnmeldung(
          <Routes>
            <Route
              path="/modul/quiz/spielen"
              element={<QuizSeite unterseite="spielen" />}
            />
            <Route path="/modul/quiz/tafel" element={<QuizSeite unterseite="tafel" />} />
          </Routes>,
          null,
        )}
      </MemoryRouter>,
    );
  }

  it("öffnet mit dem Rundencode gleich die Tafel", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand());
    mitspielen("/modul/quiz/spielen");
    const knopf = screen.getByRole("button", { name: "Als Anzeigetafel öffnen" });
    expect(knopf).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Rundencode"), "abc234");
    await userEvent.click(knopf);
    expect(
      await screen.findByRole("tablist", { name: "Was die Tafel zeigt" }),
    ).toBeInTheDocument();
  });

  it("geht auch noch, wenn schon nach dem Namen gefragt wird", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand({ ich: null }));
    mitspielen("/modul/quiz/spielen?code=ABC234");
    await userEvent.click(
      await screen.findByRole("link", { name: "Als Anzeigetafel öffnen" }),
    );
    expect(
      await screen.findByRole("tablist", { name: "Was die Tafel zeigt" }),
    ).toBeInTheDocument();
  });
});
