import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Knopf } from "./Knopf";

describe("Ein gesperrter Knopf", () => {
  it("sagt beim Darüberfahren, warum er gesperrt ist", () => {
    // Ein blasser Knopf allein lässt raten, was fehlt.
    render(
      <Knopf disabled grund="Erst einen Namen eintragen">
        Eintragen
      </Knopf>,
    );

    expect(screen.getByTitle("Erst einen Namen eintragen")).toContainElement(
      screen.getByRole("button", { name: "Eintragen" }),
    );
  });

  it("schweigt, sobald er geht", () => {
    // Ein Grund an einem Knopf, der funktioniert, wäre eine falsche Auskunft.
    render(<Knopf grund="Erst einen Namen eintragen">Eintragen</Knopf>);

    expect(screen.queryByTitle("Erst einen Namen eintragen")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Eintragen" })).toBeEnabled();
  });
});

describe("Knopf, der frei wird", () => {
  it("bleibt derselbe Knopf, wenn sein Grund wegfällt", () => {
    // Der Aufrufer schreibt grund={fehlt ? "…" : undefined}. Hinge die Hülle
    // am Wert, baute React den Knopf neu, sobald er frei wird - und wer ihn
    // in der Hand hielt (Fokus, Test), hielt danach einen anderen.
    const { rerender } = render(
      <Knopf disabled grund="Erst etwas eintragen">
        Weiter
      </Knopf>,
    );
    const vorher = screen.getByRole("button", { name: "Weiter" });

    rerender(<Knopf grund={undefined}>Weiter</Knopf>);

    expect(screen.getByRole("button", { name: "Weiter" })).toBe(vorher);
  });
});

describe("Ein arbeitender Knopf", () => {
  it("sagt, was er tut, ist solange gesperrt und meldet sich beschäftigt", () => {
    const { rerender } = render(
      <Knopf arbeitet={false} arbeitsText="Wird gespeichert …">
        Speichern
      </Knopf>,
    );
    expect(screen.getByRole("button", { name: "Speichern" })).toBeEnabled();

    rerender(
      <Knopf arbeitet arbeitsText="Wird gespeichert …">
        Speichern
      </Knopf>,
    );
    const knopf = screen.getByRole("button", { name: "Wird gespeichert …" });
    expect(knopf).toBeDisabled();
    expect(knopf).toHaveAttribute("aria-busy", "true");
  });

  it("behält seine Breite: beide Beschriftungen liegen übereinander", () => {
    // Wer "Speichern" gegen "Wird gespeichert …" tauscht, schiebt die
    // Nachbarn beiseite - genau in dem Moment, in dem man hinsieht.
    render(
      <Knopf arbeitet={false} arbeitsText="Wird gespeichert …">
        Speichern
      </Knopf>,
    );
    const knopf = screen.getByRole("button");
    expect(knopf).toHaveTextContent("Speichern");
    expect(knopf).toHaveTextContent("Wird gespeichert …");
  });
});
