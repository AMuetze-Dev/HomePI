import type { GoSicht } from "../api";

export function farbe(sicht: GoSicht, platz: number): "schwarz" | "weiß" {
  return platz === sicht.schwarz ? "schwarz" : "weiß";
}
