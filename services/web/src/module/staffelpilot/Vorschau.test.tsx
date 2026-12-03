import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";
import { Vorschau } from "./PrueflaufTafel";

/**
 * „Was der Prüfdienst gerade sieht“.
 *
 * Am 03.12.2026 flackerte das Fenster nur: alle zwei Sekunden ein neues
 * <img> mit neuer Adresse, ob es ein neues Bild gab oder nicht - und bis es
 * geladen war, stand nichts da.
 */

const LAEUFT: Pick<api.Auftrag, "id" | "zustand"> = { id: "a1", zustand: "laeuft" };

function ansichten(stand: string): api.Ansichten {
  return { arten: ["aktuell"], stand: { aktuell: stand } };
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Die Vorschau im Prüflauf", () => {
  it("lädt das Bild nicht neu, solange es kein neues gibt", async () => {
    vi.spyOn(api, "ladeAnsichten").mockResolvedValue(ansichten("T1"));
    render(<Vorschau auftrag={LAEUFT} />);
    const bild = await screen.findByAltText("Was der Prüfdienst gerade sieht");
    const adresse = bild.getAttribute("src");

    await act(() => vi.advanceTimersByTimeAsync(6500));

    expect(screen.getByAltText("Was der Prüfdienst gerade sieht")).toBe(bild);
    expect(bild.getAttribute("src")).toBe(adresse);
  });

  it("zeigt das alte Bild, bis das neue geladen ist - kein leeres Fenster", async () => {
    vi.spyOn(api, "ladeAnsichten")
      .mockResolvedValueOnce(ansichten("T1"))
      .mockResolvedValue(ansichten("T2"));
    const { container } = render(<Vorschau auftrag={LAEUFT} />);
    const bild = await screen.findByAltText("Was der Prüfdienst gerade sieht");
    expect(bild.getAttribute("src")).toContain("T1");

    await act(() => vi.advanceTimersByTimeAsync(2100));

    // Das neue lädt im Verborgenen; zu sehen ist weiter das alte.
    expect(
      screen.getByAltText("Was der Prüfdienst gerade sieht").getAttribute("src"),
    ).toContain("T1");
    const naechstes = container.querySelector('img[aria-hidden="true"]');
    expect(naechstes?.getAttribute("src")).toContain("T2");

    fireEvent.load(naechstes as Element);

    expect(
      screen.getByAltText("Was der Prüfdienst gerade sieht").getAttribute("src"),
    ).toContain("T2");
  });
});
