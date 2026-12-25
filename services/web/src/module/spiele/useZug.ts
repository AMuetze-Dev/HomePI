import { useState } from "react";

import { meldung } from "../../api/client";
import type { Zug } from "./api";

/**
 * Einen Zug schicken: währenddessen ist alles gesperrt, und was der Server
 * ablehnt, steht danach wörtlich als Meldung da.
 */
export function useZug(ziehe: (zug: Zug) => Promise<void>) {
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  async function sende(zug: Zug): Promise<boolean> {
    setFehler("");
    setArbeitet(true);
    try {
      await ziehe(zug);
      return true;
    } catch (f) {
      setFehler(meldung(f));
      return false;
    } finally {
      setArbeitet(false);
    }
  }

  return { sende, fehler, arbeitet };
}
