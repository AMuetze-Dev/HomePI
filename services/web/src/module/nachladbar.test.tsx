import { act, fireEvent, render, screen } from "@testing-library/react";
import { Suspense } from "react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { modulAusPfad, nachladbar, useVorladenBeiAbsicht } from "./nachladbar";
import { OBERFLAECHEN } from "./register";

function Fertig() {
  return <p>Oberfläche da</p>;
}

describe("nachladbar", () => {
  it("lädt beim Vorladen und beim späteren Zeigen nur einmal", async () => {
    const laden = vi.fn(() => Promise.resolve(Fertig));
    const Teil = nachladbar(laden);

    await Teil.vorladen();
    render(
      <Suspense fallback={<p>lädt</p>}>
        <Teil />
      </Suspense>,
    );

    expect(await screen.findByText("Oberfläche da")).toBeInTheDocument();
    expect(laden).toHaveBeenCalledTimes(1);
  });

  it("lädt nichts, solange niemand vorlädt oder zeigt", () => {
    const laden = vi.fn(() => Promise.resolve(Fertig));
    nachladbar(laden);
    expect(laden).not.toHaveBeenCalled();
  });

  it("versucht es beim Zeigen erneut, wenn das Vorladen scheiterte", async () => {
    const laden = vi
      .fn<() => Promise<typeof Fertig>>()
      .mockRejectedValueOnce(new Error("Netz weg"))
      .mockResolvedValue(Fertig);
    const Teil = nachladbar(laden);

    await expect(Teil.vorladen()).resolves.toBeUndefined();
    render(
      <Suspense fallback={<p>lädt</p>}>
        <Teil />
      </Suspense>,
    );

    expect(await screen.findByText("Oberfläche da")).toBeInTheDocument();
    expect(laden).toHaveBeenCalledTimes(2);
  });
});

describe("modulAusPfad", () => {
  it.each([
    ["/modul/quiz", "quiz"],
    ["/modul/quiz/", "quiz"],
    ["/modul/staffelpilot/spiele/42", "staffelpilot"],
  ])("liest aus %s die Kennung %s", (pfad, id) => {
    expect(modulAusPfad(pfad)).toBe(id);
  });

  it.each([
    "/",
    "/einstellungen",
    "/modul",
    "/modul/",
    "/modulx/quiz",
    "https://x/modul/quiz",
  ])("findet in %s kein Modul", (pfad) => {
    expect(modulAusPfad(pfad)).toBeUndefined();
  });
});

describe("Das Register lädt vor", () => {
  it("gibt jeder eigenen Oberfläche einen Weg zum Vorladen", () => {
    for (const o of OBERFLAECHEN) {
      expect(typeof o.Komponente.vorladen, o.id).toBe("function");
    }
  });
});

function Absicht({ vorladen }: { vorladen: (id: string) => void }) {
  useVorladenBeiAbsicht(vorladen);
  return (
    <nav>
      <a href="/modul/quiz">Quiz</a>
      <a href="/einstellungen">Einstellungen</a>
      <a href="https://example.org/modul/fremd">Fremd</a>
    </nav>
  );
}

describe("useVorladenBeiAbsicht", () => {
  function aufbauen() {
    const vorladen = vi.fn<(id: string) => void>();
    render(
      <MemoryRouter>
        <Absicht vorladen={vorladen} />
      </MemoryRouter>,
    );
    return vorladen;
  }

  it("lädt vor, sobald der Zeiger über einem Modullink steht", () => {
    const vorladen = aufbauen();
    fireEvent.pointerOver(screen.getByRole("link", { name: "Quiz" }));
    expect(vorladen).toHaveBeenCalledWith("quiz");
  });

  it("lädt vor, wenn ein Modullink den Fokus bekommt", () => {
    const vorladen = aufbauen();
    act(() => screen.getByRole("link", { name: "Quiz" }).focus());
    expect(vorladen).toHaveBeenCalledWith("quiz");
  });

  it("lädt vor, sobald ein Finger den Modullink berührt", () => {
    const vorladen = aufbauen();
    fireEvent.touchStart(screen.getByRole("link", { name: "Quiz" }));
    expect(vorladen).toHaveBeenCalledWith("quiz");
  });

  it("lässt andere und fremde Links in Ruhe", () => {
    const vorladen = aufbauen();
    fireEvent.pointerOver(screen.getByRole("link", { name: "Einstellungen" }));
    fireEvent.pointerOver(screen.getByRole("link", { name: "Fremd" }));
    expect(vorladen).not.toHaveBeenCalled();
  });
});

describe("vorladen im Register", () => {
  it("tut für unbekannte Kennungen und Adressen ohne Modul nichts", async () => {
    const { vorladen, vorladenFuerPfad } = await import("./register");
    expect(() => vorladen("gibt-es-nicht")).not.toThrow();
    expect(() => vorladenFuerPfad("/einstellungen")).not.toThrow();
  });
});
