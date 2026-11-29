import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TAKT } from "./abruf";
import { GETRENNT_NACH, RUHETAKT, useLive } from "./live";

/** Ein EventSource zum Anfassen: Der Test schickt Ereignisse von Hand. */
class FalscheQuelle {
  static alle: FalscheQuelle[] = [];
  readonly url: string;
  readonly mitCookies: boolean;
  geschlossen = false;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  private hoerer = new Map<string, (() => void)[]>();

  constructor(url: string, optionen?: { withCredentials?: boolean }) {
    this.url = url;
    this.mitCookies = optionen?.withCredentials ?? false;
    FalscheQuelle.alle.push(this);
  }

  addEventListener(art: string, hoerer: () => void) {
    this.hoerer.set(art, [...(this.hoerer.get(art) ?? []), hoerer]);
  }

  close() {
    this.geschlossen = true;
  }

  schicke(art: string) {
    for (const hoerer of this.hoerer.get(art) ?? []) hoerer();
  }
}

beforeEach(() => {
  vi.useFakeTimers();
  FalscheQuelle.alle = [];
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function warte(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe("useLive", () => {
  it("holt bei jeder Meldung im Stream sofort nach", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const holen = vi.fn(() => Promise.resolve(true));
    renderHook(() => useLive("/api/quiz/runden/ABC234/ereignisse", holen));
    await warte(0);

    const quelle = FalscheQuelle.alle[0]!;
    expect(quelle.url).toBe("/api/quiz/runden/ABC234/ereignisse");
    expect(quelle.mitCookies).toBe(true);
    const vorher = holen.mock.calls.length;
    act(() => quelle.schicke("stand"));
    await warte(0);
    expect(holen.mock.calls.length).toBe(vorher + 1);
  });

  it("fragt mit Stream nur im ruhigen Takt nach - als Sicherheitsnetz", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const holen = vi.fn(() => Promise.resolve(true));
    renderHook(() => useLive("/x", holen));
    await warte(0);
    const anfang = holen.mock.calls.length;
    await warte(TAKT * 3);
    expect(holen.mock.calls.length).toBe(anfang);
    await warte(RUHETAKT);
    expect(holen.mock.calls.length).toBe(anfang + 1);
  });

  it("fragt ohne Stream wie bisher im kurzen Takt", async () => {
    vi.stubGlobal("EventSource", undefined);
    const holen = vi.fn(() => Promise.resolve(true));
    renderHook(() => useLive("/x", holen));
    await warte(0);
    const anfang = holen.mock.calls.length;
    await warte(TAKT * 2);
    expect(holen.mock.calls.length).toBe(anfang + 2);
  });

  it("meldet einen Abbruch erst, wenn er anhält - und holt beim Wiederkommen nach", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const holen = vi.fn(() => Promise.resolve(true));
    const { result } = renderHook(() => useLive("/x", holen));
    await warte(0);
    const quelle = FalscheQuelle.alle[0]!;

    act(() => quelle.onerror?.());
    await warte(GETRENNT_NACH - 100);
    expect(result.current.getrennt).toBe(false);
    await warte(200);
    expect(result.current.getrennt).toBe(true);

    const vorher = holen.mock.calls.length;
    act(() => quelle.onopen?.());
    await warte(0);
    expect(result.current.getrennt).toBe(false);
    expect(holen.mock.calls.length).toBe(vorher + 1);
  });

  it("ein kurzer Wechsel der Verbindung bleibt unsichtbar", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const { result } = renderHook(() => useLive("/x", () => Promise.resolve(true)));
    await warte(0);
    const quelle = FalscheQuelle.alle[0]!;
    act(() => quelle.onerror?.());
    await warte(1000);
    act(() => quelle.onopen?.());
    await warte(GETRENNT_NACH * 2);
    expect(result.current.getrennt).toBe(false);
  });

  it("zeigt einen gescheiterten Abruf als getrennt, einen gelungenen nicht", async () => {
    vi.stubGlobal("EventSource", undefined);
    let klappt = false;
    const { result } = renderHook(() => useLive("/x", () => Promise.resolve(klappt)));
    await warte(0);
    expect(result.current.getrennt).toBe(true);
    klappt = true;
    await warte(TAKT);
    expect(result.current.getrennt).toBe(false);
  });

  it("holt sofort nach, wenn das Netz oder der Tab zurückkommt", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const holen = vi.fn(() => Promise.resolve(true));
    renderHook(() => useLive("/x", holen));
    await warte(0);
    const vorher = holen.mock.calls.length;
    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    await warte(0);
    expect(holen.mock.calls.length).toBe(vorher + 1);
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await warte(0);
    expect(holen.mock.calls.length).toBe(vorher + 2);
  });

  it("schließt den Stream beim Verlassen und ohne Adresse gibt es keinen", async () => {
    vi.stubGlobal("EventSource", FalscheQuelle);
    const { unmount } = renderHook(() => useLive("/x", () => Promise.resolve(true)));
    await warte(0);
    unmount();
    expect(FalscheQuelle.alle[0]!.geschlossen).toBe(true);

    renderHook(() => useLive(null, () => Promise.resolve(true)));
    await warte(0);
    expect(FalscheQuelle.alle).toHaveLength(1);
  });
});
