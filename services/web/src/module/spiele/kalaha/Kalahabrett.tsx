import { Druckflaeche } from "../../../ui";
import type { KalahaSicht } from "../api";
import stil from "./Kalaha.module.css";

interface Props {
  sicht: KalahaSicht;
  /** Wer unten sitzt; die Tafel zeigt Platz 1 unten. */
  sitz: number | null;
  namen: string[];
  onMulde?: ((mulde: number) => void) | undefined;
  gesperrt?: boolean;
}

function steine(n: number): string {
  return n === 0 ? "leer" : n === 1 ? "1 Stein" : `${n} Steine`;
}

/**
 * Das Kalahabrett von der Seite dessen, der davor sitzt: eigene Mulden
 * unten von links nach rechts, der eigene Speicher rechts. Gesät wird gegen
 * den Uhrzeigersinn - unten nach rechts, oben zurück nach links.
 */
export function Kalahabrett({ sicht, sitz, namen, onMulde, gesperrt = false }: Props) {
  const unten = sitz ?? 1;
  const oben = 3 - unten;
  const name = (p: number) => namen[p - 1] ?? `Spieler ${p}`;
  const letzter = sicht.letzter;

  function mulde(p: number, i: number) {
    const n = sicht.mulden[p - 1]?.[i] ?? 0;
    const daten = {
      "data-sitz": p,
      "data-leer": n === 0 || undefined,
      "data-neu": (letzter && letzter[0] === p && letzter[1] === i) || undefined,
    };
    const platz =
      p === unten ? { gridRow: 2, gridColumn: i + 2 } : { gridRow: 1, gridColumn: 7 - i };
    if (onMulde && p === sitz) {
      return (
        <Druckflaeche
          key={`${p}-${i}`}
          className={stil.mulde}
          style={platz}
          {...daten}
          aria-label={`Mulde ${i + 1}: ${steine(n)}`}
          disabled={gesperrt || n === 0}
          onClick={() => onMulde(i)}
        >
          <span aria-hidden="true">{n}</span>
        </Druckflaeche>
      );
    }
    return (
      <span
        key={`${p}-${i}`}
        className={stil.mulde}
        style={platz}
        {...daten}
        role="img"
        aria-label={`Mulde ${i + 1} von ${name(p)}: ${steine(n)}`}
      >
        {n}
      </span>
    );
  }

  function speicher(p: number) {
    const n = sicht.speicher[p - 1] ?? 0;
    return (
      <span
        key={`s${p}`}
        className={stil.speicher}
        style={{ gridColumn: p === unten ? 8 : 1 }}
        data-sitz={p}
        role="img"
        aria-label={`${p === sitz ? "Dein Speicher" : `Speicher von ${name(p)}`}: ${steine(n)}`}
      >
        {n}
      </span>
    );
  }

  return (
    <div className={stil.brett} role="group" aria-label="Kalahabrett">
      {speicher(oben)}
      {Array.from({ length: 6 }, (_, i) => mulde(oben, i))}
      {Array.from({ length: 6 }, (_, i) => mulde(unten, i))}
      {speicher(unten)}
    </div>
  );
}
