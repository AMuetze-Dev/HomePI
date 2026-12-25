import { useEffect, useState } from "react";

import { fetchOeffentlicheUrl } from "../../api/client";

/**
 * Die öffentliche Adresse, sonst die, unter der die Seite gerade läuft.
 *
 * Für alles, was ein anderes Gerät öffnen soll - der QR-Code auf dem
 * Fernseher zeigt sonst `localhost` oder die Adresse im Heimnetz, und das
 * Handy im Mobilnetz kommt nicht hin.
 */
export function useBasisAdresse(): string | null {
  const [basis, setBasis] = useState<string | null>(null);
  useEffect(() => {
    const abbruch = new AbortController();
    fetchOeffentlicheUrl(abbruch.signal)
      .then((url) => setBasis(url ?? window.location.origin))
      .catch(() => {
        if (!abbruch.signal.aborted) setBasis(window.location.origin);
      });
    return () => abbruch.abort();
  }, []);
  return basis;
}
