import type { StichSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbkarte } from "../farbkarten/Farbkarte";
import { kartenname } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";

const MELDUNG = {
  hoechste: "ist meine höchste",
  niedrigste: "ist meine niedrigste",
  einzige: "ist meine einzige",
} as const;

function wer(p: number, ich: number | null, namen: string[]) {
  return p === ich ? "du" : (namen[p - 1] ?? `Spieler ${p}`);
}

/** Die Aufträge: welche Karte wer gewinnen muss, und was schon erledigt ist. */
export function Auftraege({
  sicht,
  ich,
  namen,
}: {
  sicht: StichSicht;
  ich: number | null;
  namen: string[];
}) {
  if (sicht.auftraege.length === 0) return null;
  return (
    <ul className={stil.wahl} aria-label="Aufträge">
      {sicht.auftraege.map((a) => (
        <li
          key={a.karte}
          className={stil.marke}
          aria-label={`${kartenname(a.karte)} gewinnt ${wer(a.sitz, ich, namen)}${a.erledigt ? " - erledigt" : ""}`}
        >
          {a.erledigt ? "✓ " : ""}
          <Farbkarte karte={a.karte} groesse="sm" /> {wer(a.sitz, ich, namen)}
        </li>
      ))}
    </ul>
  );
}

/** Der laufende Stich, der letzte, die Meldungen - was alle sehen. */
export function StichMitte({
  sicht,
  ich,
  namen,
}: {
  sicht: StichSicht;
  ich: number | null;
  namen: string[];
}) {
  return (
    <>
      <p className={stil.zahl}>
        Kommandant: {wer(sicht.kommandant, ich, namen)} · Stiche: {namen[0]}{" "}
        {sicht.stiche[0] ?? 0}, {namen[1]} {sicht.stiche[1] ?? 0}
      </p>
      <div className={stil.mitte} role="group" aria-label="Stich">
        {sicht.stich.length === 0 ? (
          <p className={stil.zahl}>Der Stich ist leer.</p>
        ) : (
          sicht.stich.map(([p, k]) => (
            <figure key={k} className={stil.spalte}>
              <Farbkarte karte={k} groesse="lg" />
              <figcaption className={stil.zahl}>{wer(p, ich, namen)}</figcaption>
            </figure>
          ))
        )}
      </div>
      {sicht.meldungen.map((m, i) =>
        m ? (
          <p key={i} className={brett.auftrag}>
            {wer(i + 1, ich, namen) === "du" ? "Du meldest" : `${namen[i]} meldet`}:{" "}
            {kartenname(m.karte)} {MELDUNG[m.art]}.
          </p>
        ) : null,
      )}
    </>
  );
}
