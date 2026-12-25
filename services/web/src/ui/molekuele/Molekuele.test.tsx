import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { Eingabe, Wahl } from "../atome/Eingabe";
import { Auswahl } from "./Auswahl";
import { Beschriftet } from "./Beschriftet";
import { Dateiwahl } from "./Dateiwahl";
import { Farbwahl } from "./Farbwahl";
import { Kennzahl, Kennzahlen } from "./Kennzahlen";
import { Klappkopf } from "./Klappkopf";
import { Leerzustand } from "./Leerzustand";
import { Segmentwahl } from "./Segmentwahl";
import { Seitenkopf } from "./Seitenkopf";
import { Textfeld } from "./Textfeld";

/** Einzeltests der Moleküle, mit den Fällen, an denen sie kippen können. */

describe("Auswahl und Textfeld: Hinweis und Fehler", () => {
  it("ohne Hinweis und Fehler verweist das Feld auf nichts", () => {
    render(
      <Auswahl beschriftung="Staffel">
        <option>A</option>
      </Auswahl>,
    );
    const feld = screen.getByRole("combobox", { name: "Staffel" });
    expect(feld).not.toHaveAttribute("aria-describedby");
    expect(feld).not.toHaveAttribute("aria-invalid");
  });

  it("der Hinweis beschreibt das Feld", () => {
    render(
      <Auswahl beschriftung="Staffel" hinweis="Nur eigene Staffeln">
        <option>A</option>
      </Auswahl>,
    );
    expect(screen.getByRole("combobox", { name: "Staffel" })).toHaveAccessibleDescription(
      "Nur eigene Staffeln",
    );
  });

  it("ein Fehler verdrängt den Hinweis und macht das Feld ungültig", () => {
    render(
      <Auswahl beschriftung="Staffel" hinweis="Nur eigene Staffeln" fehler="Bitte wählen">
        <option>A</option>
      </Auswahl>,
    );
    const feld = screen.getByRole("combobox", { name: "Staffel" });
    expect(feld).toHaveAccessibleDescription("Bitte wählen");
    expect(feld).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByText("Nur eigene Staffeln")).not.toBeInTheDocument();
  });

  it("ein leerer Fehler ist kein Fehler", () => {
    render(<Textfeld beschriftung="Notiz" fehler="" hinweis="Wird gespeichert" />);
    const feld = screen.getByRole("textbox", { name: "Notiz" });
    expect(feld).not.toHaveAttribute("aria-invalid");
    expect(feld).toHaveAccessibleDescription("Wird gespeichert");
  });

  it("zwei gleiche Felder auf einer Seite verwechseln ihre Beschriftung nicht", () => {
    render(
      <>
        <Textfeld beschriftung="Notiz" hinweis="erste" />
        <Textfeld beschriftung="Notiz" hinweis="zweite" />
      </>,
    );
    const [a, b] = screen.getAllByRole("textbox", { name: "Notiz" });
    expect(a).toHaveAccessibleDescription("erste");
    expect(b).toHaveAccessibleDescription("zweite");
  });

  it("das Textfeld behält getippte Zeilenumbrüche", async () => {
    const aenderung = vi.fn<(wert: string) => void>();
    render(<Textfeld beschriftung="Notiz" onChange={(e) => aenderung(e.target.value)} />);
    await userEvent.type(screen.getByRole("textbox", { name: "Notiz" }), "a{Enter}b");
    expect(aenderung).toHaveBeenLastCalledWith("a\nb");
  });
});

describe("Beschriftet - Randfälle", () => {
  it("verborgen heißt: vorgelesen, aber nicht sichtbar beschriftet", () => {
    render(
      <Beschriftet text="Punkte für Ida" verborgen>
        <Eingabe type="number" />
      </Beschriftet>,
    );
    expect(
      screen.getByRole("spinbutton", { name: "Punkte für Ida" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Punkte für Ida")).toHaveClass("nur-vorlesen");
  });

  it("ein Klick auf die Beschriftung fokussiert das Feld", async () => {
    render(
      <Beschriftet text="Staffel">
        <Wahl>
          <option>A</option>
        </Wahl>
      </Beschriftet>,
    );
    await userEvent.click(screen.getByText("Staffel"));
    expect(screen.getByRole("combobox", { name: "Staffel" })).toHaveFocus();
  });

  it("ein eigenes aria-label des Felds gewinnt gegen die Beschriftung", () => {
    render(
      <Beschriftet text="Anna">
        <Wahl aria-label="Gegenstück zu Anna">
          <option>A</option>
        </Wahl>
      </Beschriftet>,
    );
    expect(
      screen.getByRole("combobox", { name: "Gegenstück zu Anna" }),
    ).toBeInTheDocument();
  });
});

describe("Dateiwahl", () => {
  const datei = (name: string) => new File(["x"], name);

  it("sagt vor der Wahl, dass nichts gewählt ist", () => {
    render(<Dateiwahl beschriftung="Kontoauszug" onDateien={() => {}} />);
    expect(screen.getByText("Keine Datei gewählt")).toBeInTheDocument();
    expect(screen.getByText("Datei wählen")).toBeInTheDocument();
  });

  it("mit multiple heißt der Knopf in der Mehrzahl und zeigt alle Namen", async () => {
    render(<Dateiwahl beschriftung="Belege" multiple onDateien={() => {}} />);
    expect(screen.getByText("Dateien wählen")).toBeInTheDocument();
    await userEvent.upload(screen.getByLabelText("Belege"), [
      datei("a.pdf"),
      datei("b.pdf"),
    ]);
    expect(screen.getByText("a.pdf, b.pdf")).toBeInTheDocument();
  });

  it("eine abgebrochene zweite Wahl setzt die Anzeige zurück", async () => {
    render(<Dateiwahl beschriftung="Kontoauszug" onDateien={() => {}} />);
    const feld = screen.getByLabelText("Kontoauszug");
    await userEvent.upload(feld, datei("mai.csv"));
    expect(screen.getByText("mai.csv")).toBeInTheDocument();
    fireEvent.change(feld, { target: { files: [] } });
    expect(screen.getByText("Keine Datei gewählt")).toBeInTheDocument();
  });

  it("ein Fehler macht das Feld ungültig und beschreibt es", () => {
    render(
      <Dateiwahl beschriftung="Kontoauszug" fehler="Nur CSV" onDateien={() => {}} />,
    );
    const feld = screen.getByLabelText("Kontoauszug");
    expect(feld).toHaveAttribute("aria-invalid", "true");
    expect(feld).toHaveAccessibleDescription("Nur CSV");
  });
});

describe("Farbwahl und Segmentwahl", () => {
  const GRUENDE = [
    { wert: "nocturne", wort: "Nocturne" },
    { wert: "glut", wort: "Glut" },
  ] as const;

  it("die Gruppe heißt wie ihre Beschriftung, genau eine Option ist gewählt", () => {
    render(
      <Farbwahl
        beschriftung="Grundfarbe"
        optionen={GRUENDE}
        wert="glut"
        beiWahl={() => {}}
      />,
    );
    const gruppe = screen.getByRole("radiogroup", { name: "Grundfarbe" });
    expect(within(gruppe).getByRole("radio", { name: "Glut" })).toBeChecked();
    expect(within(gruppe).getByRole("radio", { name: "Nocturne" })).not.toBeChecked();
  });

  it("die gewählte noch einmal anklicken meldet nichts", async () => {
    const wahl = vi.fn();
    render(
      <Segmentwahl beschriftung="Thema" optionen={GRUENDE} wert="glut" beiWahl={wahl} />,
    );
    await userEvent.click(screen.getByRole("radio", { name: "Glut" }));
    expect(wahl).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("radio", { name: "Nocturne" }));
    expect(wahl).toHaveBeenCalledWith("nocturne");
  });

  it("ein Wert, den es nicht gibt, wählt nichts aus - statt die erste", () => {
    render(
      <Segmentwahl
        beschriftung="Thema"
        optionen={GRUENDE}
        wert={"weg" as "glut"}
        beiWahl={() => {}}
      />,
    );
    for (const radio of screen.getAllByRole("radio")) expect(radio).not.toBeChecked();
  });

  it.each([
    ["Segmentwahl", Segmentwahl],
    ["Farbwahl", Farbwahl],
  ] as const)("zwei %s-Gruppen auf einer Seite stören sich nicht", async (_, Gruppe) => {
    render(
      <>
        <Gruppe beschriftung="Eins" optionen={GRUENDE} wert="glut" beiWahl={() => {}} />
        <Gruppe beschriftung="Zwei" optionen={GRUENDE} wert="glut" beiWahl={() => {}} />
      </>,
    );
    const eins = screen.getByRole("radiogroup", { name: "Eins" });
    const zwei = screen.getByRole("radiogroup", { name: "Zwei" });
    expect(within(eins).getByRole("radio", { name: "Glut" })).toBeChecked();
    expect(within(zwei).getByRole("radio", { name: "Glut" })).toBeChecked();
    // Hießen beide Gruppen gleich, nähme der Browser der ersten ihre Wahl.
    await userEvent.click(within(zwei).getByRole("radio", { name: "Nocturne" }));
    expect(within(eins).getByRole("radio", { name: "Glut" })).toBeChecked();
  });

  it("ohne Optionen bleibt die Gruppe leer und stürzt nicht", () => {
    render(
      <Farbwahl beschriftung="Grundfarbe" optionen={[]} wert="" beiWahl={() => {}} />,
    );
    expect(screen.getByRole("radiogroup", { name: "Grundfarbe" })).toBeEmptyDOMElement();
  });
});

describe("Seitenkopf", () => {
  function zeige(props: Parameters<typeof Seitenkopf>[0]) {
    return render(
      <MemoryRouter>
        <Seitenkopf {...props} />
      </MemoryRouter>,
    );
  }

  it("der Titel ist die Hauptüberschrift", () => {
    zeige({ titel: "Konten" });
    expect(screen.getByRole("heading", { level: 1, name: "Konten" })).toBeInTheDocument();
  });

  it("ohne Rückweg kein Verweis, ohne Beschreibung kein leerer Absatz", () => {
    const { container } = zeige({ titel: "Konten" });
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(container.querySelector("p")).toBeNull();
  });

  it("der Rückweg führt dorthin und sein Pfeil wird nicht vorgelesen", () => {
    zeige({ titel: "Konto", zurueck: { ziel: "/modul/verwaltung", text: "Konten" } });
    const weg = screen.getByRole("link", { name: "Konten" });
    expect(weg).toHaveAttribute("href", "/modul/verwaltung");
  });

  it("eine leere Beschreibung zeigt keinen Absatz", () => {
    const { container } = zeige({ titel: "Konten", beschreibung: "" });
    expect(container.querySelector("p")).toBeNull();
  });
});

describe("Leerzustand", () => {
  it("sagt, was fehlt, und bietet die Handlung an", () => {
    render(
      <Leerzustand titel="Noch keine Staffel" aktion={<button>Staffel anlegen</button>}>
        Lege die erste an.
      </Leerzustand>,
    );
    expect(screen.getByText("Noch keine Staffel")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Staffel anlegen" })).toBeInTheDocument();
  });

  it("ohne Handlung nur der Text", () => {
    render(<Leerzustand titel="Leer">Nichts da.</Leerzustand>);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("Kennzahlen", () => {
  it("jede Zahl wird mit ihrer Bezeichnung als ein Satz vorgelesen", () => {
    render(
      <Kennzahlen beschriftung="Stand">
        <Kennzahl wert={3} bezeichnung="offen" />
        <Kennzahl wert="12" bezeichnung="erledigt" />
      </Kennzahlen>,
    );
    const liste = screen.getByRole("list", { name: "Stand" });
    expect(within(liste).getByRole("listitem", { name: "3 offen" })).toBeInTheDocument();
    expect(
      within(liste).getByRole("listitem", { name: "12 erledigt" }),
    ).toBeInTheDocument();
  });

  it("die Null ist eine Zahl wie jede andere", () => {
    render(
      <Kennzahlen>
        <Kennzahl wert={0} bezeichnung="Fehler" />
      </Kennzahlen>,
    );
    expect(screen.getByRole("listitem", { name: "0 Fehler" })).toBeInTheDocument();
  });

  it("ein zusammengesetzter Wert behält seinen eigenen Text als Namen", () => {
    render(
      <Kennzahlen>
        <Kennzahl wert={<strong>3/5</strong>} bezeichnung="Runden" />
      </Kennzahlen>,
    );
    const zeile = screen.getByRole("listitem");
    expect(zeile).not.toHaveAttribute("aria-label");
    expect(zeile).toHaveTextContent("3/5Runden");
  });
});

describe("Klappkopf", () => {
  it("meldet offen und geschlossen", () => {
    const { rerender } = render(<Klappkopf offen={false}>Regeln</Klappkopf>);
    expect(screen.getByRole("button", { name: "Regeln" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    rerender(<Klappkopf offen>Regeln</Klappkopf>);
    expect(screen.getByRole("button", { name: "Regeln" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("reicht aria-controls und den Klick weiter", async () => {
    const klick = vi.fn();
    render(
      <Klappkopf offen={false} aria-controls="regeln" onClick={klick}>
        Regeln
      </Klappkopf>,
    );
    const kopf = screen.getByRole("button", { name: "Regeln" });
    expect(kopf).toHaveAttribute("aria-controls", "regeln");
    await userEvent.click(kopf);
    expect(klick).toHaveBeenCalledTimes(1);
  });

  it("sein Pfeil steht nicht im Namen, auch mit reichem Inhalt", () => {
    render(
      <Klappkopf offen={false}>
        <span>Befunde</span> <span>(3)</span>
      </Klappkopf>,
    );
    expect(screen.getByRole("button", { name: "Befunde (3)" })).toBeInTheDocument();
  });
});
