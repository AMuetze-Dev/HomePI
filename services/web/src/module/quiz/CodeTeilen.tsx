import { useState } from "react";

import { Symbol } from "./Symbol";
import stil from "./Quiz.module.css";

/**
 * Den Moderatorcode weitergeben: kopieren, oder - auf dem Handy - über das
 * Teilen-Menü des Systems an ein anderes Gerät schicken. Was der Browser
 * nicht kann, wird nicht angeboten.
 */
export function CodeTeilen({ code, adresse }: { code: string; adresse: string | null }) {
  const [meldung, setMeldung] = useState("");
  const kannKopieren = typeof navigator !== "undefined" && Boolean(navigator.clipboard);
  const kannTeilen =
    typeof navigator !== "undefined" && typeof navigator.share === "function";

  async function kopieren() {
    try {
      await navigator.clipboard.writeText(adresse ? `${code}\n${adresse}` : code);
      setMeldung("Kopiert.");
    } catch {
      setMeldung("Kopieren ging nicht - schreib den Code ab.");
    }
  }

  async function teilen() {
    try {
      await navigator.share({
        title: "Moderatorcode",
        text: `Moderatorcode: ${code}`,
        ...(adresse ? { url: adresse } : {}),
      });
    } catch {
      // Abgebrochen - nichts zu melden.
    }
  }

  if (!kannKopieren && !kannTeilen) return null;
  return (
    <div className={stil.teilenzeile}>
      {kannKopieren && (
        <button
          type="button"
          className={stil.teilenknopf}
          onClick={() => void kopieren()}
        >
          <Symbol name="kopieren" /> Kopieren
        </button>
      )}
      {kannTeilen && (
        <button type="button" className={stil.teilenknopf} onClick={() => void teilen()}>
          <Symbol name="teilen" /> Teilen
        </button>
      )}
      <span className={stil.nebensache} role="status">
        {meldung}
      </span>
    </div>
  );
}
