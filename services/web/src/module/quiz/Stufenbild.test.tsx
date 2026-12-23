import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Stufenbild } from "./Stufenbild";

/** jsdom lädt keine Bilder - die Vorlader hier melden sich auf Zuruf. */
let vorlader: { src: string; onload: (() => void) | null }[] = [];
const echtesImage = globalThis.Image;

beforeEach(() => {
  vorlader = [];
  globalThis.Image = class {
    src = "";
    onload: (() => void) | null = null;
    constructor() {
      vorlader.push(this);
    }
  } as unknown as typeof Image;
});
afterEach(() => {
  globalThis.Image = echtesImage;
  vi.restoreAllMocks();
});

const bild = () => screen.queryByRole("img", { name: "Bild zur Frage" });

describe("Stufenbild", () => {
  it("zeigt erst die kleine, dann die scharfe Fassung", () => {
    render(<Stufenbild klein="blob:klein" gross="/bild" alt="Bild zur Frage" />);
    expect(bild()).toHaveAttribute("src", "blob:klein");
    act(() => vorlader[0]!.onload?.());
    expect(bild()).toHaveAttribute("src", "/bild");
  });

  it("solange entschlüsselt wird, steht nichts da - auch kein Abruf der kleinen", () => {
    render(<Stufenbild klein={null} gross="/bild" alt="Bild zur Frage" />);
    expect(bild()).toBeNull();
    act(() => vorlader[0]!.onload?.());
    expect(bild()).toHaveAttribute("src", "/bild");
  });

  it("eine neue Frage fängt wieder klein an", () => {
    const { rerender } = render(
      <Stufenbild klein="blob:a" gross="/bild?frage=1" alt="Bild zur Frage" />,
    );
    act(() => vorlader[0]!.onload?.());
    rerender(<Stufenbild klein="blob:b" gross="/bild?frage=2" alt="Bild zur Frage" />);
    expect(bild()).toHaveAttribute("src", "blob:b");
  });

  it("die verspätete scharfe Fassung der vorigen Frage zeigt sich nicht mehr", () => {
    const { rerender } = render(
      <Stufenbild klein="blob:a" gross="/bild?frage=1" alt="Bild zur Frage" />,
    );
    rerender(<Stufenbild klein="blob:b" gross="/bild?frage=2" alt="Bild zur Frage" />);
    act(() => vorlader[0]!.onload?.());
    expect(bild()).toHaveAttribute("src", "blob:b");
  });
});
