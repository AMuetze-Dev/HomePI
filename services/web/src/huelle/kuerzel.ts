/**
 * Die Kürzel der Artefakte in der Navigation.
 *
 * Ein Buchstabe, wo er reicht - zwei Buchstaben machten aus dem Feld ein
 * Etikett. Teilen sich mehrere Artefakte den Anfang, bekommt jedes einen
 * zweiten, und zwar den ersten, an dem sie sich unterscheiden: Schiedsrichter,
 * Spielrecht und StaffelPilot werden Sc, Sp, St statt dreimal S.
 */
export function artefaktKuerzel(titel: string[]): string[] {
  // Das erste Wort, das Buchstaben oder Ziffern hat: "🎲 Würfel" heißt W.
  const woerter = titel.map(
    (t) =>
      t
        .trim()
        .split(/\s+/)
        .map((w) => w.replace(/[^\p{L}\p{N}]/gu, ""))
        .find(Boolean) ?? "",
  );
  const anfang = (w: string) => (w[0] ?? "?").toLocaleUpperCase("de");

  const gruppen = new Map<string, number[]>();
  woerter.forEach((w, i) => {
    const a = anfang(w).toLocaleLowerCase("de");
    gruppen.set(a, [...(gruppen.get(a) ?? []), i]);
  });

  const ergebnis = woerter.map(anfang);
  for (const glieder of gruppen.values()) {
    if (glieder.length < 2) continue;
    const laengste = Math.max(...glieder.map((i) => woerter[i]?.length ?? 0));
    let gefunden = false;
    for (let stelle = 1; stelle < laengste && !gefunden; stelle++) {
      const zweite = glieder.map((i) =>
        (woerter[i]?.[stelle] ?? "").toLocaleLowerCase("de"),
      );
      if (zweite.every(Boolean) && new Set(zweite).size === glieder.length) {
        glieder.forEach((i, n) => (ergebnis[i] = `${ergebnis[i]}${zweite[n]}`));
        gefunden = true;
      }
    }
    if (!gefunden) {
      glieder.forEach(
        (i) =>
          (ergebnis[i] =
            `${ergebnis[i]}${(woerter[i]?.[1] ?? "").toLocaleLowerCase("de")}`),
      );
    }
  }
  return ergebnis;
}
