import { useEffect } from "react";

/**
 * Lässt den Bildschirm an, solange gespielt wird. Ein Handy schaltet nach
 * dreißig Sekunden ab - mitten in einer Frage, für die es fünfundvierzig
 * gibt. Verweigert der Browser es (ohne HTTPS, bei wenig Akku), läuft das
 * Spiel genauso weiter.
 */
export function useWachhalten(aktiv: boolean): void {
  useEffect(() => {
    if (!aktiv || !("wakeLock" in navigator)) return;
    let sperre: WakeLockSentinel | null = null;
    let vorbei = false;
    const holen = () => {
      if (document.visibilityState === "hidden") return;
      navigator.wakeLock
        .request("screen")
        .then((neu) => {
          if (vorbei) void neu.release();
          else sperre = neu;
        })
        .catch(() => undefined);
    };
    holen();
    // Beim Wechsel in eine andere App verfällt die Sperre - danach neu holen.
    document.addEventListener("visibilitychange", holen);
    return () => {
      vorbei = true;
      document.removeEventListener("visibilitychange", holen);
      void sperre?.release().catch(() => undefined);
    };
  }, [aktiv]);
}
