import { Knopf, Knopfzeile } from "../../../ui";
import type { TagesSicht, Zug } from "../api";
import brett from "../Brettspiel.module.css";
import { useZug } from "../useZug";
import { uhrzeit, useVerstrichen, zuege } from "./tag";
import stil from "./Tag.module.css";

function name(p: number, namen: string[]) {
  return namen[p - 1] || `Platz ${p}`;
}

/** Was einer heute erreicht hat - so, wie es gewertet wird. */
function leistung(sicht: TagesSicht, p: number): string {
  const i = p - 1;
  if (sicht.geschafft[i] === false) return "nicht geschafft";
  if (sicht.wertung === "zeit") return uhrzeit(sicht.dauer[i] ?? 0);
  return zuege(sicht.zuege[i] ?? 0);
}

/**
 * Wer heute schon gespielt hat und mit welchem Ergebnis. Was der andere
 * vorgelegt hat, sieht man - sein Brett nie.
 */
export function Tageswertung({
  sicht,
  sitz,
  namen,
}: {
  sicht: TagesSicht;
  sitz: number | null;
  namen: string[];
}) {
  const laeuft =
    sitz !== null && sicht.gestartet[sitz - 1] === true && !sicht.fertig[sitz - 1];
  const verstrichen = useVerstrichen(sicht.start, laeuft);
  return (
    <ul className={stil.wertung} aria-label="Heute">
      {[1, 2].map((p) => {
        const i = p - 1;
        const ich = p === sitz;
        let stand: string;
        if (sicht.fertig[i]) stand = leistung(sicht, p);
        else if (ich && laeuft && sicht.wertung === "zeit")
          stand = uhrzeit(verstrichen ?? 0);
        else if (sicht.gestartet[i]) stand = ich ? "läuft" : "spielt gerade";
        else stand = "noch nicht gespielt";
        return (
          <li
            key={p}
            className={stil.zeile}
            data-platz={p}
            data-fertig={sicht.fertig[i] || undefined}
          >
            <span className={stil.wer}>{ich ? "Du" : name(p, namen)}</span>
            <span
              className={stil.stand}
              role={ich && laeuft && sicht.wertung === "zeit" ? "timer" : undefined}
            >
              {sicht.fertig[i] && sicht.geschafft[i] ? "✓ " : ""}
              {stand}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** Vor dem Los: worum es geht, was der andere vorgelegt hat, und der Knopf. */
export function TagesStart({
  sicht,
  sitz,
  namen,
  ziehe,
}: {
  sicht: TagesSicht;
  sitz: number;
  namen: string[];
  ziehe: (zug: Zug) => Promise<void>;
}) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = 3 - sitz;
  const vorgelegt = sicht.fertig[anderer - 1]
    ? sicht.geschafft[anderer - 1]
      ? `${name(anderer, namen)} hat ${leistung(sicht, anderer)} vorgelegt.`
      : `${name(anderer, namen)} hat es nicht geschafft.`
    : null;
  return (
    <>
      <p className={brett.auftrag}>
        {sicht.wertung === "zeit"
          ? "Sobald du auf Los tippst, siehst du das Rätsel - und deine Uhr läuft. Die kürzere Zeit gewinnt."
          : "Sobald du auf Los tippst, siehst du das Rätsel. Wer weniger Züge braucht, gewinnt."}
      </p>
      {vorgelegt && <p className={stil.vorgelegt}>{vorgelegt}</p>}
      <Knopfzeile>
        <Knopf
          auspraegung="primaer"
          arbeitet={arbeitet}
          onClick={() => void sende({ art: "los" })}
        >
          Los
        </Knopf>
      </Knopfzeile>
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </>
  );
}
