import type { MinenSicht } from "../api";

export function minenVorbei(sicht: MinenSicht): boolean {
  return (
    sicht.felder.some((f) => f === "X") ||
    sicht.offen >= sicht.seite * sicht.seite - sicht.minen
  );
}
