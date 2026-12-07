import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Ergebnis } from "./Ergebnis";
import { ERGEBNIS } from "./testdaten";

describe("Ergebnis einer Prüfung", () => {
  it("nennt je Spieler das Urteil", () => {
    render(<Ergebnis pruefung={ERGEBNIS} />);
    const liste = screen.getByRole("list", { name: "Spieler" });
    const zeilen = within(liste).getAllByRole("listitem");
    expect(zeilen).toHaveLength(3);
    expect(zeilen[0]).toHaveTextContent("Tom Krüger");
    expect(zeilen[0]).toHaveTextContent("nicht spielberechtigt");
    expect(zeilen[2]).toHaveTextContent("Max Schulz");
    expect(zeilen[2]).toHaveTextContent("spielberechtigt");
  });

  it("zeigt beim Verstoß Paragraf, Grund und Erklärung", () => {
    render(<Ergebnis pruefung={ERGEBNIS} />);
    const spieler = screen.getByRole("list", { name: "Spieler" });
    expect(
      within(spieler).getByText("§ 68 Abs. 4 · Wartefrist nach Einsatz oben"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Spielte vor 3 Tagen in SV Musterstadt."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Nach einem Einsatz oben ruht das Spielrecht unten fünf Tage."),
    ).toBeInTheDocument();
  });

  it("markiert Ersatzspieler", () => {
    render(<Ergebnis pruefung={ERGEBNIS} />);
    const zeilen = within(screen.getByRole("list", { name: "Spieler" })).getAllByRole(
      "listitem",
    );
    expect(zeilen[1]).toHaveTextContent("Bank");
  });

  it("zeigt Befunde zur ganzen Mannschaft", () => {
    render(<Ergebnis pruefung={ERGEBNIS} />);
    expect(
      screen.getByText(
        "3 Stammspieler der höheren Mannschaft aufgestellt, erlaubt sind 2.",
      ),
    ).toBeInTheDocument();
  });

  it("sagt, wenn das Ergebnis nur vorläufig ist", () => {
    render(
      <Ergebnis
        pruefung={{ ...ERGEBNIS, vorlaeufig: true, hoehere: ["SV Musterstadt"] }}
      />,
    );
    expect(screen.getByText(/Vorläufig/)).toHaveTextContent("SV Musterstadt");
  });

  it("sagt, wenn Angaben aus DFBnet fehlten", () => {
    render(<Ergebnis pruefung={{ ...ERGEBNIS, unvollstaendig: true }} />);
    expect(screen.getByText(/unvollständig/)).toBeInTheDocument();
  });

  it("nennt die Regeln, nach denen geprüft wurde, nach Regeldatei", async () => {
    render(<Ergebnis pruefung={ERGEBNIS} />);
    await userEvent.click(screen.getByText("Wonach geprüft wird (2 Regeln)"));
    expect(screen.getByRole("heading", { name: "paragraf_68.py" })).toBeInTheDocument();
    expect(
      screen.getByText("Fünf Tage Pause nach einem Einsatz in einer höheren Mannschaft."),
    ).toBeInTheDocument();
  });

  it("erklärt, wenn keine Aufstellung gefunden wurde", () => {
    render(
      <Ergebnis
        pruefung={{
          ...ERGEBNIS,
          gesamt: "keine_aufstellung",
          zusammenfassung: "Keine Aufstellung gefunden.",
          spieler: [],
          mannschaft: [],
        }}
      />,
    );
    expect(screen.getByText("Keine Aufstellung gefunden.")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Spieler" })).not.toBeInTheDocument();
  });
});
