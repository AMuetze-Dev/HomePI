import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";
import {
  alsBytes,
  useEntsperrt,
  useVorrat,
  Vorratsspeicher,
  webcryptoDa,
} from "./vorrat";

/**
 * Der Vorrat: Bilder der Runde, schon vor der Frage geladen - verschlüsselt.
 * Mit der Frage kommt der Schlüssel, und das Bild steht sofort da, auch bei
 * schlechtem Netz.
 */

async function verschluesseln(
  schluessel: Uint8Array,
  klar: Uint8Array,
): Promise<ArrayBuffer> {
  const iv = new Uint8Array(12).fill(7);
  const key = await crypto.subtle.importKey("raw", schluessel, "AES-GCM", false, [
    "encrypt",
  ]);
  const geheim = new Uint8Array(
    await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, klar),
  );
  const alles = new Uint8Array(12 + geheim.length);
  alles.set(iv);
  alles.set(geheim, 12);
  return alles.buffer;
}

function base64url(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

/** jsdom kennt Blob.arrayBuffer nicht, FileReader schon. */
function inhalt(blob: Blob): Promise<Uint8Array> {
  return new Promise((fertig) => {
    const leser = new FileReader();
    leser.onload = () => fertig(new Uint8Array(leser.result as ArrayBuffer));
    leser.readAsArrayBuffer(blob);
  });
}

const SCHLUESSEL = new Uint8Array(16).fill(3);
const BILD = new Uint8Array([1, 2, 3, 4, 5]);
const TEIL: api.Vorratsteil = {
  frage: 2,
  teil: "bild",
  mime: "image/webp",
  version: "abc",
};

let urls: string[] = [];
// jsdom kennt keine Blob-Adressen - hier zählen sie nur mit.
const erzeugen = vi.fn((_: Blob) => {
  const url = `blob:vorrat/${urls.length + 1}`;
  urls.push(url);
  return url;
});
const freigeben = vi.fn((_: string) => undefined);
beforeEach(() => {
  urls = [];
  erzeugen.mockClear();
  freigeben.mockClear();
  Object.assign(URL, { createObjectURL: erzeugen, revokeObjectURL: freigeben });
});
afterEach(() => vi.restoreAllMocks());

describe("alsBytes", () => {
  it("liest base64url ohne Auffüllung", () => {
    expect(Array.from(alsBytes(base64url(new Uint8Array([255, 254, 253]))))).toEqual([
      255, 254, 253,
    ]);
    expect(Array.from(alsBytes(base64url(new Uint8Array([251, 255]))))).toEqual([
      251, 255,
    ]);
  });
});

describe("Vorratsspeicher", () => {
  it("entsperrt mit dem richtigen Schlüssel", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    expect(vorrat.hat(2, "bild")).toBe(true);

    const blob = await vorrat.entsperren(2, "bild", base64url(SCHLUESSEL));
    expect(blob?.type).toBe("image/webp");
    expect(Array.from(await inhalt(blob!))).toEqual(Array.from(BILD));
  });

  it("ein falscher Schlüssel gibt nichts, statt zu werfen", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    expect(await vorrat.entsperren(2, "bild", base64url(new Uint8Array(16)))).toBeNull();
    expect(await vorrat.entsperren(2, "bild", "kein-schluessel!")).toBeNull();
  });

  it("was nicht im Vorrat liegt, gibt es nicht", async () => {
    const vorrat = new Vorratsspeicher();
    expect(vorrat.hat(2, "bild")).toBe(false);
    expect(await vorrat.entsperren(2, "bild", base64url(SCHLUESSEL))).toBeNull();
  });

  it("eine neue Version ersetzt die alte, eine bekannte wird nicht neu geholt", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    expect(vorrat.braucht(TEIL)).toBe(false);
    expect(vorrat.braucht({ ...TEIL, version: "neu" })).toBe(true);
  });
});

describe("useVorrat", () => {
  function antwort(daten: ArrayBuffer): Response {
    return new Response(daten, { status: 200 });
  }

  it("holt jedes Bild der Runde - eins nach dem anderen, leise", async () => {
    const zweites = { ...TEIL, frage: 3 };
    vi.spyOn(api, "ladeVorrat").mockResolvedValue([TEIL, zweites]);
    const geheim = await verschluesseln(SCHLUESSEL, BILD);
    const holen = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(() => Promise.resolve(antwort(geheim.slice(0))));

    const { result } = renderHook(() => useVorrat("ABC123", false));
    await waitFor(() => expect(result.current.hat(3, "bild")).toBe(true));

    expect(holen).toHaveBeenCalledTimes(2);
    expect(holen).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining("/vorrat/2/bild?v=abc"),
      expect.objectContaining({ credentials: "include", priority: "low" }),
    );
  });

  it("wartet, solange eine Frage offen ist - die Antwort hat Vorrang", async () => {
    vi.spyOn(api, "ladeVorrat").mockResolvedValue([TEIL]);
    const geheim = await verschluesseln(SCHLUESSEL, BILD);
    const holen = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(() => Promise.resolve(antwort(geheim.slice(0))));

    const { result, rerender } = renderHook(({ offen }) => useVorrat("ABC123", offen), {
      initialProps: { offen: true },
    });
    await waitFor(() => expect(api.ladeVorrat).toHaveBeenCalled());
    await new Promise((weiter) => setTimeout(weiter, 50));
    expect(holen).not.toHaveBeenCalled();

    rerender({ offen: false });
    await waitFor(() => expect(result.current.hat(2, "bild")).toBe(true));
  });

  it("ein abgerissener Abruf wird später noch einmal versucht", async () => {
    vi.spyOn(api, "ladeVorrat").mockResolvedValue([TEIL]);
    const geheim = await verschluesseln(SCHLUESSEL, BILD);
    const holen = vi
      .spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new TypeError("Netz weg"))
      .mockImplementation(() => Promise.resolve(antwort(geheim.slice(0))));

    const { result } = renderHook(() => useVorrat("ABC123", false, { pause: 1 }));
    await waitFor(() => expect(result.current.hat(2, "bild")).toBe(true));
    expect(holen).toHaveBeenCalledTimes(2);
  });

  it("gibt nach drei Fehlschlägen auf, statt das Netz zu fluten", async () => {
    vi.spyOn(api, "ladeVorrat").mockResolvedValue([TEIL]);
    const holen = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response("weg", { status: 404 }));

    const { result } = renderHook(() => useVorrat("ABC123", false, { pause: 1 }));
    await waitFor(() => expect(holen).toHaveBeenCalledTimes(3));
    await new Promise((weiter) => setTimeout(weiter, 30));
    expect(holen).toHaveBeenCalledTimes(3);
    expect(result.current.hat(2, "bild")).toBe(false);
  });

  it("ohne Liste kein Abruf und kein Fehler auf dem Schirm", async () => {
    vi.spyOn(api, "ladeVorrat").mockRejectedValue(new Error("offline"));
    const holen = vi.spyOn(globalThis, "fetch");
    renderHook(() => useVorrat("ABC123", false));
    await waitFor(() => expect(api.ladeVorrat).toHaveBeenCalled());
    expect(holen).not.toHaveBeenCalled();
  });

  it("ohne WebCrypto (Seite ohne https) lädt er nichts - es ließe sich nicht öffnen", async () => {
    const vorher = Object.getOwnPropertyDescriptor(globalThis, "crypto");
    Object.defineProperty(globalThis, "crypto", { value: {}, configurable: true });
    try {
      expect(webcryptoDa()).toBe(false);
      const liste = vi.spyOn(api, "ladeVorrat");
      renderHook(() => useVorrat("ABC123", false));
      await new Promise((weiter) => setTimeout(weiter, 20));
      expect(liste).not.toHaveBeenCalled();
    } finally {
      if (vorher) Object.defineProperty(globalThis, "crypto", vorher);
    }
  });

  it("ohne Code tut er nichts", async () => {
    const liste = vi.spyOn(api, "ladeVorrat");
    renderHook(() => useVorrat(null, false));
    await new Promise((weiter) => setTimeout(weiter, 20));
    expect(liste).not.toHaveBeenCalled();
  });

  it("hört beim Verlassen auf", async () => {
    vi.spyOn(api, "ladeVorrat").mockResolvedValue([TEIL, { ...TEIL, frage: 3 }]);
    let freigeben: (r: Response) => void = () => undefined;
    const holen = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(() => new Promise((fertig) => (freigeben = fertig)));
    const { unmount } = renderHook(() => useVorrat("ABC123", false));
    await waitFor(() => expect(holen).toHaveBeenCalledTimes(1));
    unmount();
    freigeben(new Response(new ArrayBuffer(8)));
    await new Promise((weiter) => setTimeout(weiter, 20));
    expect(holen).toHaveBeenCalledTimes(1);
  });
});

describe("useEntsperrt", () => {
  it("liefert eine Adresse für jedes entsperrte Teil", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    const { result } = renderHook(() =>
      useEntsperrt(vorrat, 2, { bild: base64url(SCHLUESSEL) }),
    );
    expect(result.current.bereit).toBe(false);
    await waitFor(() => expect(result.current.bereit).toBe(true));
    expect(result.current.urls).toEqual({ bild: "blob:vorrat/1" });
  });

  it("was nicht im Vorrat liegt, ist sofort bereit - ohne Adresse", () => {
    const { result } = renderHook(() =>
      useEntsperrt(new Vorratsspeicher(), 2, { bild: base64url(SCHLUESSEL) }),
    );
    expect(result.current).toEqual({ bereit: true, urls: {} });
  });

  it("ohne Schlüssel ist nichts zu entsperren", () => {
    const { result } = renderHook(() =>
      useEntsperrt(new Vorratsspeicher(), 2, undefined),
    );
    expect(result.current).toEqual({ bereit: true, urls: {} });
  });

  it("räumt die Adressen der vorigen Frage weg", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    vorrat.ablegen({ ...TEIL, frage: 3 }, await verschluesseln(SCHLUESSEL, BILD));
    const { result, rerender } = renderHook(
      ({ nummer }) => useEntsperrt(vorrat, nummer, { bild: base64url(SCHLUESSEL) }),
      { initialProps: { nummer: 2 } },
    );
    await waitFor(() => expect(result.current.urls.bild).toBe("blob:vorrat/1"));

    rerender({ nummer: 3 });
    // Die Adresse der vorigen Frage gilt nicht mehr - auch nicht kurz.
    expect(result.current.urls.bild).toBeUndefined();
    await waitFor(() => expect(result.current.urls.bild).toBe("blob:vorrat/2"));
    expect(freigeben).toHaveBeenCalledWith("blob:vorrat/1");
  });

  it("ein falscher Schlüssel endet bereit, ohne Adresse - dann lädt die Seite normal", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    const { result } = renderHook(() =>
      useEntsperrt(vorrat, 2, { bild: base64url(new Uint8Array(16)) }),
    );
    await waitFor(() => expect(result.current.bereit).toBe(true));
    expect(result.current.urls).toEqual({});
  });
});

describe("Zusammenspiel", () => {
  it("ein Bild aus dem Vorrat steht ohne Netz da", async () => {
    const vorrat = new Vorratsspeicher();
    vorrat.ablegen(TEIL, await verschluesseln(SCHLUESSEL, BILD));
    function Probe() {
      const { urls } = useEntsperrt(vorrat, 2, { bild: base64url(SCHLUESSEL) });
      return urls.bild ? <img src={urls.bild} alt="Bild zur Frage" /> : null;
    }
    const holen = vi.spyOn(globalThis, "fetch");
    render(<Probe />);
    expect(await screen.findByRole("img", { name: "Bild zur Frage" })).toHaveAttribute(
      "src",
      urls[0],
    );
    expect(holen).not.toHaveBeenCalled();
    act(() => undefined);
  });
});
