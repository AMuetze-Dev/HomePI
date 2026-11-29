import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { katalogVergessen } from "./jokerkatalog";
import { QuizSeite } from "./QuizSeite";
import { JOKERKATALOG, rundenstand, steuerung } from "./testdaten";

function zeige(unterseite: string, adresse: string) {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      {mitAnmeldung(<QuizSeite unterseite={unterseite} />, null)}
    </MemoryRouter>,
  );
}

const ERDKUNDE: api.BlockSicht = {
  titel: "Erdkunde",
  anzahl: 2,
  gespielt: 2,
  fertig: true,
  rangliste: [
    { name: "Anna", punkte: 4, rang: 1, spieler_id: "s1" },
    { name: "Ben", punkte: 2, rang: 2, spieler_id: "s2" },
  ],
};

const STATISTIK: api.StatistikSicht = {
  je_frage: [
    {
      nummer: 1,
      text: "Hauptstadt Frankreich?",
      kategorie: "Erdkunde",
      richtig: 1,
      antworten: 2,
      quote: 0.5,
    },
    {
      nummer: 2,
      text: "Hauptstadt Italien?",
      kategorie: "Erdkunde",
      richtig: 2,
      antworten: 2,
      quote: 1,
    },
  ],
  quote: 0.75,
  schwerste: {
    nummer: 1,
    text: "Hauptstadt Frankreich?",
    kategorie: "Erdkunde",
    richtig: 1,
    antworten: 2,
    quote: 0.5,
  },
  leichteste: {
    nummer: 2,
    text: "Hauptstadt Italien?",
    kategorie: "Erdkunde",
    richtig: 2,
    antworten: 2,
    quote: 1,
  },
  verlauf: { Anna: [2, 4], Ben: [0, 2] },
  joker: 3,
};

function tafelstand(mehr: Partial<api.Rundenstand> = {}): api.Rundenstand {
  return rundenstand({
    ich: null,
    tafel: "live",
    bloecke: [
      ERDKUNDE,
      { titel: "Literatur", anzahl: 1, gespielt: 0, fertig: false, rangliste: [] },
    ],
    statistik: STATISTIK,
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

describe("Tafel - Ansichten", () => {
  it("fragt Blöcke und Statistik mit an - nur die Tafel", async () => {
    const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(tafelstand());
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    await screen.findByRole("tablist", { name: "Was die Tafel zeigt" });
    expect(laden).toHaveBeenCalledWith("ABC234", { tafel: true });
  });

  it("schaltet am Gerät zwischen Live, Blöcken und Statistik um", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(tafelstand());
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    const reiter = await screen.findByRole("tablist", { name: "Was die Tafel zeigt" });
    expect(within(reiter).getByRole("tab", { name: "Live" })).toHaveAttribute(
      "aria-selected",
      "true",
    );

    await userEvent.click(within(reiter).getByRole("tab", { name: "Blöcke" }));
    const block = screen.getByRole("region", { name: "Block Erdkunde" });
    expect(block).toHaveTextContent("2 von 2 Fragen");
    expect(block).toHaveTextContent("Anna");
    expect(screen.getByRole("region", { name: "Block Literatur" })).toHaveTextContent(
      "noch offen",
    );

    await userEvent.click(within(reiter).getByRole("tab", { name: "Statistik" }));
    const statistik = screen.getByRole("region", { name: "Statistik" });
    expect(statistik).toHaveTextContent("75 %");
    expect(
      within(statistik).getByText("Schwerste Frage").parentElement,
    ).toHaveTextContent("Hauptstadt Frankreich?");
    expect(
      within(statistik).getByRole("img", { name: /Punkteverlauf/ }),
    ).toBeInTheDocument();
    expect(within(statistik).getByRole("list", { name: "Legende" })).toHaveTextContent(
      "Anna",
    );
    expect(
      within(statistik).getByRole("table", { name: "Quote je Frage" }),
    ).toHaveTextContent("50 %");
  });

  it("folgt der Leitung - und vergisst die eigene Wahl, wenn sie umschaltet", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(tafelstand({ tafel: "bloecke" }));
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    expect(
      await screen.findByRole("region", { name: "Block Erdkunde" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Live" }));
    expect(screen.queryByRole("region", { name: "Block Erdkunde" })).toBeNull();

    laden.mockResolvedValue(tafelstand({ tafel: "statistik" }));
    window.dispatchEvent(new Event("online"));
    expect(await screen.findByRole("region", { name: "Statistik" })).toBeInTheDocument();
  });

  it("zeigt nach dem letzten Block-Frage, wer den Block gewonnen hat", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      tafelstand({ phase: "aufgeloest", block_ende: ERDKUNDE }),
    );
    zeige("tafel", "/modul/quiz/tafel?code=ABC234");
    const ende = await screen.findByRole("status", { name: "Block Erdkunde geschafft" });
    expect(ende).toHaveTextContent("Anna");
    expect(ende).toHaveTextContent("+4");
  });
});

describe("Leitung - Tafel und Blöcke", () => {
  it("schaltet um, was die Tafel zeigt", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(steuerung({ tafel: "live" }));
    const schalten = vi
      .spyOn(api, "schalteTafel")
      .mockResolvedValue(steuerung({ tafel: "statistik" }));
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    await userEvent.click(
      await screen.findByRole("button", { name: "Tafelansicht wählen" }),
    );
    const dialog = await screen.findByRole("dialog", { name: "Was zeigt die Tafel?" });
    expect(within(dialog).getByRole("radio", { name: /Live/ })).toBeChecked();
    await userEvent.click(within(dialog).getByRole("radio", { name: /Statistik/ }));
    expect(schalten).toHaveBeenCalledWith("r1", "statistik");
  });

  it("bietet am Blockende an, dem Sieger einen Joker zu schenken", async () => {
    vi.spyOn(api, "ladeSteuerung").mockResolvedValue(
      steuerung({ phase: "aufgeloest", block_ende: ERDKUNDE, joker_verdienen: ["klau"] }),
    );
    const schenken = vi.spyOn(api, "schenkeJoker").mockResolvedValue(steuerung());
    zeige("leiten", "/modul/quiz/leiten?runde=r1");
    const ende = await screen.findByRole("region", { name: "Block Erdkunde geschafft" });
    expect(ende).toHaveTextContent("Anna");
    await userEvent.selectOptions(
      within(ende).getByRole("combobox", { name: "Joker für Anna" }),
      "klau",
    );
    await userEvent.click(within(ende).getByRole("button", { name: "Anna schenken" }));
    await waitFor(() => expect(schenken).toHaveBeenCalledWith("r1", "klau", "s1"));
  });
});
