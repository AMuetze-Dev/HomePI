import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Anleitung } from "../Anleitung";
import { BILDANLEITUNG } from "./bildanleitung";
import { Brett, Wuerfel } from "./Bilder";

/** Die Kennungen aller Spiele - aus den Regeln des Servers gelesen, damit ein
 *  neues Spiel hier auffällt, bevor es ohne Bilder ausgeliefert wird. */
function kennungenDesServers(): string[] {
  const ordner = resolve(
    __dirname,
    "../../../../../../modules/spiele/src/homepi_spiele/regeln",
  );
  return readdirSync(ordner)
    .filter((n) => n.endsWith(".py"))
    .flatMap((n) =>
      [
        ...readFileSync(join(ordner, n), "utf-8").matchAll(
          /kennung: ClassVar\[str\] = "(\w+)"/g,
        ),
      ].map((m) => m[1]!),
    );
}

describe("Bildanleitung", () => {
  it("gibt es für jedes Spiel des Servers, mit Bild und Text je Schritt", () => {
    const kennungen = kennungenDesServers();
    expect(kennungen.length).toBeGreaterThan(30);
    for (const kennung of kennungen) {
      const schritte = BILDANLEITUNG[kennung];
      expect(schritte, kennung).toBeDefined();
      expect(schritte!.length, kennung).toBeGreaterThan(0);
      for (const s of schritte!) {
        expect(s.titel, kennung).not.toBe("");
        expect(s.text.length, `${kennung}: ${s.titel}`).toBeGreaterThan(20);
        expect(s.bild, `${kennung}: ${s.titel}`).toBeTruthy();
      }
    }
  });

  it("zeigt bei Schach jede Figur und jeden Sonderzug", () => {
    const titel = BILDANLEITUNG.schach!.map((s) => s.titel).join(" | ");
    for (const wort of [
      "König",
      "Dame",
      "Turm",
      "Läufer",
      "Springer",
      "Bauer",
      "Rochade",
      "en passant",
      "Umwandlung",
      "Schachmatt",
      "Patt",
    ]) {
      expect(titel).toContain(wort);
    }
  });

  it("jedes Bild ist ein Bild mit Beschreibung - auch für Vorleseprogramme", () => {
    for (const [kennung, schritte] of Object.entries(BILDANLEITUNG)) {
      for (const s of schritte) {
        const { unmount } = render(<>{s.bild}</>);
        const bilder = screen.getAllByRole("img");
        expect(bilder.length, `${kennung}: ${s.titel}`).toBeGreaterThan(0);
        for (const b of bilder) expect(b).toHaveAccessibleName();
        // Eine Anleitung zeigt - antippen lässt sich darin nichts.
        expect(screen.queryAllByRole("button"), `${kennung}: ${s.titel}`).toHaveLength(0);
        unmount();
      }
    }
    // Rund 250 Bilder, jedes für sich gerendert - in der vollen Suite
    // dauert das länger als die üblichen fünf Sekunden.
  }, 30_000);
});

describe("Brett", () => {
  it("liest Figuren, Ziele und Schläge aus den Zeilen", () => {
    render(
      <Brett
        beschreibung="Turm"
        art="schach"
        figuren="schach"
        zeilen={["..p", ".R.", "..."]}
        marken={["..x", "o.o", ".o."]}
      />,
    );
    const bild = screen.getByRole("img", { name: "Turm" });
    expect(bild.querySelectorAll("[data-ziel]")).toHaveLength(3);
    expect(bild.querySelectorAll("[data-schlag]")).toHaveLength(1);
    expect(bild.querySelectorAll("[data-figur='weiss']")).toHaveLength(1);
    expect(bild.querySelectorAll("[data-figur='schwarz']")).toHaveLength(1);
  });

  it("verlangt gleich lange Zeilen - sonst verrutscht das Bild", () => {
    expect(() => render(<Brett beschreibung="schief" zeilen={["...", ".."]} />)).toThrow(
      /gleich lang/,
    );
    expect(() =>
      render(<Brett beschreibung="schief" zeilen={["..", ".."]} marken={[".."]} />),
    ).toThrow(/Marken/);
  });

  it("Würfel nennen ihre Augen", () => {
    render(<Wuerfel augen={[6, 6, 6, 2, 2]} gehalten={[0, 1, 2]} />);
    expect(screen.getByRole("img")).toHaveAccessibleName(
      "Würfel: 6 (gehalten), 6 (gehalten), 6 (gehalten), 2, 2",
    );
  });
});

describe("Im Dialog", () => {
  it("steht unter Ziel und Ablauf ein Teil „In Bildern“", async () => {
    render(
      <Anleitung
        spiel={{
          kennung: "schach",
          titel: "Schach",
          beschreibung: "",
          ziel: "Matt setzen.",
          ablauf: ["Weiß beginnt."],
          gemeinsam: false,
          modus: "duell",
          familie: "brett",
        }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Spielanleitung: Schach" }));
    const dialog = screen.getByRole("dialog", { name: "Schach" });
    const bilder = within(dialog).getByRole("region", { name: "In Bildern" });
    expect(within(bilder).getByText("Der Springer")).toBeInTheDocument();
    expect(within(bilder).getAllByRole("figure").length).toBe(
      BILDANLEITUNG.schach!.length,
    );
  });
});
