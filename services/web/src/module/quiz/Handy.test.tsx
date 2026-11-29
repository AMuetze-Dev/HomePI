import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "../../api/client";
import { mitAnmeldung } from "../../testhilfen";
import * as api from "./api";
import { QuizSeite } from "./QuizSeite";
import { oeffentlicheFrage, rundenstand } from "./testdaten";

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
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({ typ: "auswahl", optionen: ["Rot", "Blau", "Grün"] }),
      }),
    );
    const antworte = vi.spyOn(api, "antworte").mockResolvedValue(mitAntwort([1]));
    handy();

    await userEvent.click(await screen.findByRole("radio", { name: "Blau" }));
    expect(antworte).toHaveBeenCalledWith("ABC234", { auswahl: [1], eingeloggt: true });
    expect(
      screen.queryByRole("button", { name: /Antwort abgeben/ }),
    ).not.toBeInTheDocument();
    expect(await screen.findByText("Abgegeben")).toBeInTheDocument();

    antworte.mockResolvedValue(mitAntwort([2]));
    await userEvent.click(screen.getByRole("radio", { name: "Grün" }));
    expect(antworte).toHaveBeenLastCalledWith("ABC234", {
      auswahl: [2],
      eingeloggt: true,
    });
  });

  it("verlangt bei mehreren richtigen den Knopf", async () => {
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({
        frage: oeffentlicheFrage({
          typ: "auswahl",
          optionen: ["Rot", "Blau", "Grün"],
          mehrfach: true,
        }),
      }),
    );
    const antworte = vi.spyOn(api, "antworte").mockResolvedValue(mitAntwort([0, 2]));
    handy();

    await userEvent.click(await screen.findByRole("checkbox", { name: "Rot" }));
    expect(antworte).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("checkbox", { name: "Grün" }));
    await userEvent.click(screen.getByRole("button", { name: "Antwort abgeben" }));
    expect(antworte).toHaveBeenCalledWith("ABC234", {
      auswahl: [0, 2],
      eingeloggt: true,
    });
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
    vi.spyOn(api, "ladeRundenstand").mockResolvedValue(
      rundenstand({ frage: buzzerfrage, buzzer: "Ben" }),
    );
    const buzzere = vi.spyOn(api, "buzzere").mockResolvedValue(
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
    expect(buzzere).toHaveBeenCalledWith("ABC234");
    expect(
      await screen.findByText("Du bist auf Platz 2 in der Reihe."),
    ).toBeInTheDocument();
  });
});
