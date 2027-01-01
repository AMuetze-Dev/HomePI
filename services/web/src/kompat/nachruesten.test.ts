import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const warte = () =>
  new Promise((fertig) => requestAnimationFrame(() => setTimeout(fertig, 0)));

beforeEach(() => {
  vi.resetModules();
  vi.stubGlobal("AbortController", undefined);
  vi.stubGlobal("AbortSignal", undefined);
  vi.stubGlobal("ResizeObserver", undefined);
  vi.stubGlobal("fetch", vi.fn());
  vi.stubGlobal(
    "matchMedia",
    vi.fn((media: string) => ({ media })),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Abbrechen", () => {
  it("verwirft die Antwort, sobald abgebrochen wurde", async () => {
    window.fetch = vi.fn(() => new Promise<Response>(() => undefined));
    await import("./nachruesten");
    const abbrecher = new AbortController();
    const antwort = window.fetch("/x", { signal: abbrecher.signal });
    abbrecher.abort();
    await expect(antwort).rejects.toMatchObject({ name: "AbortError" });
  });

  it("fragt gar nicht erst, wenn schon abgebrochen ist", async () => {
    const hole = vi.fn();
    window.fetch = hole;
    await import("./nachruesten");
    const abbrecher = new AbortController();
    abbrecher.abort(new Error("weg"));
    await expect(window.fetch("/x", { signal: abbrecher.signal })).rejects.toThrow("weg");
    expect(hole).not.toHaveBeenCalled();
  });

  it("reicht die Antwort sonst durch", async () => {
    const antwort = new Response("ja");
    window.fetch = vi.fn(() => Promise.resolve(antwort));
    await import("./nachruesten");
    const { signal } = new AbortController();
    await expect(window.fetch("/x", { signal })).resolves.toBe(antwort);
    await expect(window.fetch("/x")).resolves.toBe(antwort);
  });
});

it("meldet neue Größen und schweigt bei gleichen", async () => {
  await import("./nachruesten");
  const melde = vi.fn();
  const ziel = document.body.appendChild(document.createElement("div"));
  const waechter = new ResizeObserver(melde);
  waechter.observe(ziel);
  await warte();
  expect(melde).toHaveBeenCalledTimes(1);
  window.dispatchEvent(new Event("resize"));
  await warte();
  expect(melde).toHaveBeenCalledTimes(1);
  waechter.unobserve(ziel);
});

it("übersetzt die Bedingung für matchMedia", async () => {
  await import("./nachruesten");
  expect(window.matchMedia("(width >= 48rem)").media).toBe("(min-width: 48rem)");
});
