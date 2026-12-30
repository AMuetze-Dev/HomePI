import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import { bewirkt, oeffentlicheFrage, rundenstand } from "./testdaten";

function handy() {
  return render(
    <MemoryRouter initialEntries={["/modul/quiz/spielen?code=ABC234"]}>
      {mitAnmeldung(<QuizSeite unterseite="spielen" />, null)}
    </MemoryRouter>,
  );
}

function mitAntwort(auswahl: number[]) {
  return rundenstand({
    frage: oeffentlicheFrage({ typ: "auswahl", optionen: ["Rot", "Blau", "Grün"] }),
    ich: {
      ...rundenstand().ich!,
      antwort: { wert: { auswahl }, eingeloggt: true, punkte: null, richtig: null },
    },
  });
}

beforeEach(() => {
  vi.spyOn(client, "fetchOeffentlicheUrl").mockResolvedValue(null);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Mitspielen am Handy", () => {
  it("gibt bei einer Antwort mit einem Tipp ab - und ändert mit dem nächsten", async () => {
    const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "auswahl", optionen: ["Rot", "Blau", "Grün"] }),
      }),
    );
    const antworte = vi.spyOn(api, "antworte");
    bewirkt(laden, antworte, mitAntwort([1]));
    handy();

    await userEvent.click(await screen.findByRole("radio", { name: "Blau" }));
    expect(antworte).toHaveBeenCalledWith("ABC234", { auswahl: [1], eingeloggt: true });
    expect(
      screen.queryByRole("button", { name: /Antwort abgeben/ }),
    ).not.toBeInTheDocument();
    expect(await screen.findByText("Abgegeben")).toBeInTheDocument();

    bewirkt(laden, antworte, mitAntwort([2]));
    await userEvent.click(screen.getByRole("radio", { name: "Grün" }));
    expect(antworte).toHaveBeenLastCalledWith("ABC234", {
      auswahl: [2],
      eingeloggt: true,
    });
  });

  it("verlangt bei mehreren richtigen den Knopf", async () => {
    const mehrere = oeffentlicheFrage({
      typ: "auswahl",
      optionen: ["Rot", "Blau", "Grün"],
      mehrfach: true,
    });
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(rundenstand({ frage: mehrere }));
    const antworte = vi
      .spyOn(api, "antworte")
      .mockResolvedValue({ ...mitAntwort([0, 2]), frage: mehrere });
    const abgegeben = expect.objectContaining({ eingeloggt: true }) as unknown;
    handy();

    // Ein Entwurf darf schon unterwegs sein, eine Abgabe nicht.
    await userEvent.click(await screen.findByRole("checkbox", { name: "Rot" }));
    expect(antworte).not.toHaveBeenCalledWith("ABC234", abgegeben);
    await userEvent.click(screen.getByRole("checkbox", { name: "Grün" }));
    expect(antworte).not.toHaveBeenCalledWith("ABC234", abgegeben);
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    await waitFor(() =>
      expect(antworte).toHaveBeenLastCalledWith("ABC234", {
        auswahl: [0, 2],
        eingeloggt: true,
      }),
    );
  });

  it("tippt in einer gesperrten Frage nichts ab", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        phase: "gesperrt",
        frage: oeffentlicheFrage({ typ: "auswahl", optionen: ["Rot", "Blau"] }),
      }),
    );
    const antworte = vi.spyOn(api, "antworte");
    handy();
    expect(await screen.findByRole("radio", { name: "Rot" })).toBeDisabled();
    expect(antworte).not.toHaveBeenCalled();
  });
});

describe("Buzzer am Handy", () => {
  const buzzerfrage = oeffentlicheFrage({ typ: "buzzer", optionen: [] });

  it("ist der große Knopf, solange niemand dran ist", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: buzzerfrage }),
    );
    handy();
    expect(await screen.findByRole("button", { name: "Buzzer" })).toBeEnabled();
  });

  it("wird zum Anstellen, sobald jemand anderes dran ist", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage, buzzer: "Ben" }));
    const buzzere = vi.spyOn(api, "buzzere");
    bewirkt(
      laden,
      buzzere,
      rundenstand({
        frage: buzzerfrage,
        buzzer: "Ben",
        ich: { ...rundenstand().ich!, buzzer_position: 2, buzzer_urteil: "wartet" },
      }),
    );
    handy();
    const knopf = await screen.findByRole("button", { name: "Anstellen" });
    expect(knopf).toHaveAttribute("data-nachruecken", "true");
    expect(screen.getByText(/Ben ist dran/)).toBeInTheDocument();
    await userEvent.click(knopf);
    expect(buzzere).toHaveBeenCalledWith("ABC234", expect.any(Number));
    expect(
      await screen.findByText("Du bist auf Platz 2 in der Reihe."),
    ).toBeInTheDocument();
  });
});

describe("Buzzer bei schlechtem Netz", () => {
  // Wer zuerst beim Server ankommt, war nicht unbedingt zuerst: Das Handy
  // misst selbst, wie lange es vom Anzeigen bis zum Druck dauerte.
  const buzzerfrage = oeffentlicheFrage({ typ: "buzzer", optionen: [] });
  let uhr = 0;
  beforeEach(() => {
    uhr = 1000;
    vi.spyOn(performance, "now").mockImplementation(() => uhr);
  });

  it("schickt die Zeit vom Anzeigen bis zum Druck mit", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: buzzerfrage }),
    );
    const buzzere = vi
      .spyOn(api, "buzzere")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    handy();
    const knopf = await screen.findByRole("button", { name: "Buzzer" });
    await act(() => Promise.resolve()); // Effekte laufen, bevor jemand tippt
    uhr = 1420;
    fireEvent.click(knopf);
    expect(buzzere).toHaveBeenCalledWith("ABC234", 420);
  });

  it("ist zu, bis die Leitung freigibt - die Frage steht schon da", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: buzzerfrage, buzzer_frei_seit: null }),
    );
    handy();
    expect(await screen.findByText(buzzerfrage.text!)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Buzzer" })).toBeDisabled();
    expect(screen.getByText(/gleich gibt die Leitung ihn frei/)).toBeInTheDocument();
  });

  it("misst jede Freigabe von neuem - auch wenn das Sperren dazwischen verloren ging", async () => {
    const laden = vi
      .spyOn(api, "ladeRundenstand")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    const buzzere = vi
      .spyOn(api, "buzzere")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    handy();
    await screen.findByRole("button", { name: "Buzzer" });
    await act(() => Promise.resolve());
    uhr = 50_000;
    laden.mockResolvedValue(
      rundenstand({ frage: buzzerfrage, buzzer_frei_seit: "2026-11-28T20:00:49Z" }),
    );
    const vorher = laden.mock.calls.length;
    fireEvent(window, new Event("online"));
    fireEvent(document, new Event("visibilitychange"));
    await vi.waitFor(() => expect(laden.mock.calls.length).toBeGreaterThan(vorher));
    await act(() => Promise.resolve());
    uhr = 50_350;
    fireEvent.click(screen.getByRole("button", { name: "Buzzer" }));
    expect(buzzere).toHaveBeenCalledWith("ABC234", 350);
  });

  it("mit Bild zählt erst, wenn das Bild zu sehen ist", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: { ...buzzerfrage, hat_bild: true }, bild_sichtbar: true }),
    );
    const buzzere = vi
      .spyOn(api, "buzzere")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    handy();
    const bild = await screen.findByRole("img", { name: "Bild zur Frage" });
    await act(() => Promise.resolve());
    uhr = 4000; // so lange brauchte das Bild übers Netz
    fireEvent.load(bild);
    await act(() => Promise.resolve());
    uhr = 4300;
    fireEvent.click(screen.getByRole("button", { name: "Buzzer" }));
    expect(buzzere).toHaveBeenCalledWith("ABC234", 300);
  });

  it("kam das Bild nie an, misst es nichts - dann zählt der Eingang beim Server", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: { ...buzzerfrage, hat_bild: true }, bild_sichtbar: true }),
    );
    const buzzere = vi
      .spyOn(api, "buzzere")
      .mockResolvedValue(rundenstand({ frage: buzzerfrage }));
    handy();
    fireEvent.click(await screen.findByRole("button", { name: "Buzzer" }));
    expect(buzzere).toHaveBeenCalledWith("ABC234", undefined);
  });

  it("nach dem Druck: wird ausgewertet, bis feststeht, wer zuerst war", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: buzzerfrage,
        buzzer_wertet: true,
        ich: { ...rundenstand().ich!, buzzer_position: 1, buzzer_urteil: "wartet" },
      }),
    );
    handy();
    expect(await screen.findByText("Gedrückt - wird ausgewertet …")).toBeInTheDocument();
    expect(screen.queryByText(/Du bist dran/)).not.toBeInTheDocument();
  });

  it("zeigt den Punkt, den eine falsche Antwort anderer bringt", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: buzzerfrage,
        ich: { ...rundenstand().ich!, buzzer_trost: 2 },
      }),
    );
    handy();
    expect(await screen.findByText("Falsch gebuzzert: +2 für dich")).toBeInTheDocument();
  });

  it("der Punkt steht auch nach dem Auflösen da - und ohne ihn nichts", async () => {
    const laden = vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        phase: "aufgeloest",
        frage: buzzerfrage,
        ich: { ...rundenstand().ich!, buzzer_trost: 1 },
      }),
    );
    const { unmount } = handy();
    expect(await screen.findByText("Falsch gebuzzert: +1 für dich")).toBeInTheDocument();
    unmount();

    laden.mockResolvedValue(rundenstand({ phase: "aufgeloest", frage: buzzerfrage }));
    handy();
    expect(await screen.findByText("Diese Frage ist entschieden.")).toBeInTheDocument();
    expect(screen.queryByText(/Falsch gebuzzert/)).not.toBeInTheDocument();
  });

  it("ohne Vorrat kommt das Bild klein, nicht in voller Größe", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "bild", hat_bild: true }),
        bild_sichtbar: true,
      }),
    );
    handy();
    const bild = await screen.findByRole("img", { name: "Bild zur Frage" });
    expect(bild.getAttribute("src")).toContain("groesse=klein");
  });
});
