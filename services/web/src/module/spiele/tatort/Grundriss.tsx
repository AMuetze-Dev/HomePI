import type { TatortSicht } from "../api";
import { Feldbrett } from "../Feldbrett";
import { brettname } from "../feldnamen";
import { DINGE, GESPERRT, personenAuf, wand } from "./tatort";
import eigen from "./Tatort.module.css";

/** Eine Person als runde Marke mit ihrem Anfangsbuchstaben. */
export function Figur({
  sicht,
  person,
  klein = false,
}: {
  sicht: TatortSicht;
  person: number;
  klein?: boolean;
}) {
  return (
    <span
      className={klein ? `${eigen.figur} ${eigen.klein}` : eigen.figur}
      data-person={person}
      data-opfer={person === sicht.opfer || undefined}
      data-taeter={person === sicht.taeter || undefined}
      aria-hidden="true"
    >
      {sicht.personen[person]?.[0]}
    </span>
  );
}

/**
 * Der Grundriss: Räume farbig mit Wänden dazwischen, darin die Möbel, die
 * gestellten Personen und die Kreuze.
 */
export function Grundriss({
  sicht,
  onTipp,
  gesperrt = false,
}: {
  sicht: TatortSicht;
  onTipp?: (feld: number) => void;
  gesperrt?: boolean;
}) {
  const g = sicht.groesse;
  const auf = personenAuf(sicht);
  const kreuze = new Set(sicht.kreuze);
  const frei = new Set(
    gesperrt
      ? []
      : sicht.dinge.flatMap((d, i) => (d !== null && GESPERRT.has(d) ? [] : [i])),
  );
  return (
    <Feldbrett
      name="Grundriss"
      breite={g}
      hoehe={g}
      feldname={(x, y) => brettname(x, y, g)}
      brettKlasse={eigen.brett}
      feldKlasse={eigen.feld}
      onTipp={onTipp}
      frei={frei}
      feld={(i) => {
        const raum = sicht.raeume[i] ?? 0;
        const ding = sicht.dinge[i] ?? null;
        const hier = auf.get(i) ?? [];
        const kreuz = kreuze.has(i) && hier.length === 0;
        const teile = [sicht.raumnamen[raum] ?? ""];
        if (ding) teile.push(DINGE[ding].name);
        teile.push(...hier.map((p) => sicht.personen[p] ?? ""));
        if (kreuz) teile.push("Kreuz");
        return {
          zustand: teile.join(", "),
          daten: {
            raum,
            n: wand(sicht, i, 0, -1),
            o: wand(sicht, i, 1, 0),
            s: wand(sicht, i, 0, 1),
            w: wand(sicht, i, -1, 0),
            gesperrt: ding !== null && GESPERRT.has(ding),
          },
          inhalt: (
            <>
              {ding && (
                <span className={eigen.ding} aria-hidden="true">
                  {DINGE[ding].zeichen}
                </span>
              )}
              {hier.map((p) => (
                <Figur key={p} sicht={sicht} person={p} klein={hier.length > 1} />
              ))}
              {kreuz && (
                <span className={eigen.kreuz} aria-hidden="true">
                  ×
                </span>
              )}
            </>
          ),
        };
      }}
    />
  );
}

/** Welche Farbe welcher Raum hat. */
export function Raeume({ sicht }: { sicht: TatortSicht }) {
  return (
    <ul className={eigen.raeume} aria-label="Räume">
      {sicht.raumnamen.map((name, r) => (
        <li key={name}>
          <span className={eigen.farbfleck} data-raum={r} aria-hidden="true" />
          {name}
        </li>
      ))}
    </ul>
  );
}
