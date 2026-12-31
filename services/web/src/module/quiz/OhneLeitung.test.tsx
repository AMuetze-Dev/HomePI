import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { ApiError } from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import { oeffentlicheFrage, runde, rundenstand, steuerung } from "./testdaten";

type Unterseite = "spielen" | "leiten";

function zeige(unterseite: Unterseite, suche: string) {
  return render(
    <MemoryRouter initialEntries={[`/modul/quiz/${unterseite}${suche}`]}>
      {mitAnmeldung(<QuizSeite unterseite={unterseite} />, null)}
    </MemoryRouter>,
  );
}

const handy = () => zeige("spielen", "?code=ABC234");

function stand(mehr: Partial<api.Rundenstand> = {}): api.Rundenstand {
  return rundenstand({ ohne_leitung: true, leitung: null, wartet_auf: [], ...mehr });
}

const AUSWAHL = oeffentlicheFrage({
  nummer: 7,
  laufend: 2,
  anzahl: 4,
  typ: "auswahl",
  optionen: ["Rot", "Blau"],
});
const GELOEST = {
  phase: "aufgeloest" as const,
  frage: oeffentlicheFrage({
    nummer: 7,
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
  }),
};
const abgegeben = {
  ...rundenstand().ich!,
  antwort: { wert: { auswahl: [0] }, eingeloggt: true, punkte: null, richtig: null },
};

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue("https://quiz.example");
  vi.spyOn(api, "ladeMeineRunden").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Ohne Moderator mitspielen", () => {
  it("zählt nur die gespielten Fragen", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand({ frage: AUSWAHL }));
    handy();
    expect(await screen.findByText("Frage 2 von 4")).toBeInTheDocument();
  });

  it("gibt eine Auswahl erst mit dem Knopf ab - ein Tipp daneben beendet nichts", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand({ frage: AUSWAHL }));
    const antworte = vi
      .spyOn(api, "antworte")
      .mockResolvedValue(stand({ frage: AUSWAHL, ich: abgegeben }));
    const fertig = expect.objectContaining({ eingeloggt: true }) as unknown;
    handy();
    await userEvent.click(await screen.findByRole("radio", { name: "Rot" }));
    expect(antworte).not.toHaveBeenCalledWith("ABC234", fertig);
    expect(await screen.findByText(/Noch nicht abgegeben/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    await waitFor(() => expect(antworte).toHaveBeenCalledWith("ABC234", fertig));
  });

  it("sagt nach der Abgabe, auf wen noch gewartet wird", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ frage: AUSWAHL, ich: abgegeben, wartet_auf: ["Ben", "Cleo"] }),
    );
    handy();
    expect(await screen.findByText("Es fehlen noch: Ben, Cleo")).toBeInTheDocument();
    // Auflösen und weiterblättern darf nur, wer die Runde gestartet hat.
    expect(
      screen.queryByRole("button", { name: "Jetzt auflösen" }),
    ).not.toBeInTheDocument();
  });

  it("lässt Mitspieler nach der Lösung warten", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(stand(GELOEST));
    handy();
    expect(await screen.findByText("Gleich geht es weiter.")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Nächste Frage" }),
    ).not.toBeInTheDocument();
  });
});

describe("Wer die Runde gestartet hat und mitspielt", () => {
  it("startet das Quiz aus der Spieleransicht", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(
        stand({ status: "lobby", phase: "keine", frage: null, leitung: "r1" }),
      );
    const weiter = vi.spyOn(api, "geheWeiter").mockImplementation(() => {
      laden.mockResolvedValue(stand({ frage: AUSWAHL, leitung: "r1" }));
      return Promise.resolve(steuerung());
    });
    handy();
    await userEvent.click(await screen.findByRole("button", { name: "Quiz starten" }));
    expect(weiter).toHaveBeenCalledWith("r1", null);
    expect(await screen.findByText("Frage 2 von 4")).toBeInTheDocument();
  });

  it("geht nach der Lösung weiter und nennt dabei die Frage", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ ...GELOEST, leitung: "r1" }),
    );
    const weiter = vi.spyOn(api, "geheWeiter").mockResolvedValue(steuerung());
    handy();
    await userEvent.click(await screen.findByRole("button", { name: "Nächste Frage" }));
    expect(weiter).toHaveBeenCalledWith("r1", 7);
  });

  it("zeigt nach der letzten Frage den Endstand", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ ...GELOEST, leitung: "r1", letzte_frage: true }),
    );
    handy();
    expect(
      await screen.findByRole("button", { name: "Endstand zeigen" }),
    ).toBeInTheDocument();
  });

  it("fragt nach, bevor es ohne jemanden auflöst", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ frage: AUSWAHL, ich: abgegeben, leitung: "r1", wartet_auf: ["Ben"] }),
    );
    const steuere = vi.spyOn(api, "steuere").mockResolvedValue(steuerung());
    handy();
    await userEvent.click(await screen.findByRole("button", { name: "Jetzt auflösen" }));
    expect(steuere).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Ja, ohne Ben auflösen" }));
    expect(steuere).toHaveBeenCalledWith("r1", { art: "aufloesen" });
  });

  it("lässt eine fast richtige Antwort gelten", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({
        ...GELOEST,
        leitung: "r1",
        strittig: [{ id: "a9", name: "Oma", anzeige: "Pariss" }],
      }),
    );
    const werten = vi.spyOn(api, "bewerteAntwort").mockResolvedValue(steuerung());
    handy();
    const liste = await screen.findByRole("list", { name: "Nicht gewertet" });
    expect(within(liste).getByText("Pariss")).toBeInTheDocument();
    await userEvent.click(
      within(liste).getByRole("button", { name: "Gelten lassen - Antwort von Oma" }),
    );
    expect(werten).toHaveBeenCalledWith("r1", "a9", { richtig: true });
  });

  it("zeigt den Fehler, wenn es nicht weitergeht", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      stand({ status: "lobby", phase: "keine", frage: null, leitung: "r1" }),
    );
    vi.spyOn(api, "geheWeiter").mockRejectedValue(
      new ApiError("Noch spielt niemand mit.", 409),
    );
    handy();
    await userEvent.click(await screen.findByRole("button", { name: "Quiz starten" }));
    expect(await screen.findByText("Noch spielt niemand mit.")).toBeInTheDocument();
  });
});

describe("Ohne Moderator starten", () => {
  const GESTARTET: api.RundeGestartet = {
    runde: runde(),
    moderatorcode: "ABCD-EFGH-JKLM-NPQR",
    hinweise: [],
  };
  const ohne = (mehr: Partial<api.Steuerung> = {}) =>
    steuerung({
      runde: runde({ status: "lobby" }),
      phase: "keine",
      frage: null,
      fragen: [],
      antworten: [],
      ohne_leitung: true,
      ohne_leitung_fragen: 28,
      ...mehr,
    });

  it("ist beim Start ankreuzbar - auch fürs eigene Quiz", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([]);
    vi.spyOn(api, "starteEigenes").mockResolvedValue(GESTARTET);
    const schalte = vi.spyOn(api, "schalteOhneLeitung").mockResolvedValue(ohne());
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(ohne());
    zeige("leiten", "");
    await userEvent.click(
      await screen.findByRole("checkbox", { name: /Ohne Moderator/ }),
    );
    await userEvent.upload(
      screen.getByLabelText("Eigenes Quiz hochladen und starten"),
      new File(["PK"], "quiz.zip", { type: "application/zip" }),
    );
    expect(schalte).toHaveBeenCalledWith("r1", true);
    expect(await screen.findByRole("link", { name: "Hier mitspielen" })).toHaveAttribute(
      "href",
      "/modul/quiz/spielen?code=ABC234",
    );
  });

  it("räumt auf, wenn das Quiz keinen Moderator entbehren kann", async () => {
    vi.spyOn(api, "ladeFreieKataloge").mockResolvedValue([
      { id: "k1", titel: "Buzzerquiz", beschreibung: "", anzahl_fragen: 2 },
    ]);
    vi.spyOn(api, "starteRunde").mockResolvedValue(GESTARTET);
    vi.spyOn(api, "schalteOhneLeitung").mockRejectedValue(
      new ApiError("Dieses Quiz hat keine Frage.", 409),
    );
    const loeschen = vi.spyOn(api, "loescheRunde").mockResolvedValue();
    zeige("leiten", "");
    await userEvent.click(
      await screen.findByRole("checkbox", { name: /Ohne Moderator/ }),
    );
    await userEvent.click(await screen.findByRole("button", { name: "Runde starten" }));
    expect(await screen.findByText("Dieses Quiz hat keine Frage.")).toBeInTheDocument();
    expect(loeschen).toHaveBeenCalledWith("r1");
  });

  it("zeigt der Leitung keine Fragen", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(ohne());
    zeige("leiten", "?runde=r1");
    expect(await screen.findByText(/28 Fragen/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Fragen" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Joker der Runde" }),
    ).not.toBeInTheDocument();
  });

  it("lässt sich vor der ersten Frage umschalten, danach nicht", async () => {
    const laden = vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        runde: runde({ status: "lobby" }),
        phase: "keine",
        frage: null,
        ohne_leitung: false,
        ohne_leitung_fragen: 1,
      }),
    );
    const schalte = vi.spyOn(api, "schalteOhneLeitung").mockResolvedValue(ohne());
    const { unmount } = zeige("leiten", "?runde=r1");
    await userEvent.click(
      await screen.findByRole("button", { name: "Ohne Moderator spielen" }),
    );
    expect(schalte).toHaveBeenCalledWith("r1", true);
    await userEvent.click(
      await screen.findByRole("button", { name: "Doch mit Moderator" }),
    );
    expect(schalte).toHaveBeenLastCalledWith("r1", false);
    unmount();

    laden.mockResolvedValue(ohne({ runde: runde({ status: "laeuft" }), phase: "offen" }));
    zeige("leiten", "?runde=r1");
    await screen.findByRole("link", { name: "Hier mitspielen" });
    expect(
      screen.queryByRole("button", { name: "Doch mit Moderator" }),
    ).not.toBeInTheDocument();
  });
});
