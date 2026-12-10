import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../api/client";
import { Mengenpuffer } from "./Mengenpuffer";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

function aufbau() {
  const senden = vi.fn<(id: string, menge: number) => Promise<void>>();
  senden.mockResolvedValue(undefined);
  const melden = { fehler: vi.fn(), wiederGut: vi.fn() };
  return { senden, melden, puffer: new Mengenpuffer(senden, melden) };
}

describe("Mengenpuffer", () => {
  it("macht aus vielen Tipps eine Anfrage je Produkt", async () => {
    const { senden, puffer } = aufbau();
    puffer.merke("a", 1);
    puffer.merke("a", 2);
    puffer.merke("b", 5);
    expect(puffer.wartet).toBe(true);
    await vi.advanceTimersByTimeAsync(500);
    expect(senden.mock.calls).toEqual([
      ["a", 2],
      ["b", 5],
    ]);
    expect(puffer.wartet).toBe(false);
  });

  it("versucht es nach einem Verbindungsabbruch erneut", async () => {
    const { senden, melden, puffer } = aufbau();
    senden.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    puffer.merke("a", 3);
    await vi.advanceTimersByTimeAsync(500);
    expect(melden.fehler).toHaveBeenCalledOnce();
    expect(puffer.wartet).toBe(true);
    await vi.advanceTimersByTimeAsync(5000);
    expect(senden).toHaveBeenLastCalledWith("a", 3);
    expect(melden.wiederGut).toHaveBeenCalledOnce();
  });

  it("gibt auf, was das Backend ablehnt", async () => {
    const { senden, melden, puffer } = aufbau();
    senden.mockRejectedValueOnce(new ApiError("Gibt es nicht", 404));
    puffer.merke("a", 3);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(senden).toHaveBeenCalledOnce();
    expect(melden.fehler).toHaveBeenCalledOnce();
    expect(puffer.wartet).toBe(false);
    // Die Meldung bleibt stehen: verloren ist der Stand trotzdem.
    await puffer.leeren();
    expect(melden.wiederGut).not.toHaveBeenCalled();
  });

  it("überschreibt einen neueren Stand nicht mit dem gescheiterten", async () => {
    const { senden, puffer } = aufbau();
    let scheitern: (e: Error) => void = () => undefined;
    senden.mockImplementationOnce(() => new Promise((_, nein) => (scheitern = nein)));
    puffer.merke("a", 1);
    const lauf = puffer.leeren();
    await vi.advanceTimersByTimeAsync(0);
    puffer.merke("a", 2);
    scheitern(new Error("weg"));
    await expect(lauf).rejects.toThrow("weg");
    await puffer.leeren();
    expect(senden).toHaveBeenLastCalledWith("a", 2);
  });

  it("wirft auch, was kein Fehlerobjekt ist, als Fehler", async () => {
    const { senden, puffer } = aufbau();
    // eslint-disable-next-line @typescript-eslint/prefer-promise-reject-errors
    senden.mockImplementationOnce(() => Promise.reject("weg"));
    puffer.merke("a", 1);
    await expect(puffer.leeren()).rejects.toThrow("Unbekannter Fehler");
  });
});
