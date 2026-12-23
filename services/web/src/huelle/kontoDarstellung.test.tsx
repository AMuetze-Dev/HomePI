import { render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as anmeldungApi from "../api/anmeldung";
import { mitAnmeldung } from "../testhilfen";
import { DARSTELLUNG_GEAENDERT } from "./darstellung";
import {
  lokaleDarstellung,
  merkeImKonto,
  uebernehmeDarstellung,
  useKontoDarstellung,
} from "./kontoDarstellung";

function Probe() {
  useKontoDarstellung();
  return null;
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.removeAttribute("data-thema");
  document.documentElement.removeAttribute("data-grund");
  document.documentElement.removeAttribute("data-bewegung");
});

describe("Die Darstellung des Kontos", () => {
  it("gilt nach dem Anmelden auch auf diesem Gerät", async () => {
    // Am Rechner dunkel gestellt, am Handy angemeldet: dann ist es dort
    // auch dunkel, ohne dass man es ein zweites Mal sucht.
    vi.spyOn(anmeldungApi, "holeDarstellung").mockResolvedValue({
      thema: "dunkel",
      grund: "moos",
      bewegung_reduziert: true,
    });
    const speichern = vi.spyOn(anmeldungApi, "speichereDarstellung");

    render(mitAnmeldung(<Probe />));

    await waitFor(() =>
      expect(document.documentElement).toHaveAttribute("data-thema", "dunkel"),
    );
    expect(document.documentElement).toHaveAttribute("data-grund", "moos");
    expect(document.documentElement).toHaveAttribute("data-bewegung", "reduziert");
    // Im Browser vermerkt: Beim nächsten Laden steht die Seite gleich
    // richtig da, ohne erst hell aufzublitzen.
    expect(localStorage.getItem("homepi.thema")).toBe("dunkel");
    expect(speichern).not.toHaveBeenCalled();
  });

  it("bringt beim ersten Anmelden die Wahl aus dem Browser ins Konto", async () => {
    // Wer vor dem Konto schon den Dunkelmodus gewählt hat, soll ihn nicht
    // durch das Anmelden verlieren.
    localStorage.setItem("homepi.thema", "hell");
    vi.spyOn(anmeldungApi, "holeDarstellung").mockResolvedValue(null);
    const speichern = vi
      .spyOn(anmeldungApi, "speichereDarstellung")
      .mockResolvedValue({ thema: "hell", grund: "nocturne", bewegung_reduziert: false });

    render(mitAnmeldung(<Probe />));

    await waitFor(() =>
      expect(speichern).toHaveBeenCalledWith({
        thema: "hell",
        grund: "nocturne",
        bewegung_reduziert: false,
      }),
    );
  });

  it("fragt ohne Anmeldung nicht nach", async () => {
    const holen = vi.spyOn(anmeldungApi, "holeDarstellung");

    render(mitAnmeldung(<Probe />, null));

    // Einen Takt warten, bis die Anmeldung geklärt ist.
    await waitFor(() => expect(anmeldungApi.holeIch).toHaveBeenCalled());
    expect(holen).not.toHaveBeenCalled();
  });

  it("ein Fehler beim Holen lässt die Seite, wie sie ist", async () => {
    localStorage.setItem("homepi.thema", "dunkel");
    document.documentElement.setAttribute("data-thema", "dunkel");
    const holen = vi
      .spyOn(anmeldungApi, "holeDarstellung")
      .mockRejectedValue(new Error("Netz weg"));
    const speichern = vi.spyOn(anmeldungApi, "speichereDarstellung");

    render(mitAnmeldung(<Probe />));

    await waitFor(() => expect(holen).toHaveBeenCalled());
    expect(document.documentElement).toHaveAttribute("data-thema", "dunkel");
    expect(speichern).not.toHaveBeenCalled();
  });

  it("kommt die Antwort erst nach dem Abmelden, wird sie verworfen", async () => {
    let antworten: (wert: anmeldungApi.Darstellungswahl) => void = () => undefined;
    vi.spyOn(anmeldungApi, "holeDarstellung").mockImplementation(
      () => new Promise((fertig) => (antworten = fertig)),
    );
    const { unmount } = render(mitAnmeldung(<Probe />));
    await waitFor(() => expect(anmeldungApi.holeDarstellung).toHaveBeenCalled());

    unmount();
    antworten({ thema: "dunkel", grund: "glut", bewegung_reduziert: true });
    await Promise.resolve();

    expect(document.documentElement).not.toHaveAttribute("data-thema");
    expect(document.documentElement).not.toHaveAttribute("data-grund");
  });
});

describe("Darstellung zwischen Konto und Browser", () => {
  it("lokaleDarstellung liest Unbekanntes als Voreinstellung", () => {
    localStorage.setItem("homepi.thema", "blau");
    localStorage.setItem("homepi.grund", "lila");
    localStorage.setItem("homepi.bewegung", "ja");
    expect(lokaleDarstellung()).toEqual({
      thema: "system",
      grund: "nocturne",
      bewegung_reduziert: false,
    });
  });

  it("lokaleDarstellung kommt ohne Speicher aus", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("gesperrt", "SecurityError");
    });
    expect(lokaleDarstellung()).toEqual({
      thema: "system",
      grund: "nocturne",
      bewegung_reduziert: false,
    });
  });

  it("ein Grund aus dem Konto, den es hier nicht gibt, wird Nocturne", () => {
    uebernehmeDarstellung({
      thema: "hell",
      grund: "lila",
      bewegung_reduziert: false,
    });
    expect(document.documentElement).not.toHaveAttribute("data-grund");
    expect(localStorage.getItem("homepi.grund")).toBeNull();
  });

  it("System aus dem Konto räumt eine alte Wahl im Browser weg", () => {
    localStorage.setItem("homepi.thema", "dunkel");
    localStorage.setItem("homepi.bewegung", "reduziert");
    document.documentElement.setAttribute("data-thema", "dunkel");
    uebernehmeDarstellung({
      thema: "system",
      grund: "nocturne",
      bewegung_reduziert: false,
    });
    expect(document.documentElement).not.toHaveAttribute("data-thema");
    expect(localStorage.getItem("homepi.thema")).toBeNull();
    expect(localStorage.getItem("homepi.bewegung")).toBeNull();
  });

  it("meldet die Übernahme, damit offene Einstellungen nachziehen", () => {
    const gehoert = vi.fn();
    window.addEventListener(DARSTELLUNG_GEAENDERT, gehoert);
    try {
      uebernehmeDarstellung({ thema: "dunkel", grund: "glut", bewegung_reduziert: true });
      expect(gehoert).toHaveBeenCalledTimes(1);
    } finally {
      window.removeEventListener(DARSTELLUNG_GEAENDERT, gehoert);
    }
  });

  it("übernimmt auch bei gesperrtem Speicher und meldet trotzdem", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("voll", "QuotaExceededError");
    });
    const gehoert = vi.fn();
    window.addEventListener(DARSTELLUNG_GEAENDERT, gehoert);
    try {
      uebernehmeDarstellung({ thema: "dunkel", grund: "glut", bewegung_reduziert: true });
      expect(document.documentElement).toHaveAttribute("data-thema", "dunkel");
      expect(gehoert).toHaveBeenCalled();
    } finally {
      window.removeEventListener(DARSTELLUNG_GEAENDERT, gehoert);
    }
  });

  it("merkeImKonto verschluckt einen Fehler, statt die Seite zu stören", async () => {
    const speichern = vi
      .spyOn(anmeldungApi, "speichereDarstellung")
      .mockRejectedValue(new Error("offline"));
    const unbehandelt = vi.fn();
    process.on("unhandledRejection", unbehandelt);
    try {
      merkeImKonto({ thema: "hell", grund: "nocturne", bewegung_reduziert: false });
      await new Promise((weiter) => setTimeout(weiter, 0));
      await new Promise((weiter) => setTimeout(weiter, 0));
      expect(speichern).toHaveBeenCalled();
      expect(unbehandelt).not.toHaveBeenCalled();
    } finally {
      process.off("unhandledRejection", unbehandelt);
    }
  });
});
