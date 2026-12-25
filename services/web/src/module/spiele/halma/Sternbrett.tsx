import { Druckflaeche } from "../../../ui";
import type { HalmaSicht } from "../api";
import stil from "./Halma.module.css";

interface Props {
  sicht: HalmaSicht;
  /** Wer schaut: dessen Lager liegt unten. ``null`` ist die Tafel. */
  sitz: number | null;
  namen: string[];
  /** Ohne `onTipp` ist das Brett nur zum Ansehen - ein Bild je Loch. */
  onTipp?: ((loch: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
  ziele?: ReadonlySet<number>;
  waehlbar?: ReadonlySet<number>;
}

const BREITE = 24;
const HOEHE = 16;

/** Wo ein Loch aus Sicht dieses Geräts liegt - Platz 2 sieht das Brett gedreht. */
function lage(sicht: HalmaSicht, sitz: number | null) {
  const gedreht = sitz === 2;
  const orte = sicht.orte.map(([x, y]): [number, number] =>
    gedreht ? [BREITE - x, HOEHE - y] : [x, y],
  );
  // Je Zeile von links gezählt; Reihe 1 ist unten.
  const namen = orte.map(([x, y]) => {
    const davor = orte.filter(([ax, ay]) => ay === y && ax < x).length;
    return `Reihe ${HOEHE + 1 - y}, Loch ${davor + 1}`;
  });
  const reihenfolge = orte
    .map((_, i) => i)
    .sort((a, b) => {
      const [ax, ay] = orte[a] ?? [0, 0];
      const [bx, by] = orte[b] ?? [0, 0];
      return ay - by || ax - bx;
    });
  return { orte, namen, reihenfolge };
}

/**
 * Das Sternbrett: 121 Löcher in einem Raster aus 26 halben Spalten, jedes
 * Loch zwei davon breit - so liegen die Zeilen versetzt wie auf dem Holz.
 * Jedes Loch sagt, wo es liegt und wessen Stein darin steht.
 */
export function Sternbrett({
  sicht,
  sitz,
  namen,
  onTipp,
  frei,
  gewaehlt = null,
  ziele,
  waehlbar,
}: Props) {
  const { orte, namen: lochnamen, reihenfolge } = lage(sicht, sitz);
  const weg = sicht.letzter ?? [];
  return (
    <div className={stil.brett} role="group" aria-label="Halmabrett">
      {reihenfolge.map((i) => {
        const [x, y] = orte[i] ?? [0, 0];
        const stein = sicht.steine[i] ?? 0;
        const besitzer =
          stein === 0
            ? ""
            : stein === sitz
              ? ": dein Stein"
              : `: Stein von ${namen[stein - 1] ?? `Spieler ${stein}`}`;
        const beschriftung = `${lochnamen[i] ?? ""}${besitzer}`;
        const daten = {
          "data-lager": sicht.lager[i] || undefined,
          "data-stein": stein || undefined,
          "data-weg": weg.includes(i) || undefined,
          "data-ziel": ziele?.has(i) || undefined,
          "data-gewaehlt": gewaehlt === i || undefined,
        };
        const lagePlatz = { gridColumn: `${x + 1} / span 2`, gridRow: y + 1 };
        const inhalt = <span className={stil.stein} aria-hidden="true" />;
        return onTipp ? (
          <Druckflaeche
            key={i}
            className={stil.loch}
            style={lagePlatz}
            {...daten}
            aria-label={beschriftung}
            aria-pressed={waehlbar?.has(i) ? gewaehlt === i : undefined}
            disabled={!frei?.has(i)}
            onClick={() => onTipp(i)}
          >
            {inhalt}
          </Druckflaeche>
        ) : (
          <span
            key={i}
            className={stil.loch}
            style={lagePlatz}
            {...daten}
            role="img"
            aria-label={beschriftung}
          >
            {inhalt}
          </span>
        );
      })}
    </div>
  );
}
