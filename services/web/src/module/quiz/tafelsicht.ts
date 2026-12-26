import type { Tafelansicht } from "./api";

interface Lage {
  /** Noch keine Frage gewählt - alle treten gerade bei. */
  lobby: boolean;
  beitrittOffen: boolean;
  beendet: boolean;
}

/**
 * Steht der QR-Code groß auf der Tafel?
 *
 * Vor der ersten Frage von selbst, danach nur auf Wunsch - sonst gehört der
 * Platz der Frage. Wo niemand mehr beitreten kann, gibt es ihn nicht.
 */
export function qrSichtbar(ansicht: Tafelansicht, lage: Lage): boolean {
  if (!lage.beitrittOffen || lage.beendet) return false;
  return ansicht === "qr" || (ansicht === "live" && lage.lobby);
}

/** Die Live-Ansicht ohne QR-Code: In der Lobby muss man ihn eigens abwählen. */
export function liveOhneQr(lobby: boolean): Tafelansicht {
  return lobby ? "ohne_qr" : "live";
}
