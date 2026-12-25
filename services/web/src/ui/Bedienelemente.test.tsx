import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import {
  Beschriftet,
  Chip,
  Dateiknopf,
  Druckflaeche,
  Eingabe,
  Kaestchen,
  Klappkopf,
  Mehrzeiler,
  Regler,
  Spielknopf,
  Suchfeld,
  Wahl,
  Zeichenknopf,
} from ".";

/**
 * Die Bedienelemente, aus denen die Artefakte bauen. Ein Artefakt schreibt
 * kein rohes `<button>`, `<input>`, `<select>` oder `<textarea>` mehr -
 * deshalb muss hier jedes Element tragen, was das rohe mitbrachte: Rolle,
 * Namen und Zustand.
 */
describe("Bedienelemente", () => {
  it("Eingabe, Wahl und Mehrzeiler sind die nackten Felder mit Namen", () => {
    render(
      <>
        <Eingabe aria-label="Punkte" type="number" defaultValue={3} />
        <Wahl aria-label="Bereich" defaultValue="b">
          <option value="a">A</option>
          <option value="b">B</option>
        </Wahl>
        <Mehrzeiler aria-label="Bemerkung" />
      </>,
    );
    expect(screen.getByRole("spinbutton", { name: "Punkte" })).toHaveValue(3);
    expect(screen.getByRole("combobox", { name: "Bereich" })).toHaveValue("b");
    expect(screen.getByRole("textbox", { name: "Bemerkung" })).toBeInTheDocument();
  });

  it("ein Kästchen trägt seinen sichtbaren Text als Namen", async () => {
    const wechsel = vi.fn<(an: boolean) => void>();
    render(
      <Kaestchen
        onChange={(e) => {
          wechsel(e.target.checked);
        }}
      >
        Mit Timer
      </Kaestchen>,
    );
    await userEvent.click(screen.getByText("Mit Timer"));
    expect(screen.getByRole("checkbox", { name: "Mit Timer" })).toBeChecked();
    expect(wechsel).toHaveBeenCalledWith(true);
  });

  it("als Punkt ist das Kästchen ein Optionsfeld", () => {
    render(
      <Kaestchen art="punkt" name="katalog" defaultChecked>
        Allgemeinwissen
      </Kaestchen>,
    );
    expect(screen.getByRole("radio", { name: "Allgemeinwissen" })).toBeChecked();
  });

  it("ein Regler ist ein Schieberegler", () => {
    render(<Regler aria-label="Lautstärke" min={0} max={10} defaultValue={4} />);
    expect(screen.getByRole("slider", { name: "Lautstärke" })).toHaveValue("4");
  });

  it("ein Zeichenknopf heißt, was er tut, und zeigt es beim Darüberfahren", () => {
    render(<Zeichenknopf zeichen="schliessen" beschriftung="Timer beenden" />);
    const knopf = screen.getByRole("button", { name: "Timer beenden" });
    expect(knopf).toHaveAttribute("title", "Timer beenden");
    expect(knopf).toHaveAttribute("type", "button");
  });

  it("ein Chip meldet, ob er gewählt ist - aber nur, wenn er umschaltet", () => {
    render(
      <>
        <Chip gewaehlt>Gruppe A</Chip>
        <Chip>Entfernen</Chip>
      </>,
    );
    expect(screen.getByRole("button", { name: "Gruppe A", pressed: true })).toBeVisible();
    expect(screen.getByRole("button", { name: "Entfernen" })).not.toHaveAttribute(
      "aria-pressed",
    );
  });

  it("ein Spielknopf löst kein Formular aus, solange er nicht soll", async () => {
    const senden = vi.fn((e: { preventDefault: () => void }) => e.preventDefault());
    render(
      <form onSubmit={senden}>
        <Spielknopf ton="gut">Richtig</Spielknopf>
      </form>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Richtig" }));
    expect(senden).not.toHaveBeenCalled();
  });

  it("eine Druckfläche ist ein Knopf ohne eigenes Aussehen", async () => {
    const tippen = vi.fn();
    render(
      <Druckflaeche onClick={tippen}>
        <span>Staffel A</span>
      </Druckflaeche>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Staffel A" }));
    expect(tippen).toHaveBeenCalledOnce();
  });

  it("ein Klappkopf sagt, ob er offen ist", () => {
    const { rerender } = render(
      <Klappkopf offen={false} onClick={() => {}}>
        Mannschaften
      </Klappkopf>,
    );
    expect(screen.getByRole("button", { name: "Mannschaften" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    rerender(
      <Klappkopf offen onClick={() => {}}>
        Mannschaften
      </Klappkopf>,
    );
    expect(screen.getByRole("button", { name: "Mannschaften" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("ein Dateiknopf reicht die Dateien weiter und nimmt dieselbe noch einmal", async () => {
    const dateien = vi.fn();
    render(<Dateiknopf onDateien={dateien}>Projektarbeit hochladen</Dateiknopf>);
    const feld = screen.getByLabelText("Projektarbeit hochladen");
    const datei = new File(["x"], "arbeit.pdf", { type: "application/pdf" });
    await userEvent.upload(feld, datei);
    await userEvent.upload(feld, datei);
    expect(dateien).toHaveBeenCalledTimes(2);
    expect(dateien).toHaveBeenLastCalledWith([datei]);
  });

  it("ein Suchfeld ist ein Suchfeld mit Namen", async () => {
    const suche = vi.fn<(text: string) => void>();
    render(
      <Suchfeld
        beschriftung="Regel suchen"
        onChange={(e) => {
          suche(e.target.value);
        }}
      />,
    );
    await userEvent.type(screen.getByRole("searchbox", { name: "Regel suchen" }), "a");
    expect(suche).toHaveBeenCalledWith("a");
  });

  it("Beschriftet gibt einem nackten Feld seinen sichtbaren Namen", () => {
    render(
      <>
        <Beschriftet text="Staffel">
          <Wahl>
            <option>A</option>
          </Wahl>
        </Beschriftet>
        <Beschriftet text="Punkte für Ida" verborgen>
          <Eingabe type="number" />
        </Beschriftet>
      </>,
    );
    expect(screen.getByRole("combobox", { name: "Staffel" })).toBeInTheDocument();
    expect(screen.getByText("Staffel")).toBeVisible();
    expect(
      screen.getByRole("spinbutton", { name: "Punkte für Ida" }),
    ).toBeInTheDocument();
  });
});
