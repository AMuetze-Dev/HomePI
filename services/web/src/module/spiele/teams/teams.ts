/** „Aaron & Tom" - die Namen eines Teams aus den Namen der vier Plätze. */
export function teamName(namen: string[], team: number): string {
  return [team, team + 2]
    .map((p) => namen[p - 1])
    .filter(Boolean)
    .join(" & ");
}
