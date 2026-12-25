import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { BombenModul, BombenSicht, Zug } from "../api";
import stil from "./Bombe.module.css";
import { modulname } from "./zeit";

type Sende = (zug: Zug) => Promise<boolean>;

function Draehte({ m, i, sende, gesperrt }: Teil) {
  const draehte = m.draehte ?? [];
  const durch = new Set(m.geschnitten ?? []);
  return (
    <ul className={stil.draehte}>
      {draehte.map((farbe, d) => (
        <li key={d}>
          <Druckflaeche
            className={stil.draht}
            data-farbe={farbe}
            data-durch={durch.has(d) || undefined}
            disabled={gesperrt || m.geloest || durch.has(d)}
            aria-label={
              durch.has(d)
                ? `Draht ${d + 1}: ${farbe}, durchgeschnitten`
                : `Draht ${d + 1}: ${farbe} schneiden`
            }
            onClick={() => void sende({ art: "schneiden", modul: i, draht: d })}
          >
            <span className={stil.ader} />
          </Druckflaeche>
        </li>
      ))}
    </ul>
  );
}

function Wortschloss({ m, i, sende, gesperrt }: Teil) {
  return (
    <>
      <p className={stil.wort}>{m.wort}</p>
      <div className={stil.ziffern} role="group" aria-label="Zahl einstellen">
        {Array.from({ length: 10 }, (_, n) => (
          <Druckflaeche
            key={n}
            className={stil.ziffer}
            disabled={gesperrt || m.geloest}
            aria-label={`${n} einstellen`}
            onClick={() => void sende({ art: "einstellen", modul: i, zahl: n })}
          >
            {n}
          </Druckflaeche>
        ))}
      </div>
    </>
  );
}

function Schalter({ m, i, sende, gesperrt }: Teil) {
  const [stellung, setStellung] = useState(m.stellung ?? []);
  return (
    <>
      <p className={stil.lampe}>
        <span className={stil.licht} data-farbe={m.lampe} aria-hidden />
        Lampe: {m.lampe}
      </p>
      <div className={stil.schalterreihe} role="group" aria-label="Schalter">
        {stellung.map((oben, s) => (
          <Druckflaeche
            key={s}
            className={stil.schalter}
            aria-pressed={oben}
            disabled={gesperrt || m.geloest}
            aria-label={`Schalter ${s + 1}: ${oben ? "oben" : "unten"}`}
            onClick={() => setStellung(stellung.map((x, k) => (k === s ? !x : x)))}
          >
            {oben ? "▲" : "▼"}
          </Druckflaeche>
        ))}
      </div>
      <Knopfzeile>
        <Knopf
          disabled={gesperrt || m.geloest}
          onClick={() => void sende({ art: "schalten", modul: i, stellung })}
        >
          Schalter übernehmen
        </Knopf>
      </Knopfzeile>
    </>
  );
}

interface Teil {
  m: BombenModul;
  i: number;
  sende: Sende;
  gesperrt: boolean;
}

const TEILE = { draehte: Draehte, wort: Wortschloss, schalter: Schalter };

/** Das Gerät: Seriennummer und drei Module. Nur wer es vor sich hat, sieht das. */
export function Geraet({
  sicht,
  sende,
  gesperrt,
}: {
  sicht: BombenSicht;
  sende: Sende;
  gesperrt: boolean;
}) {
  return (
    <div className={stil.geraet}>
      <p className={stil.serie}>
        Seriennummer <strong>{sicht.seriennummer}</strong>
      </p>
      {sicht.module.map((m, i) => {
        const Inhalt = TEILE[m.art];
        return (
          <section
            key={i}
            className={stil.modul}
            data-geloest={m.geloest || undefined}
            aria-label={`Modul ${i + 1}: ${modulname(m.art)}`}
          >
            <h3 className={stil.titel}>
              {modulname(m.art)}
              {m.geloest ? " - entschärft ✓" : ""}
            </h3>
            <Inhalt m={m} i={i} sende={sende} gesperrt={gesperrt} />
          </section>
        );
      })}
    </div>
  );
}
