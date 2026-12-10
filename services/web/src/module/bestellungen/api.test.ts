import { afterEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";

const antwort = (koerper: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(koerper), { status });

afterEach(() => vi.unstubAllGlobals());

describe("Die Wege zum Backend", () => {
  it("ruft die richtigen Adressen auf", async () => {
    const fetchMock = vi.fn((_url: string, _init?: RequestInit) =>
      Promise.resolve(antwort({ blaetter: [] })),
    );
    vi.stubGlobal("fetch", fetchMock);
    const datei = new File(["x"], "l.xlsx");
    const zugang = {} as api.Zugangsdaten;

    await api.ladeUeberblick();
    await api.merkeEinfuehrung();
    await api.legeVerkaeuferAn({ name: "a", kundennummer: "" });
    await api.benenneVerkaeuferUm("v", "b");
    await api.entferneVerkaeufer("v");
    await api.holeVerkaeuferZurueck("v");
    await api.ladeZugang("v");
    await api.speichereZugang("v", zugang);
    await api.legeProduktAn("v", { name: "a", packung: "" });
    await api.aendereProdukt("p", { name: "a", packung: "" });
    await api.entferneProdukt("p");
    await api.holeProduktZurueck("p");
    await api.setzeMenge("p", 2);
    await api.bestelle("v");
    await api.setzeZurueck("v");
    await api.stelleMengenHer("v", { mengen: {}, bestellung_id: null });
    await api.ladeArchiv("v");
    await api.ladeBestellung("b");
    await api.uebernimmBestellung("b");
    await api.pruefeExcel(datei);
    await api.liesExcelEin(datei, ["A & B", "C"]);

    expect(
      fetchMock.mock.calls.map(
        ([url, init]) =>
          `${init?.method ?? "GET"} ${url.slice(url.indexOf("/bestellungen") + 13)}`,
      ),
    ).toEqual([
      "GET /",
      "PUT /einfuehrung",
      "POST /verkaeufer",
      "PATCH /verkaeufer/v",
      "DELETE /verkaeufer/v",
      "POST /verkaeufer/v/zurueckholen",
      "GET /verkaeufer/v/zugang",
      "PUT /verkaeufer/v/zugang",
      "POST /verkaeufer/v/produkte",
      "PATCH /produkte/p",
      "DELETE /produkte/p",
      "POST /produkte/p/zurueckholen",
      "PUT /produkte/p/menge",
      "POST /verkaeufer/v/bestellung",
      "POST /verkaeufer/v/zuruecksetzen",
      "PUT /verkaeufer/v/mengen",
      "GET /archiv?verkaeufer_id=v",
      "GET /archiv/b",
      "POST /archiv/b/uebernehmen",
      "POST /import/vorschau",
      "POST /import?blatt=A%20%26%20B&blatt=C",
    ]);
  });

  it("holt ein PDF als Datei", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response("%PDF")));
    expect((await api.ladeZettel(api.zettelAdresse("b"))).byteLength).toBe(4);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(antwort({}, 404)));
    await expect(api.ladeZettel("/x")).rejects.toThrow("ließ sich nicht laden");
  });
});
