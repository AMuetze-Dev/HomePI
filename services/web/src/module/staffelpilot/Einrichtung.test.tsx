import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Einrichtung } from "./Einrichtung";
import * as api from "./api";

/**
 * Der Weg durch die Einrichtung.
 *
 * Geprüft wird nicht, wie er aussieht, sondern was er zusagt: dass der Zugang
 * wirklich ausprobiert wird, dass „Wartet" auch Warten heißt, und dass ein
 * falsches Passwort als falsches Passwort dasteht. Genau daran hängt, ob
 * jemand nach dem ersten Fehlversuch weiterkommt oder an der falschen Stelle
 * sucht.
 */

function stand(rest: Partial<api.Einrichtungsstand> = {}): api.Einrichtungsstand {
  return {
    schritt: "zugang",
    zugang: false,
    staffeln: 0,
    erledigt: false,
    schluessel_vorhanden: true,
    ...rest,
  };
}

function auftrag(rest: Partial<api.Auftrag> = {}): api.Auftrag {
  return {
    id: "a1",
    art: "anmeldeprobe",
    staffel_id: null,
    referenz: "",
    zustand: "angefordert",
    schritt: "",
    fortschritt: 0,
    gepruefte: 0,
    befunde: 0,
    meldung: "",
    gestartet_am: null,
    beendet_am: null,
    angelegt: "2026-10-24T08:00:00Z",
    protokoll: [],
    vor_dir: 0,
    pruefdienst: "bereit",
    ...rest,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Die Einrichtung", () => {
  it("erklärt zuerst, worum es geht", async () => {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());

    render(<Einrichtung onFertig={vi.fn()} />);

    // Auf die Überschrift warten, die dastehen SOLL - nicht auf irgendeine
    // und dann deren Text prüfen. Die Einrichtung hat je Schritt eine eigene,
    // und die vorige ist beim Wechsel noch da. Siehe den Test ganz unten.
    expect(
      await screen.findByRole("heading", { name: /prüft er mit/ }),
    ).toBeInTheDocument();
  });

  it("nennt die Schritte, damit man weiß, wie viel kommt", async () => {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());

    render(<Einrichtung onFertig={vi.fn()} />);

    const leiste = await screen.findByRole("list", { name: /Schritte der Einrichtung/ });
    // Ohne Ziel kein Knopf: er täte nichts.
    expect(screen.queryByRole("button", { name: "Leitfaden lesen" })).toBeNull();
    expect(leiste).toBeInTheDocument();
  });

  it("steigt beim Zugang ein, wenn der schon steht", async () => {
    // Die Erklärung zweimal zu lesen ist niemandem zuzumuten.
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(
      stand({ schritt: "staffeln", zugang: true }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);

    expect(
      await screen.findByRole("heading", { name: /Deine Staffeln/ }),
    ).toBeInTheDocument();
  });

  it("legt den Zugang ab und probiert ihn aus", async () => {
    // Ein Passwort, das erst beim ersten Prüflauf auffällt, ist das Gegenteil
    // einer Einrichtung.
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    const speichern = vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    const anfordern = vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(auftrag());

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "staffelleiter");
    await userEvent.type(screen.getByLabelText(/Passwort/), "geheim-und-lang");
    await userEvent.click(screen.getByRole("button", { name: /Speichern und anmelden/ }));

    await waitFor(() =>
      expect(speichern).toHaveBeenCalledWith("staffelleiter", "geheim-und-lang"),
    );
    expect(anfordern).toHaveBeenCalledWith("anmeldeprobe");
  });

  it("sagt, dass gewartet wird, solange nichts läuft", async () => {
    // Ein Balken, der trotzdem kriecht, wäre eine Lüge -- und zwar genau
    // dann, wenn jemand Hilfe braucht.
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(
      auftrag({ zustand: "angefordert" }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "wer");
    await userEvent.type(screen.getByLabelText(/Passwort/), "geheim");
    await userEvent.click(screen.getByRole("button", { name: /Speichern und anmelden/ }));

    expect(await screen.findByText(/Wartet auf den Prüfdienst/)).toBeInTheDocument();
  });

  it("nennt ein falsches Passwort beim Namen", async () => {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(
      auftrag({ zustand: "gescheitert", meldung: "DFBnet hat die Anmeldung abgelehnt" }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "wer");
    await userEvent.type(screen.getByLabelText(/Passwort/), "falsch");
    await userEvent.click(screen.getByRole("button", { name: /Speichern und anmelden/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/abgelehnt/);
  });

  it("geht nach geglückter Probe zu den Staffeln", async () => {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(
      auftrag({ zustand: "fertig", meldung: "Die Anmeldung bei DFBnet hat geklappt" }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "wer");
    await userEvent.type(screen.getByLabelText(/Passwort/), "geheim");
    await userEvent.click(screen.getByRole("button", { name: /Speichern und anmelden/ }));

    expect(
      await screen.findByRole("button", { name: /Staffeln holen/ }),
    ).toBeInTheDocument();
  });

  it("sperrt das Speichern, wenn der Schlüssel fehlt", async () => {
    // Abgelegt wuerde dann nichts. Das soll dastehen, bevor jemand ein
    // Passwort eintippt -- und nicht danach.
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(
      stand({ schluessel_vorhanden: false }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "wer");
    await userEvent.type(screen.getByLabelText(/Passwort/), "geheim");

    expect(screen.getByRole("button", { name: /Speichern und anmelden/ })).toBeDisabled();
  });

  it("lässt sich überspringen und hakt sich dabei ab", async () => {
    // Ein Weg, der sich nicht schliessen laesst, ist eine Sackgasse.
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    const speichern = vi
      .spyOn(api, "speichereEinstellungen")
      .mockResolvedValue({} as never);
    const fertig = vi.fn();

    render(<Einrichtung onFertig={fertig} />);
    await userEvent.click(await screen.findByRole("button", { name: /Später/ }));

    await waitFor(() =>
      expect(speichern).toHaveBeenCalledWith({ einrichtung_erledigt: true }),
    );
    expect(fertig).toHaveBeenCalled();
  });

  it("zählt am Ende, was wirklich dasteht", async () => {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(
      stand({ schritt: "staffeln", zugang: true }),
    );
    vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(
      auftrag({
        art: "staffeln",
        zustand: "fertig",
        meldung: "3 angelegt, 0 aufgefrischt",
      }),
    );

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Staffeln holen/ }));

    // Nicht findByRole("heading") und dann auf den Text prüfen: das greift
    // die Überschrift des vorigen Schrittes ("Deine Staffeln"), die noch
    // dasteht, und prüft sie auf "Fertig". Unter Last - im vollen Lauf mit
    // Coverage - war das in zwei von fünf Durchgängen rot. Mit dem Namen im
    // Aufruf wartet findByRole, bis die richtige Überschrift da ist.
    expect(await screen.findByRole("heading", { name: /Fertig/ })).toBeInTheDocument();
  });
});

describe("Der Weg zum Leitfaden", () => {
  it("steht gleich am Anfang", async () => {
    // Wer noch nicht weiß, was das Programm tut, soll es nachlesen können,
    // bevor er ein Passwort eintippt.
    const lesen = vi.fn();
    render(<Einrichtung onFertig={vi.fn()} onLeitfaden={lesen} />);

    await userEvent.click(await screen.findByRole("button", { name: "Leitfaden lesen" }));

    expect(lesen).toHaveBeenCalled();
  });
});

/**
 * Was zwischen „Speichern" und „angemeldet" passiert.
 *
 * Am 30.11.2026 stand eine Anmeldeprobe fünf Minuten auf „Wartet auf den
 * Prüfdienst", und dann kam „Failed to fetch". Auf dem Pi lief gar kein
 * Prüfdienst - und die Seite zeigte dazu dasselbe wie zu einem, der gleich
 * kommt. Ab jetzt steht da, an welcher Stelle es hängt und warum.
 */
describe("Der Ablauf der Anmeldeprobe", () => {
  async function anmelden(antwort: api.Auftrag) {
    vi.spyOn(api, "ladeEinrichtung").mockResolvedValue(stand());
    vi.spyOn(api, "speichereZugang").mockResolvedValue(undefined);
    vi.spyOn(api, "fordereAuftragAn").mockResolvedValue(antwort);

    render(<Einrichtung onFertig={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: /Los geht/ }));
    await userEvent.type(screen.getByLabelText("Benutzerkennung"), "wer");
    await userEvent.type(screen.getByLabelText(/Passwort/), "geheim");
    await userEvent.click(screen.getByRole("button", { name: /Speichern und anmelden/ }));
    return screen.findByRole("list", { name: "Ablauf" });
  }

  it("zeigt die Schritte und markiert den, an dem es gerade steht", async () => {
    const ablauf = await anmelden(auftrag({ zustand: "angefordert" }));

    const schritte = within(ablauf).getAllByRole("listitem");
    expect(schritte).toHaveLength(3);
    expect(schritte[0]).toHaveTextContent(/Zugang verschlüsselt gespeichert/);
    expect(schritte[0]).toHaveTextContent(/erledigt/);
    expect(schritte[1]).toHaveTextContent(/Prüfdienst/);
    expect(schritte[1]).toHaveAttribute("aria-current", "step");
    expect(schritte[2]).toHaveTextContent(/Anmeldung bei DFBnet/);
    expect(schritte[2]).not.toHaveAttribute("aria-current");
  });

  it("rückt weiter, sobald der Prüfdienst arbeitet, und nennt seinen Schritt", async () => {
    const ablauf = await anmelden(
      auftrag({ zustand: "laeuft", schritt: "Öffne die Anmeldeseite", fortschritt: 30 }),
    );

    const schritte = within(ablauf).getAllByRole("listitem");
    expect(schritte[1]).toHaveTextContent(/erledigt/);
    expect(schritte[2]).toHaveAttribute("aria-current", "step");
    expect(schritte[2]).toHaveTextContent(/Öffne die Anmeldeseite/);
  });

  it("sagt, wenn kein Prüfdienst eingerichtet ist - statt endlos zu warten", async () => {
    await anmelden(auftrag({ zustand: "angefordert", pruefdienst: "fehlt" }));

    const hinweis = await screen.findByRole("status", { name: /Prüfdienst/ });
    expect(hinweis).toHaveTextContent(/kein Prüfdienst eingerichtet/);
    // Was gilt: der Zugang ist abgelegt und geht nicht verloren.
    expect(hinweis).toHaveTextContent(/Zugang ist gespeichert/);
  });

  it("sagt, wenn der Prüfdienst sich nicht meldet", async () => {
    await anmelden(auftrag({ zustand: "angefordert", pruefdienst: "still" }));

    expect(await screen.findByRole("status", { name: /Prüfdienst/ })).toHaveTextContent(
      /meldet sich nicht/,
    );
  });

  it("schweigt darüber, solange der Prüfdienst da ist", async () => {
    await anmelden(auftrag({ zustand: "angefordert", pruefdienst: "bereit" }));

    expect(screen.queryByRole("status", { name: /Prüfdienst/ })).not.toBeInTheDocument();
  });

  it("zeigt bei einem Verbindungsfehler kein „Failed to fetch“ und fragt weiter", async () => {
    // Ein Telefon, das kurz das Netz verliert, ist kein gescheiterter
    // Auftrag. Der Satz aus dem Browser hilft niemandem.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const nachsehen = vi
        .spyOn(api, "ladeAuftrag")
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockResolvedValue(auftrag({ zustand: "laeuft", schritt: "Melde mich an" }));

      await anmelden(auftrag({ zustand: "angefordert" }));

      await vi.advanceTimersByTimeAsync(2100);
      expect(await screen.findByText(/Keine Verbindung zum Pi/)).toBeInTheDocument();
      expect(screen.queryByText(/Failed to fetch/)).not.toBeInTheDocument();

      await vi.advanceTimersByTimeAsync(2100);
      expect(await screen.findByText(/Melde mich an/)).toBeInTheDocument();
      expect(screen.queryByText(/Keine Verbindung zum Pi/)).not.toBeInTheDocument();
      expect(nachsehen).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("sagt, wie lange es schon dauert", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-30T04:01:05Z"));
    try {
      const ablauf = await anmelden(
        auftrag({ zustand: "angefordert", angelegt: "2026-11-30T04:00:00Z" }),
      );

      expect(within(ablauf).getAllByRole("listitem")[1]).toHaveTextContent(/seit 1:05/);
    } finally {
      vi.useRealTimers();
    }
  });
});
