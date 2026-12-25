import type { CodeSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import eigen from "./Code.module.css";
import { Codezeile, Versuche } from "./Teile";

/** Die Tafel: je Platz die Versuche - die Codes erst am Ende. */
export function CodeTafel({ sicht, namen }: TafelProps<CodeSicht>) {
  return (
    <div className={stil.tafel}>
      {sicht.phase === "verstecken" && (
        <p className={stil.auftrag}>
          {sicht.versteckt.every(Boolean)
            ? "Beide Codes sind versteckt."
            : `Es verstecken noch: ${namen.filter((_, i) => !sicht.versteckt[i]).join(" und ")}`}
        </p>
      )}
      <div className={eigen.spalten}>
        {[0, 1].map((p) => {
          const versuche = sicht.versuche[p] ?? [];
          const name = namen[p] ?? `Spieler ${p + 1}`;
          const geknackt = versuche.findIndex((v) => v.schwarz === sicht.laenge);
          const code = sicht.codes[1 - p];
          return (
            <section key={p} className={stil.spiel}>
              <p className={stil.auftrag}>
                {geknackt >= 0
                  ? `${name} hat geknackt - in ${geknackt + 1} ${geknackt === 0 ? "Versuch" : "Versuchen"}.`
                  : `${name} rät …`}
              </p>
              <Versuche versuche={versuche} name={`Versuche von ${name}`} />
              {code && (
                <p className={stil.auftrag}>
                  Gesucht war: <Codezeile code={code} klein />
                </p>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
