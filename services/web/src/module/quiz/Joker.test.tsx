import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { katalogVergessen } from "./jokerkatalog";
import { QuizSeite } from "./QuizSeite";
import {
  JOKERKATALOG,
  jokerMeins,
  oeffentlicheFrage,
  rundenstand,
  steuerung,
} from "./testdaten";

function zeige(unterseite: string, adresse: string) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(<QuizSeite unterseite={unterseite} />, null)}
    </MemoryRouter>,
  );
}

const AUSWAHL = oeffentlicheFrage({
  typ: "auswahl",
  optionen: ["Rot", "Blau", "Grün", "Gelb"],
});

function mitJoker(meins: Partial<api.JokerMeins>, mehr: Partial<api.Rundenstand> = {}) {
  return rundenstand({
    frage: AUSWAHL,
    joker: ["fuenfzig", "doppelt", "wette", "klau"],
    ich: { ...rundenstand().ich!, joker: jokerMeins(meins) },
    ...mehr,
  });
}

beforeEach(() => {
  katalogVergessen();
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue(null);
  vi.spyOn(api, "ladeJokerKatalog").mockResolvedValue(JOKERKATALOG);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Joker - Leitung", () => {
  it("wählt die Joker der Runde nach Gruppen", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ joker: ["fuenfzig"] }));
    const waehlen = vi
      .spyOn(api, "waehleJoker")
      .mockResolvedValue(steuerung({ joker: ["fuenfzig", "doppelt"] }));
    zeige("leiten", "/modul/quiz/leiten?runde=r1");

    await userEvent.click(await screen.findByRole("button", { name: "Joker der Runde" }));
    const dialog = await screen.findByRole("dialog", { name: "Joker der Runde" });
    expect(within(dialog).getByRole("group", { name: "Wissen" })).toBeInTheDocument();
    expect(within(dialog).getByRole("checkbox", { name: /50:50/ })).toBeChecked();
    await userEvent.click(
      within(dialog).getByRole("checkbox", { name: /Doppelte Punkte/ }),
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Übernehmen" }));
    expect(waehlen).toHaveBeenCalledWith("r1", ["fuenfzig", "doppelt"], []);
  });

  it("wählt alle oder keinen mit einem Klick", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung());
    const waehlen = vi.spyOn(api, "waehleJoker").mockResolvedValue(steuerung());
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(await screen.findByRole("button", { name: "Joker der Runde" }));
    const dialog = await screen.findByRole("dialog", { name: "Joker der Runde" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Alle" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Übernehmen" }));
    expect(waehlen).toHaveBeenLastCalledWith(
      "r1",
      JOKERKATALOG.map((j) => j.kennung),
      [],
    );
  });

  it("zeigt Einsätze bei der Frage dezent an", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({
        joker: ["fuenfzig", "klau"],
        joker_einsaetze: [
          { name: "Anna", joker: "fuenfzig", ziel: null, geblockt: false },
          { name: "Ben", joker: "klau", ziel: "Anna", geblockt: true },
        ],
      }),
    );
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    const liste = await screen.findByRole("list", { name: "Joker bei dieser Frage" });
    // Die Namen kommen aus dem Katalog, der nachgeladen wird.
    await waitFor(() => expect(liste).toHaveTextContent("Anna · 50:50"));
    expect(liste).toHaveTextContent("Ben · Punkteklau → Anna · abgewehrt");
  });
});

describe("Joker - Handy", () => {
  it("bietet nur, was noch da ist - und was passt, lässt sich einsetzen", async () => {
    const nachher = mitJoker({
      verfuegbar: ["doppelt"],
      eingesetzt: ["fuenfzig"],
      hilfe: { ...jokerMeins().hilfe, weg: [1, 2] },
    });
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(
        mitJoker({ verfuegbar: ["fuenfzig", "doppelt"], passend: ["fuenfzig"] }),
      );
    const setzen = vi.spyOn(api, "setzeJoker").mockImplementation(() => {
      laden.mockResolvedValue(nachher);
      return Promise.resolve(nachher);
    });
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");

    await userEvent.click(await screen.findByRole("button", { name: "Joker (2)" }));
    const dialog = await screen.findByRole("dialog", { name: "Joker" });
    await waitFor(() =>
      expect(
        within(dialog).getByRole("button", { name: /Doppelte Punkte/ }),
      ).toBeDisabled(),
    );
    expect(within(dialog).getByText(/passt gerade nicht/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: /50:50/ }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Einsetzen" }));
    expect(setzen).toHaveBeenCalledWith("ABC234", { joker: "fuenfzig" });

    // 50:50 nimmt Blau und Grün weg.
    await waitFor(() =>
      expect(screen.queryByRole("radio", { name: "Blau" })).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("radio", { name: "Rot" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Gelb" })).toBeInTheDocument();
  });

  it("fragt bei Ziel und Wette nach, bevor eingesetzt wird", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      mitJoker({ verfuegbar: ["wette", "klau"], passend: ["wette", "klau"] }),
    );
    const setzen = vi.spyOn(api, "setzeJoker").mockResolvedValue(mitJoker({}));
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");

    await userEvent.click(await screen.findByRole("button", { name: "Joker (2)" }));
    let dialog = await screen.findByRole("dialog", { name: "Joker" });
    await userEvent.click(within(dialog).getByRole("button", { name: /Punkteklau/ }));
    const einsetzen = within(dialog).getByRole("button", { name: "Einsetzen" });
    expect(einsetzen).toBeDisabled();
    const ziel = within(dialog).getByRole("combobox", { name: "Gegen wen?" });
    expect(
      within(ziel)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Bitte wählen", "Ben"]);
    await userEvent.selectOptions(ziel, "Ben");
    await userEvent.click(einsetzen);
    expect(setzen).toHaveBeenCalledWith("ABC234", { joker: "klau", ziel: "Ben" });

    await userEvent.click(await screen.findByRole("button", { name: "Joker (2)" }));
    dialog = await screen.findByRole("dialog", { name: "Joker" });
    await userEvent.click(within(dialog).getByRole("button", { name: /Wette/ }));
    await userEvent.selectOptions(
      within(dialog).getByRole("combobox", { name: "Einsatz" }),
      "3",
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Einsetzen" }));
    expect(setzen).toHaveBeenLastCalledWith("ABC234", { joker: "wette", einsatz: 3 });
  });

  it("meldet einen abgelehnten Joker wörtlich", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      mitJoker({ verfuegbar: ["doppelt"], passend: ["doppelt"] }),
    );
    vi.spyOn(api, "setzeJoker").mockRejectedValue(
      new client.ApiError("„Doppelte Punkte“ hast du schon eingesetzt.", 409),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    await userEvent.click(await screen.findByRole("button", { name: "Joker (1)" }));
    const dialog = await screen.findByRole("dialog", { name: "Joker" });
    await userEvent.click(
      within(dialog).getByRole("button", { name: /Doppelte Punkte/ }),
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Einsetzen" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "schon eingesetzt",
    );
  });

  it("zeigt Hinweise, Schild und Freilos ohne Eingabe", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage(),
        joker: ["buchstabe", "schild", "freilos"],
        ich: {
          ...rundenstand().ich!,
          joker: jokerMeins({
            eingesetzt: ["buchstabe", "freilos"],
            schild: true,
            hilfe: { ...jokerMeins().hilfe, buchstabe: "P", laenge: 5, freilos: true },
          }),
        },
      }),
    );
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    expect(await screen.findByText("Beginnt mit „P“, 5 Zeichen.")).toBeInTheDocument();
    expect(screen.getByText("Schild aktiv")).toBeInTheDocument();
    expect(screen.getByText(/Freilos/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Deine Antwort")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Joker \(/ })).not.toBeInTheDocument();
  });

  it("zeigt die eigene Frist, wenn Joker sie verschieben", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frist: "2026-11-28T20:00:30Z",
        ich: {
          ...rundenstand().ich!,
          joker: jokerMeins({ frist: "2026-11-28T20:00:45Z" }),
        },
      }),
    );
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-28T20:00:00Z"));
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    expect(await screen.findByRole("timer")).toHaveTextContent("45");
    vi.useRealTimers();
  });
});

describe("Joker - Tafel", () => {
  it("zeigt Einsätze klein unter der Frage", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: AUSWAHL,
        joker_einsaetze: [
          { name: "Anna", joker: "doppelt", ziel: null, geblockt: false },
        ],
      }),
    );
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    const liste = await screen.findByRole("list", { name: "Joker bei dieser Frage" });
    await waitFor(() => expect(liste).toHaveTextContent("Anna · Doppelte Punkte"));
  });
});

describe("Joker - API", () => {
  it("schickt Wahl und Einsatz an die richtigen Pfade", async () => {
    const aufrufe: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init: RequestInit) => {
        aufrufe.push(`${init.method ?? "GET"} ${url}`);
        return Promise.resolve(new Response("[]", { status: 200 }));
      }),
    );
    vi.mocked(api.ladeJokerKatalog).mockRestore();
    await api.ladeJokerKatalog();
    await api.waehleJoker("r1", ["fuenfzig"]);
    await api.setzeJoker("ABC234", { joker: "fuenfzig" });
    vi.unstubAllGlobals();
    expect(aufrufe).toEqual([
      "GET /quiz/joker",
      "PUT /quiz/leitung/r1/joker",
      "POST /quiz/runden/ABC234/joker",
    ]);
  });
});

describe("Joker - verdienen", () => {
  it("legt je Joker fest: für alle oder zu verdienen", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ joker: ["fuenfzig"], joker_verdienen: ["klau"] }),
    );
    const waehlen = vi.spyOn(api, "waehleJoker").mockResolvedValue(steuerung());
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(await screen.findByRole("button", { name: "Joker der Runde" }));
    const dialog = await screen.findByRole("dialog", { name: "Joker der Runde" });
    const art = await within(dialog).findByRole("combobox", {
      name: "Punkteklau: wie verteilen",
    });
    expect(art).toHaveValue("verdienen");
    await userEvent.click(
      within(dialog).getByRole("checkbox", { name: /Doppelte Punkte/ }),
    );
    await userEvent.selectOptions(
      within(dialog).getByRole("combobox", { name: "Doppelte Punkte: wie verteilen" }),
      "verdienen",
    );
    expect(within(dialog).getByText("1 für alle · 2 zu verdienen")).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Übernehmen" }));
    expect(waehlen).toHaveBeenCalledWith("r1", ["fuenfzig"], ["doppelt", "klau"]);
  });

  it("schenkt einem Spieler einen Joker und nimmt ihn zurück", async () => {
    const mitGaben = steuerung({
      joker: ["fuenfzig"],
      joker_verdienen: ["klau"],
      joker_gaben: [
        { id: "g1", joker: "klau", an: "Anna", angelegt: "2026-11-29T20:00:00Z" },
        { id: "g2", joker: "klau", an: "Ben", angelegt: "2026-11-29T20:01:00Z" },
      ],
    });
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(mitGaben);
    const schenken = vi.spyOn(api, "schenkeJoker").mockResolvedValue(mitGaben);
    const zurueck = vi.spyOn(api, "nimmJokerZurueck").mockResolvedValue(mitGaben);
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(await screen.findByRole("button", { name: /^Anna/ }));
    const dialog = await screen.findByRole("dialog", { name: "Anna" });
    await userEvent.selectOptions(
      await within(dialog).findByRole("combobox", { name: "Joker schenken" }),
      "klau",
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Schenken" }));
    expect(schenken).toHaveBeenCalledWith("r1", "klau", "s1");

    // Nur die eigenen Geschenke stehen in Annas Dialog.
    const liste = within(dialog).getByRole("list", { name: "Geschenkte Joker" });
    expect(within(liste).getAllByRole("listitem")).toHaveLength(1);
    await userEvent.click(within(liste).getByRole("button", { name: /zurücknehmen/ }));
    expect(zurueck).toHaveBeenCalledWith("r1", "g1");
  });

  it("zeigt am Handy, wie oft ein Joker da ist - und meldet einen neuen", async () => {
    const vorher = mitJoker({ verfuegbar: ["doppelt"], anzahl: { doppelt: 1 } });
    const nachher = mitJoker({
      verfuegbar: ["doppelt", "klau"],
      anzahl: { doppelt: 2, klau: 1 },
    });
    const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(vorher);
    zeige("spielen", "/modul/quiz/spielen?code=ABC234");
    expect(await screen.findByRole("button", { name: "Joker (1)" })).toBeInTheDocument();
    expect(screen.queryByText(/Neuer Joker/)).toBeNull();

    laden.mockResolvedValue(nachher);
    window.dispatchEvent(new Event("online"));
    expect(
      await screen.findByRole("button", { name: /Joker \(3\)/ }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/Neuer Joker: Doppelte Punkte, Punkteklau/),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Joker \(3\)/ }));
    const dialog = await screen.findByRole("dialog", { name: "Joker" });
    expect(within(dialog).getByText("×2")).toBeInTheDocument();
  });
});
