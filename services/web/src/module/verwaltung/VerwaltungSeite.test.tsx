import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { TESTBENUTZER, mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import type { Artefakt, Konto, KontoAngelegt } from "./api";
import { VerwaltungSeite } from "./VerwaltungSeite";

afterEach(() => {
  vi.restoreAllMocks();
});

function konto(rest: Partial<Konto> = {}): Konto {
  return {
    id: "22222222-2222-4222-8222-222222222222",
    name: "gast",
    anzeigename: "Gast",
    aktiv: true,
    rechte: {},
    angelegt: null,
    verwalter: false,
    passwort_wechseln: false,
    ...rest,
  };
}

function angelegt(rest: Partial<KontoAngelegt> = {}): KontoAngelegt {
  return { ...konto(), startpasswort: "abcd-efgh-ijkl-mnop", ...rest };
}

const ICH = konto({
  id: TESTBENUTZER.id,
  name: "pruefer",
  anzeigename: "Prüfer",
  rechte: { verwaltung: "verwalter" },
  verwalter: true,
});

const ARTEFAKTE: Artefakt[] = [
  { id: "geraete", titel: "Geräte", zugang: "geschuetzt" },
  { id: "verwaltung", titel: "Verwaltung", zugang: "geschuetzt" },
];

function zeige(konten: Konto[] = [ICH, konto()], artefakte = ARTEFAKTE) {
  vi.spyOn(api, "ladeKonten").mockResolvedValue(konten);
  vi.spyOn(api, "ladeArtefakte").mockResolvedValue(artefakte);
  render(mitAnmeldung(<VerwaltungSeite />));
}

/**
 * Die Zeile eines Kontos aufklappen - dort stehen Rechte und Handlungen.
 *
 * Vorher trug jede Karte drei Knoepfe und einen Rechteblock. Bei zwanzig
 * Konten war das eine Wand, durch die man den gesuchten Namen nicht mehr sah.
 */
async function zeileOeffnen(anzeigename = "Gast") {
  await userEvent.click(
    await screen.findByRole("button", { name: new RegExp(`^${anzeigename}`) }),
  );
}

/** Das Anlegeformular steht erst auf Knopfdruck da. */
async function anlegenOeffnen() {
  await userEvent.click(await screen.findByRole("button", { name: "Konto anlegen" }));
}

describe("Verwaltungsseite", () => {
  it("zeigt zuerst einen Ladehinweis", () => {
    vi.spyOn(api, "ladeKonten").mockReturnValue(new Promise(() => {}));
    vi.spyOn(api, "ladeArtefakte").mockReturnValue(new Promise(() => {}));
    render(mitAnmeldung(<VerwaltungSeite />));

    expect(screen.getAllByRole("status").length).toBeGreaterThan(0);
  });

  it("öffnet das Anlegeformular über der Liste und setzt den Fokus hinein", async () => {
    // Es ging bisher UNTER der Kontenliste auf. Bei zwanzig Konten lag es
    // außer Sicht, und der Klick auf „Konto anlegen" schien nichts zu tun.
    zeige();
    const knopf = await screen.findByRole("button", { name: "Konto anlegen" });
    expect(knopf).toHaveAttribute("aria-expanded", "false");

    await userEvent.click(knopf);

    const formular = screen.getByRole("region", { name: "Konto anlegen" });
    const liste = screen.getByRole("list", { name: "Konten" });
    expect(
      formular.compareDocumentPosition(liste) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.getByLabelText("Benutzername")).toHaveFocus();
  });

  it("listet die Konten", async () => {
    zeige();

    const liste = await screen.findByRole("list", { name: "Konten" });

    expect(within(liste).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText("pruefer")).toBeInTheDocument();
    expect(screen.getByText("gast")).toBeInTheDocument();
  });

  it("kennzeichnet ein noch nicht gewechseltes Startpasswort", async () => {
    // Bis es ersetzt ist, kommt das Konto an keine Anwendung - das soll man
    // sehen, ohne es ausprobieren zu muessen.
    zeige([ICH, konto({ passwort_wechseln: true })]);

    const liste = await screen.findByRole("list", { name: "Konten" });
    expect(within(liste).getByText("Startpasswort")).toBeInTheDocument();

    // Warum das zaehlt, steht in der offenen Zeile - das Etikett allein
    // sagt, DASS etwas ist, nicht was daraus folgt.
    await zeileOeffnen();
    expect(screen.getByText(/an keine Anwendung/)).toBeInTheDocument();
  });

  it("weist Verwalter und Sperren aus", async () => {
    zeige([ICH, konto({ aktiv: false })]);

    // In der Liste, nicht in den Kennzahlen darueber - dort steht das Wort
    // ebenfalls, meint aber etwas anderes.
    const liste = await screen.findByRole("list", { name: "Konten" });

    expect(within(liste).getByText("Verwalter")).toBeInTheDocument();
    expect(within(liste).getByText("Gesperrt")).toBeInTheDocument();
  });

  it("markiert das eigene Konto", async () => {
    // Damit beim Sperren klar ist, warum der Knopf nicht geht.
    zeige();

    expect(await screen.findByText("Du")).toBeInTheDocument();
  });

  it("schaltet Sperren und Löschen am eigenen Konto ab", async () => {
    // Ein Fehlgriff am eigenen Konto ließe sich nicht zurücknehmen.
    zeige();

    await zeileOeffnen("Prüfer");

    expect(screen.getByRole("button", { name: /pruefer sperren/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /pruefer löschen/ })).toBeDisabled();
  });

  it("sperrt ein fremdes Konto", async () => {
    const setzen = vi.spyOn(api, "setzeAktiv").mockResolvedValue(konto({ aktiv: false }));
    zeige();

    await zeileOeffnen();
    await userEvent.click(screen.getByRole("button", { name: /gast sperren/ }));

    expect(setzen).toHaveBeenCalledWith(konto().id, false);
  });

  it("löscht ein fremdes Konto", async () => {
    const loeschen = vi.spyOn(api, "loescheKonto").mockResolvedValue(undefined);
    zeige();

    await zeileOeffnen();
    await userEvent.click(screen.getByRole("button", { name: /gast löschen/ }));

    expect(loeschen).toHaveBeenCalledWith(konto().id);
  });

  it("zeigt die Meldung des Backends, statt sie zu verschlucken", async () => {
    vi.spyOn(api, "loescheKonto").mockRejectedValue(
      new ApiError("Löschen geht nicht am eigenen Konto.", 409),
    );
    zeige();

    await zeileOeffnen();
    await userEvent.click(screen.getByRole("button", { name: /gast löschen/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/eigenen Konto/);
  });

  it("meldet, wenn die Konten nicht abrufbar sind", async () => {
    vi.spyOn(api, "ladeKonten").mockRejectedValue(new ApiError("Gateway weg", 503));
    vi.spyOn(api, "ladeArtefakte").mockResolvedValue(ARTEFAKTE);
    render(mitAnmeldung(<VerwaltungSeite />));

    expect(await screen.findByText(/Gateway weg/)).toBeInTheDocument();
  });

  it("zeigt im Erstzustand, was als Nächstes zu tun ist", async () => {
    zeige([]);

    expect(await screen.findByText(/erste an/)).toBeInTheDocument();
  });

  describe("Rechte", () => {
    async function oeffneRechte(anzeigename = "Gast") {
      zeige();
      await zeileOeffnen(anzeigename);
    }

    it("bietet je Artefakt eine Rolle an", async () => {
      await oeffneRechte();

      const feld = screen.getByLabelText("Geräte");
      expect(feld).toHaveValue("-");
      expect(within(feld as HTMLSelectElement).getAllByRole("option")).toHaveLength(4);
    });

    it("nennt die Rollen beim Namen dessen, was man damit tut, und erklärt sie", async () => {
      // "leser / nutzer / verwalter" ist die Sprache der Datenbank. Im
      // Rundgang am 03.12.2026 stand das so in der Auswahl, ohne ein Wort dazu.
      await oeffneRechte();

      const feld = screen.getByLabelText("Geräte");
      expect(
        within(feld)
          .getAllByRole("option")
          .map((o) => o.textContent),
      ).toEqual(["kein Recht", "Ansehen", "Benutzen", "Verwalten"]);
      expect(screen.getByText(/Ansehen heißt nur lesen/)).toBeInTheDocument();
    });

    it("setzt ein Recht", async () => {
      const setzen = vi.spyOn(api, "setzeRecht").mockResolvedValue(konto());
      await oeffneRechte();

      await userEvent.selectOptions(screen.getByLabelText("Geräte"), "nutzer");

      expect(setzen).toHaveBeenCalledWith(konto().id, "geraete", "nutzer");
    });

    it("entzieht ein Recht", async () => {
      const entziehen = vi.spyOn(api, "entzieheRecht").mockResolvedValue(konto());
      vi.spyOn(api, "ladeKonten").mockResolvedValue([
        ICH,
        konto({ rechte: { geraete: "nutzer" } }),
      ]);
      vi.spyOn(api, "ladeArtefakte").mockResolvedValue(ARTEFAKTE);
      render(mitAnmeldung(<VerwaltungSeite />));
      await zeileOeffnen();

      await userEvent.selectOptions(screen.getByLabelText("Geräte"), "-");

      expect(entziehen).toHaveBeenCalledWith(konto().id, "geraete");
    });

    it("zeigt das gesetzte Recht danach auch an", async () => {
      // Der Fall aus dem Oberflaechentest: das Backend hatte das Recht, die
      // Ansicht zeigte weiter "kein Recht".
      const mitRecht = konto({ rechte: { geraete: "nutzer" } });
      vi.spyOn(api, "setzeRecht").mockResolvedValue(mitRecht);
      const laden = vi.spyOn(api, "ladeKonten").mockResolvedValue([ICH, konto()]);
      vi.spyOn(api, "ladeArtefakte").mockResolvedValue(ARTEFAKTE);
      render(mitAnmeldung(<VerwaltungSeite />));
      await zeileOeffnen();

      // Ab jetzt antwortet das Backend mit dem gesetzten Recht.
      laden.mockResolvedValue([ICH, mitRecht]);
      await userEvent.selectOptions(screen.getByLabelText("Geräte"), "nutzer");

      await waitFor(() => expect(screen.getByLabelText("Geräte")).toHaveValue("nutzer"));
    });

    it("sperrt die eigene Verwaltung im Auswahlfeld", async () => {
      // Das Backend lehnt es ohnehin ab - hier steht es gar nicht erst als
      // anklickbare Falle da.
      await oeffneRechte("Prüfer");

      expect(screen.getByLabelText("Verwaltung")).toBeDisabled();
    });
  });

  describe("Passwort zuruecksetzen", () => {
    async function oeffne(anzeigename = "Gast") {
      zeige();
      await zeileOeffnen(anzeigename);
    }

    it("bietet kein Feld an, in das sich eines tippen liesse", async () => {
      // Der Kern der Regel: was ein Verwalter tippt, kennt er danach. Es gibt
      // deshalb nichts einzugeben - weder hier noch im Backend.
      await oeffne();

      expect(screen.queryByLabelText(/Neues Passwort/)).not.toBeInTheDocument();
      expect(screen.queryByLabelText(/Passwort für/)).not.toBeInTheDocument();
    });

    it("erzeugt eines und zeigt es genau einmal", async () => {
      const setzen = vi
        .spyOn(api, "setzePasswort")
        .mockResolvedValue({ startpasswort: "qrst-uvwx-yzab-cdef" });
      await oeffne();

      await userEvent.click(
        screen.getByRole("button", { name: /Passwort von gast zurücksetzen/ }),
      );

      expect(setzen).toHaveBeenCalledWith(konto().id);
      expect(await screen.findByText("qrst-uvwx-yzab-cdef")).toBeInTheDocument();
    });

    it("sagt, dass alle Sitzungen dieses Kontos enden", async () => {
      await oeffne();

      expect(screen.getByText(/Sitzungen dieses Kontos enden/)).toBeInTheDocument();
    });

    it("zeigt den Fehler des Backends, statt ihn zu verschlucken", async () => {
      vi.spyOn(api, "setzePasswort").mockRejectedValue(
        new ApiError("geht gerade nicht", 409),
      );
      await oeffne();

      await userEvent.click(
        screen.getByRole("button", { name: /Passwort von gast zurücksetzen/ }),
      );

      await waitFor(() =>
        expect(screen.getByRole("alert")).toHaveTextContent(/geht gerade nicht/),
      );
    });
  });

  describe("Anlegen", () => {
    it("legt ein Konto an", async () => {
      const anlegen = vi.spyOn(api, "legeKontoAn").mockResolvedValue(angelegt());
      zeige();
      await anlegenOeffnen();

      await userEvent.type(screen.getByLabelText("Benutzername"), "neuling");
      await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

      expect(anlegen).toHaveBeenCalledWith({ name: "neuling" });
    });

    it("bietet gar kein Passwortfeld an", async () => {
      // Was ein Verwalter tippt, kennt er auch. Das Startpasswort erzeugt
      // der Dienst - hier gibt es nichts einzugeben.
      zeige();
      await screen.findByRole("list", { name: "Konten" });

      expect(screen.queryByLabelText("Passwort")).not.toBeInTheDocument();
    });

    it("lässt sich leer nicht absenden", async () => {
      zeige();
      await anlegenOeffnen();

      expect(screen.getByRole("button", { name: "Anlegen" })).toBeDisabled();
    });

    it("behält die Eingabe, wenn es schiefgeht", async () => {
      // Sonst tippt man nach einem vergebenen Namen alles neu.
      vi.spyOn(api, "legeKontoAn").mockRejectedValue(new ApiError("schon vergeben", 409));
      zeige();
      await anlegenOeffnen();

      await userEvent.type(screen.getByLabelText("Benutzername"), "gast");
      await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

      await waitFor(() => expect(screen.getByRole("alert")).toBeInTheDocument());
      expect(screen.getByLabelText("Benutzername")).toHaveValue("gast");
    });

    it("sagt, dass ein neues Konto keine Rechte hat", async () => {
      zeige();
      await anlegenOeffnen();

      expect(screen.getByText(/Rechte hat ein neues Konto/)).toBeInTheDocument();
    });

    it("zeigt das Startpasswort genau einmal", async () => {
      vi.spyOn(api, "legeKontoAn").mockResolvedValue(
        angelegt({ name: "neuling", startpasswort: "abcd-efgh-ijkl-mnop" }),
      );
      zeige();
      await anlegenOeffnen();

      await userEvent.type(screen.getByLabelText("Benutzername"), "neuling");
      await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

      expect(await screen.findByText("abcd-efgh-ijkl-mnop")).toBeInTheDocument();
      expect(screen.getByText(/nicht mehr abrufbar/)).toBeInTheDocument();
    });

    it("blendet es erst auf ausdrückliches Wegklicken aus", async () => {
      // Wer es wegklickt, ohne es weiterzugeben, muss ein neues erzeugen.
      vi.spyOn(api, "legeKontoAn").mockResolvedValue(
        angelegt({ startpasswort: "abcd-efgh-ijkl-mnop" }),
      );
      zeige();
      await anlegenOeffnen();
      await userEvent.type(screen.getByLabelText("Benutzername"), "neuling");
      await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));
      await screen.findByText("abcd-efgh-ijkl-mnop");

      await userEvent.click(screen.getByRole("button", { name: /ausblenden/ }));

      expect(screen.queryByText("abcd-efgh-ijkl-mnop")).not.toBeInTheDocument();
    });
  });

  it("zeigt unter „dienste“ die Schlüssel statt der Konten", async () => {
    vi.spyOn(api, "ladeFremddienste").mockResolvedValue({ hindernis: null, dienste: [] });
    const konten = vi.spyOn(api, "ladeKonten");
    render(mitAnmeldung(<VerwaltungSeite unterseite="dienste" />));

    expect(
      await screen.findByRole("heading", { name: "Schlüssel & Dienste" }),
    ).toBeInTheDocument();
    expect(konten).not.toHaveBeenCalled();
  });
});
