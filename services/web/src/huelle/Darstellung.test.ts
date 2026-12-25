import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  BEWEGUNG_SCHLUESSEL,
  DARSTELLUNG_GEAENDERT,
  GRUND_SCHLUESSEL,
  istGrund,
  THEMA_SCHLUESSEL,
  wendeDarstellungAn,
} from "./darstellung";
import { useBewegung } from "./useBewegung";
import { useGrund } from "./useGrund";
import { useThema } from "./useThema";

/**
 * Thema, Grundfarbe und Bewegung: drei Einstellungen, die vor dem ersten
 * Bild greifen müssen und einen Speicher benutzen, der fehlen darf (privates
 * Fenster, volle Quote). Die Randfälle sind hier wichtiger als der Normalfall.
 */

const wurzel = document.documentElement;

/** Ein Systemschema, das sich umschalten lässt wie das echte. */
function systemSchema(dunkel: boolean) {
  const hoerer = new Set<(e: MediaQueryListEvent) => void>();
  const abfrage = {
    matches: dunkel,
    addEventListener: (_: string, f: (e: MediaQueryListEvent) => void) => hoerer.add(f),
    removeEventListener: (_: string, f: (e: MediaQueryListEvent) => void) =>
      hoerer.delete(f),
  };
  vi.stubGlobal("matchMedia", () => abfrage);
  return {
    wechsle(jetztDunkel: boolean) {
      abfrage.matches = jetztDunkel;
      for (const f of hoerer) f({ matches: jetztDunkel } as MediaQueryListEvent);
    },
    hoererZahl: () => hoerer.size,
  };
}

/** Ein Speicher, der bei jedem Zugriff wirft - wie Safari im privaten Fenster. */
function speicherGesperrt() {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new DOMException("gesperrt", "SecurityError");
  });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new DOMException("voll", "QuotaExceededError");
  });
  vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => {
    throw new DOMException("gesperrt", "SecurityError");
  });
}

beforeEach(() => {
  localStorage.clear();
  for (const a of ["data-thema", "data-grund", "data-bewegung"])
    wurzel.removeAttribute(a);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("useThema", () => {
  it("folgt ohne Wahl dem System und schreibt kein Attribut", () => {
    systemSchema(true);
    const { result } = renderHook(() => useThema());
    expect(result.current.thema).toBe("system");
    expect(result.current.istDunkel).toBe(true);
    expect(wurzel).not.toHaveAttribute("data-thema");
  });

  it("ohne matchMedia gilt das System als hell", () => {
    vi.stubGlobal("matchMedia", undefined);
    const { result } = renderHook(() => useThema());
    expect(result.current.istDunkel).toBe(false);
  });

  it("übernimmt eine gespeicherte Wahl beim Start", () => {
    localStorage.setItem(THEMA_SCHLUESSEL, "dunkel");
    systemSchema(false);
    const { result } = renderHook(() => useThema());
    expect(result.current.thema).toBe("dunkel");
    expect(result.current.istDunkel).toBe(true);
    expect(wurzel).toHaveAttribute("data-thema", "dunkel");
  });

  it.each(["", "Dunkel", "blau", "system", "null"])(
    "ein unbekannter gespeicherter Wert (%j) heißt System",
    (wert) => {
      localStorage.setItem(THEMA_SCHLUESSEL, wert);
      systemSchema(false);
      const { result } = renderHook(() => useThema());
      expect(result.current.thema).toBe("system");
    },
  );

  it("wechsle geht vom sichtbaren Zustand aus, nicht vom gespeicherten", () => {
    // Im System-Dunkel ist "wechseln" hell - nicht noch einmal dunkel.
    systemSchema(true);
    const { result } = renderHook(() => useThema());
    act(() => result.current.wechsle());
    expect(result.current.thema).toBe("hell");
    act(() => result.current.wechsle());
    expect(result.current.thema).toBe("dunkel");
  });

  it("zurück auf System löscht Attribut und Speicher", () => {
    systemSchema(false);
    const { result } = renderHook(() => useThema());
    act(() => result.current.setzeThema("dunkel"));
    expect(localStorage.getItem(THEMA_SCHLUESSEL)).toBe("dunkel");
    act(() => result.current.setzeThema("system"));
    expect(wurzel).not.toHaveAttribute("data-thema");
    expect(localStorage.getItem(THEMA_SCHLUESSEL)).toBeNull();
  });

  it("zieht nach, wenn das System mitten in der Sitzung umschaltet", () => {
    const system = systemSchema(false);
    const { result } = renderHook(() => useThema());
    expect(result.current.istDunkel).toBe(false);
    act(() => system.wechsle(true));
    expect(result.current.istDunkel).toBe(true);
  });

  it("eine ausdrückliche Wahl überstimmt den Systemwechsel", () => {
    const system = systemSchema(false);
    const { result } = renderHook(() => useThema());
    act(() => result.current.setzeThema("hell"));
    act(() => system.wechsle(true));
    expect(result.current.istDunkel).toBe(false);
  });

  it("räumt seinen Systembeobachter beim Abbau weg", () => {
    const system = systemSchema(false);
    const { unmount } = renderHook(() => useThema());
    expect(system.hoererZahl()).toBe(1);
    unmount();
    expect(system.hoererZahl()).toBe(0);
  });

  it("übernimmt, was eine andere Stelle gespeichert und gemeldet hat", () => {
    systemSchema(false);
    const { result } = renderHook(() => useThema());
    localStorage.setItem(THEMA_SCHLUESSEL, "dunkel");
    act(() => {
      window.dispatchEvent(new Event(DARSTELLUNG_GEAENDERT));
    });
    expect(result.current.thema).toBe("dunkel");
  });

  it("funktioniert ohne Speicher, nur ohne sich zu erinnern", () => {
    speicherGesperrt();
    systemSchema(false);
    const { result } = renderHook(() => useThema());
    expect(result.current.thema).toBe("system");
    act(() => result.current.setzeThema("dunkel"));
    expect(wurzel).toHaveAttribute("data-thema", "dunkel");
    act(() => result.current.setzeThema("system"));
    expect(wurzel).not.toHaveAttribute("data-thema");
  });
});

describe("useGrund", () => {
  it("ist ohne Wahl Nocturne, ohne Attribut", () => {
    const { result } = renderHook(() => useGrund());
    expect(result.current.grund).toBe("nocturne");
    expect(wurzel).not.toHaveAttribute("data-grund");
  });

  it("setzt einen anderen Grund als Attribut und merkt ihn sich", () => {
    const { result } = renderHook(() => useGrund());
    act(() => result.current.setzeGrund("glut"));
    expect(wurzel).toHaveAttribute("data-grund", "glut");
    expect(localStorage.getItem(GRUND_SCHLUESSEL)).toBe("glut");
  });

  it("zurück auf Nocturne räumt Attribut und Speicher", () => {
    localStorage.setItem(GRUND_SCHLUESSEL, "moos");
    const { result } = renderHook(() => useGrund());
    expect(wurzel).toHaveAttribute("data-grund", "moos");
    act(() => result.current.setzeGrund("nocturne"));
    expect(wurzel).not.toHaveAttribute("data-grund");
    expect(localStorage.getItem(GRUND_SCHLUESSEL)).toBeNull();
  });

  it("ein Grund, den es nicht mehr gibt, fällt auf Nocturne zurück", () => {
    localStorage.setItem(GRUND_SCHLUESSEL, "lila");
    const { result } = renderHook(() => useGrund());
    expect(result.current.grund).toBe("nocturne");
  });

  it("zieht auf die Meldung hin nach", () => {
    const { result } = renderHook(() => useGrund());
    localStorage.setItem(GRUND_SCHLUESSEL, "bernstein");
    act(() => {
      window.dispatchEvent(new Event(DARSTELLUNG_GEAENDERT));
    });
    expect(result.current.grund).toBe("bernstein");
  });

  it("übersteht einen gesperrten Speicher", () => {
    speicherGesperrt();
    const { result } = renderHook(() => useGrund());
    act(() => result.current.setzeGrund("schiefer"));
    expect(wurzel).toHaveAttribute("data-grund", "schiefer");
  });
});

describe("useBewegung", () => {
  it("ist ohne Wahl nicht reduziert", () => {
    const { result } = renderHook(() => useBewegung());
    expect(result.current.reduziert).toBe(false);
    expect(wurzel).not.toHaveAttribute("data-bewegung");
  });

  it("an und wieder aus: Attribut und Speicher folgen", () => {
    const { result } = renderHook(() => useBewegung());
    act(() => result.current.setzeReduziert(true));
    expect(wurzel).toHaveAttribute("data-bewegung", "reduziert");
    expect(localStorage.getItem(BEWEGUNG_SCHLUESSEL)).toBe("reduziert");
    act(() => result.current.setzeReduziert(false));
    expect(wurzel).not.toHaveAttribute("data-bewegung");
    expect(localStorage.getItem(BEWEGUNG_SCHLUESSEL)).toBeNull();
  });

  it("nur genau 'reduziert' zählt", () => {
    localStorage.setItem(BEWEGUNG_SCHLUESSEL, "true");
    const { result } = renderHook(() => useBewegung());
    expect(result.current.reduziert).toBe(false);
  });

  it("zieht auf die Meldung hin nach", () => {
    const { result } = renderHook(() => useBewegung());
    localStorage.setItem(BEWEGUNG_SCHLUESSEL, "reduziert");
    act(() => {
      window.dispatchEvent(new Event(DARSTELLUNG_GEAENDERT));
    });
    expect(result.current.reduziert).toBe(true);
  });

  it("übersteht einen gesperrten Speicher", () => {
    speicherGesperrt();
    const { result } = renderHook(() => useBewegung());
    expect(result.current.reduziert).toBe(false);
    act(() => result.current.setzeReduziert(true));
    expect(wurzel).toHaveAttribute("data-bewegung", "reduziert");
  });
});

describe("wendeDarstellungAn - vor dem ersten Bild", () => {
  it("setzt, was gespeichert ist", () => {
    localStorage.setItem(THEMA_SCHLUESSEL, "hell");
    localStorage.setItem(BEWEGUNG_SCHLUESSEL, "reduziert");
    localStorage.setItem(GRUND_SCHLUESSEL, "glut");
    wendeDarstellungAn();
    expect(wurzel).toHaveAttribute("data-thema", "hell");
    expect(wurzel).toHaveAttribute("data-bewegung", "reduziert");
    expect(wurzel).toHaveAttribute("data-grund", "glut");
  });

  it("lässt Unbekanntes und die Voreinstellungen weg", () => {
    localStorage.setItem(THEMA_SCHLUESSEL, "system");
    localStorage.setItem(BEWEGUNG_SCHLUESSEL, "ja");
    localStorage.setItem(GRUND_SCHLUESSEL, "nocturne");
    wendeDarstellungAn();
    expect(wurzel).not.toHaveAttribute("data-thema");
    expect(wurzel).not.toHaveAttribute("data-bewegung");
    expect(wurzel).not.toHaveAttribute("data-grund");
  });

  it("wirft nicht, wenn der Speicher gesperrt ist", () => {
    speicherGesperrt();
    expect(() => wendeDarstellungAn()).not.toThrow();
  });

  it.each([
    [null, false],
    ["", false],
    ["Glut", false],
    ["glut", true],
    ["nocturne", true],
  ])("istGrund(%j) ist %s", (wert, erwartet) => {
    expect(istGrund(wert)).toBe(erwartet);
  });
});
