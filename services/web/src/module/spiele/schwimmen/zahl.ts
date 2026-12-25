export function zahl(wert: number | null | undefined): string {
  return wert === null || wert === undefined ? "" : String(wert).replace(".", ",");
}
