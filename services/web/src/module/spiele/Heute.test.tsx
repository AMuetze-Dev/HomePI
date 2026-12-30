import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import * as api from "./api";
import type { Tagesrangliste } from "./api";
import { SpieleSeite } from "./SpieleSeite";

function Adresse() {
  const ort = useLocation();
  return <output aria-label="Adresse">{ort.pathname + ort.search}</output>;
}

function zeige(adresse = "/modul/spiele/heute") {
  return render(
    <MemoryRouter initialEntries={[adresse]}>
      <Routes>
        <Route
          path="*"
          element={
            <>
              <SpieleSeite unterseite="heute" />
              <Adresse />
            </>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

function heute(): string {
  const d = new Date();
  const zwei = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${zwei(d.getMonth() + 1)}-${zwei(d.getDate())}`;
}

function liste(rest: Partial<Tagesrangliste> = {}): Tagesrangliste {
  return {
    datum: heute(),
    gesamt: [
      { platz: 1, name: "Lisa", punkte: 2, gespielt: 2 },
      { platz: 2, name: "Aaron", punkte: 0, gespielt: 2 },
    ],
    spiele: [
      {
        kennung: "memorytag",
        titel: "Memory des Tages",
        eintraege: [
          { platz: 1, name: "Lisa", text: "12 Züge · 1:05", geschafft: true },
          { platz: 2, name: "Aaron", text: "14 Züge · 0:58", geschafft: true },
        ],
      },
      {
        kennung: "codetag",
        titel: "Codeknacker des Tages",
        eintraege: [
          { platz: 1, name: "Lisa", text: "4 Züge · 1:30", geschafft: true },
          { platz: 2, name: "Aaron", text: "nicht geschafft", geschafft: false },
          { platz: null, name: "Mia", text: "spielt noch", geschafft: false },
        ],
      },
    ],
    ...rest,
  };
}

afterEach(() => vi.restoreAllMocks());

describe("Rangliste des Tages", () => {
  it("zeigt alle, die heute gespielt haben - gesamt und je Spiel", async () => {
    const laden = vi.spyOn(api, "ladeTagesrangliste").mockResolvedValue(liste());
    zeige();

    const gesamt = within(await screen.findByRole("list", { name: "Gesamt" }));
    const zeilen = gesamt.getAllByRole("listitem");
    expect(zeilen[0]).toHaveTextContent("1.Lisa2 Punkte");
    expect(zeilen[1]).toHaveTextContent("2.Aaron0 Punkte");
    expect(laden).toHaveBeenCalledWith(null, expect.anything());

    const code = within(screen.getByRole("list", { name: "Codeknacker des Tages" }));
    expect(code.getByText("nicht geschafft")).toBeInTheDocument();
    expect(code.getAllByRole("listitem")[2]).toHaveTextContent("Mia");
    expect(code.getAllByRole("listitem")[2]).toHaveTextContent("spielt noch");
    // Die Regel steht dabei - sonst wundert sich, wer schneller war.
    expect(screen.getByText(/zuerst die Züge/)).toBeInTheDocument();
  });

  it("blättert zum Vortag - nicht in die Zukunft", async () => {
    const laden = vi.spyOn(api, "ladeTagesrangliste").mockResolvedValue(liste());
    zeige();
    await screen.findByRole("list", { name: "Gesamt" });
    expect(screen.getByRole("button", { name: "Nächster Tag" })).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "Vortag" }));
    const gestern = new Date();
    gestern.setDate(gestern.getDate() - 1);
    const iso = `${gestern.getFullYear()}-${String(gestern.getMonth() + 1).padStart(2, "0")}-${String(gestern.getDate()).padStart(2, "0")}`;
    expect(screen.getByLabelText("Adresse")).toHaveTextContent(
      `/modul/spiele/heute?datum=${iso}`,
    );
    expect(laden).toHaveBeenLastCalledWith(iso, expect.anything());
  });

  it("ohne Spiele: sagt, was zu tun ist", async () => {
    vi.spyOn(api, "ladeTagesrangliste").mockResolvedValue(
      liste({ spiele: [], gesamt: [] }),
    );
    zeige();
    expect(
      await screen.findByText("Heute hat noch niemand gespielt"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Zu den Spielen" })).toHaveAttribute(
      "href",
      "/modul/spiele",
    );
  });

  it("ein Fehler steht wörtlich da, mit erneutem Versuch", async () => {
    const laden = vi
      .spyOn(api, "ladeTagesrangliste")
      .mockRejectedValueOnce(new ApiError("Die Datenbank schläft.", 503))
      .mockResolvedValue(liste());
    zeige();
    expect(await screen.findByText("Die Datenbank schläft.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Erneut versuchen" }));
    expect(await screen.findByRole("list", { name: "Gesamt" })).toBeInTheDocument();
    expect(laden).toHaveBeenCalledTimes(2);
  });
});
