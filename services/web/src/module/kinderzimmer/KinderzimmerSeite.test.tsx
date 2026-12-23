import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Benutzer } from "../../api/anmeldung";
import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import * as audio from "./audio";
import { KinderzimmerSeite } from "./KinderzimmerSeite";
import {
  aufnahme,
  einstellungen,
  ereignis,
  figur,
  geraet,
  notiz,
  symbol,
  uebersicht,
} from "./testdaten";

const ELTERN: Benutzer = { ...TESTBENUTZER, rechte: { kinderzimmer: "verwalter" } };
const OMA: Benutzer = { ...TESTBENUTZER, rechte: { kinderzimmer: "leser" } };

/** Die Uebersicht verweist auf die anderen Bereiche - ohne Router kein Link. */
function huelle(unterseite: string, benutzer: Benutzer = ELTERN) {
  return (
    <MemoryRouter>
      {mitAnmeldung(<KinderzimmerSeite unterseite={unterseite} />, benutzer)}
    </MemoryRouter>
  );
}

function zeige(unterseite: string, benutzer: Benutzer = ELTERN) {
  return render(huelle(unterseite, benutzer));
}

/** Alles, was die Seite beim Öffnen holt - leer, sofern nicht anders gesagt. */
function daten(
  rest: Partial<{
    figuren: api.Figur[];
    symbole: api.Symbol[];
    unbekannte: api.UnbekannteFigur[];
    aufnahmen: api.Aufnahme[];
    geraete: api.Geraet[];
    protokoll: api.Ereignis[];
    tagebuch: api.Tagebucheintrag[];
    einstellungen: api.Einstellungen;
    abend: api.Abend | null;
    abendangebot: api.AbendAngebot[];
  }> = {},
) {
  vi.spyOn(api, "ladeUebersicht").mockResolvedValue(uebersicht());
  vi.spyOn(api, "ladeEinstellungen").mockResolvedValue(
    rest.einstellungen ?? einstellungen(),
  );
  vi.spyOn(api, "ladeFiguren").mockResolvedValue(rest.figuren ?? []);
  vi.spyOn(api, "ladeSymbole").mockResolvedValue(rest.symbole ?? []);
  vi.spyOn(api, "ladeUnbekannte").mockResolvedValue(rest.unbekannte ?? []);
  vi.spyOn(api, "ladeAufnahmen").mockResolvedValue(rest.aufnahmen ?? []);
  vi.spyOn(api, "ladeGeraete").mockResolvedValue(rest.geraete ?? []);
  vi.spyOn(api, "ladeProtokoll").mockResolvedValue(rest.protokoll ?? []);
  vi.spyOn(api, "ladeTagebuch").mockResolvedValue(rest.tagebuch ?? []);
  vi.spyOn(api, "ladeAbend").mockResolvedValue(rest.abend ?? null);
  vi.spyOn(api, "ladeAbendangebot").mockResolvedValue(rest.abendangebot ?? []);
}

beforeEach(() => {
  daten();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Laden", () => {
  it("zeigt zuerst einen Platzhalter", () => {
    vi.spyOn(api, "ladeUebersicht").mockReturnValue(new Promise(() => {}));

    zeige("spiele");

    expect(screen.getByRole("status", { name: /wird geladen/ })).toBeInTheDocument();
  });

  it("meldet wörtlich, wenn nichts geladen werden kann", async () => {
    vi.spyOn(api, "ladeUebersicht").mockRejectedValue(new ApiError("Gateway weg", 503));

    zeige("spiele");

    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });

  it("holt je Bereich nur, was er zeigt", async () => {
    /* Vorher elf Abrufe für jeden Bereich - das Tagebuch stand über zwei
       Sekunden als Skelett da, weil es auf die Figuren wartete. */
    zeige("tagebuch");

    await waitFor(() =>
      expect(
        screen.queryByRole("status", { name: /wird geladen/ }),
      ).not.toBeInTheDocument(),
    );
    expect(api.ladeTagebuch).toHaveBeenCalled();
    expect(api.ladeFiguren).not.toHaveBeenCalled();
    expect(api.ladeAbendangebot).not.toHaveBeenCalled();
  });

  it("holt beim Wechsel den neuen Bereich frisch, ohne Skelett für Bekanntes", async () => {
    const { rerender } = zeige("aufnahmen");
    await waitFor(() => expect(api.ladeAufnahmen).toHaveBeenCalledTimes(1));
    rerender(huelle("figuren"));
    await waitFor(() => expect(api.ladeAufnahmen).toHaveBeenCalledTimes(2));
    expect(api.ladeSymbole).toHaveBeenCalled();
  });
});

describe("Heute (Startseite)", () => {
  const DELFIN: api.AbendAngebot = {
    geschichte: "g1",
    lesung: null,
    titel: "Der kleine Delfin",
    vorleser: null,
    dauer_ms: 480000,
  };
  const OMA_LIEST: api.AbendAngebot = {
    geschichte: "g2",
    lesung: "l1",
    titel: "Mond und Stern",
    vorleser: "Oma",
    dauer_ms: 300000,
  };
  const GUTE_NACHT = figur({ id: "f9", name: "Mond", art: "geschichte", uid: "04AA" });

  beforeEach(() => {
    vi.spyOn(api, "waehleAbend").mockResolvedValue({
      ...OMA_LIEST,
      gewaehlt: "2026-12-17T17:30:00Z",
    });
    vi.spyOn(api, "vergissAbend").mockResolvedValue(undefined);
    vi.spyOn(api, "legeFigurAn").mockResolvedValue(figur());
    vi.spyOn(api, "speichereEinstellungen").mockResolvedValue(einstellungen());
  });

  it("führt beim ersten Mal durch die Einrichtung", async () => {
    zeige("uebersicht");

    const schritte = await screen.findByRole("list", { name: "Einrichtung" });
    const ziel = (wort: string) =>
      within(schritte).getByRole("link", { name: wort }).getAttribute("href");
    expect(ziel("Gerät anmelden")).toBe("/modul/kinderzimmer/einstellungen");
    expect(ziel("Stimmen aufnehmen")).toBe("/modul/kinderzimmer/aufnahmen");
    expect(ziel("Figuren anlernen")).toBe("/modul/kinderzimmer/figuren");
    expect(within(schritte).getAllByText("offen")).toHaveLength(3);
  });

  it("wählt die Geschichte für heute Abend", async () => {
    daten({ figuren: [GUTE_NACHT], abendangebot: [DELFIN, OMA_LIEST] });
    zeige("uebersicht");

    const abend = await screen.findByRole("region", { name: "Heute Abend" });
    expect(
      within(abend).getByText(/Noch keine Geschichte ausgesucht/),
    ).toBeInTheDocument();
    await userEvent.selectOptions(
      within(abend).getByLabelText("Geschichte für heute Abend"),
      "g2|l1",
    );
    expect(
      within(abend).getByRole("option", { name: /Mond und Stern – liest Oma/ }),
    ).toBeInTheDocument();
    await userEvent.click(within(abend).getByRole("button", { name: "Für heute Abend" }));

    expect(api.waehleAbend).toHaveBeenCalledWith({ geschichte: "g2", lesung: "l1" });
  });

  it("zeigt die Auswahl und ob die Box sie schon hat", async () => {
    daten({
      figuren: [GUTE_NACHT],
      abendangebot: [DELFIN],
      abend: { ...DELFIN, gewaehlt: "2026-12-17T17:30:00Z" },
      geraete: [
        geraet({ stand_aktuell: false, zuletzt_gesehen: "2026-12-17T17:29:00Z" }),
      ],
    });
    zeige("uebersicht");

    const abend = await screen.findByRole("region", { name: "Heute Abend" });
    expect(within(abend).getByText("Der kleine Delfin")).toBeInTheDocument();
    expect(within(abend).getByText("KI-Stimme · 8:00 min")).toBeInTheDocument();
    expect(
      within(abend).getByText(/holt sie in der nächsten Spielpause/),
    ).toBeInTheDocument();
    expect(within(abend).getByText(/„Mond“ auflegen/)).toBeInTheDocument();

    await userEvent.click(
      within(abend).getByRole("button", { name: "Keine Geschichte" }),
    );
    expect(api.vergissAbend).toHaveBeenCalled();
  });

  it("sagt, was zur Gute-Nacht-Geschichte noch fehlt", async () => {
    daten({ abendangebot: [] });
    zeige("uebersicht");

    const abend = await screen.findByRole("region", { name: "Heute Abend" });
    expect(
      within(abend).getByText(/Noch keine Geschichte zum Anhören/),
    ).toBeInTheDocument();
    expect(
      within(abend).getByRole("link", { name: "Geschichten" }).getAttribute("href"),
    ).toBe("/modul/kinderzimmer/geschichten");
    expect(within(abend).getByText(/Noch keine Figur „Gute Nacht“/)).toBeInTheDocument();
  });

  it("schaltet ausgeschaltete Rituale mit einem Klick ein", async () => {
    daten({
      figuren: [GUTE_NACHT],
      abendangebot: [DELFIN],
      einstellungen: einstellungen({ spiele_aktiv: ["licht-und-klang"] }),
    });
    zeige("uebersicht");

    await userEvent.click(
      await screen.findByRole("button", { name: "Rituale einschalten" }),
    );

    expect(api.speichereEinstellungen).toHaveBeenCalledWith(
      expect.objectContaining({ spiele_aktiv: ["licht-und-klang", "rituale"] }),
    );
  });

  it("lernt einen aufgelegten Tag gleich hier an", async () => {
    daten({ unbekannte: [{ uid: "04FFEEDD", zuletzt: null }] });
    zeige("uebersicht");

    const neu = await screen.findByRole("region", { name: "Neu aufgelegt" });
    await userEvent.click(
      within(neu).getByRole("button", { name: "Tag 04:FF:EE:DD anlernen" }),
    );
    expect(screen.getByLabelText("UID des Tags")).toHaveValue("04FFEEDD");
    await userEvent.type(screen.getByLabelText("Name"), "Mond");
    await userEvent.selectOptions(
      screen.getByLabelText("Was ist die Figur?"),
      "geschichte",
    );
    await userEvent.click(screen.getByRole("button", { name: "Figur anlegen" }));

    expect(api.legeFigurAn).toHaveBeenCalledWith(
      expect.objectContaining({ uid: "04FFEEDD", name: "Mond", art: "geschichte" }),
    );
  });

  it("zeigt, was zuletzt an der Box war", async () => {
    daten({ protokoll: [ereignis()] });
    zeige("uebersicht");

    const zuletzt = await screen.findByRole("region", { name: "Zuletzt an der Box" });
    expect(within(zuletzt).getByText(ereignis().text)).toBeInTheDocument();
    expect(
      within(zuletzt)
        .getByRole("link", { name: /Ganzes Tagebuch/ })
        .getAttribute("href"),
    ).toBe("/modul/kinderzimmer/tagebuch");
  });
});

describe("Spiele", () => {
  it("erklärt jedes Spiel: wie, was es fördert und warum", async () => {
    zeige("spiele");

    const spiel = await screen.findByRole("article", { name: /Licht und Klang/ });
    expect(within(spiel).getByText("So geht’s")).toBeInTheDocument();
    expect(within(spiel).getByText("Das fördert es")).toBeInTheDocument();
    expect(within(spiel).getByText(/Rovee-Collier/)).toBeInTheDocument();
    expect(within(spiel).getByText("eingeschaltet")).toBeInTheDocument();
  });

  it("zeigt auch die geplanten Spiele, nach Phasen geordnet", async () => {
    zeige("spiele");

    expect(
      await screen.findByRole("heading", { name: /Phase 2 · Dinge verschwinden nicht/ }),
    ).toBeInTheDocument();
    const kuckuck = screen.getByRole("article", { name: /Kuckuck/ });
    expect(within(kuckuck).getByText("geplant")).toBeInTheDocument();
    expect(within(kuckuck).getByText(/Piaget/)).toBeInTheDocument();
    expect(screen.getByText(/2 von 3 am Gerät/)).toBeInTheDocument();
  });
});

describe("Figuren", () => {
  beforeEach(() => {
    vi.spyOn(api, "legeFigurAn").mockResolvedValue(figur());
    vi.spyOn(api, "aendereFigur").mockResolvedValue(figur());
    vi.spyOn(api, "entferneFigur").mockResolvedValue(undefined);
  });

  it("erklärt im Erstzustand, wie eine Figur hierherkommt", async () => {
    zeige("figuren");

    expect(await screen.findByText("Noch keine Figur")).toBeInTheDocument();
    expect(screen.getByText(/Legt eine Figur mit Tag aufs Gerät/)).toBeInTheDocument();
  });

  it("legt einen aufgelegten Tag ohne Abtippen als Figur an", async () => {
    daten({ unbekannte: [{ uid: "04FFEEDD", zuletzt: null }] });
    zeige("figuren");

    await userEvent.click(
      await screen.findByRole("button", { name: "Tag 04:FF:EE:DD als Figur anlegen" }),
    );
    expect(screen.getByLabelText("UID des Tags")).toHaveValue("04FFEEDD");
    await userEvent.type(screen.getByLabelText("Name"), "Kuh");
    await userEvent.selectOptions(screen.getByLabelText("Was ist die Figur?"), "form");
    // Nur, was zur Art gehört: eine Form fragt nach der Form, nicht nach Farbe.
    expect(screen.queryByLabelText("Farbe")).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Form"), "dreieck");
    await userEvent.click(screen.getByRole("button", { name: "Figur anlegen" }));

    expect(api.legeFigurAn).toHaveBeenCalledWith(
      expect.objectContaining({
        uid: "04FFEEDD",
        name: "Kuh",
        art: "form",
        form: "dreieck",
      }),
    );
    await waitFor(() => expect(screen.queryByLabelText("Name")).not.toBeInTheDocument());
  });

  it("behält die Eingabe und zeigt den Grund, wenn das Anlegen scheitert", async () => {
    vi.spyOn(api, "legeFigurAn").mockRejectedValue(
      new ApiError("Diese UID gehört schon zu einer anderen Figur.", 409),
    );
    zeige("figuren");

    await userEvent.click(await screen.findByRole("button", { name: "Figur anlegen" }));
    await userEvent.type(screen.getByLabelText("Name"), "Schaf");
    await userEvent.type(screen.getByLabelText("UID des Tags"), "04A1B2C3");
    await userEvent.click(screen.getByRole("button", { name: "Figur anlegen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("gehört schon");
    expect(screen.getByLabelText("Name")).toHaveValue("Schaf");
  });

  it("ändert und entfernt über die Ausklappung", async () => {
    daten({
      figuren: [figur({ stimme: "a1" })],
      aufnahmen: [aufnahme()],
    });
    zeige("figuren");

    expect(await screen.findByText("Oma sagt Hallo")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Oma/ }));
    await userEvent.click(screen.getByRole("button", { name: "„Oma“ ändern" }));
    const name = screen.getByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Oma Gerda");
    await userEvent.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(api.aendereFigur).toHaveBeenCalledWith(
      "f1",
      expect.objectContaining({ name: "Oma Gerda", stimme: "a1" }),
    );
    expect(vi.mocked(api.aendereFigur).mock.calls[0]?.[1]).not.toHaveProperty("id");

    await userEvent.click(screen.getByRole("button", { name: "„Oma“ entfernen …" }));
    expect(api.entferneFigur).not.toHaveBeenCalled();
    expect(
      screen.getByText(/Das Gerät erkennt den Tag danach nicht mehr/),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ja, entfernen" }));
    expect(api.entferneFigur).toHaveBeenCalledWith("f1");
  });

  it("lässt Stimme und Klang im Formular vorhören", async () => {
    daten({
      aufnahmen: [aufnahme(), aufnahme({ id: "a2", titel: "Glocke", art: "klang" })],
    });
    zeige("figuren");

    await userEvent.click(await screen.findByRole("button", { name: "Figur anlegen" }));
    // Nichts gewählt, nichts anzuhören.
    expect(
      screen.queryByRole("button", { name: "Stimme beim Auflegen anhören" }),
    ).not.toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Stimme beim Auflegen"), "a1");
    await userEvent.click(
      screen.getByRole("button", { name: "Stimme beim Auflegen anhören" }),
    );
    await userEvent.selectOptions(screen.getByLabelText("Klang beim Auflegen"), "a2");
    expect(
      screen.getByRole("button", { name: "Klang beim Auflegen anhören" }),
    ).toBeInTheDocument();
  });

  it("braucht für „Gute Nacht“ keinen Klang, sondern nennt die Abendgeschichte", async () => {
    zeige("figuren");

    await userEvent.click(await screen.findByRole("button", { name: "Figur anlegen" }));
    await userEvent.selectOptions(
      screen.getByLabelText("Was ist die Figur?"),
      "geschichte",
    );

    expect(screen.queryByLabelText("Stimme beim Auflegen")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Klang beim Auflegen")).not.toBeInTheDocument();
    expect(
      screen.getByText(/spielt die Geschichte, die ihr für heute Abend/),
    ).toBeInTheDocument();
  });

  it("gibt einem Ritual ein Lied, das in jedem Spiel läuft", async () => {
    daten({
      aufnahmen: [
        aufnahme(),
        aufnahme({ id: "l1", titel: "Zähneputzlied", art: "lied", dauer_ms: 180000 }),
      ],
    });
    zeige("figuren");

    await userEvent.click(await screen.findByRole("button", { name: "Figur anlegen" }));
    await userEvent.selectOptions(screen.getByLabelText("Was ist die Figur?"), "ritual");
    expect(screen.queryByLabelText("Stimme beim Auflegen")).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Lied oder Klang"), "l1");
    await userEvent.type(screen.getByLabelText("Name"), "Zahnbürste");
    await userEvent.type(screen.getByLabelText("UID des Tags"), "04A1B2C3");
    await userEvent.click(screen.getByRole("button", { name: "Figur anlegen" }));

    expect(api.legeFigurAn).toHaveBeenCalledWith(
      expect.objectContaining({ art: "ritual", klang: "l1" }),
    );
  });

  it("führt die Plättchen für die Knöpfe auf derselben Seite", async () => {
    daten({ symbole: [symbol()] });
    zeige("figuren");

    const plaettchen = await screen.findByRole("region", {
      name: "Plättchen für die Knöpfe",
    });
    expect(within(plaettchen).getByText(symbol().name)).toBeInTheDocument();
    expect(
      within(plaettchen).getByRole("button", { name: "Plättchen anlegen" }),
    ).toBeInTheDocument();
  });

  it("zeigt Lesern nur die Liste", async () => {
    daten({ figuren: [figur()], unbekannte: [{ uid: "04FFEEDD", zuletzt: null }] });
    zeige("figuren", OMA);

    expect(await screen.findByText("Oma")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Figur anlegen" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("Aufgelegt, aber unbekannt")).not.toBeInTheDocument();
  });
});

describe("Aufnahmen", () => {
  beforeEach(() => {
    vi.spyOn(api, "ladeAufnahmeHoch").mockResolvedValue(aufnahme());
    vi.spyOn(api, "aendereAufnahme").mockResolvedValue(aufnahme());
    vi.spyOn(api, "entferneAufnahme").mockResolvedValue(undefined);
    URL.createObjectURL = vi.fn(() => "blob:vorschau");
    URL.revokeObjectURL = vi.fn();
  });

  it("erklärt im Erstzustand, womit man anfängt", async () => {
    zeige("aufnahmen");

    expect(await screen.findByText("Noch keine Aufnahme")).toBeInTheDocument();
  });

  it("nennt, wofür eine Aufnahme benutzt wird", async () => {
    daten({
      aufnahmen: [aufnahme(), aufnahme({ id: "a2", titel: "Glocke", art: "klang" })],
      figuren: [figur({ stimme: "a1" })],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: "a2", stimme: null, symbol: null },
        ],
      }),
    });
    zeige("aufnahmen");

    expect(await screen.findByText("Oma")).toBeInTheDocument();
    expect(screen.getByText("Knopf 1")).toBeInTheDocument();
    expect(screen.getAllByText("2,0 s")).toHaveLength(2);
  });

  it("bereitet eine Datei auf und lädt sie hoch", async () => {
    const wav = new Blob([new Uint8Array(44 + 22050 * 2)], { type: "audio/wav" });
    vi.spyOn(audio, "bereiteAuf").mockResolvedValue(wav);
    zeige("aufnahmen");

    await userEvent.click(await screen.findByRole("button", { name: "Neue Aufnahme" }));
    await userEvent.type(screen.getByLabelText("Titel"), "Muh");
    await userEvent.click(screen.getByRole("radio", { name: "Klang" }));
    const datei = new File(["roh"], "kuh.mp3", { type: "audio/mpeg" });
    await userEvent.upload(screen.getByLabelText("Oder eine Tondatei wählen"), datei);

    expect(await screen.findByText(/1,0 s, Stille abgeschnitten/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Aufnahme speichern" }));

    expect(api.ladeAufnahmeHoch).toHaveBeenCalledWith("Muh", "klang", wav);
    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Aufnahme speichern" }),
      ).not.toBeInTheDocument(),
    );
  });

  it("lädt ein langes Lied im Format für Lieder hoch", async () => {
    const wav = new Blob([new Uint8Array(44 + 24000 * 2)], { type: "audio/wav" });
    const aufbereiten = vi.spyOn(audio, "bereiteAuf").mockResolvedValue(wav);
    zeige("aufnahmen");

    await userEvent.click(await screen.findByRole("button", { name: "Neue Aufnahme" }));
    await userEvent.type(screen.getByLabelText("Titel"), "Zähneputzlied");
    await userEvent.click(screen.getByRole("radio", { name: "Lied" }));
    expect(screen.getByText(/bis zu 10 Minuten/)).toBeInTheDocument();
    const datei = new File(["roh"], "lied.mp3", { type: "audio/mpeg" });
    await userEvent.upload(screen.getByLabelText("Oder eine Tondatei wählen"), datei);
    await screen.findByText(/Stille abgeschnitten/);
    await userEvent.click(screen.getByRole("button", { name: "Aufnahme speichern" }));

    expect(aufbereiten).toHaveBeenCalledWith(expect.anything(), audio.LIED);
    expect(api.ladeAufnahmeHoch).toHaveBeenCalledWith("Zähneputzlied", "lied", wav);
  });

  it("sagt, wenn in der Datei nichts zu hören ist", async () => {
    vi.spyOn(audio, "bereiteAuf").mockRejectedValue(
      new Error("In der Aufnahme ist nichts zu hören."),
    );
    zeige("aufnahmen");

    await userEvent.click(await screen.findByRole("button", { name: "Neue Aufnahme" }));
    await userEvent.upload(
      screen.getByLabelText("Oder eine Tondatei wählen"),
      new File(["x"], "leer.wav", { type: "audio/wav" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("nichts zu hören");
    expect(screen.getByRole("button", { name: "Aufnahme speichern" })).toBeDisabled();
  });

  it("benennt um und meldet wörtlich, warum Löschen nicht geht", async () => {
    daten({ aufnahmen: [aufnahme()] });
    vi.spyOn(api, "entferneAufnahme").mockRejectedValue(
      new ApiError("Die Aufnahme gehört noch zu Figur „Oma“.", 409),
    );
    zeige("aufnahmen");

    await userEvent.click(await screen.findByRole("button", { name: /Oma sagt Hallo/ }));
    expect(screen.getByLabelText("Oma sagt Hallo anhören")).toHaveAttribute(
      "src",
      expect.stringContaining("/kinderzimmer/aufnahmen/a1/datei"),
    );
    const titel = screen.getByLabelText("Titel");
    await userEvent.clear(titel);
    await userEvent.type(titel, "Oma");
    await userEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(api.aendereAufnahme).toHaveBeenCalledWith("a1", {
      titel: "Oma",
      art: "stimme",
    });

    await userEvent.click(
      screen.getByRole("button", { name: "„Oma sagt Hallo“ löschen …" }),
    );
    expect(api.entferneAufnahme).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Ja, löschen" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "gehört noch zu Figur „Oma“",
    );
  });
});

describe("Symbole", () => {
  beforeEach(() => {
    vi.spyOn(api, "legeSymbolAn").mockResolvedValue(symbol());
    vi.spyOn(api, "aendereSymbol").mockResolvedValue(symbol());
    vi.spyOn(api, "entferneSymbol").mockResolvedValue(undefined);
  });

  it("erklärt im Erstzustand, was ein Symbol ist", async () => {
    zeige("symbole");

    expect(await screen.findByText("Noch kein Symbol")).toBeInTheDocument();
    expect(screen.getByText(/Plättchen für einen Knopf/)).toBeInTheDocument();
  });

  it("legt ein Tier mit seinem Geräusch an", async () => {
    daten({ aufnahmen: [aufnahme({ id: "muh", titel: "Muh", art: "klang" })] });
    zeige("symbole");

    await userEvent.click(
      await screen.findByRole("button", { name: "Plättchen anlegen" }),
    );
    await userEvent.type(screen.getByLabelText("Name"), "Kuh");
    await userEvent.selectOptions(screen.getByLabelText("Geräusch beim Drücken"), "muh");
    await userEvent.click(screen.getByRole("button", { name: "Plättchen anlegen" }));

    expect(api.legeSymbolAn).toHaveBeenCalledWith({
      name: "Kuh",
      art: "tier",
      farbe: null,
      form: null,
      menge: null,
      klang: "muh",
    });
    await waitFor(() => expect(screen.queryByLabelText("Name")).not.toBeInTheDocument());
  });

  it("zeigt, auf welchem Knopf ein Symbol klebt, und ändert es", async () => {
    daten({
      symbole: [symbol({ id: "kuh", name: "Kuh", klang: "muh" })],
      aufnahmen: [aufnahme({ id: "muh", titel: "Muh", art: "klang" })],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 3, farbe: "#FF69B4", klang: null, stimme: null, symbol: "kuh" },
        ],
      }),
    });
    zeige("symbole");

    expect(await screen.findByText("Knopf 3")).toBeInTheDocument();
    expect(screen.getByText("Muh")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Kuh/ }));
    await userEvent.click(screen.getByRole("button", { name: "„Kuh“ ändern" }));
    const name = screen.getByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Rote Kuh");
    await userEvent.click(screen.getByRole("button", { name: "Änderung speichern" }));

    expect(api.aendereSymbol).toHaveBeenCalledWith(
      "kuh",
      expect.objectContaining({ name: "Rote Kuh", klang: "muh" }),
    );
    expect(vi.mocked(api.aendereSymbol).mock.calls[0]?.[1]).not.toHaveProperty("id");
  });

  it("entfernt erst nach Rückfrage und zeigt, warum es nicht geht", async () => {
    daten({ symbole: [symbol({ id: "kuh", name: "Kuh" })] });
    vi.spyOn(api, "entferneSymbol").mockRejectedValue(
      new ApiError("„Kuh“ klebt noch auf Knopf 3.", 409),
    );
    zeige("symbole");

    await userEvent.click(await screen.findByRole("button", { name: /Kuh/ }));
    await userEvent.click(screen.getByRole("button", { name: "„Kuh“ entfernen …" }));
    expect(api.entferneSymbol).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Ja, entfernen" }));

    expect(api.entferneSymbol).toHaveBeenCalledWith("kuh");
    expect(await screen.findByRole("alert")).toHaveTextContent("klebt noch auf Knopf 3");
  });
});

describe("Symbole auf den Knöpfen", () => {
  const KUH = symbol({ id: "kuh", name: "Kuh", klang: "muh" });
  const HUND = symbol({ id: "hund", name: "Hund", klang: null });

  beforeEach(() => {
    vi.spyOn(api, "speichereEinstellungen").mockImplementation((w) => Promise.resolve(w));
    vi.spyOn(api, "mischeKnoepfe").mockResolvedValue(einstellungen());
  });

  it("klebt ein Symbol auf einen Knopf, das dann den Klang bestimmt", async () => {
    daten({
      symbole: [KUH, HUND],
      aufnahmen: [aufnahme({ id: "muh", titel: "Muh", art: "klang" })],
    });
    zeige("einstellungen");

    expect(await screen.findByLabelText("Klang für Knopf 1")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Symbol auf Knopf 1"), "kuh");

    expect(screen.queryByLabelText("Klang für Knopf 1")).not.toBeInTheDocument();
    expect(screen.getByText("Geräusch von „Kuh“")).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Einstellungen speichern" }),
    );
    expect(api.speichereEinstellungen).toHaveBeenCalledWith(
      expect.objectContaining({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: "kuh" },
        ],
      }),
    );
  });

  it("bietet ein Symbol nicht zweimal an", async () => {
    daten({
      symbole: [KUH, HUND],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: "kuh" },
          { nummer: 2, farbe: "#2F80ED", klang: null, stimme: null, symbol: null },
        ],
      }),
    });
    zeige("einstellungen");

    const wahl = await screen.findByLabelText("Symbol auf Knopf 2");
    const namen = within(wahl)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(namen).toEqual(["kein Symbol", "Hund"]);
  });

  it("mischt neu und sagt, dass die Plättchen umgesteckt werden müssen", async () => {
    daten({
      symbole: [KUH, HUND],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: "kuh" },
          { nummer: 2, farbe: "#2F80ED", klang: null, stimme: null, symbol: "hund" },
        ],
      }),
    });
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Symbole neu mischen" }),
    );

    expect(api.mischeKnoepfe).toHaveBeenCalled();
    expect(
      await screen.findByText(/Steckt die Plättchen jetzt so um/),
    ).toBeInTheDocument();
  });

  it("mischt nicht über einen ungespeicherten Entwurf hinweg", async () => {
    daten({
      symbole: [KUH],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: "kuh" },
        ],
      }),
    });
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Knopf hinzufügen" }),
    );

    expect(screen.getByRole("button", { name: "Symbole neu mischen" })).toBeDisabled();
    expect(screen.getByText(/Erst speichern oder verwerfen/)).toBeInTheDocument();
  });

  it("zeigt den Grund, wenn Mischen nicht geht", async () => {
    daten({
      symbole: [KUH],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: "kuh" },
        ],
      }),
    });
    vi.spyOn(api, "mischeKnoepfe").mockRejectedValue(
      new ApiError("Zum Mischen braucht es mindestens zwei Knöpfe.", 422),
    );
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Symbole neu mischen" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("mindestens zwei Knöpfe");
    expect(screen.queryByText(/Steckt die Plättchen/)).not.toBeInTheDocument();
  });
});

describe("Einstellungen", () => {
  beforeEach(() => {
    vi.spyOn(api, "speichereEinstellungen").mockImplementation((w) => Promise.resolve(w));
  });

  it("speichert Grenzen, Spiele und Knöpfe", async () => {
    daten({ aufnahmen: [aufnahme({ id: "a2", titel: "Glocke", art: "klang" })] });
    zeige("einstellungen");

    fireEvent.change(await screen.findByLabelText("Höchste Lautstärke"), {
      target: { value: "25" },
    });
    expect(screen.getByText("25 %")).toBeInTheDocument();
    // Das Startspiel auszuschalten schiebt das nächste nach vorn.
    await userEvent.click(screen.getByRole("checkbox", { name: "Licht und Klang" }));
    await userEvent.click(screen.getByRole("button", { name: "Knopf hinzufügen" }));
    await userEvent.selectOptions(screen.getByLabelText("Klang für Knopf 2"), "a2");
    // Nach dem Speichern meldet das Backend einen neuen Stand - genau dann
    // darf die Rückmeldung nicht mit dem Formular verschwinden.
    vi.spyOn(api, "ladeUebersicht").mockResolvedValue(
      uebersicht({ stand: "neuerstand000000" }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Einstellungen speichern" }),
    );

    expect(api.speichereEinstellungen).toHaveBeenCalledWith(
      expect.objectContaining({
        lautstaerke_max: 25,
        spiele_aktiv: ["stimmen"],
        startspiel: "stimmen",
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: null },
          expect.objectContaining({ nummer: 2, klang: "a2" }),
        ],
      }),
    );
    expect(
      await screen.findByText(/Gespeichert\. Das Gerät übernimmt es/),
    ).toBeInTheDocument();
  });

  it("legt je Knopf eine eigene Stimme für „Vertraute Stimmen“ fest", async () => {
    // Dieselben Knöpfe, anderes Spiel: bei Licht und Klang die Glocke, bei
    // Vertraute Stimmen Mama. Am Elternpult geht dasselbe, hier sieht man es.
    daten({
      aufnahmen: [
        aufnahme({ id: "glocke", titel: "Glocke", art: "klang" }),
        aufnahme({ id: "mama", titel: "Mama sagt Hallo", art: "stimme" }),
      ],
    });
    zeige("einstellungen");

    await userEvent.selectOptions(
      await screen.findByLabelText("Stimme für Knopf 1 bei „Vertraute Stimmen“"),
      "mama",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Einstellungen speichern" }),
    );

    expect(api.speichereEinstellungen).toHaveBeenCalledWith(
      expect.objectContaining({
        knoepfe: [expect.objectContaining({ nummer: 1, klang: null, stimme: "mama" })],
      }),
    );
  });

  it("wählt das Lob für „Hör und finde“, nur wenn das Spiel an ist", async () => {
    // Eure Stimme, wenn sie den richtigen Knopf gefunden hat. Immer dieselbe:
    // keine Zufallsfanfare.
    daten({
      aufnahmen: [aufnahme({ id: "toll", titel: "Toll gemacht", art: "stimme" })],
      einstellungen: einstellungen({ spiele_aktiv: ["licht-und-klang", "finden"] }),
    });
    zeige("einstellungen");

    await userEvent.selectOptions(
      await screen.findByLabelText("Lob bei „Hör und finde“"),
      "toll",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Einstellungen speichern" }),
    );

    expect(api.speichereEinstellungen).toHaveBeenCalledWith(
      expect.objectContaining({ lob: "toll" }),
    );
  });

  it("zeigt kein Lob, solange „Hör und finde“ aus ist", async () => {
    daten({ aufnahmen: [aufnahme()] });
    zeige("einstellungen");

    await screen.findByLabelText("Startet mit");
    expect(screen.queryByLabelText("Lob bei „Hör und finde“")).not.toBeInTheDocument();
  });

  it("entfernt einen Knopf, aber nie den letzten", async () => {
    daten({
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: null, stimme: null, symbol: null },
          { nummer: 2, farbe: "#2F80ED", klang: null, stimme: null, symbol: null },
        ],
      }),
    });
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Knopf 2 entfernen" }),
    );

    expect(screen.queryByText("Knopf 2")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Knopf 1 entfernen" }),
    ).not.toBeInTheDocument();
  });

  it("behält geänderte Werte beim Bereichswechsel", async () => {
    const { rerender } = zeige("einstellungen");

    fireEvent.change(await screen.findByLabelText("Höchste Lautstärke"), {
      target: { value: "25" },
    });
    expect(screen.getByText(/Nicht gespeichert/)).toBeInTheDocument();

    rerender(huelle("aufnahmen"));
    expect(await screen.findByText("Noch keine Aufnahme")).toBeInTheDocument();

    rerender(huelle("einstellungen"));
    expect(await screen.findByText("25 %")).toBeInTheDocument();
    expect(screen.getByText(/Nicht gespeichert/)).toBeInTheDocument();
  });

  it("verwirft geänderte Werte auf Wunsch", async () => {
    zeige("einstellungen");

    fireEvent.change(await screen.findByLabelText("Höchste Lautstärke"), {
      target: { value: "25" },
    });
    expect(screen.getByText("25 %")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Verwerfen" }));

    // Zurück auf den Wert vom Pi - 40 % steht dann zweimal da, bei
    // Lautstärke und Helligkeit.
    expect(screen.queryByText("25 %")).not.toBeInTheDocument();
    expect(screen.getAllByText("40 %")).toHaveLength(2);
    expect(screen.queryByText(/Nicht gespeichert/)).not.toBeInTheDocument();
  });

  it("lässt den Klang eines Knopfes vorhören", async () => {
    daten({
      aufnahmen: [aufnahme({ id: "a2", titel: "Glocke", art: "klang" })],
      einstellungen: einstellungen({
        knoepfe: [
          { nummer: 1, farbe: "#FFB000", klang: "a2", stimme: null, symbol: null },
        ],
      }),
    });
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Klang für Knopf 1 anhören" }),
    );

    // Kein Klang gewählt, kein Knopf zum Anhören.
    await userEvent.selectOptions(screen.getByLabelText("Klang für Knopf 1"), "");
    expect(
      screen.queryByRole("button", { name: "Klang für Knopf 1 anhören" }),
    ).not.toBeInTheDocument();
  });

  it("zeigt Lesern die Werte ohne Speichern", async () => {
    zeige("einstellungen", OMA);

    expect(await screen.findByText(/Ansehen geht/)).toBeInTheDocument();
    expect(screen.getByLabelText("Höchste Lautstärke")).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: "Einstellungen speichern" }),
    ).not.toBeInTheDocument();
  });

  it("meldet den Grund, wenn das Backend ablehnt", async () => {
    vi.spyOn(api, "speichereEinstellungen").mockRejectedValue(
      new ApiError("„Kuckuck“ ist geplant, das Gerät kann es noch nicht.", 422),
    );
    zeige("einstellungen");

    await userEvent.click(
      await screen.findByRole("button", { name: "Einstellungen speichern" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("Kuckuck");
  });
});

describe("Geräte in den Einstellungen", () => {
  it("stehen als eigener Abschnitt unter den Einstellungen", async () => {
    daten({ geraete: [geraet()] });
    zeige("einstellungen");

    const geraete = await screen.findByRole("region", { name: "Geräte" });
    expect(within(geraete).getByText(geraet().name)).toBeInTheDocument();
    expect(
      within(geraete).getByRole("button", { name: "Gerät anlegen" }),
    ).toBeInTheDocument();
  });
});

describe("Geräte", () => {
  const MIT_TOKEN = { ...geraet(), token: "geheim-123" };

  beforeEach(() => {
    vi.spyOn(api, "legeGeraetAn").mockResolvedValue(MIT_TOKEN);
    vi.spyOn(api, "stelleTokenAus").mockResolvedValue(MIT_TOKEN);
    vi.spyOn(api, "entferneGeraet").mockResolvedValue(undefined);
  });

  it("zeigt das Token genau einmal nach dem Anlegen", async () => {
    zeige("geraete");

    await userEvent.click(await screen.findByRole("button", { name: "Gerät anlegen" }));
    await userEvent.type(screen.getByLabelText("Name des Geräts"), "Spielkiste");
    await userEvent.click(screen.getByRole("button", { name: "Gerät anlegen" }));

    expect(api.legeGeraetAn).toHaveBeenCalledWith("Spielkiste");
    expect(await screen.findByLabelText("Token")).toHaveValue("geheim-123");
    expect(screen.getByLabelText("Adresse für das Gerät")).toHaveDisplayValue(
      /\/kinderzimmer$/,
    );
    expect(screen.getByText(/secrets\.h/)).toBeInTheDocument();
    expect(screen.getByText(/neu aufspielen/)).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Eingetragen, Karte schließen" }),
    );
    expect(screen.queryByLabelText("Token")).not.toBeInTheDocument();
  });

  it("zeigt Stand und stellt ein neues Token aus", async () => {
    daten({
      geraete: [
        geraet({
          zuletzt_gesehen: "2026-11-20T08:00:00Z",
          firmware: "0.1.0",
          stand_aktuell: false,
        }),
      ],
    });
    zeige("geraete");

    expect(
      await screen.findByText("übernimmt beim nächsten Abgleich"),
    ).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Spielkiste/ }));
    await userEvent.click(screen.getByRole("button", { name: "Neues Token …" }));

    // Ein neues Token macht das Geraet stumm, bis jemand neu flasht - das
    // darf kein Klick allein auslösen.
    expect(api.stelleTokenAus).not.toHaveBeenCalled();
    expect(screen.getByText(/meldet sich erst wieder/)).toBeInTheDocument();
    await userEvent.click(
      screen.getByRole("button", { name: "Ja, neues Token ausstellen" }),
    );

    expect(api.stelleTokenAus).toHaveBeenCalledWith("g1");
    expect(await screen.findByLabelText("Token")).toHaveValue("geheim-123");
  });

  it("entfernt ein Gerät erst nach Rückfrage", async () => {
    daten({ geraete: [geraet()] });
    zeige("geraete");

    await userEvent.click(await screen.findByRole("button", { name: /Spielkiste/ }));
    await userEvent.click(
      screen.getByRole("button", { name: "„Spielkiste“ entfernen …" }),
    );
    expect(api.entferneGeraet).not.toHaveBeenCalled();
    expect(screen.getByText(/darf sich danach nicht mehr melden/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Doch behalten" }));
    expect(api.entferneGeraet).not.toHaveBeenCalled();

    await userEvent.click(
      screen.getByRole("button", { name: "„Spielkiste“ entfernen …" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Ja, entfernen" }));
    expect(api.entferneGeraet).toHaveBeenCalledWith("g1");
  });

  it("kopiert Token und Adresse", async () => {
    const schreibe = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText: schreibe } });
    zeige("geraete");

    await userEvent.click(await screen.findByRole("button", { name: "Gerät anlegen" }));
    await userEvent.type(screen.getByLabelText("Name des Geräts"), "Spielkiste");
    await userEvent.click(screen.getByRole("button", { name: "Gerät anlegen" }));

    await userEvent.click(await screen.findByRole("button", { name: "Token kopieren" }));
    expect(schreibe).toHaveBeenCalledWith("geheim-123");
    expect(await screen.findByText("Kopiert")).toBeInTheDocument();
  });

  it("lässt nur Verwalter Geräte anlegen", async () => {
    daten({ geraete: [geraet({ stand_aktuell: true })] });
    zeige("geraete", OMA);

    expect(await screen.findByText("aktuell")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Gerät anlegen" }),
    ).not.toBeInTheDocument();
  });
});

describe("Tagebuch", () => {
  beforeEach(() => {
    vi.spyOn(api, "schreibeTagebuch").mockResolvedValue(notiz());
    vi.spyOn(api, "entferneTagebuch").mockResolvedValue(undefined);
  });

  it("erklärt beide leeren Hälften", async () => {
    zeige("tagebuch");

    expect(await screen.findByText("Noch nichts notiert")).toBeInTheDocument();
    expect(screen.getByText("Noch nichts gemeldet")).toBeInTheDocument();
  });

  it("schreibt eine Notiz", async () => {
    zeige("tagebuch");

    await userEvent.click(await screen.findByRole("button", { name: "Notiz schreiben" }));
    await userEvent.type(screen.getByLabelText("Was ist passiert?"), "Erstes Lachen");
    await userEvent.click(screen.getByRole("button", { name: "Notiz speichern" }));

    expect(api.schreibeTagebuch).toHaveBeenCalledWith(
      expect.objectContaining({ text: "Erstes Lachen" }),
    );
  });

  it("zeigt Notizen und Protokoll und löscht erst nach Rückfrage", async () => {
    daten({
      tagebuch: [notiz()],
      protokoll: [
        ereignis(),
        ereignis({ id: 2, text: "„Oma“ aufgelegt", zeitpunkt: null }),
      ],
    });
    zeige("tagebuch");

    expect(
      await screen.findByText("Hat gelacht, als Omas Stimme kam."),
    ).toBeInTheDocument();
    expect(screen.getByText("„Oma“ aufgelegt")).toBeInTheDocument();
    expect(screen.getByText("Zeit unbekannt")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Notiz vom .* löschen/ }));
    expect(api.entferneTagebuch).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Notiz löschen" }));
    expect(api.entferneTagebuch).toHaveBeenCalledWith("t1");
  });
});
