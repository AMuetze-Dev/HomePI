import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { alsDatum } from "./datum";
import { StaffelpilotSeite } from "./StaffelpilotSeite";

function staffel(rest: Partial<api.Staffel> = {}): api.Staffel {
  return {
    id: "s1",
    name: "Stadtliga C",
    altersklasse: "maenner",
    spielklasse: "3.Kreisliga (C)",
    saison: "26/27",
    spieltage: 0,
    sportgericht: "",
    aktiv: true,
    ...rest,
  };
}

function zeile(rest: Partial<api.SpielZeile> = {}): api.SpielZeile {
  return {
    id: "m1",
    dfbnet_id: "M-1",
    datum: "2026-09-13",
    heim: "SG Gittersee",
    gast: "SV Fortschritt",
    ergebnis: "2 : 1",
    abgehakt: false,
    offene_befunde: 1,
    kritische_befunde: 1,
    faellig: true,
    ...rest,
  };
}

function befund(rest: Partial<api.Befund> = {}): api.Befund {
  return {
    id: "b1",
    regel: "rote_karte",
    schwere: "kritisch",
    titel: "Feldverweis auf Dauer",
    text: "Feldverweis in Minute 71.",
    person: "Max Müller",
    mannschaft: "SG Gittersee",
    entscheidung: "offen",
    grund: "",
    weg: "kein",
    vorgang_id: null,
    ...rest,
  };
}

function spiel(rest: Partial<api.Spiel> = {}): api.Spiel {
  return {
    id: "m1",
    staffel_id: "s1",
    dfbnet_id: "M-1",
    datum: "2026-09-13",
    heim: "SG Gittersee",
    gast: "SV Fortschritt",
    ergebnis: "2 : 1",
    abgehakt: false,
    abgehakt_am: null,
    befunde: [befund()],
    ...rest,
  };
}

function uebersicht(rest: Partial<api.Zusammenfassung> = {}): api.Zusammenfassung {
  return {
    spiele: 1,
    offen: 1,
    abgehakt: 0,
    befunde_offen: 1,
    befunde_kritisch: 1,
    staffeln_aktiv: 1,
    vorgaenge_entwurf: 0,
    ...rest,
  };
}

/**
 * Rendert das Modul in einem bestimmten Bereich.
 *
 * Die Bereiche sind Adressen, keine Zustaende im Modul mehr - welcher gilt,
 * kommt von aussen. Der MemoryRouter ist noetig, weil das Modul fuer den
 * Sprung zwischen Bereichen navigiert (etwa vom leeren Zustand zu den
 * Staffeln).
 */
function zeige(unterseite = "uebersicht") {
  return render(
    <MemoryRouter initialEntries={[`/modul/staffelpilot/${unterseite}`]}>
      <StaffelpilotSeite unterseite={unterseite} />
    </MemoryRouter>,
  );
}

/**
 * Zeigt die Adresse als Text an.
 *
 * Fuer die Weiche zur Einrichtung: sie navigiert, und ob sie das tut, steht
 * in der Adresse -- nicht in der Flaeche, die diese Datei von Hand setzt.
 */
function Adresse() {
  return <span>{useLocation().pathname}</span>;
}

/** Eine Anlage, bei der noch etwas fehlt. */
function nichtEingerichtet(rest: Partial<api.Einrichtungsstand> = {}) {
  vi.spyOn(api, "ladeEinrichtung").mockResolvedValue({
    schritt: "zugang",
    zugang: false,
    staffeln: 0,
    erledigt: false,
    schluessel_vorhanden: true,
    ...rest,
  });
}

function mitDaten(
  staffeln: api.Staffel[] = [staffel()],
  spiele: api.SpielZeile[] = [zeile()],
  zusammenfassung = uebersicht(),
) {
  vi.spyOn(api, "ladeStaffeln").mockResolvedValue(staffeln);
  vi.spyOn(api, "ladeWarteschlange").mockResolvedValue(spiele);
  vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue(zusammenfassung);
}

beforeEach(() => {
  vi.spyOn(api, "ladeSpiel").mockResolvedValue(spiel());
  vi.spyOn(api, "entscheide").mockResolvedValue(befund({ entscheidung: "kenntnis" }));
  vi.spyOn(api, "hakeAb").mockResolvedValue(spiel({ abgehakt: true }));
  vi.spyOn(api, "loeseHaken").mockResolvedValue(spiel());
  vi.spyOn(api, "legeStaffelAn").mockResolvedValue(staffel());
  vi.spyOn(api, "ladeEinstellungen").mockResolvedValue({
    staffelleiter: "",
    verband: "",
    absender: "",
    pruefzeitraum_tage: 30,
    frist_tage: 14,
    uebertragung_pausiert: true,
    browser_sichtbar: false,
    beispieldaten: false,
    einrichtung_erledigt: true,
    folgesatz: "",
    vorgabe_folgesatz: "",
  });
  // Eingerichtet ist der Normalfall dieser Datei. Sonst schickte die Weiche
  // jeden Test in die Einrichtung, und geprueft waere ueberall dasselbe.
  vi.spyOn(api, "ladeEinrichtung").mockResolvedValue({
    schritt: "fertig",
    zugang: true,
    staffeln: 1,
    erledigt: true,
    schluessel_vorhanden: true,
  });
  vi.spyOn(api, "ladeVorgaenge").mockResolvedValue([]);
  vi.spyOn(api, "ladeMannschaften").mockResolvedValue([]);
  vi.spyOn(api, "ladeRegeln").mockResolvedValue([]);
  vi.spyOn(api, "ladeAlleBefunde").mockResolvedValue([]);
  vi.spyOn(api, "ladeErgebnisse").mockResolvedValue({
    befunde: 0,
    offen: 0,
    spiele: 0,
    abgehakt: 0,
    ohne_befund: 0,
    vorgaenge: 0,
    nach_schwere: [],
    nach_regel: [],
    nach_mannschaft: [],
    nach_monat: [],
  });
  vi.spyOn(api, "ladeOffenenAuftrag").mockResolvedValue(null);
  vi.spyOn(api, "ladeAuftraege").mockResolvedValue([]);
  vi.spyOn(api, "ladeUebertragung").mockResolvedValue({
    pausiert: true,
    offen: 0,
    laeuft: 0,
    fertig: 0,
    fehler: 0,
    selbst: 0,
    fehlerhafte: [],
  });
  vi.spyOn(api, "ladeZugang").mockResolvedValue({
    gespeichert: false,
    benutzer: "",
    schluessel_vorhanden: true,
  });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Datum", () => {
  it("wird deutsch geschrieben", () => {
    expect(alsDatum("2026-09-13")).toBe("13.09.2026");
  });

  it("bleibt unveraendert, wenn es nicht wie ein Datum aussieht", () => {
    expect(alsDatum("irgendwas")).toBe("irgendwas");
  });
});

describe("StaffelPilot — die vier Zustände", () => {
  it("zeigt beim Laden einen Platzhalter statt eines Sprungs", () => {
    vi.spyOn(api, "ladeStaffeln").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "ladeWarteschlange").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "ladeZusammenfassung").mockReturnValue(new Promise(() => {}));

    zeige();

    expect(screen.getByRole("status", { name: /geladen/i })).toBeInTheDocument();
  });

  it("zeigt die Meldung des Backends wörtlich, wenn das Laden scheitert", async () => {
    vi.spyOn(api, "ladeStaffeln").mockRejectedValue(
      new ApiError("Die Datenbank antwortet nicht", 503),
    );
    vi.spyOn(api, "ladeWarteschlange").mockResolvedValue([]);
    vi.spyOn(api, "ladeZusammenfassung").mockResolvedValue(uebersicht());

    zeige();

    expect(await screen.findByText("Die Datenbank antwortet nicht")).toBeInTheDocument();
  });

  it("sagt ohne Staffel schon auf der Übersicht, was zu tun ist", async () => {
    // Wer das Programm zum ersten Mal aufmacht, landet hier - und soll nicht
    // erst eine Fläche suchen müssen.
    mitDaten(
      [],
      [],
      uebersicht({
        spiele: 0,
        offen: 0,
        befunde_offen: 0,
        befunde_kritisch: 0,
        staffeln_aktiv: 0,
      }),
    );

    zeige();

    expect(await screen.findByText(/keine aktive staffel/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Staffeln verwalten" }),
    ).toBeInTheDocument();
  });

  it("und auch in der Spielprüfung", async () => {
    mitDaten([], [], uebersicht({ staffeln_aktiv: 0 }));

    zeige("spiele");

    expect(await screen.findByText(/noch keine staffel angelegt/i)).toBeInTheDocument();
  });

  it("sagt mit Staffel, aber ohne Spiele, woher die Berichte kommen", async () => {
    mitDaten([staffel()], []);

    zeige("spiele");

    expect(await screen.findByText(/keine spielberichte/i)).toBeInTheDocument();
    expect(screen.getByText(/POST \/staffelpilot\/import/)).toBeInTheDocument();
  });

  it("zeigt gefüllt die Paarung und die Zähler", async () => {
    mitDaten();

    zeige("spiele");

    expect(await screen.findByText("SG Gittersee – SV Fortschritt")).toBeInTheDocument();
    expect(screen.getByText("1 kritisch")).toBeInTheDocument();
  });

  it("zeigt auf der Startseite, was wartet, und die Wege", async () => {
    // Seit dem 30.11.2026 eine Startseite: eine Zeile zum Stand, darunter
    // die Wege. Die Zahlenreihe steht in der Spielprüfung und der Statistik.
    mitDaten();

    zeige();

    expect(await screen.findByRole("list", { name: "Wohin" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /warte/ })).toBeInTheDocument();
  });
});

describe("Ein Spielbericht", () => {
  it("klappt auf und zeigt seine Befunde", async () => {
    mitDaten();
    zeige("spiele");
    const kopf = await screen.findByRole("button", {
      name: /SG Gittersee – SV Fortschritt/,
    });

    await userEvent.click(kopf);

    expect(await screen.findByText("Feldverweis auf Dauer")).toBeInTheDocument();
    expect(screen.getByText("Feldverweis in Minute 71.")).toBeInTheDocument();
  });

  it("klappt beim zweiten Klick wieder zu", async () => {
    mitDaten();
    zeige("spiele");
    const kopf = await screen.findByRole("button", { name: /SG Gittersee/ });
    await userEvent.click(kopf);
    await screen.findByText("Feldverweis auf Dauer");

    await userEvent.click(kopf);

    await waitFor(() =>
      expect(screen.queryByText("Feldverweis auf Dauer")).not.toBeInTheDocument(),
    );
  });

  it("sagt, dass nichts zu tun ist, wenn der Bericht sauber ist", async () => {
    mitDaten([staffel()], [zeile({ offene_befunde: 0, kritische_befunde: 0 })]);
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(spiel({ befunde: [] }));
    zeige("spiele");

    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    expect(await screen.findByText(/keine befunde/i)).toBeInTheDocument();
  });
});

describe("Einen Befund entscheiden", () => {
  it("nimmt ihn zur Kenntnis", async () => {
    mitDaten();
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    await userEvent.click(
      await screen.findByRole("button", { name: "Zur Kenntnis genommen" }),
    );

    expect(api.entscheide).toHaveBeenCalledWith("b1", "kenntnis", "");
  });

  it("fragt beim Verwerfen erst nach dem Grund", async () => {
    mitDaten();
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    await userEvent.click(await screen.findByRole("button", { name: "Kein Verstoß" }));

    expect(screen.getByRole("textbox", { name: /warum/i })).toBeInTheDocument();
    expect(api.entscheide).not.toHaveBeenCalled();
  });

  it("schickt den Grund mit", async () => {
    mitDaten();
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Kein Verstoß" }));

    await userEvent.type(
      screen.getByRole("textbox", { name: /warum/i }),
      "Spieler war spielberechtigt",
    );
    await userEvent.click(screen.getByRole("button", { name: "Verwerfen" }));

    expect(api.entscheide).toHaveBeenCalledWith(
      "b1",
      "verworfen",
      "Spieler war spielberechtigt",
    );
  });

  it("behält die Eingabe, wenn das Verwerfen scheitert", async () => {
    mitDaten();
    vi.spyOn(api, "entscheide").mockRejectedValue(
      new ApiError("Zum Verwerfen eines Befundes gehört eine Begründung", 422),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Kein Verstoß" }));
    const feld = screen.getByRole("textbox", { name: /warum/i });
    await userEvent.type(feld, "halber Satz");

    await userEvent.click(screen.getByRole("button", { name: "Verwerfen" }));

    expect(
      await screen.findByText("Zum Verwerfen eines Befundes gehört eine Begründung"),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /warum/i })).toHaveValue("halber Satz");
  });

  it("zeigt eine getroffene Entscheidung samt Grund", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({
        befunde: [befund({ entscheidung: "verworfen", grund: "war spielberechtigt" })],
      }),
    );
    zeige("spiele");

    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    expect(await screen.findByText(/Verworfen: war spielberechtigt/)).toBeInTheDocument();
  });
});

describe("Abhaken", () => {
  it("hakt ab", async () => {
    mitDaten([staffel()], [zeile({ offene_befunde: 0, kritische_befunde: 0 })]);
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    await userEvent.click(await screen.findByRole("button", { name: "Abhaken" }));

    expect(api.hakeAb).toHaveBeenCalledWith("m1");
  });

  it("zeigt die Meldung des Backends, wenn noch Befunde offen sind", async () => {
    mitDaten();
    vi.spyOn(api, "hakeAb").mockRejectedValue(
      new ApiError("1 Befund braucht noch eine Entscheidung", 409),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    await userEvent.click(await screen.findByRole("button", { name: "Abhaken" }));

    // Gezielt die Meldung, nicht die Standzeile darunter: derselbe Satz
    // steht bewusst an beiden Stellen - einmal als Antwort auf den Klick,
    // einmal als dauerhafter Stand.
    const meldung = await screen.findByRole("alert");
    expect(meldung).toHaveTextContent("1 Befund braucht noch eine Entscheidung");
    // Die Liste bleibt stehen - ein Fehler bei einer Aktion tauscht sie nicht
    // gegen eine Fehlerseite aus.
    expect(screen.getByRole("list", { name: "Spielberichte" })).toBeInTheDocument();
  });

  it("löst den Haken wieder", async () => {
    mitDaten(
      [staffel()],
      [zeile({ abgehakt: true, offene_befunde: 0, kritische_befunde: 0 })],
    );
    zeige("spiele");
    await userEvent.click(await screen.findByRole("button", { name: /SG Gittersee/ }));

    await userEvent.click(await screen.findByRole("button", { name: "Haken entfernen" }));

    expect(api.loeseHaken).toHaveBeenCalledWith("m1");
  });
});

describe("Staffeln", () => {
  it("legt eine an und leert das Formular", async () => {
    mitDaten();
    zeige("staffeln");
    await userEvent.click(await screen.findByRole("button", { name: "Staffel anlegen" }));

    await userEvent.type(
      screen.getByRole("textbox", { name: "Name" }),
      "Ü35 1. Stadtklasse",
    );
    await userEvent.type(
      screen.getByRole("textbox", { name: "Spielklasse" }),
      "1.Kreisklasse",
    );
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(api.legeStaffelAn).toHaveBeenCalledWith({
      name: "Ü35 1. Stadtklasse",
      altersklasse: "maenner",
      spielklasse: "1.Kreisklasse",
      saison: "",
      spieltage: 0,
    });
    await waitFor(() =>
      expect(screen.queryByRole("textbox", { name: "Name" })).not.toBeInTheDocument(),
    );
  });

  it("behält die Eingabe, wenn das Anlegen scheitert", async () => {
    mitDaten();
    vi.spyOn(api, "legeStaffelAn").mockRejectedValue(
      new ApiError("Eine Staffel namens 'Stadtliga C' gibt es bereits", 409),
    );
    zeige("staffeln");
    await userEvent.click(await screen.findByRole("button", { name: "Staffel anlegen" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Name" }), "Stadtliga C");
    await userEvent.type(
      screen.getByRole("textbox", { name: "Spielklasse" }),
      "3.Kreisliga (C)",
    );

    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(
      await screen.findByText("Eine Staffel namens 'Stadtliga C' gibt es bereits"),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveValue("Stadtliga C");
  });

  it("bietet den Filter erst ab zwei Staffeln an", async () => {
    mitDaten();
    zeige("spiele");
    await screen.findByText("SG Gittersee – SV Fortschritt");

    expect(screen.queryByRole("combobox", { name: "Staffel" })).not.toBeInTheDocument();
  });

  it("filtert nach Staffel", async () => {
    mitDaten([staffel(), staffel({ id: "s2", name: "Ü35 1. Stadtklasse" })]);
    zeige("spiele");
    const filter = await screen.findByRole("combobox", { name: "Staffel" });

    await userEvent.selectOptions(filter, "s2");

    await waitFor(() =>
      expect(api.ladeWarteschlange).toHaveBeenLastCalledWith(
        "s2",
        expect.anything(),
        false,
      ),
    );
  });
});

describe("Die Bereiche", () => {
  it("zeigen ohne Bereich in der Adresse die Übersicht", async () => {
    // Die Fläche, die man morgens aufmacht. Welcher Bereich das ist, sagt
    // die Reihenfolge im Register - hier wird nur geprüft, dass das Modul
    // ohne Angabe nicht leer bleibt.
    mitDaten();
    render(
      <MemoryRouter>
        <StaffelpilotSeite />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("list", { name: "Wohin" })).toBeInTheDocument();
  });

  it("führen zu den Vorgängen", async () => {
    mitDaten();
    zeige("vorgaenge");

    expect(await screen.findByText("Keine Vorgänge")).toBeInTheDocument();
  });

  it("führen zu den Einstellungen", async () => {
    mitDaten();
    zeige("einstellungen");

    expect(await screen.findByLabelText(/Staffelleiter/)).toBeInTheDocument();
  });

  it("führen zu den Staffeln, und die Mannschaften stehen dort", async () => {
    // Eine Staffel wird einmal im Jahr eingerichtet, und dazu gehört, wer
    // darin spielt. Zwei Flächen dafür wären ein Weg zu viel.
    mitDaten();
    zeige("staffeln");
    await userEvent.click(await screen.findByRole("button", { name: /Stadtliga C/ }));

    expect(
      await screen.findByRole("heading", { name: "Mannschaften" }),
    ).toBeInTheDocument();
  });
});

describe("Aus einem Befund einen Entwurf machen", () => {
  it("bietet nichts an, wenn der Prüflauf keinen Weg gemeldet hat", async () => {
    // Die meisten Befunde sind Hinweise. Fuer sie einen Knopf anzubieten
    // hiesse, Arbeit vorzuschlagen, die es nicht gibt.
    mitDaten();
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    await screen.findByText("Feldverweis auf Dauer");
    expect(screen.queryByRole("button", { name: /entwerfen/ })).not.toBeInTheDocument();
  });

  it("bietet die Mahnung an, wenn der Weg dorthin führt", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ weg: "mahnung" })] }),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    expect(
      await screen.findByRole("button", { name: "Mahnung entwerfen" }),
    ).toBeInTheDocument();
  });

  it("legt den Entwurf an", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ weg: "sportgericht" })] }),
    );
    const anlegen = vi.spyOn(api, "legeVorgangAn").mockResolvedValue({
      id: "v1",
      befund_id: "b1",
      art: "sportgericht",
      verein: "SG Gittersee",
      betroffener: "Max Müller",
      betreff: "Antrag",
      zustand: "entwurf",
      grund: "",
      empfaenger: "",
      text: "",
      versandt_am: null,
      spiel_id: "m1",
      dfbnet_aktenzeichen: "",
      anlagen: "",
      hinweis: "",
    });
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    await userEvent.click(
      await screen.findByRole("button", { name: "Antrag entwerfen" }),
    );

    await waitFor(() => expect(anlegen).toHaveBeenCalledWith("b1"));
  });

  it("zeigt statt des Knopfes, dass der Entwurf schon steht", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ weg: "mahnung", vorgang_id: "v1" })] }),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    expect(await screen.findByText(/Entwurf angelegt/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /entwerfen/ })).not.toBeInTheDocument();
  });
});

describe("Nur fällige", () => {
  it("fragt die Warteschlange gefiltert ab", async () => {
    // Der haeufigste Handgriff am Montag: was ist seit dem Wochenende faellig.
    mitDaten();
    zeige("spiele");
    await screen.findByText("SG Gittersee – SV Fortschritt");

    await userEvent.click(screen.getByRole("radio", { name: "Nur fällige" }));

    await waitFor(() =>
      expect(api.ladeWarteschlange).toHaveBeenLastCalledWith(
        undefined,
        expect.anything(),
        true,
      ),
    );
  });

  it("markiert ein Spiel außerhalb des Prüfzeitraums", async () => {
    mitDaten([staffel()], [zeile({ faellig: false })]);
    zeige("spiele");

    expect(await screen.findByText("außerhalb des Prüfzeitraums")).toBeInTheDocument();
  });

  it("markiert ein abgehaktes Spiel nicht zusätzlich", async () => {
    // Zwei Etiketten fuer denselben Umstand sind eines zu viel: abgehakt
    // heisst erledigt, und dann ist der Zeitraum keine Auskunft mehr.
    mitDaten([staffel()], [zeile({ faellig: false, abgehakt: true })]);
    zeige("spiele");

    const liste = await screen.findByRole("list", { name: "Spielberichte" });
    expect(within(liste).getByText("abgehakt")).toBeInTheDocument();
    expect(
      within(liste).queryByText("außerhalb des Prüfzeitraums"),
    ).not.toBeInTheDocument();
  });

  it("führt zu den Regeln", async () => {
    mitDaten();
    zeige("regeln");

    expect(await screen.findByText("Noch keine Regeln")).toBeInTheDocument();
  });

  it("führt zum Leitfaden", async () => {
    mitDaten();
    zeige("leitfaden");

    expect(await screen.findByRole("heading", { name: "Leitfaden" })).toBeInTheDocument();
  });
});

describe("Eine Entscheidung zurücknehmen", () => {
  it("bietet es am entschiedenen Befund an", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ entscheidung: "kenntnis" })] }),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    expect(
      await screen.findByRole("button", { name: "Zurücknehmen" }),
    ).toBeInTheDocument();
  });

  it("bietet es am offenen Befund nicht an", async () => {
    mitDaten();
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    await screen.findByText("Feldverweis auf Dauer");
    expect(
      screen.queryByRole("button", { name: "Zurücknehmen" }),
    ).not.toBeInTheDocument();
  });

  it("nimmt zurück", async () => {
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ entscheidung: "verworfen", grund: "kein Verstoß" })] }),
    );
    const zurueck = vi.spyOn(api, "nimmEntscheidungZurueck").mockResolvedValue(befund());
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    await userEvent.click(await screen.findByRole("button", { name: "Zurücknehmen" }));

    await waitFor(() => expect(zurueck).toHaveBeenCalledWith("b1"));
  });

  it("zeigt die Meldung, wenn schon ein Schreiben hinaus ist", async () => {
    // Der Verein hat es. Ein Befund, der hier wieder "offen" heisst, waere
    // eine Akte, die dem widerspricht.
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(
      spiel({ befunde: [befund({ entscheidung: "kenntnis", vorgang_id: "v1" })] }),
    );
    vi.spyOn(api, "nimmEntscheidungZurueck").mockRejectedValue(
      new ApiError("Zu diesem Befund ist ein Schreiben versandt.", 409),
    );
    zeige("spiele");
    await userEvent.click(await screen.findByText("SG Gittersee – SV Fortschritt"));

    await userEvent.click(await screen.findByRole("button", { name: "Zurücknehmen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/Schreiben versandt/);
  });
});

describe("Die später ergänzten Bereiche", () => {
  it("führen zur Statistik", async () => {
    mitDaten();
    zeige("statistik");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Statistik" }),
    ).toBeInTheDocument();
  });

  it("führen von der alten Adresse der Ergebnisse zur Statistik", async () => {
    mitDaten();
    zeige("ergebnisse");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Statistik" }),
    ).toBeInTheDocument();
  });

  it("führen zum DFBnet-Zugang in den Einstellungen", async () => {
    mitDaten();
    zeige("zugang");

    expect(
      await screen.findByRole("heading", { name: "DFBnet-Zugang" }),
    ).toBeInTheDocument();
    expect(await screen.findByLabelText(/Staffelleiter/)).toBeInTheDocument();
  });

  it("führen zu den Regeldateien unter den Regeln", async () => {
    mitDaten();
    vi.spyOn(api, "ladeRegeln").mockResolvedValue([]);
    vi.spyOn(api, "ladeRegeldateien").mockResolvedValue([]);
    zeige("regeldateien");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Regeln" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "Regeldateien" }),
    ).toBeInTheDocument();
  });

  it("führen zum Prüflauf", async () => {
    mitDaten();
    zeige("prueflauf");

    expect(
      await screen.findByRole("button", { name: "Prüflauf anfordern" }),
    ).toBeInTheDocument();
  });

  it("zeigen den Zugang in den Einstellungen", async () => {
    mitDaten();
    zeige("einstellungen");

    await screen.findByLabelText(/Staffelleiter/);
    expect(
      await screen.findByRole("heading", { name: "DFBnet-Zugang" }),
    ).toBeInTheDocument();
  });
});

describe("Die Weiche zur Einrichtung", () => {
  it("führt von der Übersicht aus hinein, solange etwas fehlt", async () => {
    // Vorher stand dort "keine Spielberichte" und gemeint war "nicht
    // eingerichtet". Das ist der Unterschied zwischen einer Anwendung, die
    // nichts zu tun hat, und einer, die noch nichts tun kann.
    //
    // Geprueft wird die Adresse und nicht die Flaeche: welcher Bereich gilt,
    // entscheidet die Huelle aus der Adresse -- hier steht nur, dass der Weg
    // dorthin zeigt.
    nichtEingerichtet();
    mitDaten();

    render(
      <MemoryRouter initialEntries={["/modul/staffelpilot/uebersicht"]}>
        <StaffelpilotSeite unterseite="uebersicht" />
        <Adresse />
      </MemoryRouter>,
    );

    expect(await screen.findByText("/modul/staffelpilot/einrichten")).toBeInTheDocument();
  });

  it("lässt jeden anderen Bereich in Ruhe", async () => {
    // Wer einen Bereich ansteuert, wollte dorthin. Ein Weg, der jeden Aufruf
    // abfängt, ist eine Falle.
    nichtEingerichtet();
    mitDaten();

    zeige("staffeln");

    // Der Bereich traegt seinen Titel selbst (level 1) - darunter steht mit
    // "Staffel anlegen" eine zweite Ueberschrift, die ebenfalls auf /Staffel/
    // passt. Gemeint ist hier die Flaeche, also die erste Ebene.
    expect(
      await screen.findByRole("heading", { level: 1, name: "Staffeln" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("list", { name: /Schritte der Einrichtung/ }),
    ).not.toBeInTheDocument();
  });
});

describe("Der Kopf der Spielprüfung", () => {
  it("sagt neben dem Titel, wie viel ansteht", async () => {
    // Die Frage, mit der man die Fläche aufmacht. Sie stand vorher nur auf
    // der Übersicht, also eine Fläche weiter weg.
    mitDaten(
      [staffel()],
      [
        zeile({ id: "m1", faellig: true }),
        zeile({ id: "m2", faellig: false }),
        zeile({ id: "m3", abgehakt: true }),
      ],
    );
    zeige("spiele");

    expect(
      await screen.findByRole("heading", { level: 1, name: "Spielprüfung" }),
    ).toBeInTheDocument();
    expect(screen.getByText("2 Berichte warten · 1 fällig")).toBeInTheDocument();
  });

  it("zählt im Singular, wenn es einer ist", async () => {
    mitDaten([staffel()], [zeile()]);
    zeige("spiele");

    expect(await screen.findByText("1 Bericht wartet · 1 fällig")).toBeInTheDocument();
  });

  it("zählt gar nicht, solange nichts da ist", async () => {
    mitDaten([staffel()], []);
    zeige("spiele");

    await screen.findByRole("heading", { level: 1, name: "Spielprüfung" });

    expect(screen.queryByText(/Berichte warten/)).not.toBeInTheDocument();
  });

  it("stellt den Staffelfilter neben die anderen Filter", async () => {
    // Er stand vorher als eigene Karte zwischen Titel und Liste - eine
    // Fläche für ein Auswahlfeld.
    mitDaten([staffel(), staffel({ id: "s2", name: "1. Kreisklasse" })]);
    zeige("spiele");

    const wahl = await screen.findByRole("combobox", { name: "Staffel" });

    expect(wahl).toBeInTheDocument();
    expect(screen.getByRole("radiogroup", { name: "Welche Spiele" })).toBeInTheDocument();
  });
});

describe("Eine Zeile der Spielprüfung", () => {
  it("nennt den Stand in Worten, nicht nur in der Farbe", async () => {
    mitDaten([staffel()], [zeile({ faellig: true, kritische_befunde: 0 })]);
    zeige("spiele");

    const liste = await screen.findByRole("list", { name: "Spielberichte" });

    expect(within(liste).getByText("fällig")).toBeInTheDocument();
    expect(within(liste).getByText("1 offen")).toBeInTheDocument();
  });

  it("sagt es, wenn ein Bericht sauber ist", async () => {
    // Eine leere Zelle liest sich wie ein fehlender Wert.
    mitDaten([staffel()], [zeile({ offene_befunde: 0, kritische_befunde: 0 })]);
    zeige("spiele");

    const liste = await screen.findByRole("list", { name: "Spielberichte" });

    expect(within(liste).getByText("ohne Befund")).toBeInTheDocument();
  });

  it("klappt den Bericht unter der Zeile auf, statt wegzuführen", async () => {
    // Ein Staffelleiter arbeitet die Liste von oben nach unten ab. Jeder
    // Sprung auf eine eigene Seite kostet den Platz in der Liste.
    mitDaten();
    vi.spyOn(api, "ladeSpiel").mockResolvedValue(spiel());
    zeige("spiele");

    const reihe = await screen.findByRole("button", { name: /SG Gittersee/ });
    expect(reihe).toHaveAttribute("aria-expanded", "false");

    await userEvent.click(reihe);

    expect(await screen.findByRole("list", { name: "Befunde" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /SG Gittersee/ })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });
});

describe("Schwere und Stand in derselben Zelle", () => {
  it("nennt bei einem kritischen Befund auch, wie viele offen sind", async () => {
    // Zwischendurch stand hier nur das eine von beiden. Bei einem kritischen
    // Befund verschwand damit die Auskunft, ob er schon entschieden ist -
    // also genau die Frage, mit der man die Zeile ansieht.
    mitDaten([staffel()], [zeile({ kritische_befunde: 1, offene_befunde: 2 })]);
    zeige("spiele");

    const liste = await screen.findByRole("list", { name: "Spielberichte" });

    expect(within(liste).getByText("1 kritisch")).toBeInTheDocument();
    expect(within(liste).getByText("2 offen")).toBeInTheDocument();
  });

  it("lässt den Stand weg, wenn alles entschieden ist", async () => {
    mitDaten([staffel()], [zeile({ kritische_befunde: 1, offene_befunde: 0 })]);
    zeige("spiele");

    const liste = await screen.findByRole("list", { name: "Spielberichte" });

    expect(within(liste).getByText("1 kritisch")).toBeInTheDocument();
    expect(within(liste).queryByText(/offen/)).not.toBeInTheDocument();
    expect(within(liste).queryByText("ohne Befund")).not.toBeInTheDocument();
  });
});
