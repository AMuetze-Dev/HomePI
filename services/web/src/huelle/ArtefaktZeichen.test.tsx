import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ArtefaktZeichen } from "./ArtefaktZeichen";
import { kennzeichenFuer } from "./kennzeichen";

describe("Das Zeichen eines Artefakts", () => {
  it("ist Schmuck und wird nicht vorgelesen", () => {
    render(<ArtefaktZeichen id="quiz" kuerzel="Q" />);
    expect(screen.getByTestId("artefaktzeichen")).toHaveAttribute("aria-hidden", "true");
  });

  it("trägt für ein bekanntes Artefakt dessen Symbol", () => {
    render(<ArtefaktZeichen id="quiz" kuerzel="Q" />);
    expect(screen.queryByText("Q")).not.toBeInTheDocument();
  });

  it("zeigt für ein neues Artefakt sein Kürzel, ohne dass das Frontend es kennen muss", () => {
    render(<ArtefaktZeichen id="messwerte" kuerzel="M" />);
    expect(screen.getByText("M")).toBeInTheDocument();
  });

  it("gibt jedem unbekannten Artefakt dauerhaft dieselbe Farbe", () => {
    expect(kennzeichenFuer("messwerte").farbe).toBe(kennzeichenFuer("messwerte").farbe);
    expect(kennzeichenFuer("quiz").farbe).toBe("violett");
  });
});
