import { anzahl } from "./karten";
import { Karte, KartenKnopf } from "./Karte";
import stil from "./Karten.module.css";

interface Props {
  karten: string[];
  name?: string;
  /** Welche Karten gerade gehen - ohne Angabe alle. */
  frei?: ReadonlySet<string> | undefined;
  gewaehlt?: ReadonlySet<string> | undefined;
  /** Ohne `onTipp` ist die Hand nur zum Ansehen. */
  onTipp?: ((karte: string) => void) | undefined;
  groesse?: "sm" | "md" | "lg";
}

/** Eine offene Hand: nebeneinander, bei vielen Karten in mehreren Reihen. */
export function Hand({
  karten,
  name = "Deine Hand",
  frei,
  gewaehlt,
  onTipp,
  groesse = "md",
}: Props) {
  return (
    <div className={stil.hand} role="group" aria-label={name}>
      {karten.map((k) =>
        onTipp ? (
          <KartenKnopf
            key={k}
            karte={k}
            groesse={groesse}
            frei={frei ? frei.has(k) : true}
            gewaehlt={gewaehlt ? gewaehlt.has(k) : undefined}
            onClick={() => onTipp(k)}
          />
        ) : (
          <Karte key={k} karte={k} groesse={groesse} />
        ),
      )}
    </div>
  );
}

/** Die Hand des anderen: nur Rückseiten, und wie viele. */
export function VerdeckteHand({
  anzahl: n,
  wer,
  groesse = "sm",
}: {
  anzahl: number;
  wer: string;
  groesse?: "sm" | "md";
}) {
  return (
    <div className={stil.verdeckt} role="img" aria-label={`${wer}: ${anzahl(n)}`}>
      {Array.from({ length: Math.min(n, 14) }, (_, i) => (
        <span key={i} className={stil.ruecken} data-groesse={groesse} />
      ))}
      <span className={stil.zahl} aria-hidden="true">
        {wer}: {anzahl(n)}
      </span>
    </div>
  );
}
