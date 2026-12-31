import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import * as client from "../../api/client";
import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import type { Frage, OeffentlicheFrage } from "./api";
import {
  bewirkt,
  frage,
  katalog,
  oeffentlicheFrage,
  runde,
  steuerung,
} from "./testdaten";

const LEITUNG: Benutzer = { ...TESTBENUTZER, rechte: { quiz: "verwalter" } };
const TEAMS: api.TeamPlatz[] = [
  { id: "t1", name: "Rot", punkte: 5, rang: 1, mitglieder: 2 },
  { id: "t2", name: "Blau", punkte: 1, rang: 2, mitglieder: 1 },
];
const GESTARTET: api.RundeGestartet = {
  runde: runde(),
  moderatorcode: "ABCD-EFGH-JKLM-NPQR",
  hinweise: [],
};

/** Zeigt, wo der Router gerade steht - die Leitung lebt in der Adresse. */
function Adresse() {
  const ort = useLocation();
  return <output aria-label="Adresse">{ort.pathname + ort.search}</output>;
}

function zeige(adresse: string, benutzer: Benutzer | null = null) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(
        <>
          <QuizSeite unterseite="leiten" />
          <Adresse />
        </>,
        benutzer,
      )}
    </MemoryRouter>,
  );
}

function dashboard(benutzer: Benutzer | null = null) {
  return zeige("/modul/quiz/leiten?runde=r1", benutzer);
}

async function dialog(knopf: string, titel: string): Promise<HTMLElement> {
  await userEvent.click(await screen.findByRole("button", { name: knopf }));
  return screen.findByRole("dialog", { name: titel });
}

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue("https://quiz.example");
  vi.spyOn(api, "ladeMeineRunden").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ======================================================= Start

describe("Leiten - Start", () => {
  it("bleibt typografisch - keine Symbole vor Überschriften und Knöpfen", async () => {
    // Das Designsystem ist rein typografisch (docs/08-design.md). Hier standen
    // vier Symbole, die nirgends sonst in der Oberfläche vorkommen.
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([
      { id: "k1", titel: "Kneipenquiz", beschreibung: "", anzahl_fragen: 2 },
    ]);
    const { container } = zeige("/modul/quiz/leiten");

    await screen.findByText("Kneipenquiz");
    const tafel = screen
      .getByRole("heading", { level: 1, name: "Leiten" })
      .closest("section")!;
    expect(container.contains(tafel)).toBe(true);
    // Der Haken im Kästchen gehört zum Bedienelement und zählt nicht.
    expect(
      tafel.querySelectorAll(":is(h1, h2, h3, button, a) svg, [role=button] svg"),
    ).toHaveLength(0);
  });

  it("zeigt ohne Konto nur die freigegebenen Kataloge und startet eine Runde", async () => {
    const frei = vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([
      { id: "k1", titel: "Kneipenquiz", beschreibung: "Für alle", anzahl_fragen: 2 },
      { id: "k2", titel: "Filmquiz", beschreibung: "", anzahl_fragen: 5 },
    ]);
    const alle = vi.spyOn(api, "ladeKataloge");
    const starten = vi.spyOn(api, "starteRunde").mockResolvedValue(GESTARTET);
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten");

    expect(await screen.findByText("Kneipenquiz")).toBeInTheDocument();
    expect(frei).toHaveBeenCalled();
    expect(alle).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("radio", { name: /Filmquiz/ }));
    await userEvent.click(screen.getByRole("button", { name: "Runde starten" }));
    expect(starten).toHaveBeenCalledWith("k2");

    const code = await screen.findByRole("dialog", { name: "Dein Moderatorcode" });
    expect(within(code).getByText("ABCD-EFGH-JKLM-NPQR")).toBeInTheDocument();
    expect(
      await within(code).findByRole("img", {
        name: "QR-Code für https://quiz.example/modul/quiz/leiten?zugang=ABCD-EFGH-JKLM-NPQR",
      }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Adresse")).toHaveTextContent("?runde=r1");

    await userEvent.click(
      within(code).getByRole("button", { name: "Verstanden - zur Runde" }),
    );
    expect(
      screen.queryByRole("dialog", { name: "Dein Moderatorcode" }),
    ).not.toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "Kneipenquiz" }),
    ).toBeInTheDocument();
  });

  it("nennt nach dem Start, was beim eigenen Quiz nicht übernommen wurde", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    const eigenes = vi.spyOn(api, "starteEigenes").mockResolvedValue({
      ...GESTARTET,
      hinweise: ["Frage 1: Bild nicht geholt"],
    });
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten");

    expect(await screen.findByText("Noch kein Quiz freigegeben")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Runde starten" }),
    ).not.toBeInTheDocument();

    const datei = new File(["PK"], "quiz.zip", { type: "application/zip" });
    await userEvent.upload(
      screen.getByLabelText("Eigenes Quiz hochladen und starten"),
      datei,
    );
    expect(eigenes).toHaveBeenCalledWith(datei);
    const code = await screen.findByRole("dialog", { name: "Dein Moderatorcode" });
    expect(within(code).getByText("Frage 1: Bild nicht geholt")).toBeInTheDocument();
  });

  it("meldet einen abgelehnten Start wörtlich", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    vi.spyOn(api, "starteEigenes").mockRejectedValue(
      new ApiError("Gerade laufen zu viele Runden ohne Konto.", 429),
    );
    zeige("/modul/quiz/leiten");
    await userEvent.upload(
      await screen.findByLabelText("Eigenes Quiz hochladen und starten"),
      new File(["x"], "quiz.zip", { type: "application/zip" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Gerade laufen zu viele Runden ohne Konto.",
    );
  });

  it("zeigt mit Recht alle Kataloge mit Fragen und die laufenden Runden", async () => {
    vi.spyOn(api, "ladeKataloge").mockResolvedValue([
      katalog(),
      katalog({ id: "leer", titel: "Leerer Katalog", anzahl_fragen: 0 }),
    ]);
    vi.spyOn(api, "ladeRunden").mockResolvedValue([
      runde(),
      runde({ id: "r2", code: "ZZZ999", status: "beendet" }),
    ]);
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten", LEITUNG);

    expect(await screen.findByRole("radio", { name: /Kneipenquiz/ })).toBeChecked();
    expect(screen.queryByText("Leerer Katalog")).not.toBeInTheDocument();
    expect(screen.queryByText("ZZZ999")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /ABC234/ }));
    expect(await screen.findByLabelText("Adresse")).toHaveTextContent("?runde=r1");
  });

  it("meldet, wenn die Kataloge nicht laden", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockRejectedValue(
      new ApiError("Gateway weg", 503),
    );
    zeige("/modul/quiz/leiten");
    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });

  it("übernimmt eine Runde mit dem Moderatorcode", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    const uebernehmen = vi
      .spyOn(api, "uebernimmLeitung")
      .mockRejectedValueOnce(
        new ApiError("Dieser Moderatorcode passt zu keiner Runde.", 404),
      )
      .mockResolvedValue(runde());
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten");

    const feld = await screen.findByLabelText(/Moderatorcode/);
    const knopf = screen.getByRole("button", { name: "Übernehmen" });
    expect(knopf).toBeDisabled();
    await userEvent.type(feld, "abcd-efgh-jklm-npqr");
    await userEvent.click(knopf);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Dieser Moderatorcode passt zu keiner Runde.",
    );
    expect(feld).toHaveValue("abcd-efgh-jklm-npqr");

    await userEvent.click(knopf);
    expect(uebernehmen).toHaveBeenLastCalledWith("abcd-efgh-jklm-npqr");
    await waitFor(() =>
      expect(screen.getByLabelText("Adresse")).toHaveTextContent("?runde=r1"),
    );
  });
});

describe("Leiten - Start, ergänzt", () => {
  it("macht ohne freigegebenen Katalog das eigene Quiz zur Hauptsache", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    zeige("/modul/quiz/leiten");
    const neu = await screen.findByRole("region", { name: /Neue Runde/ });
    const hochladen = await within(neu).findByLabelText(
      "Eigenes Quiz hochladen und starten",
    );
    // Als Hauptsache sagt der Knopf, was er tut - sonst nur „Eigenes Quiz".
    expect(hochladen.closest("label")).toHaveTextContent("Eigenes Quiz hochladen");
    expect(within(neu).getByText(/Battle\.Net/)).toBeInTheDocument();
  });

  it("listet die Runden, die dieses Gerät leitet - ohne Konto", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    vi.spyOn(api, "ladeMeineRunden").mockResolvedValue([
      runde(),
      runde({ id: "r9", code: "ZZZ999", status: "beendet", katalog_titel: "Altes Quiz" }),
    ]);
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten");

    const liste = await screen.findByRole("list", {
      name: "Deine Runden auf diesem Gerät",
    });
    expect(within(liste).getByText("ZZZ999").closest("li")).toHaveTextContent("beendet");
    await userEvent.click(within(liste).getByRole("button", { name: /ABC234/ }));
    expect(await screen.findByLabelText("Adresse")).toHaveTextContent("?runde=r1");
  });

  it("zeigt mit Konto jede Runde nur einmal", async () => {
    vi.spyOn(api, "ladeKataloge").mockResolvedValue([katalog()]);
    vi.spyOn(api, "ladeRunden").mockResolvedValue([runde()]);
    vi.spyOn(api, "ladeMeineRunden").mockResolvedValue([runde()]);
    zeige("/modul/quiz/leiten", LEITUNG);
    const liste = await screen.findByRole("list", {
      name: "Deine Runden auf diesem Gerät",
    });
    expect(within(liste).getAllByRole("button", { name: /ABC234/ })).toHaveLength(1);
  });

  it("übersteht eine Liste, die nicht lädt", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    vi.spyOn(api, "ladeMeineRunden").mockRejectedValue(new ApiError("weg", 503));
    zeige("/modul/quiz/leiten");
    expect(await screen.findByText("Noch kein Quiz freigegeben")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("kopiert den Moderatorcode samt Adresse", async () => {
    const kopieren = vi.fn(() => Promise.resolve());
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: kopieren },
    });
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([
      { id: "k1", titel: "Kneipenquiz", beschreibung: "", anzahl_fragen: 2 },
    ]);
    vi.spyOn(api, "starteRunde").mockResolvedValue(GESTARTET);
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten");

    await userEvent.click(await screen.findByRole("button", { name: "Runde starten" }));
    const code = await screen.findByRole("dialog", { name: "Dein Moderatorcode" });
    await userEvent.click(within(code).getByRole("button", { name: /Kopieren/ }));
    expect(kopieren).toHaveBeenCalledWith(
      "ABCD-EFGH-JKLM-NPQR\nhttps://quiz.example/modul/quiz/leiten?zugang=ABCD-EFGH-JKLM-NPQR",
    );
    expect(await within(code).findByText("Kopiert.")).toBeInTheDocument();
    delete (navigator as { clipboard?: unknown }).clipboard;
  });
});

// ======================================================= Zugang per QR

describe("Leiten - Zugang über den QR-Code", () => {
  it("übernimmt die Runde und ersetzt den Code in der Adresse", async () => {
    const uebernehmen = vi.spyOn(api, "uebernimmLeitung").mockResolvedValue(runde());
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    zeige("/modul/quiz/leiten?zugang=ABCD-EFGH-JKLM-NPQR");

    expect(
      screen.getByRole("status", { name: "Runde wird übernommen" }),
    ).toBeInTheDocument();
    expect(uebernehmen).toHaveBeenCalledWith("ABCD-EFGH-JKLM-NPQR");
    await waitFor(() =>
      expect(screen.getByLabelText("Adresse")).toHaveTextContent(
        "/modul/quiz/leiten?runde=r1",
      ),
    );
    expect(screen.getByLabelText("Adresse")).not.toHaveTextContent("zugang");
  });

  it("meldet einen ungültigen Code wörtlich", async () => {
    vi.spyOn(api, "uebernimmLeitung").mockRejectedValue(
      new ApiError("Dieser Moderatorcode passt zu keiner Runde.", 404),
    );
    zeige("/modul/quiz/leiten?zugang=FALSCH");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Dieser Moderatorcode passt zu keiner Runde.",
    );
  });
});

// ======================================================= Dashboard

describe("Dashboard", () => {
  it("zeigt beim Laden einen Platzhalter und dann die drei Spalten", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    dashboard();
    expect(
      screen.getByRole("status", { name: "Runde wird geladen" }),
    ).toBeInTheDocument();

    expect(await screen.findByRole("region", { name: "Fragen" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Aktuelle Frage" })).toHaveTextContent(
      "Hauptstadt von Frankreich?",
    );
    const spieler = screen.getByRole("region", { name: "Spieler" });
    expect(spieler).toHaveTextContent("1 verbunden");
    expect(screen.getByLabelText("Rundencode ABC234")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Anzeigetafel öffnen" })).toHaveAttribute(
      "href",
      "/modul/quiz/tafel?code=ABC234",
    );
  });

  it("meldet, wenn die Runde nicht lädt, und führt zurück", async () => {
    vi.spyOn(api, "ladeSteuerung").mockRejectedValue(
      new ApiError("Diese Runde leitest du nicht.", 401),
    );
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    dashboard();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Diese Runde leitest du nicht.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Zurück" }));
    expect(
      await screen.findByRole("heading", { name: /Neue Runde/ }),
    ).toBeInTheDocument();
  });

  it("beginnt aus der Lobby mit der ersten Frage", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ frage: null, phase: "keine", runde: runde({ status: "lobby" }) }),
    );
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();
    expect(await screen.findByText("Mitspielen mit dem Code")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Mit Frage 1 beginnen" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "frage", frage_id: "f1" });
  });

  it("zeigt ohne Timer, sperrt, öffnet wieder und löst auf", async () => {
    const laden = vi
      .spyOn(api, "ladeSteuerung")
      .mockResolvedValue(steuerung({ phase: "bereit" }));
    const steuern = vi.spyOn(api, "steuere");
    bewirkt(laden, steuern, steuerung({ phase: "offen" }));
    dashboard();

    const timer = await screen.findByRole("checkbox", { name: "Mit Timer" });
    expect(timer).toBeChecked();
    await userEvent.click(timer);
    expect(screen.getByLabelText("Sekunden")).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Frage zeigen" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "zeigen", timer: false });

    bewirkt(laden, steuern, steuerung({ phase: "gesperrt" }));
    await userEvent.click(await screen.findByRole("button", { name: "Eingabe sperren" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "sperren" });

    bewirkt(laden, steuern, steuerung({ phase: "offen" }));
    await userEvent.click(
      await screen.findByRole("button", { name: "Eingabe wieder öffnen" }),
    );
    expect(steuern).toHaveBeenCalledWith("r1", { art: "oeffnen" });

    bewirkt(laden, steuern, steuerung({ phase: "gesperrt" }));
    await userEvent.click(await screen.findByRole("button", { name: "Eingabe sperren" }));
    await userEvent.click(await screen.findByRole("button", { name: "Auflösen" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "aufloesen" });
  });

  it("eine gehaltene Leertaste löst nur einmal aus", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ phase: "bereit" }));
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();
    await screen.findByRole("button", { name: "Frage zeigen" });
    fireEvent.keyDown(document.body, { key: " " });
    fireEvent.keyDown(document.body, { key: " ", repeat: true });
    fireEvent.keyDown(document.body, { key: " ", repeat: true });
    expect(steuern).toHaveBeenCalledTimes(1);
  });

  it("ein Doppelklick zeigt die Frage und sperrt sie nicht gleich wieder", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ phase: "bereit" }));
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();
    await userEvent.dblClick(await screen.findByRole("button", { name: "Frage zeigen" }));
    expect(steuern).toHaveBeenCalledTimes(1);
  });

  it("führt nach der letzten Frage zur Siegerehrung", async () => {
    const s = steuerung({ phase: "aufgeloest" });
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue({ ...s, fragen: [s.frage!] });
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();
    await userEvent.click(
      await screen.findByRole("button", { name: "Zur Siegerehrung" }),
    );
    expect(steuern).not.toHaveBeenCalled();
    await userEvent.click(
      screen.getByRole("button", { name: /^Runde beenden und Sieger/ }),
    );
    expect(steuern).toHaveBeenCalledWith("r1", { art: "beenden" });
  });

  it("löst sofort auf - als Hauptaktion, sobald alle geantwortet haben", async () => {
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    const { unmount } = dashboard();

    expect(
      await screen.findByRole("button", { name: "Eingabe sperren" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Sofort auflösen" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "aufloesen" });
    unmount();

    const alle = steuerung();
    laden.mockResolvedValue({ ...alle, spieler: alle.spieler.slice(0, 1) });
    dashboard();
    const aufloesen = await screen.findByRole("button", { name: "Auflösen" });
    expect(
      screen.queryByRole("button", { name: "Eingabe sperren" }),
    ).not.toBeInTheDocument();
    await userEvent.click(aufloesen);
    expect(steuern).toHaveBeenCalledTimes(2);
  });

  it("vergibt nach dem Auflösen Punkte von Hand und geht zur nächsten Frage", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ phase: "aufgeloest", beantwortet: ["f1"] }),
    );
    const steuern = vi
      .spyOn(api, "steuere")
      .mockResolvedValue(steuerung({ phase: "bereit" }));
    const bewerten = vi
      .spyOn(api, "bewerteAntwort")
      .mockResolvedValue(steuerung({ phase: "aufgeloest", beantwortet: ["f1"] }));
    dashboard();

    expect(await screen.findByText("1 / 2 Antworten")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Punkte für Anna"), "2");
    await userEvent.click(
      screen.getByRole("button", { name: "Punkte für Anna speichern" }),
    );
    expect(bewerten).toHaveBeenCalledWith("r1", "a1", { punkte: 2 });

    await userEvent.click(screen.getByRole("button", { name: "Nächste Frage" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "frage", frage_id: "f2" });
  });

  it("zeigt erst die Frage und gibt den Buzzer dann von Hand frei", async () => {
    const buzzerfrage = steuerung().fragen[1]!;
    const zu = steuerung({ frage: buzzerfrage, antworten: [], buzzer_frei_seit: null });
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(zu);
    const steuern = vi.spyOn(api, "steuere");
    bewirkt(laden, steuern, { ...zu, buzzer_frei_seit: zu.jetzt });
    dashboard();

    expect(await screen.findByText(/Der Buzzer ist noch zu/)).toBeInTheDocument();
    // Die Uhr läuft erst mit dem Buzzer - also wird sie auch hier gestellt.
    expect(screen.getByRole("checkbox", { name: "Mit Timer" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sofort auflösen" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Buzzer freigeben" }));
    expect(steuern).toHaveBeenCalledWith(
      "r1",
      expect.objectContaining({ art: "buzzer/freigeben" }),
    );
    expect(await screen.findByText("Warte auf den ersten Druck …")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Buzzer freigeben" }),
    ).not.toBeInTheDocument();
  });

  it("zeigt bei Bild antippen, wo geklickt wurde, wo die Lösung ist und wie weit daneben", async () => {
    const klickfrage = frage({
      id: "f9",
      text: "Wo ist der Turm?",
      hat_bild: true,
      daten: { typ: "hotspot", ziele: [{ x: 30, y: 70, radius: 8 }] },
    });
    const klick = (id: string, spieler: string, x: number, y: number, px: number) => ({
      id,
      spieler_id: id,
      spieler,
      anzeige: `Abweichung ${px} px`,
      eingeloggt: true,
      punkte: null,
      richtig: null,
      wert: { x, y },
      abweichung: px,
    });
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: klickfrage,
        fragen: [klickfrage],
        antworten: [klick("a1", "Anna", 32, 71, 24), klick("a2", "Ben", 80, 10, 640)],
      }),
    );
    dashboard();

    const bild = await screen.findByRole("figure", { name: "Klicks im Bild" });
    expect(within(bild).getByRole("img", { name: "Bild zur Frage" })).toHaveAttribute(
      "src",
      expect.stringContaining("/leitung/r1/medien/bild"),
    );
    expect(within(bild).getByTestId("zielkreis")).toHaveStyle({
      left: "30%",
      top: "70%",
      width: "16%",
    });
    expect(within(bild).getByLabelText("Klick von Anna")).toHaveStyle({
      left: "32%",
      top: "71%",
    });
    expect(within(bild).getByLabelText("Klick von Ben")).toHaveTextContent("2");
    const ben = screen.getByRole("listitem", { name: "Antwort von Ben" });
    expect(ben).toHaveTextContent("2");
    expect(ben).toHaveTextContent("Abweichung 640 px");
    expect(ben).not.toHaveTextContent("%");
  });

  it("urteilt über den Buzzer und sperrt ihn für einen neuen Anlauf", async () => {
    const buzzerfrage = steuerung().fragen[1]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: buzzerfrage,
        antworten: [],
        buzzer: [
          { spieler_id: "s2", spieler: "Ben", position: 1, urteil: "falsch" },
          { spieler_id: "s1", spieler: "Anna", position: 2, urteil: "wartet" },
        ],
      }),
    );
    const steuern = vi
      .spyOn(api, "steuere")
      .mockImplementation(() => api.ladeSteuerung("r1"));
    dashboard();

    expect(await screen.findByText(/ist dran/)).toHaveTextContent("Anna ist dran");
    // Damit niemand den Punkt zusätzlich von Hand gibt.
    expect(
      screen.getByText("Bei „Falsch“ bekommen alle anderen automatisch 1 Punkt."),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Falsch - nächster" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "buzzer", richtig: false });
    await userEvent.click(screen.getByRole("button", { name: "Richtig" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "buzzer", richtig: true });
    await userEvent.click(
      screen.getByRole("button", { name: "Buzzer sperren und neu ansetzen" }),
    );
    expect(steuern).toHaveBeenCalledWith("r1", { art: "buzzer/zuruecksetzen" });
  });

  it("urteilt erst, wenn feststeht, wer zuerst war", async () => {
    // Ein späterer Druck mit schnellerer Reaktion kann noch vorbeiziehen -
    // ein Urteil jetzt träfe womöglich den Falschen.
    const buzzerfrage = steuerung().fragen[1]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: buzzerfrage,
        antworten: [],
        buzzer_wertet: true,
        buzzer: [{ spieler_id: "s1", spieler: "Anna", position: 1, urteil: "wartet" }],
      }),
    );
    dashboard();
    expect(await screen.findByText("Gedrückt - wird ausgewertet …")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Richtig" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Falsch - nächster" })).toBeDisabled();
  });

  it("zeigt je Druck die Reaktion und wie viel Netz ausgeglichen wurde", async () => {
    const buzzerfrage = steuerung().fragen[1]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: buzzerfrage,
        antworten: [],
        buzzer: [
          {
            spieler_id: "s2",
            spieler: "Ben",
            position: 1,
            urteil: "wartet",
            reaktion_ms: 500,
            ausgleich_ms: 820,
          },
          {
            spieler_id: "s1",
            spieler: "Anna",
            position: 2,
            urteil: "wartet",
            reaktion_ms: 800,
            ausgleich_ms: 40,
          },
          // Vor der Messung gedrückt: keine Zeit, kein Fehler.
          { spieler_id: "s3", spieler: "Cleo", position: 3, urteil: "wartet" },
        ],
      }),
    );
    dashboard();
    const liste = await screen.findByRole("list", { name: "Buzzer-Reihenfolge" });
    const [ben, anna, cleo] = within(liste).getAllByRole("listitem");
    expect(ben).toHaveTextContent("0,50 s");
    expect(ben).toHaveTextContent("Netz +0,82 s");
    expect(anna).toHaveTextContent("0,80 s");
    // Ein paar Millisekunden Ausgleich sind kein Hinweis wert.
    expect(anna).not.toHaveTextContent("Netz");
    expect(cleo).not.toHaveTextContent(" s");
  });

  it("wartet beim Buzzer auf den ersten Druck", async () => {
    const buzzerfrage = steuerung().fragen[1]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ frage: buzzerfrage, antworten: [] }),
    );
    dashboard();
    expect(await screen.findByText("Warte auf den ersten Druck …")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Richtig" })).toBeDisabled();
  });

  it("wählt eine andere Frage aus der Leiste", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ beantwortet: ["f1"] }));
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();
    expect(await screen.findByRole("button", { name: /Frage 1 wählen/ })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: /Frage 2 wählen/ }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "frage", frage_id: "f2" });
  });

  it("bietet die Zeit der Runde an und lässt sie anpassen", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ phase: "bereit", frage: frage({ zeitlimit: null }) }),
    );
    const steuern = vi
      .spyOn(api, "steuere")
      .mockResolvedValue(steuerung({ phase: "offen" }));
    dashboard();

    const sekunden = await screen.findByLabelText("Sekunden");
    expect(sekunden).toHaveValue(30);
    await userEvent.clear(sekunden);
    await userEvent.type(sekunden, "45");
    await userEvent.click(screen.getByRole("button", { name: "Frage zeigen" }));
    expect(steuern).toHaveBeenCalledWith("r1", {
      art: "zeigen",
      timer: true,
      sekunden: 45,
    });
  });

  it("blendet ohne Bild nichts ein - und warnt nur bei Bildfragen", async () => {
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const { unmount } = dashboard();
    expect(
      await screen.findByRole("button", { name: "Diese Frage hat kein Bild" }),
    ).toBeDisabled();
    expect(screen.queryByText(/braucht ein Bild/)).not.toBeInTheDocument();
    unmount();

    const ohneBild = frage({ id: "f1", daten: { typ: "bild", loesungen: [] } });
    laden.mockResolvedValue(
      steuerung({ phase: "bereit", frage: ohneBild, fragen: [ohneBild] }),
    );
    dashboard();
    expect(await screen.findByText(/braucht ein Bild/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Frage zeigen" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Frage 1 wählen.*Bild fehlt/ }),
    ).toBeInTheDocument();
  });

  it("zeigt die Verteilung je Option", async () => {
    const auswahl = frage({
      id: "f1",
      daten: {
        typ: "auswahl",
        optionen: [
          { text: "Rot", richtig: true },
          { text: "Blau", richtig: false },
        ],
      },
    });
    const vorlage = steuerung().antworten[0]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: auswahl,
        fragen: [auswahl],
        antworten: [
          { ...vorlage, wert: { auswahl: [0] } },
          { ...vorlage, id: "a2", wert: { auswahl: [1] } },
          { ...vorlage, id: "a3", wert: { auswahl: [0] } },
        ],
      }),
    );
    dashboard();
    const verteilung = await screen.findByRole("list", { name: "Verteilung" });
    expect(within(verteilung).getByText("Rot").closest("li")).toHaveTextContent("2");
    expect(within(verteilung).getByText("Blau").closest("li")).toHaveTextContent("1");
  });

  describe("zum Vorlesen", () => {
    function mitFrage(daten: Frage["daten"], vorlesen: Partial<OeffentlicheFrage>) {
      const f = frage({ id: "f1", daten });
      return steuerung({
        phase: "bereit",
        frage: f,
        fragen: [f],
        antworten: [],
        vorlesen: oeffentlicheFrage({ typ: daten.typ, ...vorlesen }),
      });
    }

    it("nennt beim Sortieren die Begriffe in der Reihenfolge der Spieler", async () => {
      vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
        mitFrage(
          { typ: "sortieren", elemente: ["Rosine", "Walnuss", "Orange"] },
          {
            elemente: [
              { kennung: "c", text: "Orange" },
              { kennung: "a", text: "Rosine" },
              { kennung: "b", text: "Walnuss" },
            ],
          },
        ),
      );
      dashboard();
      const liste = await screen.findByRole("list", { name: "Zum Vorlesen" });
      expect(
        within(liste)
          .getAllByRole("listitem")
          .map((li) => li.textContent),
      ).toEqual(["Orange", "Rosine", "Walnuss"]);
      expect(screen.getByText("Rosine → Walnuss → Orange")).toBeInTheDocument();
    });

    it("nennt beim Zuordnen beide Seiten, rechts gemischt", async () => {
      vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
        mitFrage(
          {
            typ: "zuordnen",
            paare: [
              { links: "Stroh", rechts: "Stern" },
              { links: "Schnee", rechts: "Ball" },
            ],
          },
          {
            links: ["Stroh", "Schnee"],
            rechts: [
              { kennung: "y", text: "Ball" },
              { kennung: "x", text: "Stern" },
            ],
          },
        ),
      );
      dashboard();
      const links = await screen.findByRole("list", { name: "Zum Vorlesen, links" });
      expect(links).toHaveTextContent(/Stroh.*Schnee/);
      expect(
        screen.getByRole("list", { name: "Zum Vorlesen, rechts" }),
      ).toHaveTextContent(/Ball.*Stern/);
    });

    it("nennt beim Schätzen den Bereich", async () => {
      vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
        mitFrage(
          {
            typ: "schaetzung",
            minimum: 0,
            maximum: 100,
            schritt: 1,
            loesung: 31,
            einheit: "Prozent",
          },
          { minimum: 0, maximum: 100, schritt: 1, einheit: "Prozent" },
        ),
      );
      dashboard();
      expect(await screen.findByText("Zwischen 0 und 100 Prozent")).toBeInTheDocument();
    });

    it("zeigt die Auswahl schon, bevor jemand geantwortet hat", async () => {
      vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
        mitFrage(
          {
            typ: "auswahl",
            optionen: [
              { text: "Rot", richtig: true },
              { text: "Blau", richtig: false },
            ],
          },
          { optionen: ["Rot", "Blau"] },
        ),
      );
      dashboard();
      const liste = await screen.findByRole("list", { name: "Zum Vorlesen" });
      expect(liste).toHaveTextContent(/A.*Rot.*B.*Blau/);
    });
  });

  it("stellt nach dem Auflösen die richtigen nach vorn, Punkte auf Wunsch", async () => {
    const vorlage = steuerung().antworten[0]!;
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        phase: "aufgeloest",
        antworten: [
          { ...vorlage, id: "a1", spieler: "Ben", richtig: false, punkte: 0 },
          { ...vorlage, id: "a2", spieler: "Anna", richtig: true, punkte: 2 },
        ],
      }),
    );
    const bewerten = vi.spyOn(api, "bewerteAntwort").mockResolvedValue(steuerung());
    dashboard();

    const karten = await screen.findAllByRole("listitem", { name: /Antwort von/ });
    expect(karten.map((k) => k.getAttribute("aria-label"))).toEqual([
      "Antwort von Anna",
      "Antwort von Ben",
    ]);
    expect(screen.queryByLabelText("Punkte für Anna")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Punkte für Anna ändern" }));
    const feld = screen.getByLabelText("Punkte für Anna");
    await userEvent.clear(feld);
    await userEvent.type(feld, "1");
    await userEvent.click(
      screen.getByRole("button", { name: "Punkte für Anna speichern" }),
    );
    expect(bewerten).toHaveBeenCalledWith("r1", "a2", { punkte: 1 });
    // Gespeichert: Das Feld weicht wieder dem Etikett.
    expect(screen.queryByLabelText("Punkte für Anna")).not.toBeInTheDocument();
  });

  it("wertet eine Antwort von Hand als richtig oder falsch", async () => {
    const vorlage = steuerung().antworten[0]!;
    const stand = (richtig: boolean | null) =>
      steuerung({
        phase: "aufgeloest",
        antworten: [
          { ...vorlage, richtig, punkte: richtig === null ? null : richtig ? 2 : 0 },
        ],
      });
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(stand(false));
    const bewerten = vi.spyOn(api, "bewerteAntwort");
    bewirkt(laden, bewerten, stand(true));
    dashboard();

    await userEvent.click(
      await screen.findByRole("button", { name: "Doch richtig - Antwort von Anna" }),
    );
    expect(bewerten).toHaveBeenCalledWith("r1", "a1", { richtig: true });

    // Aus Versehen gedrückt? Derselbe Platz nimmt es zurück.
    bewirkt(laden, bewerten, stand(null));
    await userEvent.click(
      await screen.findByRole("button", { name: "Doch falsch - Antwort von Anna" }),
    );
    expect(bewerten).toHaveBeenLastCalledWith("r1", "a1", { richtig: false });

    // Ohne hinterlegte Lösung stehen beide Urteile und das Punktefeld bereit.
    expect(
      await screen.findByRole("button", { name: "Richtig - Antwort von Anna" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Falsch - Antwort von Anna" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Punkte für Anna")).toBeInTheDocument();
  });

  it("wertet erst nach dem Auflösen von Hand", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    dashboard();
    await screen.findByRole("listitem", { name: "Antwort von Anna" });
    expect(
      screen.queryByRole("button", { name: /- Antwort von Anna$/ }),
    ).not.toBeInTheDocument();
  });

  it("stellt die Spieler vor die Bühne und die Fragen dahinter", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    dashboard();
    await screen.findByRole("region", { name: "Spieler" });
    const namen = screen
      .getAllByRole("region")
      .map((r) => r.getAttribute("aria-label"))
      .filter((n) => ["Spieler", "Aktuelle Frage", "Fragen"].includes(n ?? ""));
    expect(namen).toEqual(["Spieler", "Aktuelle Frage", "Fragen"]);
  });

  it("zeigt dezent, welche Frage schon in einer früheren Runde lief", async () => {
    const basis = steuerung();
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        fragen: [
          { ...basis.fragen[0]!, gespielt: "2026-11-27T20:00:00Z" },
          basis.fragen[1]!,
        ],
      }),
    );
    dashboard();
    const fragen = await screen.findByRole("region", { name: "Fragen" });
    expect(within(fragen).getByText(/gespielt am 27\.11\./)).toBeInTheDocument();
    expect(within(fragen).getAllByText(/gespielt am/)).toHaveLength(1);
  });

  it("nennt, seit wann ein Spieler weg ist", async () => {
    const basis = steuerung();
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        spieler: [
          basis.spieler[0]!,
          { ...basis.spieler[1]!, zuletzt_gesehen: "2026-11-28T19:55:00Z" },
        ],
      }),
    );
    dashboard();
    expect(
      await screen.findByRole("button", { name: /^Ben, offline vor 5 min/ }),
    ).toBeInTheDocument();
  });

  it("lässt sich mit der Tastatur führen", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ phase: "aufgeloest", beantwortet: ["f1"] }),
    );
    const steuern = vi
      .spyOn(api, "steuere")
      .mockResolvedValue(steuerung({ phase: "aufgeloest", beantwortet: ["f1"] }));
    dashboard();
    await screen.findByRole("region", { name: "Aktuelle Frage" });

    await userEvent.keyboard(" ");
    expect(steuern).toHaveBeenLastCalledWith("r1", { art: "frage", frage_id: "f2" });
    await userEvent.keyboard("{ArrowRight}");
    expect(steuern).toHaveBeenCalledTimes(2);
    await userEvent.keyboard("{ArrowLeft}");
    // Vor Frage 1 gibt es keine - nichts passiert.
    expect(steuern).toHaveBeenCalledTimes(2);

    await userEvent.keyboard("q");
    const qr = await screen.findByRole("dialog", { name: "Mitspielen" });
    // Im offenen Dialog gilt die Tastatur dem Dialog.
    await userEvent.keyboard(" ");
    expect(steuern).toHaveBeenCalledTimes(2);
    await userEvent.click(within(qr).getByRole("button", { name: "Schließen" }));

    await userEvent.keyboard("?");
    expect(await screen.findByRole("dialog", { name: "Tastenkürzel" })).toHaveTextContent(
      "Leertaste",
    );
  });

  it("schaltet das Bild und spielt den Ton der aktuellen Frage", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        frage: frage({ hat_bild: true, medien: ["ton"] }),
        bild_sichtbar: true,
      }),
    );
    const steuern = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    dashboard();

    expect(await screen.findByLabelText("Ton zur Frage")).toHaveAttribute(
      "src",
      "/quiz/leitung/r1/medien/ton?stand=f1",
    );
    await userEvent.click(screen.getByRole("button", { name: "Bild verbergen" }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "bild", sichtbar: false });
  });

  it("schließt und öffnet den Beitritt mit einem Knopf", async () => {
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const steuern = vi.spyOn(api, "steuere");
    bewirkt(laden, steuern, steuerung({ runde: runde({ beitritt_offen: false }) }));
    dashboard();

    await userEvent.click(
      await screen.findByRole("button", { name: "Beitritt schließen" }),
    );
    expect(steuern).toHaveBeenCalledWith("r1", { art: "beitritt", offen: false });
    expect(
      await screen.findByRole("button", { name: "Beitritt öffnen" }),
    ).toBeInTheDocument();
  });

  it("meldet eine abgelehnte Aktion wörtlich und behält die Steuerung", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    vi.spyOn(api, "steuere").mockRejectedValue(
      new ApiError("Die Frage ist nicht offen.", 409),
    );
    dashboard();
    await userEvent.click(await screen.findByRole("button", { name: "Eingabe sperren" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Die Frage ist nicht offen.",
    );
    expect(screen.getByRole("region", { name: "Aktuelle Frage" })).toBeInTheDocument();
  });
});

// ======================================================= Dialoge

describe("Dashboard - Dialoge", () => {
  it("zeigt den QR-Code nur auf Knopfdruck", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ runde: runde({ beitritt_offen: false }) }),
    );
    dashboard();
    await screen.findByRole("region", { name: "Spieler" });
    expect(screen.queryByRole("img", { name: /QR-Code/ })).not.toBeInTheDocument();

    const qr = await dialog("QR-Code zum Mitspielen", "Mitspielen");
    expect(
      await within(qr).findByRole("img", {
        name: "QR-Code für https://quiz.example/modul/quiz/spielen?code=ABC234",
      }),
    ).toBeInTheDocument();
    expect(within(qr).getByText(/Der Beitritt ist geschlossen/)).toBeInTheDocument();

    await userEvent.click(within(qr).getByRole("button", { name: "Schließen" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("schließt einen Dialog mit Escape und mit einem Klick daneben", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    dashboard();
    const qr = await dialog("QR-Code zum Mitspielen", "Mitspielen");
    act(() => {
      qr.dispatchEvent(new Event("cancel", { cancelable: true }));
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

    const wieder = await dialog("QR-Code zum Mitspielen", "Mitspielen");
    await userEvent.click(wieder);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("legt Teams an, ordnet Spieler zu und löst ein Team auf", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ teams: TEAMS }));
    const anlegen = vi
      .spyOn(api, "legeTeamAn")
      .mockResolvedValue(steuerung({ teams: TEAMS }));
    const zuordnen = vi
      .spyOn(api, "weiseTeamZu")
      .mockResolvedValue(steuerung({ teams: TEAMS }));
    const aufloesen = vi.spyOn(api, "loescheTeam").mockResolvedValue(steuerung());
    dashboard();

    expect(await screen.findByRole("list", { name: "Teams" })).toHaveTextContent("Rot");
    const teams = await dialog("Teams einteilen", "Teams");
    await userEvent.type(within(teams).getByLabelText("Neues Team"), "Grün");
    await userEvent.click(within(teams).getByRole("button", { name: "Team anlegen" }));
    expect(anlegen).toHaveBeenCalledWith("r1", "Grün");
    await waitFor(() =>
      expect(within(teams).getByLabelText("Neues Team")).toHaveValue(""),
    );

    await userEvent.selectOptions(within(teams).getByLabelText("Team von Ben"), "t1");
    expect(zuordnen).toHaveBeenCalledWith("r1", "s2", "t1");
    await userEvent.selectOptions(within(teams).getByLabelText("Team von Anna"), "");
    expect(zuordnen).toHaveBeenCalledWith("r1", "s1", null);

    await userEvent.click(
      within(teams).getByRole("button", { name: "Team Blau auflösen" }),
    );
    expect(aufloesen).toHaveBeenCalledWith("r1", "t2");
  });

  it("zeigt die Auswertung im Dialog und bietet die CSV an", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ beantwortet: ["f1"] }));
    const laden = vi.spyOn(api, "ladeAuswertung").mockResolvedValue([
      {
        frage_id: "f1",
        nummer: 1,
        text: "Hauptstadt?",
        typ: "freitext",
        loesung: "Paris",
        richtig: 1,
        gesamt: 2,
        antworten: [
          { spieler: "Anna", anzeige: "Paris", punkte: 2, richtig: true },
          { spieler: "Ben", anzeige: "Bonn", punkte: null, richtig: null },
        ],
      },
    ]);
    dashboard();

    const auswertung = await dialog("Auswertung", "Auswertung");
    expect(laden).toHaveBeenCalledWith("r1", expect.any(AbortSignal));
    expect(await within(auswertung).findByText("1 von 2 richtig")).toBeInTheDocument();
    expect(within(auswertung).getByText("Bonn")).toBeInTheDocument();
    expect(within(auswertung).getByText("? P.")).toBeInTheDocument();
    expect(
      within(auswertung).getByRole("link", { name: "Ergebnis als CSV herunterladen" }),
    ).toHaveAttribute("href", "/quiz/leitung/r1/ergebnis.csv");
  });

  it("meldet eine fehlgeschlagene und eine leere Auswertung", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const laden = vi
      .spyOn(api, "ladeAuswertung")
      .mockRejectedValue(new ApiError("Gateway weg", 503));
    dashboard();

    const auswertung = await dialog("Auswertung", "Auswertung");
    expect(await within(auswertung).findByRole("alert")).toHaveTextContent("Gateway weg");
    await userEvent.click(within(auswertung).getByRole("button", { name: "Schließen" }));

    laden.mockResolvedValue([]);
    const leer = await dialog("Auswertung", "Auswertung");
    expect(
      await within(leer).findByText("Noch keine Frage aufgelöst."),
    ).toBeInTheDocument();
  });

  it("stellt einen neuen Moderatorcode aus und zeigt ihn mit QR-Code", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const neu = vi.spyOn(api, "neuerModeratorcode").mockResolvedValue(GESTARTET);
    dashboard();

    const code = await dialog("Moderatorcode", "Moderatorcode");
    expect(within(code).queryByText("ABCD-EFGH-JKLM-NPQR")).not.toBeInTheDocument();
    await userEvent.click(
      within(code).getByRole("button", { name: "Neuen Moderatorcode ausstellen" }),
    );
    expect(neu).toHaveBeenCalledWith("r1");
    expect(await within(code).findByText("ABCD-EFGH-JKLM-NPQR")).toBeInTheDocument();
    expect(
      await within(code).findByRole("img", {
        name: "QR-Code für https://quiz.example/modul/quiz/leiten?zugang=ABCD-EFGH-JKLM-NPQR",
      }),
    ).toBeInTheDocument();

    // Wer den Dialog schließt, sieht den Code nicht noch einmal.
    await userEvent.click(within(code).getByRole("button", { name: "Schließen" }));
    const wieder = await dialog("Moderatorcode", "Moderatorcode");
    expect(within(wieder).queryByText("ABCD-EFGH-JKLM-NPQR")).not.toBeInTheDocument();
  });

  it("beendet die Runde und löscht sie", async () => {
    const beendet = steuerung({ runde: runde({ status: "beendet" }) });
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const steuern = vi.spyOn(api, "steuere").mockImplementation(() => {
      laden.mockResolvedValue(beendet);
      return Promise.resolve(beendet);
    });
    const loeschen = vi.spyOn(api, "loescheRunde").mockResolvedValue();
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    dashboard();

    const ende = await dialog("Runde beenden oder löschen", "Runde");
    await userEvent.click(within(ende).getByRole("button", { name: /Runde beenden/ }));
    expect(steuern).toHaveBeenCalledWith("r1", { art: "beenden" });
    expect(await screen.findByText("Beendet")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Beitritt schließen" }),
    ).not.toBeInTheDocument();

    const nochmal = await dialog("Runde beenden oder löschen", "Runde");
    expect(
      within(nochmal).queryByRole("button", { name: /Runde beenden/ }),
    ).not.toBeInTheDocument();
    await userEvent.click(
      within(nochmal).getByRole("button", { name: "Runde mit allen Punkten löschen" }),
    );
    // Erst die Rückfrage - ein Klick allein löscht nichts.
    expect(loeschen).not.toHaveBeenCalled();
    expect(within(nochmal).getByText(/nicht rückgängig/)).toBeInTheDocument();
    await userEvent.click(within(nochmal).getByRole("button", { name: "Abbrechen" }));
    expect(
      within(nochmal).queryByRole("button", { name: "Ja, endgültig löschen" }),
    ).not.toBeInTheDocument();

    await userEvent.click(
      within(nochmal).getByRole("button", { name: "Runde mit allen Punkten löschen" }),
    );
    await userEvent.click(
      within(nochmal).getByRole("button", { name: "Ja, endgültig löschen" }),
    );
    expect(loeschen).toHaveBeenCalledWith("r1");
    expect(
      await screen.findByRole("heading", { name: /Neue Runde/ }),
    ).toBeInTheDocument();
  });

  it("korrigiert Punkte, stellt einen Wiederkehrcode aus und entfernt einen Spieler", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const korrektur = vi.spyOn(api, "korrigiere").mockResolvedValue(steuerung());
    vi.spyOn(api, "stelleWiederkehrAus").mockResolvedValue({
      code: "WXYZ-2345",
      gueltig_bis: "x",
    });
    const entfernen = vi.spyOn(api, "entferneSpieler").mockResolvedValue();
    dashboard();

    const ben = await dialog(
      "Ben, offline gerade eben, Platz 2, 1 Punkte - Aktionen",
      "Ben",
    );
    expect(within(ben).getByText(/Platz 2/)).toBeInTheDocument();
    await userEvent.click(
      within(ben).getByRole("button", { name: "Ben einen Punkt geben" }),
    );
    expect(korrektur).toHaveBeenCalledWith("r1", "s2", 1);
    await userEvent.click(
      within(ben).getByRole("button", { name: "Ben einen Punkt abziehen" }),
    );
    expect(korrektur).toHaveBeenCalledWith("r1", "s2", -1);

    // Eine Zusatzaufgabe bringt auch mal mehr als einen Punkt.
    await userEvent.type(within(ben).getByLabelText("Punkte für Ben"), "5");
    await userEvent.click(
      within(ben).getByRole("button", { name: "Punkte für Ben gutschreiben" }),
    );
    expect(korrektur).toHaveBeenLastCalledWith("r1", "s2", 5);
    expect(within(ben).getByLabelText("Punkte für Ben")).toHaveValue(null);
    // Null ändert nichts - dann geht auch nichts hinaus.
    await userEvent.type(within(ben).getByLabelText("Punkte für Ben"), "0");
    expect(
      within(ben).getByRole("button", { name: "Punkte für Ben gutschreiben" }),
    ).toBeDisabled();

    await userEvent.click(
      within(ben).getByRole("button", { name: /Wiederkehrcode für ein neues Gerät/ }),
    );
    expect(await within(ben).findByText("WXYZ-2345")).toBeInTheDocument();

    await userEvent.click(
      within(ben).getByRole("button", { name: /Ben aus der Runde entfernen/ }),
    );
    expect(entfernen).toHaveBeenCalledWith("r1", "s2");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("bittet ohne Spieler um den QR-Code", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ spieler: [] }));
    dashboard();
    expect(await screen.findByText(/Noch niemand da/)).toBeInTheDocument();
  });
});
