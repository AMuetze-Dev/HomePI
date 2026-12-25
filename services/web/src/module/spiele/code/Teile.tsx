import type { Versuch } from "../api";
import stil from "./Code.module.css";
import { bewertungSatz, farbname } from "./farben";

/** Ein Code als Reihe farbiger Stifte. */
export function Codezeile({ code, klein = false }: { code: number[]; klein?: boolean }) {
  return (
    <span
      className={[stil.zeile, klein ? stil.klein : ""].join(" ")}
      role="img"
      aria-label={code.map(farbname).join(", ")}
    >
      {code.map((f, i) => (
        <span key={i} className={stil.stift} data-farbe={f} aria-hidden="true">
          {f + 1}
        </span>
      ))}
    </span>
  );
}

/** Die Versuche eines Platzes, jeder mit seiner Bewertung. */
export function Versuche({ versuche, name }: { versuche: Versuch[]; name: string }) {
  return (
    <ol className={stil.versuche} aria-label={name}>
      {versuche.map((v, i) => (
        <li key={i}>
          <span className={stil.nummer}>{i + 1}</span>
          <Codezeile code={v.code} klein />
          <span className={stil.bewertung} aria-hidden="true">
            {Array.from({ length: v.schwarz }, (_, k) => (
              <span key={`s${k}`} className={stil.punkt} data-art="schwarz" />
            ))}
            {Array.from({ length: v.weiss }, (_, k) => (
              <span key={`w${k}`} className={stil.punkt} data-art="weiss" />
            ))}
          </span>
          <span className={stil.unsichtbar}>{bewertungSatz(v.schwarz, v.weiss)}</span>
        </li>
      ))}
    </ol>
  );
}
