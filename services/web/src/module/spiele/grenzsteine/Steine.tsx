import type { GrenzSicht, GrenzStein } from "../api";
import { Farbkarte } from "../farbkarten/Farbkarte";
import stil from "../farbkarten/Farbkarten.module.css";
import { Druckflaeche } from "../../../ui";

function beschreibe(stein: GrenzStein, i: number, ich: number | null, namen: string[]) {
  const wer = (p: number) => (p === ich ? "du" : (namen[p - 1] ?? `Spieler ${p}`));
  const seiten = [1, 2].map((p) => `${wer(p)} ${stein.seiten[p - 1]?.length ?? 0} von 3`);
  const besitz = stein.besitzer
    ? `, gehört ${wer(stein.besitzer) === "du" ? "dir" : wer(stein.besitzer)}`
    : "";
  return `Stein ${i + 1}: ${seiten.join(", ")}${besitz}`;
}

/**
 * Die neun Steine: oben die Karten des anderen, unten die eigenen - auf der
 * Tafel oben Platz 2, unten Platz 1. Ein Stein ist ein Knopf, wenn gerade
 * eine Karte dorthin kann.
 */
export function Steine({
  sicht,
  ich,
  namen,
  frei,
  onStein,
}: {
  sicht: GrenzSicht;
  ich: number | null;
  namen: string[];
  frei?: (stein: number) => boolean;
  onStein?: (stein: number) => void;
}) {
  const unten = ich ?? 1;
  const oben = unten === 1 ? 2 : 1;
  return (
    <div className={stil.steine} role="group" aria-label="Grenzsteine">
      {sicht.steine.map((stein, i) => {
        const name = beschreibe(stein, i, ich, namen);
        const geht = onStein && frei?.(i);
        return (
          <div key={i} className={stil.stein}>
            <div className={`${stil.seite} ${stil.oben}`}>
              {(stein.seiten[oben - 1] ?? []).map((k) => (
                <Farbkarte key={k} karte={k} groesse="sm" />
              ))}
            </div>
            {onStein ? (
              <Druckflaeche
                className={stil.knopfStein}
                data-besitzer={stein.besitzer ?? undefined}
                data-beweisbar={sicht.beweisbar[i] || undefined}
                disabled={!geht}
                aria-label={name}
                onClick={() => onStein(i)}
              >
                {i + 1}
              </Druckflaeche>
            ) : (
              <span
                className={stil.knopfStein}
                data-besitzer={stein.besitzer ?? undefined}
                role="img"
                aria-label={name}
              >
                {i + 1}
              </span>
            )}
            <div className={stil.seite}>
              {(stein.seiten[unten - 1] ?? []).map((k) => (
                <Farbkarte key={k} karte={k} groesse="sm" />
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
