import { render, screen, within } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import { verschiebe } from "./daten";
import { HaushaltsbuchSeite } from "./HaushaltsbuchSeite";
import { mitAnmeldung, TESTBENUTZER } from "../../testhilfen";

/** Im Router, wie in der Hülle. Ohne Anmeldung darüber entscheidet das Backend. */
function zeige(seite: ReactElement) {
  return render(<MemoryRouter>{seite}</MemoryRouter>);
}

/** Als jemand, der das Haushaltsbuch nur benutzt - nicht verwaltet. */
function alsNutzer(seite: ReactElement) {
  return render(
    <MemoryRouter>
      {mitAnmeldung(seite, { ...TESTBENUTZER, rechte: { haushaltsbuch: "nutzer" } })}
    </MemoryRouter>,
  );
}

const AARON = "11111111-1111-1111-1111-111111111111";
const JESSI = "22222222-2222-2222-2222-222222222222";
const GEMEINSAM = "33333333-3333-3333-3333-333333333333";
const WOHNEN = "44444444-4444-4444-4444-444444444444";
const MIETE = "55555555-5555-5555-5555-555555555555";

function personen(): api.Person[] {
  return [
    { id: AARON, name: "Aaron", reihenfolge: 0, sockel: "0.00" },
    { id: JESSI, name: "Jessi", reihenfolge: 1, sockel: "0.00" },
  ];
}

function konten(): api.Konto[] {
  return [
    {
      id: GEMEINSAM,
      name: "DKB1",
      art: "verteiler",
      inhaber_id: null,
      notiz: "",
      reihenfolge: 0,
    },
  ];
}

function kategorien(): api.Kategorie[] {
  return [{ id: WOHNEN, name: "Wohnen", zaehlt_als_sparen: false, reihenfolge: 0 }];
}

function posten(rest: Partial<api.Posten> = {}): api.Posten {
  return {
    id: MIETE,
    name: "Miete",
    art: "ausgabe",
    betrag: "900.00",
    intervall_monate: 1,
    faelligkeitsmonat: 1,
    abbuchungstag: 1,
    konto_id: GEMEINSAM,
    kategorie_id: WOHNEN,
    variabel: false,
    aktiv: true,
    anlage_gewicht: null,
    anteile: [
      { person_id: JESSI, gewicht: 1 },
      { person_id: AARON, gewicht: 2 },
    ],
    ...rest,
  };
}

/** Ein Konto mit Inhaber - nur dort gibt es einen Überschuss einer Person. */
const EIGENES: api.Konto = {
  id: "77777777-7777-4777-8777-777777777777",
  name: "CON1",
  art: "verteiler",
  inhaber_id: AARON,
  notiz: "",
  reihenfolge: 1,
};

function zeile(): api.PostenZeile {
  return {
    id: MIETE,
    name: "Miete",
    art: "ausgabe",
    konto: "DKB1",
    kategorie: "Wohnen",
    betrag: "900.00",
    monatsrate: "900.00",
    intervall_monate: 1,
    faelligkeitsmonat: 1,
    abbuchungstag: 1,
    faellige_monate: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    faellig_im_monat: true,
    ruecklagenstand: "0.00",
    anteile: { [JESSI]: "300.00", [AARON]: "600.00" },
  };
}

function bilanz(name: string, einzahlung: string): api.PersonBilanz {
  return {
    person_id: name === "Aaron" ? AARON : JESSI,
    name,
    einnahmen: "3000.00",
    eigene_ausgaben: "0.00",
    einzahlung_gemeinschaft: einzahlung,
    gutschrift_gemeinschaft: "0.00",
    ausgaben_gesamt: einzahlung,
    feste_kosten: einzahlung,
    sparen: "0.00",
    variabel: "0.00",
    moeglich: "2400.00",
    rest: "2400.00",
    sparquote: "0.0",
    moegliche_sparquote: "80.0",
    anlage: "0.00",
    sockel: "0.00",
    nach_kategorie: [
      { kategorie: "Wohnen", betrag: einzahlung, zaehlt_als_sparen: false },
    ],
  };
}

function uebersicht(rest: Partial<api.Uebersicht> = {}): api.Uebersicht {
  return {
    jahr: 2026,
    monat: 6,
    personen: [bilanz("Aaron", "600.00"), bilanz("Jessi", "300.00")],
    gemeinschaft: {
      einnahmen: "0.00",
      ausgaben: "900.00",
      bedarf: "900.00",
      ohne_aufteilung: [],
    },
    faellig: [zeile()],
    ruecklagen: [],
    ruecklagen_summe: "0.00",
    alle: [zeile()],
    umbuchungen: [],
    ...rest,
  };
}

function flussbild(): api.Flussbild {
  return {
    ebenen: 4,
    knoten: [
      {
        id: "einnahme:g",
        beschriftung: "Gehalt",
        art: "einnahme",
        ebene: 0,
        betrag: "1200.00",
      },
      {
        id: "summe",
        beschriftung: "Einnahmen gesamt",
        art: "summe",
        ebene: 1,
        betrag: "1200.00",
      },
      {
        id: "kategorie:w",
        beschriftung: "Wohnen",
        art: "kategorie",
        ebene: 2,
        betrag: "900.00",
      },
      {
        id: "rest",
        beschriftung: "Bleibt übrig",
        art: "rest",
        ebene: 2,
        betrag: "300.00",
      },
      {
        id: "posten:m",
        beschriftung: "Miete",
        art: "posten",
        ebene: 3,
        betrag: "900.00",
      },
    ],
    fluesse: [
      { von: "einnahme:g", nach: "summe", betrag: "1200.00" },
      { von: "summe", nach: "kategorie:w", betrag: "900.00" },
      { von: "summe", nach: "rest", betrag: "300.00" },
      { von: "kategorie:w", nach: "posten:m", betrag: "900.00" },
    ],
  };
}

/** Derselbe Haushalt, nur dass 200 € fehlen. */
function flussbildMitFehlbetrag(): api.Flussbild {
  return {
    ebenen: 4,
    knoten: [
      {
        id: "einnahme:g",
        beschriftung: "Gehalt",
        art: "einnahme",
        ebene: 0,
        betrag: "700.00",
      },
      {
        id: "fehlbetrag",
        beschriftung: "Fehlbetrag",
        art: "fehlbetrag",
        ebene: 0,
        betrag: "200.00",
      },
      {
        id: "summe",
        beschriftung: "Einnahmen + Fehlbetrag",
        art: "summe",
        ebene: 1,
        betrag: "900.00",
      },
      {
        id: "kategorie:w",
        beschriftung: "Wohnen",
        art: "kategorie",
        ebene: 2,
        betrag: "900.00",
      },
      {
        id: "posten:m",
        beschriftung: "Miete",
        art: "posten",
        ebene: 3,
        betrag: "900.00",
      },
    ],
    fluesse: [
      { von: "einnahme:g", nach: "summe", betrag: "700.00" },
      { von: "fehlbetrag", nach: "summe", betrag: "200.00" },
      { von: "summe", nach: "kategorie:w", betrag: "900.00" },
      { von: "kategorie:w", nach: "posten:m", betrag: "900.00" },
    ],
  };
}

/** Alle sechs Abrufe der Hülle auf einmal - sonst hängt jeder Test im Laden. */
function alles(rest: Partial<Parameters<typeof mocke>[0]> = {}) {
  return mocke({
    uebersicht: uebersicht(),
    flussbild: flussbild(),
    personen: personen(),
    konten: konten(),
    kategorien: kategorien(),
    posten: [posten()],
    ...rest,
  });
}

/**
 * Die Zeile eines Postens aufklappen - dort stehen seine Handlungen.
 *
 * Vorher trug jede Zeile drei Knoepfe. Bei zwanzig Posten waren das sechzig
 * auf einem Bildschirm, und die Liste war nicht mehr zu lesen.
 */
async function zeileOeffnen(anfang: string) {
  await userEvent.click(
    await screen.findByRole("button", { name: new RegExp(`^${anfang}`) }),
  );
}

/** Das Anlegeformular steht erst auf Knopfdruck da. */
async function formularOeffnen() {
  await userEvent.click(await screen.findByRole("button", { name: "Posten anlegen" }));
}

function mocke(daten: {
  uebersicht: api.Uebersicht;
  flussbild: api.Flussbild;
  personen: api.Person[];
  konten: api.Konto[];
  kategorien: api.Kategorie[];
  posten: api.Posten[];
}) {
  vi.spyOn(api, "ladeUebersicht").mockResolvedValue(daten.uebersicht);
  vi.spyOn(api, "ladeFlussbild").mockResolvedValue(daten.flussbild);
  vi.spyOn(api, "ladePersonen").mockResolvedValue(daten.personen);
  vi.spyOn(api, "ladeKonten").mockResolvedValue(daten.konten);
  vi.spyOn(api, "ladeKategorien").mockResolvedValue(daten.kategorien);
  vi.spyOn(api, "ladePosten").mockResolvedValue(daten.posten);
  return daten;
}

beforeEach(() => {
  vi.spyOn(api, "legePostenAn").mockResolvedValue(posten());
  vi.spyOn(api, "aenderePosten").mockResolvedValue(posten({ aktiv: false }));
  vi.spyOn(api, "entfernePosten").mockResolvedValue(undefined);
  vi.spyOn(api, "legePersonAn").mockResolvedValue(personen()[0]!);
  vi.spyOn(api, "entfernePerson").mockResolvedValue(undefined);
  vi.spyOn(api, "legeKontoAn").mockResolvedValue(konten()[0]!);
  vi.spyOn(api, "legeKategorieAn").mockResolvedValue(kategorien()[0]!);
  vi.spyOn(api, "legeGrundgeruestAn").mockResolvedValue(kategorien());
  vi.spyOn(api, "aendereKategorie").mockResolvedValue(kategorien()[0]!);
  vi.spyOn(api, "aendereKonto").mockResolvedValue(konten()[0]!);
  vi.spyOn(api, "aenderePerson").mockResolvedValue(personen()[0]!);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Monatsrechnung der Hülle", () => {
  it("zählt über den Jahreswechsel richtig weiter", () => {
    // Mit einem Date statt der Monatszahl landet der 31. Januar plus einen
    // Monat im März.
    expect(verschiebe({ jahr: 2026, monat: 12 }, 1)).toEqual({ jahr: 2027, monat: 1 });
    expect(verschiebe({ jahr: 2026, monat: 1 }, -1)).toEqual({ jahr: 2025, monat: 12 });
  });
});

describe("Haushaltsbuch", () => {
  it("landet ohne Bereich auf dem Monatsplan", async () => {
    alles();

    zeige(<HaushaltsbuchSeite />);

    // Erst die Umbuchungen abwarten: Die Titelzeile steht auch beim Laden da.
    expect(await screen.findByText(/Es ist nichts umzubuchen/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Monatsplan" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Einen Monat vor" })).toBeInTheDocument();
  });

  it("zeigt zuerst einen Ladehinweis", () => {
    alles();
    vi.spyOn(api, "ladeUebersicht").mockReturnValue(new Promise(() => {}));

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("meldet, wenn gar nichts geladen werden kann", async () => {
    alles();
    vi.spyOn(api, "ladeUebersicht").mockRejectedValue(new ApiError("Gateway weg", 503));

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Gateway weg");
  });

  it("sagt im Erstzustand, was zu tun ist", async () => {
    alles({
      posten: [],
      uebersicht: uebersicht({ personen: [], faellig: [], alle: [] }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText(/Noch kein Posten erfasst/)).toBeInTheDocument();
  });
});

describe("Monatsplan", () => {
  it("zeigt, wer wie viel in die Gemeinschaft einzahlt", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    const gemeinsam = await screen.findByLabelText("Einzahlungen in die Gemeinschaft");
    expect(within(gemeinsam).getByText(/600,00/)).toBeInTheDocument();
    expect(within(gemeinsam).getByText(/300,00/)).toBeInTheDocument();
  });

  it("warnt vor gemeinsamen Posten, die niemand trägt", async () => {
    // Die zahlt sonst niemand, und auffallen würde es erst beim Kontoauszug.
    alles({
      uebersicht: uebersicht({
        gemeinschaft: {
          einnahmen: "0.00",
          ausgaben: "900.00",
          bedarf: "900.00",
          ohne_aufteilung: ["Strom"],
        },
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText(/Strom/)).toBeInTheDocument();
  });

  it("holt beim Monatswechsel den neuen Monat", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);
    await screen.findByRole("button", { name: "Heute" });

    const vorher = vi.mocked(api.ladeUebersicht).mock.calls.at(-1)?.[0];
    await userEvent.click(screen.getByRole("button", { name: "Einen Monat vor" }));

    const nachher = vi.mocked(api.ladeUebersicht).mock.calls.at(-1)?.[0];
    expect(nachher).not.toEqual(vorher);
  });

  it("kommt über 'Heute' und einen Schritt zurück wieder in diesen Monat", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);
    await screen.findByRole("button", { name: "Heute" });

    await userEvent.click(screen.getByRole("button", { name: "Einen Monat zurück" }));
    await userEvent.click(screen.getByRole("button", { name: "Heute" }));

    const heute = new Date();
    expect(vi.mocked(api.ladeUebersicht).mock.calls.at(-1)?.[0]).toEqual({
      jahr: heute.getFullYear(),
      monat: heute.getMonth() + 1,
    });
  });

  it("stellt die seltenen Abbuchungen nach oben und zaehlt den Monat zusammen", async () => {
    /* Was jeden Monat gleich abgeht, weiss man. Die Frage an diese Liste
       ist, was DIESEN Monat anders ist - und was zusammenkommt. */
    const jaehrlich = {
      ...zeile(),
      id: "kfz",
      name: "Kfz-Versicherung",
      betrag: "612.00",
      monatsrate: "51.00",
      intervall_monate: 12,
      faellige_monate: [1],
    };
    alles({ uebersicht: uebersicht({ faellig: [zeile(), jaehrlich] }) });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    const tabelle = await screen.findByRole("table", { name: /bucht die Bank ab/ });
    const namen = within(tabelle)
      .getAllByRole("row")
      .slice(1)
      .map((reihe) => reihe.textContent ?? "");
    expect(namen[0]).toContain("Kfz-Versicherung");
    expect(tabelle).toHaveTextContent("zusammen 1.512,00 €");
  });

  it("macht eine Unterdeckung als solche kenntlich", async () => {
    // Ein Minus ist leicht zu übersehen - ein Etikett nicht.
    const knapp = { ...bilanz("Aaron", "600.00"), rest: "-120.00" };
    alles({ uebersicht: uebersicht({ personen: [knapp] }) });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText("Unterdeckung")).toBeInTheDocument();
  });

  it("zeichnet keinen Balken für eine Person ohne Einkommen", async () => {
    const ohne = { ...bilanz("Jessi", "0.00"), einnahmen: "0.00", feste_kosten: "0.00" };
    alles({ uebersicht: uebersicht({ personen: [ohne] }) });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    await screen.findByText("Jessi");
    expect(screen.queryByRole("img", { name: /Jessi:/ })).not.toBeInTheDocument();
  });

  it("nennt den Rücklagenstand, nicht nur den Jahresbetrag", async () => {
    const kfz: api.PostenZeile = {
      ...zeile(),
      id: "kfz",
      name: "Kfz-Versicherung",
      betrag: "600.00",
      monatsrate: "50.00",
      intervall_monate: 12,
      faellige_monate: [1],
      faellig_im_monat: false,
      ruecklagenstand: "250.00",
    };
    alles({ uebersicht: uebersicht({ ruecklagen: [kfz], ruecklagen_summe: "250.00" }) });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    const tabelle = await screen.findByRole("table", { name: "Rücklagen" });
    // Einmal in der Zeile, einmal in der Summe darunter.
    expect(within(tabelle).getAllByText(/250,00/)).toHaveLength(2);
    expect(within(tabelle).getByText("jährlich (Jan)")).toBeInTheDocument();
    expect(within(tabelle).getByText(/^50,00/)).toBeInTheDocument();
  });
});

describe("Umbuchungen", () => {
  function umbuchung(rest: Partial<api.Umbuchung> = {}): api.Umbuchung {
    return {
      person_id: AARON,
      person: "Aaron",
      von_konto: "CON1",
      nach_konto: "DKB1",
      betrag: "600.00",
      ...rest,
    };
  }

  it("sagt je Person, von welchem Konto wie viel wohin geht", async () => {
    alles({
      uebersicht: uebersicht({
        umbuchungen: [
          umbuchung(),
          umbuchung({ nach_konto: "Karte", betrag: "24.98" }),
          umbuchung({
            person_id: JESSI,
            person: "Jessi",
            von_konto: "SPK",
            betrag: "300.00",
          }),
        ],
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    const aaron = await screen.findByRole("list", { name: "Umbuchungen von Aaron" });
    const zeilen = within(aaron)
      .getAllByRole("listitem")
      .map((z) => z.textContent);
    expect(zeilen).toEqual(["CON1 → DKB1600,00\u00a0€", "CON1 → Karte24,98\u00a0€"]);
    expect(screen.getByText(/zusammen 624,98/)).toBeInTheDocument();
    expect(
      within(screen.getByRole("list", { name: "Umbuchungen von Jessi" })).getByText(
        "SPK → DKB1",
      ),
    ).toBeInTheDocument();
  });

  it("erklärt, warum nichts umzubuchen ist, statt einen leeren Block zu zeigen", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText(/Es ist nichts umzubuchen/)).toBeInTheDocument();
  });

  it("behauptet nicht, alles sei gedeckt, wenn gemeinsame Posten niemand trägt", async () => {
    alles({
      uebersicht: uebersicht({
        gemeinschaft: {
          einnahmen: "0.00",
          ausgaben: "900.00",
          bedarf: "900.00",
          ohne_aufteilung: ["Miete"],
        },
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(
      await screen.findByText(/Umbuchen lässt sich erst, wenn die gemeinsamen Posten/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Es ist nichts umzubuchen/)).not.toBeInTheDocument();
  });

  it("sagt, wenn jemand kein eigenes Konto hat", async () => {
    alles({
      uebersicht: uebersicht({
        umbuchungen: [umbuchung({ person_id: JESSI, person: "Jessi", von_konto: null })],
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText("ohne eigenes Konto → DKB1")).toBeInTheDocument();
    expect(screen.getByText(/Jessi hat kein eigenes Konto/)).toBeInTheDocument();
  });
});

describe("Posten", () => {
  it("zeigt in der offenen Zeile, wer wie viel von einem Posten traegt", async () => {
    /* Das Verhaeltnis allein ("Jessi 1 : Aaron 2") beantwortet die Frage
       nicht, die man an dieser Stelle hat: wie viel zahle ICH dafuer. */
    alles();

    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await zeileOeffnen("Miete");

    const traeger = screen.getByText("Wer trägt das").parentElement;

    expect(traeger).toHaveTextContent("Jessi 1");
    expect(traeger).toHaveTextContent("300,00");
    expect(traeger).toHaveTextContent("Aaron 2");
    expect(traeger).toHaveTextContent("600,00");
  });

  it("zeigt die Handlungen erst in der offenen Zeile", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await screen.findByText("Miete");

    expect(
      screen.queryByRole("button", { name: "Miete ändern" }),
    ).not.toBeInTheDocument();

    await zeileOeffnen("Miete");

    expect(screen.getByRole("button", { name: "Miete ändern" })).toBeInTheDocument();
  });

  it("zeigt nur die Posten einer Person, wenn man sie waehlt", async () => {
    alles({
      posten: [
        posten(),
        posten({ id: "p-eigen", name: "Zahnzusatz", konto_id: EIGENES.id, anteile: [] }),
      ],
      konten: [...konten(), EIGENES],
    });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await screen.findByText("Miete");
    await userEvent.click(screen.getByRole("radio", { name: "Aaron" }));

    expect(screen.getByText("Zahnzusatz")).toBeInTheDocument();
    expect(screen.queryByText("Miete")).not.toBeInTheDocument();
  });

  it("nennt, was die gezeigten Posten im Monat ausmachen", async () => {
    /* Die Zahl, die man beim Durchsehen eigentlich sucht - und die vorher
       nirgends stand. */
    alles();

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    const summe = (await screen.findByText("Ausgaben im Monat")).parentElement;

    expect(summe).toHaveTextContent("900,00");
  });

  it("zeigt das Anlegeformular erst auf Knopfdruck", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await screen.findByText("Miete");

    expect(screen.queryByLabelText(/Betrag je Abbuchung/)).not.toBeInTheDocument();

    await formularOeffnen();

    expect(screen.getByLabelText(/Betrag je Abbuchung/)).toBeInTheDocument();
  });

  it("pausiert einen Posten, statt ihn zu löschen", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: /Miete pausieren/ }));

    expect(api.aenderePosten).toHaveBeenCalledWith(MIETE, { aktiv: false });
  });

  it("nimmt ein Komma als Dezimaltrennzeichen an", async () => {
    // Auf einer deutschen Tastatur tippt man 549,09 - das Backend will einen
    // Punkt, und niemand soll das wissen müssen.
    alles({ posten: [] });
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    await userEvent.type(screen.getByLabelText("Name"), "Kfz");
    await userEvent.type(screen.getByLabelText(/Betrag je Abbuchung/), "549,09");
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(api.legePostenAn).toHaveBeenCalledWith(
      expect.objectContaining({ name: "Kfz", betrag: "549.09" }),
    );
  });

  it("fragt den Fälligkeitsmonat erst, wenn er gebraucht wird", async () => {
    alles({ posten: [] });
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    expect(screen.queryByLabelText(/Erstmals fällig/)).not.toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Rhythmus"), "12");

    expect(await screen.findByLabelText(/Erstmals fällig/)).toBeInTheDocument();
  });

  it("behält die Eingabe, wenn das Anlegen fehlschlägt", async () => {
    alles({ posten: [] });
    vi.spyOn(api, "legePostenAn").mockRejectedValue(
      new ApiError("Ein Posten namens 'Kfz' gibt es bereits", 409),
    );
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    await userEvent.type(screen.getByLabelText("Name"), "Kfz");
    await userEvent.type(screen.getByLabelText(/Betrag je Abbuchung/), "10");
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/gibt es bereits/);
    expect(screen.getByLabelText("Name")).toHaveValue("Kfz");
  });

  it("warnt, solange ein gemeinsamer Posten niemandem gehört", async () => {
    alles({ posten: [] });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();

    expect(
      screen.getByText(/Ohne Aufteilung zahlt diesen Posten niemand/),
    ).toBeInTheDocument();
  });

  it("entfernt einen Posten", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete entfernen" }));

    expect(api.entfernePosten).toHaveBeenCalledWith(MIETE);
  });

  it("nimmt Art, Kategorie und Gewichte aus dem Formular", async () => {
    alles({ posten: [] });
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    await userEvent.type(screen.getByLabelText("Name"), "Kindergeld");
    await userEvent.type(screen.getByLabelText(/Betrag je Abbuchung/), "250");
    await userEvent.selectOptions(screen.getByLabelText("Art"), "einnahme");
    await userEvent.selectOptions(screen.getByLabelText("Kategorie"), WOHNEN);
    await userEvent.type(screen.getByLabelText("Aaron"), "1");
    await userEvent.type(screen.getByLabelText("Jessi"), "1");
    await userEvent.click(screen.getByLabelText(/Frei verfügbar/));
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(api.legePostenAn).toHaveBeenCalledWith({
      name: "Kindergeld",
      art: "einnahme",
      betrag: "250",
      intervall_monate: 1,
      faelligkeitsmonat: 1,
      abbuchungstag: null,
      konto_id: GEMEINSAM,
      kategorie_id: WOHNEN,
      variabel: true,
      anteile: [
        { person_id: AARON, gewicht: 1 },
        { person_id: JESSI, gewicht: 1 },
      ],
      anlage_gewicht: null,
    });
  });

  it("verlangt erst ein Konto", async () => {
    alles({ konten: [], posten: [] });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    expect(await screen.findByText(/Erst ein Konto/)).toBeInTheDocument();
  });
});

describe("Posten ändern", () => {
  it("füllt das Formular mit dem, was dasteht", async () => {
    // Der Grund für diese ganze Maske: ein falscher Betrag soll sich
    // korrigieren lassen, ohne den Posten samt Aufteilung wegzuwerfen.
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete ändern" }));

    expect(
      await screen.findByRole("heading", { name: /„Miete" ändern/ }),
    ).toBeInTheDocument();
    const formular = within(screen.getByRole("region", { name: /Miete/ }));
    expect(formular.getByLabelText("Name")).toHaveValue("Miete");
    // Deutsch angezeigt, nicht "900.00".
    expect(formular.getByLabelText(/Betrag je Abbuchung/)).toHaveValue("900,00");
    expect(formular.getByLabelText("Abbuchungstag")).toHaveValue("1");
    expect(formular.getByLabelText("Jessi")).toHaveValue("1");
    expect(formular.getByLabelText("Aaron")).toHaveValue("2");
  });

  it("schickt die Änderung als PATCH und behält die Aufteilung", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete ändern" }));

    const betrag = screen.getByLabelText(/Betrag je Abbuchung/);
    await userEvent.clear(betrag);
    await userEvent.type(betrag, "950,50");
    await userEvent.click(screen.getByRole("button", { name: "Änderungen speichern" }));

    expect(api.aenderePosten).toHaveBeenCalledWith(
      MIETE,
      expect.objectContaining({
        name: "Miete",
        betrag: "950.50",
        kategorie_id: WOHNEN,
        anteile: [
          { person_id: AARON, gewicht: 2 },
          { person_id: JESSI, gewicht: 1 },
        ],
      }),
    );
  });

  it("sagt ausdrücklich, dass Kategorie und Tag weg sollen", async () => {
    // Ein leeres Feld hieße beim PATCH sonst "nicht angefasst" - der Posten
    // behielte seine Kategorie, obwohl man sie gerade entfernt hat.
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete ändern" }));

    await userEvent.selectOptions(screen.getByLabelText("Kategorie"), "");
    await userEvent.clear(screen.getByLabelText("Abbuchungstag"));
    await userEvent.click(screen.getByRole("button", { name: "Änderungen speichern" }));

    expect(api.aenderePosten).toHaveBeenCalledWith(
      MIETE,
      expect.objectContaining({ kategorie_loeschen: true, tag_loeschen: true }),
    );
  });

  it("lässt sich abbrechen, ohne etwas zu schicken", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete ändern" }));

    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));

    expect(screen.queryByLabelText(/Betrag je Abbuchung/)).not.toBeInTheDocument();
    expect(api.aenderePosten).not.toHaveBeenCalled();
  });

  it("dreht die Richtung um, statt den Posten wegzuwerfen", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="posten" />);
    await zeileOeffnen("Miete");
    await userEvent.click(screen.getByRole("button", { name: "Miete ändern" }));

    await userEvent.selectOptions(screen.getByLabelText("Art"), "einnahme");
    await userEvent.click(screen.getByRole("button", { name: "Änderungen speichern" }));

    expect(api.aenderePosten).toHaveBeenCalledWith(
      MIETE,
      expect.objectContaining({ art: "einnahme" }),
    );
  });
});

describe("Stammdaten", () => {
  it("legt eine Person an und leert danach das Feld", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Personen" }));
    // Kein Formular, solange niemand anlegen will - nur der Knopf dazu.
    expect(abschnitt.queryByLabelText("Name")).not.toBeInTheDocument();
    await userEvent.click(abschnitt.getByRole("button", { name: "Neue Person" }));
    await userEvent.type(abschnitt.getByLabelText("Name"), "Neu");
    await userEvent.click(abschnitt.getByRole("button", { name: "Person anlegen" }));

    expect(api.legePersonAn).toHaveBeenCalledWith({ name: "Neu" });
    expect(abschnitt.queryByLabelText("Name")).not.toBeInTheDocument();
    await userEvent.click(abschnitt.getByRole("button", { name: "Neue Person" }));
    expect(abschnitt.getByLabelText("Name")).toHaveValue("");
  });

  it("bietet im leeren Zustand die üblichen Kategorien an", async () => {
    alles({ kategorien: [] });
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    await userEvent.click(
      await screen.findByRole("button", { name: "Die üblichen anlegen" }),
    );

    expect(api.legeGrundgeruestAn).toHaveBeenCalled();
  });

  it("zeigt die Meldung des Backends wörtlich", async () => {
    alles();
    vi.spyOn(api, "entfernePerson").mockRejectedValue(
      new ApiError("Diese Person hat noch Konten oder Anteile.", 409),
    );
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    await userEvent.click(await screen.findByRole("button", { name: "Aaron entfernen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /noch Konten oder Anteile/,
    );
  });

  it("legt ein Konto mit Inhaber an", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Konten" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "Neues Konto" }));
    await userEvent.type(abschnitt.getByLabelText("Name"), "CON1");
    await userEvent.selectOptions(abschnitt.getByLabelText("Art"), "verbrauch");
    await userEvent.selectOptions(abschnitt.getByLabelText("Inhaber"), AARON);
    await userEvent.click(abschnitt.getByRole("button", { name: "Konto anlegen" }));

    expect(api.legeKontoAn).toHaveBeenCalledWith({
      name: "CON1",
      art: "verbrauch",
      inhaber_id: AARON,
    });
  });

  it("legt eine Kategorie an, die als Sparen zählt", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Kategorien" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "Neue Kategorie" }));
    await userEvent.type(abschnitt.getByLabelText("Name"), "Investments");
    await userEvent.click(abschnitt.getByLabelText(/Zählt als Sparen/));
    await userEvent.click(abschnitt.getByRole("button", { name: "Kategorie anlegen" }));

    expect(api.legeKategorieAn).toHaveBeenCalledWith({
      name: "Investments",
      zaehlt_als_sparen: true,
    });
  });

  it("entfernt Konto und Kategorie über ihre eigenen Knöpfe", async () => {
    alles();
    vi.spyOn(api, "entferneKonto").mockResolvedValue(undefined);
    vi.spyOn(api, "entferneKategorie").mockResolvedValue(undefined);
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    await userEvent.click(await screen.findByRole("button", { name: "DKB1 entfernen" }));
    await userEvent.click(screen.getByRole("button", { name: "Wohnen entfernen" }));

    expect(api.entferneKonto).toHaveBeenCalledWith(GEMEINSAM);
    expect(api.entferneKategorie).toHaveBeenCalledWith(WOHNEN);
  });

  it("benennt eine Person um, statt sie neu anzulegen", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Personen" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "Aaron ändern" }));
    const feld = abschnitt.getByLabelText("Name");
    expect(feld).toHaveValue("Aaron");

    await userEvent.clear(feld);
    await userEvent.type(feld, "Aaron M.");
    await userEvent.click(abschnitt.getByRole("button", { name: /umbenennen/ }));

    expect(api.aenderePerson).toHaveBeenCalledWith(AARON, {
      name: "Aaron M.",
      // Steht schon da und wird unveraendert mitgeschickt.
      sockel: "0.00",
    });
    expect(api.legePersonAn).not.toHaveBeenCalled();
  });

  it("macht ein Konto über das eigene Feld wieder gemeinschaftlich", async () => {
    // Ein leeres inhaber_id hieße beim PATCH "nicht angefasst".
    alles({
      konten: [{ ...konten()[0]!, inhaber_id: AARON, name: "CON1", art: "verbrauch" }],
    });
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Konten" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "CON1 ändern" }));
    expect(abschnitt.getByLabelText("Inhaber")).toHaveValue(AARON);

    await userEvent.selectOptions(abschnitt.getByLabelText("Inhaber"), "");
    await userEvent.click(abschnitt.getByRole("button", { name: /„CON1" ändern/ }));

    expect(api.aendereKonto).toHaveBeenCalledWith(
      GEMEINSAM,
      expect.objectContaining({ name: "CON1", gemeinschaftlich: true }),
    );
  });

  it("ändert, ob eine Kategorie als Sparen zählt", async () => {
    alles();
    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Kategorien" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "Wohnen ändern" }));
    await userEvent.click(abschnitt.getByLabelText(/Zählt als Sparen/));
    await userEvent.click(abschnitt.getByRole("button", { name: /„Wohnen" ändern/ }));

    expect(api.aendereKategorie).toHaveBeenCalledWith(WOHNEN, {
      name: "Wohnen",
      zaehlt_als_sparen: true,
    });
  });

  it("sagt, dass ein Konto ohne Inhaber ein gemeinsames ist", async () => {
    alles({ konten: [] });

    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    expect(await screen.findByText(/Ein Konto ohne Inhaber/)).toBeInTheDocument();
  });
});

describe("Geldfluss", () => {
  it("zeichnet die Bänder und sagt dasselbe als Tabelle", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="fluss" />);

    expect(
      await screen.findByRole("img", { name: /Geldfluss eines Monats/ }),
    ).toBeInTheDocument();
    const tabelle = screen.getByRole("table", { name: "Geldfluss in Zahlen" });
    const zeilen = within(tabelle)
      .getAllByRole("row")
      .slice(1)
      .map((z) =>
        within(z)
          .getAllByRole("cell")
          .map((c) => c.textContent),
      );
    expect(zeilen).toEqual([
      ["Einnahme Gehalt", "Einnahmen gesamt", "1.200,00\u00a0€"],
      ["Einnahmen gesamt", "Kategorie Wohnen", "900,00\u00a0€"],
      ["Einnahmen gesamt", "Bleibt übrig", "300,00\u00a0€"],
      ["Kategorie Wohnen", "Posten Miete", "900,00\u00a0€"],
    ]);
  });

  it("sagt, wo steht, wer wie viel davon zahlt", async () => {
    /* Im Bild steht es bewusst nicht mehr - dann muss dort stehen, wo sonst. */
    alles();

    zeige(<HaushaltsbuchSeite unterseite="fluss" />);

    expect(await screen.findByRole("link", { name: "Monatsplan" })).toHaveAttribute(
      "href",
      "/modul/haushaltsbuch/uebersicht",
    );
  });

  it("sagt einen Fehlbetrag in Worten, nicht nur als Farbe im Bild", async () => {
    alles({ flussbild: flussbildMitFehlbetrag() });

    zeige(<HaushaltsbuchSeite unterseite="fluss" />);

    expect(await screen.findByText(/Im Monat fehlen 200,00/)).toBeInTheDocument();
  });

  it("schweigt vom Fehlbetrag, solange das Geld reicht", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="fluss" />);

    await screen.findByRole("img", { name: /Geldfluss eines Monats/ });
    expect(screen.queryByText(/Im Monat fehlen/)).not.toBeInTheDocument();
  });

  it("erklärt im leeren Zustand, was fehlt", async () => {
    alles({ flussbild: { knoten: [], fluesse: [], ebenen: 0 } });

    zeige(<HaushaltsbuchSeite unterseite="fluss" />);

    expect(await screen.findByText(/Noch nichts zu zeigen/)).toBeInTheDocument();
  });
});

describe("Anlage aus dem Überschuss", () => {
  it("legt einen Posten an, der sich am Überschuss orientiert", async () => {
    /* Kein Betrag, sondern ein Gewicht: Was angelegt wird, rechnet das
       Haushaltsbuch Monat für Monat aus dem aus, was übrig bleibt. */
    alles({ konten: [...konten(), EIGENES] });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    await userEvent.type(screen.getByLabelText("Name"), "ETF Welt");
    await userEvent.selectOptions(screen.getByLabelText("Konto"), EIGENES.id);
    await userEvent.click(screen.getByLabelText(/Aus dem Überschuss anlegen/));
    await userEvent.type(screen.getByLabelText("Gewichtung"), "50");
    await userEvent.click(screen.getByRole("button", { name: "Anlegen" }));

    expect(api.legePostenAn).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "ETF Welt",
        anlage_gewicht: 50,
        betrag: "0",
        konto_id: EIGENES.id,
      }),
    );
  });

  it("fragt beim Anlageposten nicht mehr nach Betrag und Rhythmus", async () => {
    alles({ konten: [...konten(), EIGENES] });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    await formularOeffnen();
    await userEvent.selectOptions(screen.getByLabelText("Konto"), EIGENES.id);
    await userEvent.click(screen.getByLabelText(/Aus dem Überschuss anlegen/));

    expect(screen.queryByLabelText(/Betrag je Abbuchung/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Rhythmus")).not.toBeInTheDocument();
  });

  it("nennt in der Liste den Anteil statt eines Rhythmus", async () => {
    alles({
      posten: [
        posten({
          id: "etf-1",
          name: "ETF Welt",
          betrag: "500.00",
          anlage_gewicht: 50,
          anteile: [],
        }),
      ],
      uebersicht: uebersicht({
        alle: [{ ...zeile(), id: "etf-1", name: "ETF Welt", monatsrate: "500.00" }],
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="posten" />);

    const reihe = await screen.findByRole("button", { name: /^ETF Welt/ });

    expect(reihe).toHaveTextContent("50 vom Überschuss");
  });

  it("zeigt im Monatsplan, was angelegt wird und was liegen bleibt", async () => {
    alles({
      uebersicht: uebersicht({
        personen: [
          {
            ...bilanz("Aaron", "600.00"),
            anlage: "1000.00",
            sockel: "300.00",
            rest: "300.00",
          },
        ],
      }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(await screen.findByText("Angelegt")).toBeInTheDocument();
    expect(screen.getByText(/1\.000,00/)).toBeInTheDocument();
    expect(screen.getByText(/Puffer/)).toBeInTheDocument();
  });

  it("trägt den Puffer bei der Person ein", async () => {
    alles();

    zeige(<HaushaltsbuchSeite unterseite="stammdaten" />);

    const abschnitt = within(await screen.findByRole("region", { name: "Personen" }));
    await userEvent.click(abschnitt.getByRole("button", { name: "Aaron ändern" }));
    const feld = abschnitt.getByLabelText(/Puffer/);
    await userEvent.clear(feld);
    await userEvent.type(feld, "300");
    await userEvent.click(abschnitt.getByRole("button", { name: /„Aaron" umbenennen/ }));

    expect(api.aenderePerson).toHaveBeenCalledWith(
      AARON,
      expect.objectContaining({ sockel: "300" }),
    );
  });
});

/**
 * Wer das Haushaltsbuch nur benutzt, darf nichts anlegen - das Backend
 * verlangt dafür „Verwalten". Am 03.12.2026 im Rundgang stand trotzdem jedes
 * Formular offen, und nach dem Klick kam "Für 'haushaltsbuch' fehlt die
 * Rolle 'verwalter'". Jetzt steht da, was geht und wer den Rest übernimmt.
 */
describe("Wer nur benutzt", () => {
  it("bekommt im Erstzustand gesagt, wer einrichtet - statt eines Auftrags", async () => {
    alles({
      posten: [],
      uebersicht: uebersicht({ personen: [], faellig: [], alle: [] }),
    });

    alsNutzer(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(
      await screen.findByText(/wer das Haushaltsbuch verwaltet/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /einrichten/ })).not.toBeInTheDocument();
  });

  it("sieht Personen und Konten, aber keine Formulare", async () => {
    alles();

    alsNutzer(<HaushaltsbuchSeite unterseite="stammdaten" />);

    expect(await screen.findByText("Aaron")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Neue Person/ })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Aaron ändern/ }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Nur ansehen" })).toHaveTextContent(
      /wer das Haushaltsbuch verwaltet/,
    );
  });

  it("bekommt auch bei leeren Kategorien keinen Knopf zum Anlegen", async () => {
    alles({ kategorien: [] });

    alsNutzer(<HaushaltsbuchSeite unterseite="stammdaten" />);

    expect(await screen.findByText("Noch keine Kategorie")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Die üblichen anlegen" }),
    ).not.toBeInTheDocument();
  });

  it("sieht die Posten, kann aber keine anlegen", async () => {
    alles();

    alsNutzer(<HaushaltsbuchSeite unterseite="posten" />);

    expect(await screen.findByText("Miete")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Posten anlegen" }),
    ).not.toBeInTheDocument();
  });
});

describe("Der Erstzustand führt weiter", () => {
  it("mit einem Knopf zu Konten & Personen - unter dem Namen, den der Reiter trägt", async () => {
    alles({
      posten: [],
      personen: [],
      konten: [],
      uebersicht: uebersicht({ personen: [], faellig: [], alle: [] }),
    });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    const weiter = await screen.findByRole("link", {
      name: /Konten & Personen einrichten/,
    });
    expect(weiter).toHaveAttribute("href", "/modul/haushaltsbuch/stammdaten");
    expect(screen.queryByText(/Stammdaten/)).not.toBeInTheDocument();
  });

  it("zu den Posten, sobald Konten da sind", async () => {
    alles({ posten: [], uebersicht: uebersicht({ faellig: [], alle: [] }) });

    zeige(<HaushaltsbuchSeite unterseite="uebersicht" />);

    expect(
      await screen.findByRole("link", { name: /Ersten Posten eintragen/ }),
    ).toHaveAttribute("href", "/modul/haushaltsbuch/posten");
  });
});
