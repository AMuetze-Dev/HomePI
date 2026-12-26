import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef } from "react";
import { describe, expect, it, vi } from "vitest";

import { Chip } from "./Chip";
import { Dateiknopf } from "./Dateiknopf";
import { Etikett } from "./Etikett";
import { Knopf } from "./Knopf";
import { Marke } from "./Marke";
import { Monogramm } from "./Monogramm";
import { Schalter } from "./Schalter";
import { Spielknopf } from "./Spielknopf";
import { Statuspunkt } from "./Statuspunkt";
import { Tastaturfang } from "./Tastaturfang";
import { Zeichenknopf } from "./Zeichenknopf";

/**
 * Einzeltests der Atome mit ihren Randfällen. Was jedes Bedienelement
 * grundsätzlich tragen muss (Rolle, Name), steht in Bedienelemente.test.tsx;
 * hier stehen die Fälle, an denen ein Atom kippen kann.
 */

describe("Monogramm", () => {
  function kuerzel(name: string, kuerzel?: string) {
    const { container } = render(<Monogramm name={name} kuerzel={kuerzel} />);
    return container.textContent;
  }

  it.each([
    ["Anna", "A"],
    ["anna maria", "AM"],
    ["Anna Maria Lena", "AM"],
    ["  anna   maria  ", "AM"],
    ["ärger öl", "ÄÖ"],
  ])("%j wird %j", (name, erwartet) => {
    expect(kuerzel(name)).toBe(erwartet);
  });

  it.each(["", "   ", "\t\n"])("ohne Namen (%j) steht ein Fragezeichen", (name) => {
    expect(kuerzel(name)).toBe("?");
  });

  it("ein Emoji bleibt ganz - keine halbe Ersatzzeichenhälfte", () => {
    // "😀" sind zwei UTF-16-Einheiten. Nur die erste genommen, steht ein
    // kaputtes Zeichen im Kreis.
    expect(kuerzel("😀 Team")).toBe("😀T");
  });

  it("ein festes Kürzel gewinnt gegen den Namen", () => {
    expect(kuerzel("Anna Maria", "X")).toBe("X");
  });

  it("ein leeres festes Kürzel bleibt leer und erfindet nichts", () => {
    expect(kuerzel("Anna", "")).toBe("");
  });

  it("ist Schmuck: der Name steht daneben, vorgelesen wird er nicht doppelt", () => {
    const { container } = render(<Monogramm name="Anna" />);
    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
  });
});

describe("Knopf - Randfälle", () => {
  it("arbeitet ohne arbeitsText: gesperrt, beschäftigt, Name bleibt", () => {
    render(<Knopf arbeitet>Speichern</Knopf>);
    const knopf = screen.getByRole("button", { name: "Speichern" });
    expect(knopf).toBeDisabled();
    expect(knopf).toHaveAttribute("aria-busy", "true");
  });

  it("arbeitet überstimmt ein ausdrückliches disabled={false}", () => {
    render(
      <Knopf arbeitet disabled={false} arbeitsText="Lädt …">
        Laden
      </Knopf>,
    );
    expect(screen.getByRole("button", { name: "Lädt …" })).toBeDisabled();
  });

  it("löst während der Arbeit kein zweites Mal aus", async () => {
    const klick = vi.fn();
    render(
      <Knopf arbeitet arbeitsText="Wird gespeichert …" onClick={klick}>
        Speichern
      </Knopf>,
    );
    await userEvent.click(screen.getByRole("button"));
    expect(klick).not.toHaveBeenCalled();
  });

  it("ruhend trägt er kein aria-busy", () => {
    render(
      <Knopf arbeitet={false} arbeitsText="Lädt …">
        Laden
      </Knopf>,
    );
    expect(screen.getByRole("button", { name: "Laden" })).not.toHaveAttribute(
      "aria-busy",
    );
  });

  it("arbeitet mit Grund: gesperrt, aber der Grund gilt nur fürs Sperren aus Gründen", () => {
    render(
      <Knopf arbeitet arbeitsText="Lädt …" grund="Erst einen Namen eintragen">
        Laden
      </Knopf>,
    );
    expect(screen.getByRole("button", { name: "Lädt …" })).toBeDisabled();
  });

  it("ist von sich aus kein Absendeknopf", () => {
    const senden = vi.fn((e: Event) => e.preventDefault());
    render(
      <form onSubmit={(e) => senden(e.nativeEvent)}>
        <Knopf>Abbrechen</Knopf>
      </form>,
    );
    fireEvent.click(screen.getByRole("button"));
    expect(senden).not.toHaveBeenCalled();
  });
});

describe("Chip", () => {
  it("ohne gewaehlt ist er ein gewöhnlicher Knopf ohne Druckzustand", () => {
    render(<Chip>Alle</Chip>);
    expect(screen.getByRole("button", { name: "Alle" })).not.toHaveAttribute(
      "aria-pressed",
    );
  });

  it.each([
    [true, "true"],
    [false, "false"],
  ])("gewaehlt=%s meldet aria-pressed=%s", (gewaehlt, wert) => {
    render(<Chip gewaehlt={gewaehlt}>Offen</Chip>);
    expect(screen.getByRole("button", { name: "Offen" })).toHaveAttribute(
      "aria-pressed",
      wert,
    );
  });

  it("sein Zeichen ändert den Namen nicht", () => {
    render(
      <Chip gewaehlt zeichen="haken">
        Erledigt
      </Chip>,
    );
    expect(screen.getByRole("button", { name: "Erledigt" })).toBeInTheDocument();
  });

  it("sendet kein Formular ab, aber type=submit darf er sein", () => {
    const senden = vi.fn((e: Event) => e.preventDefault());
    render(
      <form onSubmit={(e) => senden(e.nativeEvent)}>
        <Chip>Filter</Chip>
        <Chip type="submit">Los</Chip>
      </form>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Filter" }));
    expect(senden).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Los" }));
    expect(senden).toHaveBeenCalledTimes(1);
  });
});

describe("Spielknopf", () => {
  it("reicht seine Referenz weiter, damit Tastenkürzel ihn fokussieren können", () => {
    const ref = createRef<HTMLButtonElement>();
    render(<Spielknopf ref={ref}>Buzzer</Spielknopf>);
    expect(ref.current).toBe(screen.getByRole("button", { name: "Buzzer" }));
  });

  it("gesperrt nimmt er keinen Druck an", async () => {
    const druck = vi.fn();
    render(
      <Spielknopf disabled onClick={druck}>
        Buzzer
      </Spielknopf>,
    );
    await userEvent.click(screen.getByRole("button"));
    expect(druck).not.toHaveBeenCalled();
  });

  it("sein Zeichen steht nicht im Namen", () => {
    render(<Spielknopf zeichen="haken">Richtig</Spielknopf>);
    expect(screen.getByRole("button", { name: "Richtig" })).toBeInTheDocument();
  });
});

describe("Zeichenknopf", () => {
  it("nimmt auch ein eigenes Zeichen - der Name kommt trotzdem aus der Beschriftung", () => {
    render(<Zeichenknopf zeichen={<svg data-eigen="ja" />} beschriftung="Drucken" />);
    const knopf = screen.getByRole("button", { name: "Drucken" });
    expect(knopf.querySelector("[data-eigen]")).not.toBeNull();
    expect(knopf).toHaveAttribute("title", "Drucken");
  });

  it("gesperrt: kein Klick, aber weiter mit Namen", async () => {
    const klick = vi.fn();
    render(
      <Zeichenknopf
        zeichen="schliessen"
        beschriftung="Entfernen"
        disabled
        onClick={klick}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Entfernen" }));
    expect(klick).not.toHaveBeenCalled();
  });
});

describe("Schalter", () => {
  it("heißt wie seine Beschriftung und zeigt seinen Stand", () => {
    render(<Schalter beschriftung="Rituale" an beiWechsel={() => {}} />);
    expect(screen.getByRole("checkbox", { name: "Rituale" })).toBeChecked();
  });

  it("meldet den neuen Stand, nicht den alten", async () => {
    const wechsel = vi.fn();
    const { rerender } = render(
      <Schalter beschriftung="Ton" an={false} beiWechsel={wechsel} />,
    );
    await userEvent.click(screen.getByRole("checkbox", { name: "Ton" }));
    expect(wechsel).toHaveBeenLastCalledWith(true);
    rerender(<Schalter beschriftung="Ton" an beiWechsel={wechsel} />);
    await userEvent.click(screen.getByRole("checkbox", { name: "Ton" }));
    expect(wechsel).toHaveBeenLastCalledWith(false);
  });

  it("gesperrt meldet er nichts", async () => {
    const wechsel = vi.fn();
    render(<Schalter beschriftung="Ton" an={false} beiWechsel={wechsel} disabled />);
    await userEvent.click(screen.getByRole("checkbox", { name: "Ton" }));
    expect(wechsel).not.toHaveBeenCalled();
    expect(screen.getByRole("checkbox", { name: "Ton" })).toBeDisabled();
  });

  it("lässt sich mit der Leertaste schalten", async () => {
    const wechsel = vi.fn();
    render(<Schalter beschriftung="Ton" an={false} beiWechsel={wechsel} />);
    screen.getByRole("checkbox", { name: "Ton" }).focus();
    await userEvent.keyboard(" ");
    expect(wechsel).toHaveBeenCalledWith(true);
  });
});

describe("Dateiknopf", () => {
  const datei = (name: string) => new File(["x"], name, { type: "text/plain" });

  it("reicht mehrere Dateien in ihrer Reihenfolge weiter", async () => {
    const dateien = vi.fn<(d: File[]) => void>();
    render(
      <Dateiknopf multiple onDateien={dateien}>
        Hochladen
      </Dateiknopf>,
    );
    await userEvent.upload(screen.getByLabelText("Hochladen"), [
      datei("a.txt"),
      datei("b.txt"),
    ]);
    expect(dateien.mock.calls[0]?.[0].map((d) => d.name)).toEqual(["a.txt", "b.txt"]);
  });

  it("abgebrochene Wahl meldet eine leere Liste statt nichts", () => {
    const dateien = vi.fn();
    render(<Dateiknopf onDateien={dateien}>Hochladen</Dateiknopf>);
    fireEvent.change(screen.getByLabelText("Hochladen"), { target: { files: [] } });
    expect(dateien).toHaveBeenCalledWith([]);
  });

  it("gesperrt nimmt er keine Datei an", async () => {
    const dateien = vi.fn();
    render(
      <Dateiknopf disabled onDateien={dateien}>
        Hochladen
      </Dateiknopf>,
    );
    await userEvent.upload(screen.getByLabelText("Hochladen"), datei("a.txt"));
    expect(dateien).not.toHaveBeenCalled();
  });

  it("reicht accept an das Feld weiter", () => {
    render(
      <Dateiknopf accept=".json" onDateien={() => {}}>
        Quiz übernehmen
      </Dateiknopf>,
    );
    expect(screen.getByLabelText("Quiz übernehmen")).toHaveAttribute("accept", ".json");
  });
});

describe("Schmuck wird nicht vorgelesen", () => {
  it("Marke und Statuspunkt sind aria-hidden", () => {
    const { container } = render(
      <>
        <Marke aktiv gross />
        <Statuspunkt ton="gut" laedt />
      </>,
    );
    for (const el of Array.from(container.children)) {
      expect(el).toHaveAttribute("aria-hidden", "true");
    }
  });

  it("ein Etikett dagegen ist Text und wird gelesen", () => {
    render(<Etikett ton="gut">Verwalter</Etikett>);
    expect(screen.getByText("Verwalter")).not.toHaveAttribute("aria-hidden");
  });
});

describe("Tastaturfang", () => {
  function zeige() {
    const zeichen = vi.fn();
    const zurueck = vi.fn();
    const taste = vi.fn();
    render(
      <Tastaturfang
        beschriftung="Buchstaben"
        onZeichen={zeichen}
        onZurueck={zurueck}
        onTaste={taste}
      />,
    );
    return {
      feld: screen.getByRole("textbox", { name: "Buchstaben" }),
      zeichen,
      zurueck,
      taste,
    };
  }

  it("meldet jeden Buchstaben einzeln und bleibt selbst leer", async () => {
    const { feld, zeichen } = zeige();
    await userEvent.click(feld);
    await userEvent.keyboard("ab");
    expect(zeichen.mock.calls).toEqual([["a"], ["b"]]);
    expect(feld).toHaveValue(" ");
  });

  it("die Rücktaste kommt an, auch wenn das Feld scheinbar leer ist", async () => {
    const { feld, zurueck, zeichen } = zeige();
    await userEvent.click(feld);
    await userEvent.keyboard("{Backspace}{Backspace}");
    expect(zurueck).toHaveBeenCalledTimes(2);
    expect(zeichen).not.toHaveBeenCalled();
  });

  it("Handytastaturen schicken ganze Stücke - die gehen gemeinsam weiter", () => {
    const { feld, zeichen } = zeige();
    fireEvent.change(feld, { target: { value: " Haus" } });
    expect(zeichen).toHaveBeenCalledWith("Haus");
  });

  it("reicht andere Tasten weiter", async () => {
    const { feld, taste } = zeige();
    await userEvent.click(feld);
    await userEvent.keyboard("{ArrowDown}");
    expect(taste).toHaveBeenCalledWith(expect.objectContaining({ key: "ArrowDown" }));
  });
});
