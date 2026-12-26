import schach from "../schach/Schach.module.css";
import { figurName, figurZeichen } from "../schach/figuren";
import stil from "./Tandem.module.css";
import { gezaehlt } from "./tandem";

export function Reserve({ codes, wer }: { codes: string[]; wer: string }) {
  if (codes.length === 0) return <p className={stil.leer}>{wer}: keine Reserve</p>;
  return (
    <p className={stil.reserve} aria-label={`Reserve von ${wer}`}>
      {gezaehlt(codes).map(([code, n]) => (
        <span
          key={code}
          role="img"
          className={stil.stein}
          aria-label={`${figurName(code)}${n > 1 ? ` (${n})` : ""}`}
        >
          <span className={schach.figur} data-farbe={code[0]} aria-hidden="true">
            {figurZeichen(code)}
          </span>
          {n > 1 && (
            <span className={stil.anzahl} aria-hidden="true">
              {n}
            </span>
          )}
        </span>
      ))}
    </p>
  );
}
