import { afterEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";
import { tisch } from "./testdaten";

function antwort(koerper: unknown, status = 200): Response {
  return new Response(JSON.stringify(koerper), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

/** Welche Anfrage ging raus - Methode, Pfad ab /spiele, Körper. */
function letzte(abruf: { mock: { calls: unknown[][] } }) {
  const [ziel, optionen] = abruf.mock.calls.at(-1) as [string, RequestInit | undefined];
  const pfad = ziel.slice(ziel.indexOf("/spiele"));
  const roh = optionen?.body;
  const koerper = typeof roh === "string" ? (JSON.parse(roh) as unknown) : undefined;
  return { methode: optionen?.method ?? "GET", pfad, koerper };
}

describe("Spiele-API", () => {
  it("spricht jeden Endpunkt unter seinem Pfad an", async () => {
    const abruf = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(() => Promise.resolve(antwort(tisch())));

    await api.ladeTisch("AB 23");
    expect(letzte(abruf)).toEqual({
      methode: "GET",
      pfad: "/spiele/tische/AB%2023",
      koerper: undefined,
    });

    await api.ladeTisch("ABC23", { tafel: true });
    expect(letzte(abruf).pfad).toBe("/spiele/tische/ABC23?tafel=true");

    await api.legeTischAn(null);
    expect(letzte(abruf)).toEqual({
      methode: "POST",
      pfad: "/spiele/tische",
      koerper: {},
    });

    await api.legeTischAn("Aaron");
    expect(letzte(abruf).koerper).toEqual({ name: "Aaron" });

    await api.setzeDich("ABC23", "Lisa");
    expect(letzte(abruf)).toEqual({
      methode: "POST",
      pfad: "/spiele/tische/ABC23/beitreten",
      koerper: { name: "Lisa" },
    });

    await api.setzeDich("ABC23", "", 2);
    expect(letzte(abruf).koerper).toEqual({ name: "", uebernehmen: 2 });

    await api.verlasseTisch("ABC23");
    expect(letzte(abruf).pfad).toBe("/spiele/tische/ABC23/verlassen");

    await api.waehleSpiel("ABC23", "schach");
    expect(letzte(abruf)).toEqual({
      methode: "POST",
      pfad: "/spiele/tische/ABC23/spiel",
      koerper: { spiel: "schach" },
    });

    await api.ziehe("ABC23", { art: "zug", von: "e2", nach: "e4" });
    expect(letzte(abruf)).toEqual({
      methode: "POST",
      pfad: "/spiele/tische/ABC23/zug",
      koerper: { art: "zug", von: "e2", nach: "e4" },
    });

    await api.gibAuf("ABC23");
    expect(letzte(abruf).pfad).toBe("/spiele/tische/ABC23/aufgeben");
  });

  it("lädt den Katalog und kennt die Adresse des Weckkanals", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(antwort({ spiele: [] }));
    expect(await api.ladeSpiele()).toEqual({ spiele: [] });
    expect(api.tischEreignisAdresse("ABC23")).toMatch(
      /\/spiele\/tische\/ABC23\/ereignisse$/,
    );
  });
});
