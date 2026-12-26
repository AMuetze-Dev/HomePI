import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { CodeSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import eigen from "./Code.module.css";
import { farbname } from "./farben";
import { Codezeile, Versuche } from "./Teile";

/** Vier Plätze und die Palette: Farbe antippen füllt den nächsten freien Platz. */
function Eingabe({
  sicht,
  knopf,
  arbeitet,
  onFertig,
}: {
  sicht: CodeSicht;
  knopf: string;
  arbeitet: boolean;
  onFertig: (code: number[]) => Promise<boolean>;
}) {
  const leer = (): (number | null)[] => Array.from({ length: sicht.laenge }, () => null);
  const [code, setCode] = useState(leer);
  const voll = code.every((f) => f !== null);

  function waehle(farbe: number) {
    const frei = code.indexOf(null);
    if (frei < 0) return;
    setCode(code.map((f, i) => (i === frei ? farbe : f)));
  }

  async function fertig() {
    const fertig = code.filter((f): f is number => f !== null);
    if (fertig.length < sicht.laenge) return;
    if (await onFertig(fertig)) setCode(leer());
  }

  return (
    <div className={stil.spiel}>
      <div className={eigen.zeile} aria-label="Dein Code" role="group">
        {code.map((f, i) => (
          <Druckflaeche
            key={i}
            className={eigen.stift}
            data-farbe={f ?? undefined}
            aria-label={
              f === null
                ? `Platz ${i + 1}: leer`
                : `Platz ${i + 1}: ${farbname(f)} - entfernen`
            }
            disabled={f === null}
            onClick={() => setCode(code.map((g, k) => (k === i ? null : g)))}
          >
            {f === null ? "" : f + 1}
          </Druckflaeche>
        ))}
      </div>
      <div className={eigen.zeile} role="group" aria-label="Farben">
        {Array.from({ length: sicht.farben }, (_, f) => (
          <Druckflaeche
            key={f}
            className={eigen.stift}
            data-farbe={f}
            aria-label={farbname(f)}
            disabled={voll}
            onClick={() => waehle(f)}
          >
            {f + 1}
          </Druckflaeche>
        ))}
      </div>
      <Knopfzeile>
        <Knopf
          auspraegung="primaer"
          disabled={!voll}
          arbeitet={arbeitet}
          onClick={() => void fertig()}
        >
          {knopf}
        </Knopf>
      </Knopfzeile>
    </div>
  );
}

/**
 * Codeknacker am Handy: erst den eigenen Code verstecken, dann den des
 * anderen knacken - gleichzeitig, jeder in seinem Tempo.
 */
export function CodeSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  allein = false,
}: SpielerProps<CodeSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";
  const meine = sicht.versuche[sitz - 1] ?? [];
  const deren = sicht.versuche[2 - sitz] ?? [];
  const ich = sicht.am_zug.includes(sitz);
  const geknackt = meine.some((v) => v.schwarz === sicht.laenge);

  return (
    <div className={stil.spiel}>
      {sicht.phase === "verstecken" &&
        (ich ? (
          <>
            <p className={stil.auftrag}>
              Versteck deinen Code - {anderer} versucht ihn zu knacken.
            </p>
            <Eingabe
              sicht={sicht}
              knopf="Code verstecken"
              arbeitet={arbeitet}
              onFertig={(code) => sende({ art: "verstecken", code })}
            />
          </>
        ) : (
          <p className={stil.auftrag}>Warte, bis {anderer} einen Code versteckt hat …</p>
        ))}

      {!allein && sicht.eigener_code && sicht.phase !== "verstecken" && (
        <p className={stil.auftrag}>
          Dein Code: <Codezeile code={sicht.eigener_code} klein />
        </p>
      )}

      {sicht.phase !== "verstecken" && (
        <>
          <Versuche versuche={meine} name="Deine Versuche" />
          {sicht.phase === "raten" && ich && (
            <Eingabe
              sicht={sicht}
              knopf={`Raten (${meine.length + 1} von ${sicht.grenze})`}
              arbeitet={arbeitet}
              onFertig={(code) => sende({ art: "raten", code })}
            />
          )}
          {sicht.phase === "raten" && !ich && (
            <p className={stil.auftrag}>
              {geknackt
                ? `Geknackt! Jetzt hat ${anderer} noch ${Math.max(meine.length - deren.length, 0)} Versuche.`
                : `Keine Versuche mehr. Warte auf ${anderer} …`}
            </p>
          )}
          {sicht.phase === "ende" && sicht.codes[2 - sitz] && (
            <p className={stil.auftrag}>
              {allein ? "Der Code war" : `Der Code von ${anderer}`}:{" "}
              <Codezeile code={sicht.codes[2 - sitz] ?? []} klein />
            </p>
          )}
          {!allein && (
            <details>
              <summary>
                {anderer}: {deren.length} {deren.length === 1 ? "Versuch" : "Versuche"}{" "}
                auf deinen Code
              </summary>
              <Versuche versuche={deren} name={`Versuche von ${anderer}`} />
            </details>
          )}
        </>
      )}
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
