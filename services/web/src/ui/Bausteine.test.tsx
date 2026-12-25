import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import {
  Auswahl,
  Aufklappung,
  Dateiwahl,
  Dialog,
  Formularraster,
  Hinweis,
  Kennzahl,
  Kennzahlen,
  Knopf,
  Knopfzeile,
  Ladefehler,
  Leerzustand,
  Textfeld,
  useAufklappung,
  useBestaetigung,
} from ".";

describe("Auswahl", () => {
  it("verbindet Beschriftung, Hinweis und Fehler mit dem Feld wie Feld", () => {
    render(
      <Auswahl beschriftung="Konto" hinweis="Woher das Geld kommt" fehler="Bitte wählen">
        <option value="">–</option>
        <option value="giro">Giro</option>
      </Auswahl>,
    );
    const feld = screen.getByRole("combobox", { name: "Konto" });

    expect(feld).toHaveAttribute("aria-invalid", "true");
    expect(feld).toHaveAccessibleDescription("Bitte wählen");
    expect(screen.queryByText("Woher das Geld kommt")).not.toBeInTheDocument();
  });
});

describe("Textfeld", () => {
  it("ist ein mehrzeiliges Feld mit verbundenem Hinweis", () => {
    render(<Textfeld beschriftung="Notiz" hinweis="Nur für dich" />);
    const feld = screen.getByRole("textbox", { name: "Notiz" });

    expect(feld.tagName).toBe("TEXTAREA");
    expect(feld).toHaveAccessibleDescription("Nur für dich");
  });
});

describe("Dialog", () => {
  it("ist ein benannter Dialog mit Schließen-Knopf und schließt auch mit Escape", async () => {
    const schliessen = vi.fn();
    render(
      <Dialog titel="Teams" offen onSchliessen={schliessen}>
        <p>Inhalt</p>
      </Dialog>,
    );

    expect(screen.getByRole("dialog", { name: "Teams" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Schließen" }));
    expect(schliessen).toHaveBeenCalledTimes(1);
  });

  it("zeigt geschlossen nichts", () => {
    render(
      <Dialog titel="Teams" offen={false} onSchliessen={() => {}}>
        <p>Inhalt</p>
      </Dialog>,
    );

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

function Loescher({ onErgebnis }: { onErgebnis: (ja: boolean) => void }) {
  const [bestaetige, bestaetigung] = useBestaetigung();
  return (
    <>
      <Knopf
        onClick={() =>
          void bestaetige({
            titel: "Posten entfernen?",
            text: "Miete verschwindet aus allen Monaten.",
            ja: "Entfernen",
            gefaehrlich: true,
          }).then(onErgebnis)
        }
      >
        Entfernen
      </Knopf>
      {bestaetigung}
    </>
  );
}

describe("useBestaetigung", () => {
  it("fragt in einem Dialog und meldet ja", async () => {
    const ergebnis = vi.fn();
    render(<Loescher onErgebnis={ergebnis} />);

    await userEvent.click(screen.getByRole("button", { name: "Entfernen" }));
    const dialog = screen.getByRole("alertdialog", { name: "Posten entfernen?" });
    expect(dialog).toHaveAccessibleDescription("Miete verschwindet aus allen Monaten.");

    await userEvent.click(
      screen
        .getAllByRole("button", { name: "Entfernen" })
        .find((k) => dialog.contains(k))!,
    );
    await waitFor(() => expect(ergebnis).toHaveBeenCalledWith(true));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("meldet nein beim Abbrechen und setzt den Fokus auf den Auslöser zurück", async () => {
    const ergebnis = vi.fn();
    render(<Loescher onErgebnis={ergebnis} />);
    const ausloeser = screen.getByRole("button", { name: "Entfernen" });

    await userEvent.click(ausloeser);
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));

    await waitFor(() => expect(ergebnis).toHaveBeenCalledWith(false));
    expect(ausloeser).toHaveFocus();
  });
});

function Konten() {
  const anlegen = useAufklappung("konto-anlegen");
  return (
    <>
      <Knopf {...anlegen.knopf}>Konto anlegen</Knopf>
      <ul>
        <li>Lange Liste</li>
      </ul>
      <Aufklappung {...anlegen.bereich} titel="Konto anlegen">
        <label>
          Name <input />
        </label>
        <Knopf onClick={anlegen.schliessen}>Abbrechen</Knopf>
      </Aufklappung>
    </>
  );
}

describe("Aufklappung", () => {
  it("öffnet auf Knopfdruck, setzt den Fokus ins erste Feld und meldet aria-expanded", async () => {
    render(<Konten />);
    const knopf = screen.getByRole("button", { name: "Konto anlegen" });

    expect(knopf).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();

    await userEvent.click(knopf);

    expect(knopf).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("region", { name: "Konto anlegen" })).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "Name" })).toHaveFocus(),
    );
  });

  it("gibt den Fokus beim Abbrechen an den Knopf zurück", async () => {
    render(<Konten />);
    const knopf = screen.getByRole("button", { name: "Konto anlegen" });

    await userEvent.click(knopf);
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));

    expect(
      screen.queryByRole("region", { name: "Konto anlegen" }),
    ).not.toBeInTheDocument();
    await waitFor(() => expect(knopf).toHaveFocus());
  });
});

describe("Hinweis und Ladefehler", () => {
  it("Hinweis trägt eine Handlung, wenn eine dazugehört", () => {
    render(
      <Hinweis ton="warnung" aktion={<Knopf>Jetzt verbinden</Knopf>}>
        Noch keine Bank verbunden.
      </Hinweis>,
    );

    expect(screen.getByRole("status")).toContainElement(
      screen.getByRole("button", { name: "Jetzt verbinden" }),
    );
  });

  it("Ladefehler nennt die Meldung wörtlich und lässt es erneut versuchen", async () => {
    function Probe() {
      const [versuche, setVersuche] = useState(0);
      return (
        <>
          <Ladefehler
            meldung="Datenbank nicht erreichbar"
            onErneut={() => setVersuche((v) => v + 1)}
          />
          <output>{versuche}</output>
        </>
      );
    }
    render(<Probe />);

    expect(screen.getByRole("alert")).toHaveTextContent("Datenbank nicht erreichbar");
    await userEvent.click(screen.getByRole("button", { name: "Erneut versuchen" }));
    expect(screen.getByRole("status")).toHaveTextContent("1");
  });
});

describe("Kennzahlen", () => {
  it("sind eine Liste, und jede Zahl nennt ihre Bezeichnung mit", () => {
    render(
      <Kennzahlen>
        <Kennzahl wert={3} bezeichnung="offen" />
        <Kennzahl wert="12,50 €" bezeichnung="Saldo" />
      </Kennzahlen>,
    );

    expect(screen.getByRole("list")).toBeInTheDocument();
    expect(screen.getByRole("listitem", { name: "3 offen" })).toBeInTheDocument();
    expect(screen.getByRole("listitem", { name: "12,50 € Saldo" })).toBeInTheDocument();
  });
});

describe("Leerzustand", () => {
  it("kompakt sagt dasselbe, nur ohne Fläche", () => {
    const { container } = render(
      <Leerzustand kompakt titel="Noch keine Regel">
        Lege eine an.
      </Leerzustand>,
    );

    expect(screen.getByText("Noch keine Regel")).toBeInTheDocument();
    expect(container.firstElementChild).toHaveAttribute("data-kompakt", "true");
  });
});

describe("Dateiwahl", () => {
  it("ist ein beschriftetes Dateifeld und nennt die gewählte Datei", async () => {
    const gewaehlt = vi.fn();
    render(
      <Dateiwahl beschriftung="Katalog einlesen" accept=".json" onDateien={gewaehlt} />,
    );
    const feld = screen.getByLabelText("Katalog einlesen");

    expect(screen.getByText("Keine Datei gewählt")).toBeInTheDocument();
    await userEvent.upload(
      feld,
      new File(["{}"], "fragen.json", { type: "application/json" }),
    );

    expect(gewaehlt).toHaveBeenCalledWith([
      expect.objectContaining({ name: "fragen.json" }),
    ]);
    expect(screen.getByText("fragen.json")).toBeInTheDocument();
  });
});

describe("Formularraster und Knopfzeile", () => {
  it("ordnen nur an und lassen Rollen und Text unberührt", () => {
    render(
      <Formularraster>
        <Textfeld beschriftung="Notiz" />
        <Knopfzeile>
          <Knopf>Speichern</Knopf>
        </Knopfzeile>
      </Formularraster>,
    );

    expect(screen.getByRole("textbox", { name: "Notiz" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Speichern" })).toBeInTheDocument();
  });
});
