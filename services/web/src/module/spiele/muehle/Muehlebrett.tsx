import { Druckflaeche } from "../../../ui";
import type { MuehleSicht } from "../api";
import stil from "./Muehle.module.css";

interface Props {
  sicht: MuehleSicht;
  /** Wer schaut - für „dein Stein". ``null`` ist die Tafel. */
  sitz: number | null;
  namen: string[];
  /** Ohne `onTipp` ist das Brett nur zum Ansehen - ein Bild je Punkt. */
  onTipp?: ((punkt: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
  ziele?: ReadonlySet<number>;
  waehlbar?: ReadonlySet<number>;
}

/**
 * Das Mühlebrett: drei Quadrate und die Linien zwischen ihren Seitenmitten
 * als Zeichnung, darüber ein Raster von 7 x 7 mit den 24 Punkten. Jeder
 * Punkt sagt seinen Namen und wessen Stein darauf steht („d7: dein Stein").
 */
export function Muehlebrett({
  sicht,
  sitz,
  namen,
  onTipp,
  frei,
  gewaehlt = null,
  ziele,
  waehlbar,
}: Props) {
  const letzter = new Set(sicht.letzter ?? []);
  const muehle = new Set(sicht.muehle);
  return (
    <div className={stil.brett} role="group" aria-label="Mühlebrett">
      <svg className={stil.linien} viewBox="-0.5 -0.5 7 7" aria-hidden="true">
        {[0, 1, 2].map((r) => (
          <rect key={r} x={r} y={r} width={6 - 2 * r} height={6 - 2 * r} />
        ))}
        <path d="M3 0V2M3 4V6M0 3H2M4 3H6" />
      </svg>
      <div className={stil.punkte}>
        {sicht.orte.map(([x, y], i) => {
          const stein = sicht.steine[i] ?? 0;
          const name = sicht.namen[i] ?? "";
          const besitzer =
            stein === 0
              ? ""
              : stein === sitz
                ? ": dein Stein"
                : `: Stein von ${namen[stein - 1] ?? `Spieler ${stein}`}`;
          const daten = {
            "data-stein": stein || undefined,
            "data-neu": letzter.has(i) || undefined,
            "data-muehle": muehle.has(i) || undefined,
            "data-geschlagen": sicht.geschlagen === i || undefined,
            "data-ziel": ziele?.has(i) || undefined,
            "data-gewaehlt": gewaehlt === i || undefined,
          };
          const platz = { gridColumn: x + 1, gridRow: y + 1 };
          const inhalt = <span className={stil.stein} aria-hidden="true" />;
          return onTipp ? (
            <Druckflaeche
              key={i}
              className={stil.punkt}
              style={platz}
              {...daten}
              aria-label={`${name}${besitzer}`}
              aria-pressed={waehlbar?.has(i) ? gewaehlt === i : undefined}
              disabled={!frei?.has(i)}
              onClick={() => onTipp(i)}
            >
              {inhalt}
            </Druckflaeche>
          ) : (
            <span
              key={i}
              className={stil.punkt}
              style={platz}
              {...daten}
              role="img"
              aria-label={`${name}${besitzer}`}
            >
              {inhalt}
            </span>
          );
        })}
      </div>
    </div>
  );
}
