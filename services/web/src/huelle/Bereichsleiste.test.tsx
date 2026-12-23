import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { sichtbareUnterseiten, unterseitenFuer } from "../module/register";
import { Bereichsleiste } from "./Bereichsleiste";

/**
 * Bewusst OHNE <Routes> darum herum - genau so steht die Leiste in der
 * Hülle. Der Pfad kommt deshalb aus useMatch und nicht aus useParams.
 */
function zeige(pfad: string) {
  render(
    <MemoryRouter initialEntries={[pfad]}>
      <Bereichsleiste />
    </MemoryRouter>,
  );
}

describe("Bereichsleiste", () => {
  it("führt zu jedem sichtbaren Bereich des geöffneten Artefakts", () => {
    zeige("/modul/staffelpilot/spiele");

    const leiste = screen.getByRole("navigation", { name: "Bereiche" });

    // Die Zahl kommt aus dem Register und nicht aus dieser Datei: sonst
    // scheitert der Test bei jedem neuen Bereich, ohne dass an der Leiste
    // etwas falsch waere.
    expect(within(leiste).getAllByRole("link")).toHaveLength(
      sichtbareUnterseiten("staffelpilot").length,
    );
    expect(within(leiste).getByRole("link", { name: "Spielprüfung" })).toHaveAttribute(
      "href",
      "/modul/staffelpilot/spiele",
    );
  });

  it("lässt versteckte Unterseiten weg", () => {
    // Eine versteckte Unterseite ist eine echte Adresse, aber kein Reiter -
    // die Einrichtung läuft man einmal durch und danach nie wieder.
    expect(unterseitenFuer("staffelpilot").length).toBeGreaterThan(
      sichtbareUnterseiten("staffelpilot").length,
    );

    zeige("/modul/staffelpilot/spiele");

    expect(screen.queryByRole("link", { name: "Einrichtung" })).not.toBeInTheDocument();
  });

  it("markiert den Bereich, auf dem man steht", () => {
    zeige("/modul/staffelpilot/regeln");

    const hier = screen.getByRole("link", { name: "Regeln" });

    expect(hier).toHaveAttribute("aria-current", "page");
  });

  it("zeigt nichts, wo es nichts zu wechseln gibt", () => {
    // "bestellungen" hat eine eigene Oberflaeche, aber keine zweite Ebene.
    // Eine leere Leiste waere ein Streifen, der aussieht, als fehle etwas.
    zeige("/modul/bestellungen");

    expect(
      screen.queryByRole("navigation", { name: "Bereiche" }),
    ).not.toBeInTheDocument();
  });

  it("zeigt auch auf der Startseite nichts", () => {
    zeige("/");

    expect(
      screen.queryByRole("navigation", { name: "Bereiche" }),
    ).not.toBeInTheDocument();
  });

  it("rollt den aktiven Bereich in den Blick, wenn die Leiste schmaler ist", () => {
    // Auf dem Telefon stand „Statistik" rechts außerhalb, und nichts zeigte,
    // dass man dorthin wischen kann.
    const rollen = vi.fn();
    Element.prototype.scrollIntoView = rollen;

    zeige("/modul/staffelpilot/statistik");

    const aktiv = screen.getByRole("link", { current: "page" });
    expect(rollen).toHaveBeenCalled();
    expect(rollen.mock.contexts.at(-1)).toBe(aktiv);
  });

  it("misst neu, wenn die Leiste selbst schmaler wird", () => {
    // Die Leiste teilt die Kopfzeile mit Brotkrume und Konto. Laden die nach,
    // wird sie schmaler, ohne dass das Fenster sich ändert - der letzte
    // Bereich stand dann abgeschnitten da, ohne Verlauf und ohne Hinweis.
    let melden: () => void = () => undefined;
    const vorher = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      constructor(rueckruf: () => void) {
        melden = rueckruf;
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver;
    const rollen = vi.fn();
    Element.prototype.scrollIntoView = rollen;

    try {
      zeige("/modul/staffelpilot/leitfaden");
      const leiste = screen.getByRole("navigation", { name: "Bereiche" });
      expect(leiste).not.toHaveAttribute("data-mehr-rechts");

      Object.defineProperty(leiste, "clientWidth", { value: 300, configurable: true });
      Object.defineProperty(leiste, "scrollWidth", { value: 600, configurable: true });
      rollen.mockClear();
      act(() => melden());

      expect(leiste).toHaveAttribute("data-mehr-rechts");
      expect(rollen.mock.contexts.at(-1)).toBe(
        screen.getByRole("link", { current: "page" }),
      );
    } finally {
      globalThis.ResizeObserver = vorher;
    }
  });
});
