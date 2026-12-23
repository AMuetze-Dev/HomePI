import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Knopf } from "../atome/Knopf";
import { Abschnitt } from "./Abschnitt";
import { Aufklappung } from "./Aufklappung";
import { Dialog } from "./Dialog";
import { Tafel } from "./Tafel";
import { useAufklappung } from "./useAufklappung";

/** Einzeltests der Organismen: Öffnen, Schließen, Fokus - und was dabei schiefgeht. */

afterEach(() => vi.restoreAllMocks());

describe("Dialog", () => {
  it("geschlossen steht nichts im Dokument", () => {
    render(
      <Dialog titel="Löschen?" offen={false} onSchliessen={() => {}}>
        Inhalt
      </Dialog>,
    );
    expect(screen.queryByText("Inhalt")).not.toBeInTheDocument();
  });

  it("offen heißt er wie sein Titel und ist modal", () => {
    render(
      <Dialog titel="Konto anlegen" offen onSchliessen={() => {}}>
        Inhalt
      </Dialog>,
    );
    const dialog = screen.getByRole("dialog", { name: "Konto anlegen" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
  });

  it("als Rückfrage ist er ein alertdialog und hat eine Beschreibung", () => {
    render(
      <Dialog
        titel="Löschen?"
        offen
        onSchliessen={() => {}}
        rolle="alertdialog"
        beschreibung="was"
      >
        <p id="was">Das lässt sich nicht zurücknehmen.</p>
      </Dialog>,
    );
    expect(
      screen.getByRole("alertdialog", { name: "Löschen?" }),
    ).toHaveAccessibleDescription("Das lässt sich nicht zurücknehmen.");
  });

  it("Escape schließt über onSchliessen, nicht am Zustand vorbei", () => {
    const schliessen = vi.fn();
    render(
      <Dialog titel="X" offen onSchliessen={schliessen}>
        Inhalt
      </Dialog>,
    );
    const abbruch = new Event("cancel", { cancelable: true });
    fireEvent(screen.getByRole("dialog"), abbruch);
    expect(schliessen).toHaveBeenCalledTimes(1);
    // Ohne preventDefault schlösse der Browser selbst, und React wüsste es nicht.
    expect(abbruch.defaultPrevented).toBe(true);
  });

  it("ein Klick neben den Inhalt schließt einen Dialog", () => {
    const schliessen = vi.fn();
    render(
      <Dialog titel="X" offen onSchliessen={schliessen}>
        <p>Inhalt</p>
      </Dialog>,
    );
    fireEvent.click(screen.getByText("Inhalt"));
    expect(schliessen).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("dialog"));
    expect(schliessen).toHaveBeenCalledTimes(1);
  });

  it("eine Rückfrage schließt ein Klick daneben nicht - sie verlangt eine Antwort", () => {
    const schliessen = vi.fn();
    render(
      <Dialog titel="Löschen?" offen onSchliessen={schliessen} rolle="alertdialog">
        Inhalt
      </Dialog>,
    );
    fireEvent.click(screen.getByRole("alertdialog"));
    expect(schliessen).not.toHaveBeenCalled();
  });

  it("ohneSchliessen zeigt keinen Schließen-Knopf", () => {
    render(
      <Dialog titel="X" offen onSchliessen={() => {}} ohneSchliessen>
        Inhalt
      </Dialog>,
    );
    expect(screen.queryByRole("button", { name: "Schließen" })).not.toBeInTheDocument();
  });

  it("der Fokus kehrt nach dem Schließen zum Auslöser zurück", async () => {
    function Probe() {
      const [offen, setOffen] = useState(false);
      return (
        <>
          <Knopf onClick={() => setOffen(true)}>Öffnen</Knopf>
          <Dialog titel="X" offen={offen} onSchliessen={() => setOffen(false)}>
            Inhalt
          </Dialog>
        </>
      );
    }
    render(<Probe />);
    await userEvent.click(screen.getByRole("button", { name: "Öffnen" }));
    await userEvent.click(screen.getByRole("button", { name: "Schließen" }));
    expect(screen.getByRole("button", { name: "Öffnen" })).toHaveFocus();
  });

  it("ist der Auslöser inzwischen weg, stürzt das Schließen nicht", async () => {
    function Probe() {
      const [offen, setOffen] = useState(false);
      return (
        <>
          {!offen && <Knopf onClick={() => setOffen(true)}>Öffnen</Knopf>}
          <Dialog titel="X" offen={offen} onSchliessen={() => setOffen(false)}>
            Inhalt
          </Dialog>
        </>
      );
    }
    render(<Probe />);
    await userEvent.click(screen.getByRole("button", { name: "Öffnen" }));
    await userEvent.click(screen.getByRole("button", { name: "Schließen" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("ohne showModal (alter Browser) öffnet er per Attribut", () => {
    const vorher = Object.getOwnPropertyDescriptor(
      HTMLDialogElement.prototype,
      "showModal",
    );
    // @ts-expect-error - der Fall, den es abzufangen gilt
    delete HTMLDialogElement.prototype.showModal;
    try {
      render(
        <Dialog titel="X" offen onSchliessen={() => {}}>
          Inhalt
        </Dialog>,
      );
      expect(screen.getByRole("dialog")).toHaveAttribute("open");
    } finally {
      if (vorher) Object.defineProperty(HTMLDialogElement.prototype, "showModal", vorher);
    }
  });
});

describe("Aufklappung", () => {
  it("geschlossen steht nichts da", () => {
    render(
      <Aufklappung id="a" offen={false} onSchliessen={() => {}} titel="Neue Staffel">
        <input aria-label="Name" />
      </Aufklappung>,
    );
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });

  it("offen fokussiert das erste benutzbare Feld - nicht versteckte, nicht gesperrte", () => {
    render(
      <Aufklappung id="a" offen onSchliessen={() => {}} titel="Neue Staffel">
        <input type="hidden" name="x" />
        <input aria-label="Gesperrt" disabled />
        <input aria-label="Name" />
        <input aria-label="Kürzel" />
      </Aufklappung>,
    );
    expect(screen.getByRole("region", { name: "Neue Staffel" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveFocus();
  });

  it("ohne Feld bekommt die Fläche selbst den Fokus", () => {
    render(
      <Aufklappung id="a" offen onSchliessen={() => {}} titel="Hinweis">
        <p>Nur Text</p>
      </Aufklappung>,
    );
    expect(screen.getByRole("region", { name: "Hinweis" })).toHaveFocus();
  });

  it("Escape schließt sie - und nur sie, nicht auch das, worin sie liegt", () => {
    const schliessen = vi.fn();
    const aussen = vi.fn();
    render(
      <div onKeyDown={aussen}>
        <Aufklappung id="a" offen onSchliessen={schliessen} titel="Neu">
          <input aria-label="Name" />
        </Aufklappung>
      </div>,
    );
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Name" }), { key: "Escape" });
    expect(schliessen).toHaveBeenCalledTimes(1);
    expect(aussen).not.toHaveBeenCalled();
  });

  it("andere Tasten gehen durch", () => {
    const schliessen = vi.fn();
    const aussen = vi.fn();
    render(
      <div onKeyDown={aussen}>
        <Aufklappung id="a" offen onSchliessen={schliessen} titel="Neu">
          <input aria-label="Name" />
        </Aufklappung>
      </div>,
    );
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Name" }), { key: "Enter" });
    expect(schliessen).not.toHaveBeenCalled();
    expect(aussen).toHaveBeenCalledTimes(1);
  });
});

describe("useAufklappung", () => {
  function Probe({ kennung }: { kennung?: string }) {
    const anlegen = useAufklappung(kennung);
    return (
      <>
        <Knopf {...anlegen.knopf}>Staffel anlegen</Knopf>
        <Aufklappung {...anlegen.bereich} titel="Neue Staffel">
          <input aria-label="Name" />
          <Knopf onClick={anlegen.schliessen}>Abbrechen</Knopf>
        </Aufklappung>
      </>
    );
  }

  it("verbindet Knopf und Fläche", async () => {
    render(<Probe />);
    const knopf = screen.getByRole("button", { name: "Staffel anlegen" });
    expect(knopf).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(knopf);
    expect(knopf).toHaveAttribute("aria-expanded", "true");
    expect(knopf).toHaveAttribute(
      "aria-controls",
      screen.getByRole("region", { name: "Neue Staffel" }).id,
    );
  });

  it("nimmt eine feste Kennung, wenn eine kommt", () => {
    render(<Probe kennung="staffel-neu" />);
    expect(screen.getByRole("button", { name: "Staffel anlegen" })).toHaveAttribute(
      "aria-controls",
      "staffel-neu",
    );
  });

  it("ein zweiter Klick auf den Knopf schließt", async () => {
    render(<Probe />);
    const knopf = screen.getByRole("button", { name: "Staffel anlegen" });
    await userEvent.click(knopf);
    await userEvent.click(knopf);
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });

  it("nach Abbrechen steht der Fokus wieder auf dem Knopf", async () => {
    render(<Probe />);
    await userEvent.click(screen.getByRole("button", { name: "Staffel anlegen" }));
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));
    expect(screen.getByRole("button", { name: "Staffel anlegen" })).toHaveFocus();
  });

  it("nach Escape ebenso", async () => {
    render(<Probe />);
    await userEvent.click(screen.getByRole("button", { name: "Staffel anlegen" }));
    await userEvent.keyboard("{Escape}");
    expect(screen.getByRole("button", { name: "Staffel anlegen" })).toHaveFocus();
  });

  it("beim ersten Zeichnen stiehlt er niemandem den Fokus", () => {
    render(
      <>
        <input aria-label="Suche" autoFocus />
        <Probe />
      </>,
    );
    expect(screen.getByRole("textbox", { name: "Suche" })).toHaveFocus();
  });
});

describe("Tafel und Abschnitt", () => {
  it("die Tafel trägt die Hauptüberschrift, Beiwort und Aktionen nur, wenn da", () => {
    const { container, rerender } = render(<Tafel titel="Staffeln">Inhalt</Tafel>);
    expect(
      screen.getByRole("heading", { level: 1, name: "Staffeln" }),
    ).toBeInTheDocument();
    expect(container.querySelector("p")).toBeNull();
    rerender(
      <Tafel titel="Staffeln" beiwort="3 aktiv" aktionen={<button>Anlegen</button>}>
        Inhalt
      </Tafel>,
    );
    expect(screen.getByText("3 aktiv")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Anlegen" })).toBeInTheDocument();
  });

  it("ein Abschnitt mit Kennung ist eine benannte Region", () => {
    render(
      <Abschnitt titel="Dein Spiel" id="dein-spiel">
        Inhalt
      </Abschnitt>,
    );
    expect(screen.getByRole("region", { name: "Dein Spiel" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "Dein Spiel" }),
    ).toBeInTheDocument();
  });

  it("ohne Kennung bleibt er eine Gliederung ohne Landmarke", () => {
    render(<Abschnitt titel="Notizen">Inhalt</Abschnitt>);
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "Notizen" }),
    ).toBeInTheDocument();
  });
});
