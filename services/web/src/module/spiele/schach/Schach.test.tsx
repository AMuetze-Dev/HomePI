import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SchachSicht } from "../api";
import { SchachSpieler } from "./SchachSpieler";
import { SchachTafel } from "./SchachTafel";

const NAMEN = ["Aaron", "Lisa"];

/** Die Grundstellung, a1 zuerst - wie der Server sie schickt. */
function grundstellung(): string[] {
  const felder = Array<string>(64).fill("");
  const offizier = ["R", "N", "B", "Q", "K", "B", "N", "R"];
  offizier.forEach((f, x) => {
    felder[x] = `w${f}`;
    felder[56 + x] = `b${f}`;
    felder[8 + x] = "wP";
    felder[48 + x] = "bP";
  });
  return felder;
}

function schach(rest: Partial<SchachSicht> = {}): SchachSicht {
  return {
    spiel: "schach",
    felder: grundstellung(),
    weiss: 1,
    dran: 1,
    schach: false,
    letzter: null,
    zuege: { e2: ["e3", "e4"], g1: ["f3", "h3"] },
    geschlagen: [],
    notation: [],
    remis_angeboten: null,
    ...rest,
  };
}

function brett() {
  return screen.getByRole("group", { name: "Schachbrett" });
}

describe("Schach am Handy", () => {
  it("zieht mit zwei Tipps: Figur, dann Ziel", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SchachSpieler sicht={schach()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    expect(screen.getByText("Du bist dran")).toBeInTheDocument();
    expect(screen.getByText("Du spielst Weiß")).toBeInTheDocument();

    const ziel = within(brett()).getByRole("button", { name: "e4" });
    expect(ziel).toBeDisabled();
    await userEvent.click(
      within(brett()).getByRole("button", { name: "e2: weißer Bauer" }),
    );
    expect(ziel).toBeEnabled();
    await userEvent.click(ziel);
    expect(ziehe).toHaveBeenCalledWith({ art: "zug", von: "e2", nach: "e4" });
  });

  it("nur Figuren mit einem Zug lassen sich antippen", () => {
    render(<SchachSpieler sicht={schach()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    expect(
      within(brett()).getByRole("button", { name: "g1: weißer Springer" }),
    ).toBeEnabled();
    expect(
      within(brett()).getByRole("button", { name: "e1: weißer König" }),
    ).toBeDisabled();
    expect(
      within(brett()).getByRole("button", { name: "e7: schwarzer Bauer" }),
    ).toBeDisabled();
  });

  it("ein zweiter Tipp auf die Figur legt sie wieder hin", async () => {
    render(<SchachSpieler sicht={schach()} sitz={1} namen={NAMEN} ziehe={vi.fn()} />);
    const bauer = within(brett()).getByRole("button", { name: "e2: weißer Bauer" });
    await userEvent.click(bauer);
    expect(bauer).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(bauer);
    expect(bauer).toHaveAttribute("aria-pressed", "false");
    expect(within(brett()).getByRole("button", { name: "e4" })).toBeDisabled();
  });

  it("Schwarz sieht das Brett von seiner Seite", () => {
    render(
      <SchachSpieler
        sicht={schach({ dran: 1, zuege: {} })}
        sitz={2}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Du spielst Schwarz")).toBeInTheDocument();
    expect(screen.getByText("Aaron ist dran")).toBeInTheDocument();
    const felder = within(brett()).getAllByRole("button");
    expect(felder[0]).toHaveAccessibleName("h1: weißer Turm");
    expect(felder[63]).toHaveAccessibleName("a8: schwarzer Turm");
  });

  it("fragt bei der Umwandlung, wozu der Bauer wird", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    const felder = Array<string>(64).fill("");
    felder[4] = "wK";
    felder[63] = "bK";
    felder[6 * 8] = "wP";
    render(
      <SchachSpieler
        sicht={schach({ felder, zuege: { a7: ["a8"], e1: ["d1"] } })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    await userEvent.click(
      within(brett()).getByRole("button", { name: "a7: weißer Bauer" }),
    );
    await userEvent.click(within(brett()).getByRole("button", { name: "a8" }));
    expect(ziehe).not.toHaveBeenCalled();
    const wahl = screen.getByRole("group", { name: "Umwandeln in" });
    await userEvent.click(within(wahl).getByRole("button", { name: "Springer" }));
    expect(ziehe).toHaveBeenCalledWith({
      art: "zug",
      von: "a7",
      nach: "a8",
      umwandlung: "S",
    });
  });

  it("zeigt die Meldung des Servers, wenn ein Zug scheitert", async () => {
    const ziehe = vi.fn().mockRejectedValue(new Error("Dieser Zug ist nicht erlaubt."));
    render(<SchachSpieler sicht={schach()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(
      within(brett()).getByRole("button", { name: "e2: weißer Bauer" }),
    );
    await userEvent.click(within(brett()).getByRole("button", { name: "e4" }));
    expect(await screen.findByText("Dieser Zug ist nicht erlaubt.")).toBeInTheDocument();
  });

  it("meldet Schach", () => {
    render(
      <SchachSpieler
        sicht={schach({ schach: true })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Schach!")).toBeInTheDocument();
  });

  it("bietet Remis an", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(<SchachSpieler sicht={schach()} sitz={1} namen={NAMEN} ziehe={ziehe} />);
    await userEvent.click(screen.getByRole("button", { name: "Remis anbieten" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "remis_anbieten" });
  });

  it("wer ein Remis angeboten hat, wartet auf die Antwort", () => {
    render(
      <SchachSpieler
        sicht={schach({ remis_angeboten: 1 })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(screen.getByText("Remis angeboten – Lisa entscheidet.")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Remis anbieten" }),
    ).not.toBeInTheDocument();
  });

  it("nimmt ein angebotenes Remis an oder lehnt ab", async () => {
    const ziehe = vi.fn().mockResolvedValue(undefined);
    render(
      <SchachSpieler
        sicht={schach({ remis_angeboten: 2 })}
        sitz={1}
        namen={NAMEN}
        ziehe={ziehe}
      />,
    );
    expect(screen.getByText("Lisa bietet Remis an.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remis annehmen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "remis_annehmen" });
    await userEvent.click(screen.getByRole("button", { name: "Ablehnen" }));
    expect(ziehe).toHaveBeenCalledWith({ art: "remis_ablehnen" });
  });

  it("nach dem Ende ist nichts mehr zu tun", () => {
    render(
      <SchachSpieler
        sicht={schach({ dran: null, zuege: {} })}
        sitz={1}
        namen={NAMEN}
        ziehe={vi.fn()}
      />,
    );
    expect(
      screen.queryByRole("button", { name: "Remis anbieten" }),
    ).not.toBeInTheDocument();
  });
});

describe("Schach auf der Tafel", () => {
  it("zeigt das Brett mit Weiß unten, die Züge und wer dran ist", () => {
    const felder = grundstellung();
    felder[12] = "";
    felder[28] = "wP";
    render(
      <SchachTafel
        sicht={schach({
          felder,
          dran: 2,
          zuege: {},
          letzter: ["e2", "e4"],
          notation: ["e2-e4"],
          geschlagen: [],
        })}
        namen={NAMEN}
      />,
    );
    const bilder = within(brett()).getAllByRole("img");
    expect(bilder[0]).toHaveAccessibleName("a8: schwarzer Turm");
    expect(
      within(brett()).getByRole("img", { name: "e4: weißer Bauer" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText("Lisa ist dran")).toBeInTheDocument();
    expect(screen.getByText("Aaron spielt Weiß")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Züge" })).toHaveTextContent("e2-e4");
  });

  it("zeigt geschlagene Figuren und ein Remisangebot", () => {
    render(
      <SchachTafel
        sicht={schach({ geschlagen: ["bP", "wN"], remis_angeboten: 1 })}
        namen={NAMEN}
      />,
    );
    expect(
      screen.getByRole("img", { name: "Geschlagen: schwarzer Bauer" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: "Geschlagen: weißer Springer" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Aaron bietet Remis an.")).toBeInTheDocument();
  });
});
