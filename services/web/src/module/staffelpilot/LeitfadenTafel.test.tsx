import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { OBERFLAECHEN } from "../register";
import { LeitfadenTafel, SCHRITTE } from "./LeitfadenTafel";

describe("Leitfaden", () => {
  it("erklärt den Weg in sieben Schritten", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    const liste = screen.getByRole("list", { name: "Die sieben Schritte" });
    expect(
      within(liste)
        .getAllByRole("heading")
        .map((h) => h.textContent),
    ).toEqual([
      "Einrichten",
      "Regeln einstellen",
      "Prüflauf starten",
      "Befunde entscheiden",
      "Schreiben vorbereiten",
      "Abhaken und freigeben",
      "Nachschlagen",
    ]);
  });

  it("führt von jedem Schritt dorthin", async () => {
    const gehe = vi.fn();
    render(<LeitfadenTafel onWechsel={gehe} />);

    await userEvent.click(screen.getByRole("button", { name: "Zu den Regeln" }));

    expect(gehe).toHaveBeenCalledWith("regeln");
  });

  it("verweist nur auf Bereiche, die es gibt", () => {
    // Ein Verweis auf einen unbekannten Bereich landet stumm auf der
    // Übersicht - der Knopf täte dann nichts Erkennbares.
    const bereiche = OBERFLAECHEN.find((o) => o.id === "staffelpilot")?.unterseiten ?? [];
    const ids = bereiche.map((b) => b.id);

    for (const schritt of SCHRITTE) expect(ids).toContain(schritt.ziel);
  });

  it("verweist nicht auf die alten Adressen", () => {
    // Regeldateien und DFBnet-Zugang stehen seit dem 30.11.2026 unter Regeln
    // und Einstellungen; der Leitfaden nennt den Ort, den man in der Leiste
    // findet.
    const sichtbar = (
      OBERFLAECHEN.find((o) => o.id === "staffelpilot")?.unterseiten ?? []
    )
      .filter((b) => !b.versteckt)
      .map((b) => b.id);

    for (const schritt of SCHRITTE.filter((s) => s.ziel !== "einrichten")) {
      expect(sichtbar).toContain(schritt.ziel);
    }
  });

  it("sagt, warum eine Freigabe nicht hinausgeht", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    expect(screen.getByText(/Freigabe geht nicht hinaus/)).toBeInTheDocument();
  });

  it("steht selbst in der Navigation", () => {
    const bereiche = OBERFLAECHEN.find((o) => o.id === "staffelpilot")?.unterseiten ?? [];
    const leitfaden = bereiche.find((b) => b.id === "leitfaden");

    expect(leitfaden).toBeDefined();
    expect(leitfaden?.versteckt).not.toBe(true);
  });

  it("zeigt am Beispiel, wie man eine Frist lockert", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    expect(screen.getByText(/am selben Tag/)).toBeInTheDocument();
    expect(screen.getByText(/Kulanz/)).toBeInTheDocument();
  });

  it("sagt, was nicht von allein passiert", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    expect(screen.getByText(/Verschickt wird nichts/)).toBeInTheDocument();
  });

  it("sagt, dass Konten voneinander nichts sehen", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    expect(screen.getByText(/eigenen Staffeln/)).toBeInTheDocument();
    expect(screen.queryByText(/alle Konten alle Staffeln/)).toBeNull();
    expect(screen.queryByText(/Zugang ist gemeinsam/)).toBeNull();
  });

  it("sagt, was geschieht, wenn zwei dieselbe Staffel haben", () => {
    render(<LeitfadenTafel onWechsel={vi.fn()} />);

    expect(screen.getByText(/zu zweit/)).toBeInTheDocument();
    expect(screen.getByText(/jeder für sich/)).toBeInTheDocument();
  });
});
