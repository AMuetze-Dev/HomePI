import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { TatortDing, TatortSicht } from "../api";
import { TatortSpieler } from "./TatortSpieler";
import { TatortTafel } from "./TatortTafel";

const NAMEN = ["Aaron", "Lisa"];

const werkzeug = (name: string) =>
  within(screen.getByRole("group", { name: "Was ein Tipp setzt" })).getByRole("button", {
    name,
  });

function tatort(rest: Partial<TatortSicht> = {}): TatortSicht {
  // Links die Küche (Spalten a-c), rechts das Bad.
  const raeume = Array.from({ length: 36 }, (_, i) => (i % 6 < 3 ? 0 : 1));
  const dinge = Array<TatortDing | null>(36).fill(null);
  dinge[0] = "tisch";
  dinge[7] = "stuhl";
  return {
    spiel: "tatort",
    groesse: 6,
    personen: ["Anna", "Bruno", "Clara", "David", "Emil", "Viktor"],
    opfer: 5,
    raeume,
    raumnamen: ["Küche", "Bad"],
    dinge,
    hinweise: ["Anna saß auf einem Stuhl.", "Bruno war im Bad."],
    abgehakt: [1],
    platz: [null, 3, null, null, null, null],
    kreuze: [8],
    notizen: [],
    angeklagt: [],
    versuche: 3,
    loesung: null,
    taeter: null,
    ...rest,
  };
}

describe("Tatort am Handy", () => {
  it("stellt die gewählte Person auf ein Feld", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TatortSpieler sicht={tatort()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const plan = screen.getByRole("group", { name: "Grundriss" });
    expect(within(plan).getByRole("button", { name: "a6: Küche, Tisch" })).toBeDisabled();
    expect(within(plan).getByRole("button", { name: "d6: Bad, Bruno" })).toBeEnabled();
    expect(within(plan).getByRole("button", { name: "c5: Küche, Kreuz" })).toBeEnabled();
    await userEvent.click(werkzeug("Anna"));
    await userEvent.click(within(plan).getByRole("button", { name: "b5: Küche, Stuhl" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", person: 0, feld: 7 });
  });

  it("nimmt eine Person mit einem zweiten Tipp wieder weg und setzt Kreuze", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TatortSpieler sicht={tatort()} sitz={2} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(werkzeug("Bruno"));
    await userEvent.click(screen.getByRole("button", { name: "d6: Bad, Bruno" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "setzen", person: 1, feld: null });
    await userEvent.click(werkzeug("Kreuz"));
    await userEvent.click(screen.getByRole("button", { name: "f1: Bad" }));
    expect(ziehe).toHaveBeenLastCalledWith({ art: "kreuz", feld: 35 });
  });

  it("Notizen: mit „Nur notieren“ setzt ein Tipp einen kleinen Buchstaben statt der Person", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TatortSpieler sicht={tatort()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    const notieren = screen.getByRole("checkbox", { name: /Nur notieren/ });
    // Ohne Person gewählt ist erst Anna dran - wie beim Aufstellen.
    await userEvent.click(notieren);
    await userEvent.click(werkzeug("Clara"));
    await userEvent.click(screen.getByRole("button", { name: "e1: Bad" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "notiz", feld: 34, person: 2 });
    expect(screen.getByText(/Clara könnte hier gewesen sein/)).toBeInTheDocument();
    // Das Kreuz ist kein Notizwerkzeug: dann ist der Schalter aus.
    await userEvent.click(werkzeug("Kreuz"));
    expect(screen.getByRole("checkbox", { name: /Nur notieren/ })).toBeDisabled();
  });

  it("zeigt Notizen im Feld und nennt sie", () => {
    render(
      <TatortSpieler
        sicht={tatort({
          notizen: [
            [34, 0],
            [34, 2],
          ],
        })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    const feld = screen.getByRole("button", { name: "e1: Bad, notiert: Anna, Clara" });
    expect(within(feld).getByText("A")).toBeInTheDocument();
    expect(within(feld).getByText("C")).toBeInTheDocument();
  });

  it("wo jemand steht, treten die Notizen zurück", () => {
    render(
      <TatortSpieler
        sicht={tatort({ notizen: [[3, 0]] })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "d6: Bad, Bruno" })).toBeInTheDocument();
  });

  it("hakt Hinweise ab", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<TatortSpieler sicht={tatort()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByRole("checkbox", { name: "Bruno war im Bad." })).toBeChecked();
    await userEvent.click(
      screen.getByRole("checkbox", { name: "Anna saß auf einem Stuhl." }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "abhaken", hinweis: 0 });
  });

  it("klagt erst nach der Wahl an, falsche Verdächtige sind raus", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <TatortSpieler
        sicht={tatort({ angeklagt: [2] })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    const anklage = screen.getByRole("region", { name: "Anklagen" });
    expect(within(anklage).getByText(/Noch 2 Versuche/)).toBeInTheDocument();
    expect(within(anklage).getByRole("button", { name: "Clara" })).toBeDisabled();
    expect(within(anklage).queryByRole("button", { name: "Viktor" })).toBeNull();
    expect(within(anklage).getByRole("button", { name: "Anklagen" })).toBeDisabled();
    await userEvent.click(within(anklage).getByRole("button", { name: "David" }));
    await userEvent.click(
      within(anklage).getByRole("button", { name: "David anklagen" }),
    );
    expect(ziehe).toHaveBeenCalledWith({ art: "anklagen", person: 3 });
  });
});

describe("Tatort auf der Tafel", () => {
  it("zeigt am Ende, wo alle wirklich waren", () => {
    render(
      <TatortTafel
        sicht={tatort({
          loesung: [7, 3, 14, 21, 28, 11],
          taeter: 0,
          platz: Array(6).fill(null),
        })}
        namen={NAMEN}
      />,
    );
    expect(screen.getByText("Anna war es.")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "b5: Küche, Stuhl, Anna" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "f5: Bad, Viktor" })).toBeInTheDocument();
  });
});
