import { Druckflaeche } from "../../../ui";
import type { KaeseSicht } from "../api";
import stil from "./Kaese.module.css";

interface Props {
  sicht: KaeseSicht;
  namen: string[];
  /** Ohne `onStrich` ist das Feld nur zum Ansehen. */
  onStrich?: ((richtung: "h" | "v", x: number, y: number) => void) | undefined;
  gesperrt?: boolean;
}

/** Punkt (x, y) heißt wie ein Feld auf dem Brett: A1 oben links. */
function punkt(x: number, y: number): string {
  return `${String.fromCharCode(65 + x)}${y + 1}`;
}

/**
 * Das Kästchenfeld: Punkte, die Striche dazwischen und die Kästchen. Jeder
 * Strich ist ein Knopf und sagt, welche Punkte er verbindet.
 */
export function Kaesefeld({ sicht, namen, onStrich, gesperrt = false }: Props) {
  const n = sicht.kaestchen_zahl;
  const teile = [];
  const wer = (sitz: number) => namen[sitz - 1] ?? `Spieler ${sitz}`;

  function strich(richtung: "h" | "v", x: number, y: number, sitz: number) {
    const bis = richtung === "h" ? punkt(x + 1, y) : punkt(x, y + 1);
    const name = `Strich ${punkt(x, y)} bis ${bis}${sitz ? `: gezogen von ${wer(sitz)}` : ""}`;
    const platz =
      richtung === "h"
        ? { gridColumn: 2 * x + 2, gridRow: 2 * y + 1 }
        : { gridColumn: 2 * x + 1, gridRow: 2 * y + 2 };
    const l = sicht.letzter;
    const daten = {
      "data-richtung": richtung,
      "data-sitz": sitz || undefined,
      "data-neu": (l && l[0] === richtung && l[1] === x && l[2] === y) || undefined,
    };
    return onStrich ? (
      <Druckflaeche
        key={`${richtung}${x},${y}`}
        className={stil.strich}
        style={platz}
        {...daten}
        aria-label={name}
        disabled={gesperrt || sitz !== 0}
        onClick={() => onStrich(richtung, x, y)}
      />
    ) : (
      <span
        key={`${richtung}${x},${y}`}
        className={stil.strich}
        style={platz}
        {...daten}
        aria-hidden="true"
      />
    );
  }

  for (let y = 0; y <= n; y++) {
    for (let x = 0; x <= n; x++) {
      teile.push(
        <span
          key={`p${x},${y}`}
          className={stil.punkt}
          style={{ gridColumn: 2 * x + 1, gridRow: 2 * y + 1 }}
          aria-hidden="true"
        />,
      );
      if (x < n) teile.push(strich("h", x, y, sicht.waagrecht[y]?.[x] ?? 0));
      if (y < n) teile.push(strich("v", x, y, sicht.senkrecht[y]?.[x] ?? 0));
      if (x < n && y < n) {
        const sitz = sicht.kaestchen[y]?.[x] ?? 0;
        const platz = { gridColumn: 2 * x + 2, gridRow: 2 * y + 2 };
        teile.push(
          sitz ? (
            <span
              key={`k${x},${y}`}
              className={stil.kaestchen}
              style={platz}
              data-sitz={sitz}
              role="img"
              aria-label={`Kästchen ${punkt(x, y)}: ${wer(sitz)}`}
            >
              {wer(sitz).slice(0, 1)}
            </span>
          ) : (
            <span key={`k${x},${y}`} style={platz} aria-hidden="true" />
          ),
        );
      }
    }
  }
  return (
    <div className={stil.feld} role="group" aria-label="Kästchenfeld">
      {teile}
    </div>
  );
}
