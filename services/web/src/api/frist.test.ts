import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { fetchModule } from "./client";
import {
  KEINE_ANTWORT,
  KEINE_ANTWORT_SCHREIBEN,
  KeineAntwort,
  LESEFRIST_MS,
  SCHREIBFRIST_MS,
  mitFrist,
} from "./frist";
import { schnittstelle } from "./schnittstelle";

/** Eine Anfrage, die nie antwortet - bis jemand abbricht. */
function haengt(signal: AbortSignal): Promise<never> {
  return new Promise((_, ablehnen) => {
    signal.addEventListener("abort", () =>
      ablehnen(new DOMException("abgebrochen", "AbortError")),
    );
  });
}

function haengendesNetz() {
  vi.stubGlobal(
    "fetch",
    vi.fn((_: string, init?: RequestInit) => haengt(init?.signal as AbortSignal)),
  );
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("mitFrist", () => {
  it("gibt das Ergebnis durch und räumt die Uhr weg", async () => {
    await expect(
      mitFrist(1000, "zu spät", undefined, () => Promise.resolve(7)),
    ).resolves.toBe(7);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("bricht nach Ablauf ab und sagt es in Worten", async () => {
    const lauf = mitFrist(1000, "zu spät", undefined, haengt);
    const pruefung = expect(lauf).rejects.toThrow(new KeineAntwort("zu spät"));
    await vi.advanceTimersByTimeAsync(1000);
    await pruefung;
  });

  it("wartet bis zum Ablauf und keinen Augenblick kürzer", async () => {
    let fertig = false;
    void mitFrist(1000, "zu spät", undefined, haengt).catch(() => {
      fertig = true;
    });
    await vi.advanceTimersByTimeAsync(999);
    expect(fertig).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(fertig).toBe(true);
  });

  it("lässt einen Abbruch von außen ein Abbruch bleiben", async () => {
    const aussen = new AbortController();
    const lauf = mitFrist(1000, "zu spät", aussen.signal, haengt);
    aussen.abort();
    await expect(lauf).rejects.toMatchObject({ name: "AbortError" });
    expect(vi.getTimerCount()).toBe(0);
  });

  it("fängt gar nicht erst an, wenn schon abgebrochen ist", async () => {
    const aussen = new AbortController();
    aussen.abort();
    const arbeit = vi.fn(haengt);
    await expect(mitFrist(1000, "zu spät", aussen.signal, arbeit)).rejects.toMatchObject({
      name: "AbortError",
    });
    expect(arbeit).not.toHaveBeenCalled();
  });

  it("reicht andere Fehler unverändert durch", async () => {
    const fehler = new Error("kaputt");
    await expect(
      mitFrist(1000, "zu spät", undefined, () => Promise.reject(fehler)),
    ).rejects.toBe(fehler);
  });
});

describe("Fristen der Anfragen", () => {
  it("gibt einer lesenden Anfrage zwanzig Sekunden", async () => {
    haengendesNetz();
    const lauf = schnittstelle("/quiz").anfrage("/runden");
    const pruefung = expect(lauf).rejects.toThrow(KEINE_ANTWORT);
    await vi.advanceTimersByTimeAsync(LESEFRIST_MS);
    await pruefung;
    expect(LESEFRIST_MS).toBe(20_000);
  });

  it("lässt einer schreibenden Anfrage länger Zeit und sagt, dass unklar ist, was geschah", async () => {
    haengendesNetz();
    let fehler: unknown;
    const lauf = schnittstelle("/quiz")
      .sende("POST", "/runden", { name: "x" })
      .catch((e: unknown) => {
        fehler = e;
      });
    await vi.advanceTimersByTimeAsync(LESEFRIST_MS);
    expect(fehler).toBeUndefined();
    await vi.advanceTimersByTimeAsync(SCHREIBFRIST_MS - LESEFRIST_MS);
    await lauf;
    expect(fehler).toEqual(new KeineAntwort(KEINE_ANTWORT_SCHREIBEN));
  });

  it("begrenzt auch die Liste der Artefakte", async () => {
    haengendesNetz();
    const lauf = fetchModule();
    const pruefung = expect(lauf).rejects.toThrow(KEINE_ANTWORT);
    await vi.advanceTimersByTimeAsync(LESEFRIST_MS);
    await pruefung;
  });
});
