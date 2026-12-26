import type { WhistSicht } from "../api";
import { FARBNAME, SYMBOL } from "../karten/karten";
import { Karte } from "../karten/Karte";
import stil from "../karten/Karten.module.css";
import { teamName } from "../teams/teams";

function wer(p: number, sitz: number | null, namen: string[]) {
  return p === sitz ? "Du" : (namen[p - 1] ?? `Platz ${p}`);
}

/** Punkte und Stiche beider Teams, dazu die Trumpffarbe. */
export function Whiststand({ sicht, namen }: { sicht: WhistSicht; namen: string[] }) {
  return (
    <ul className={stil.zeile} aria-label="Stand">
      {[1, 2].map((t) => (
        <li key={t} className={stil.platz}>
          <strong>
            {teamName(namen, t)}: {sicht.punkte[t - 1]} von {sicht.ziel}
            {sicht.team === t ? " (ihr)" : ""}
          </strong>
          <span>
            {sicht.stiche[t - 1]} Stiche in Runde {sicht.runde}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Trumpf und der Stich - jede Karte mit dem Namen dessen, der sie gelegt hat. */
export function Whisttisch({
  sicht,
  sitz,
  namen,
  groesse = "md",
}: {
  sicht: WhistSicht;
  sitz: number | null;
  namen: string[];
  groesse?: "md" | "lg";
}) {
  const stich = sicht.stich.length ? sicht.stich : (sicht.letzter_stich ?? []);
  const alt = sicht.stich.length === 0 && stich.length > 0;
  return (
    <div className={stil.tisch}>
      <div className={stil.platz}>
        <Karte karte={sicht.trumpfkarte} groesse={groesse} />
        <span>
          Trumpf {SYMBOL[sicht.trumpf]} {FARBNAME[sicht.trumpf]}
        </span>
      </div>
      <div
        className={stil.platz}
        role="group"
        aria-label={alt ? "Letzter Stich" : "Stich"}
      >
        <span className={stil.zeile}>
          {stich.map(([p, k]) => (
            <span key={k} className={stil.platz}>
              <Karte karte={k} groesse={groesse} />
              <span>{wer(p, sitz, namen)}</span>
            </span>
          ))}
        </span>
        <span>
          {alt && sicht.letzter_sieger !== null
            ? `Stich an ${wer(sicht.letzter_sieger, sitz, namen)}`
            : stich.length
              ? `${wer(stich[0]?.[0] ?? 1, sitz, namen)} spielt aus`
              : `${wer(sicht.vorhand, sitz, namen)} spielt aus`}
        </span>
      </div>
    </div>
  );
}

/** Nach dreizehn Stichen: wer wie viele hatte und was es an Punkten bringt. */
export function Rundenende({ sicht, namen }: { sicht: WhistSicht; namen: string[] }) {
  return (
    <ul className={stil.zeile} aria-label="Runde vorbei">
      {[1, 2].map((t) => {
        const stiche = sicht.stiche[t - 1] ?? 0;
        const plus = Math.max(0, stiche - 6);
        return (
          <li key={t} className={stil.platz}>
            <strong>
              {teamName(namen, t)}: {stiche} Stiche
            </strong>
            <span>
              {plus ? `+${plus} ${plus === 1 ? "Punkt" : "Punkte"}` : "kein Punkt"}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
