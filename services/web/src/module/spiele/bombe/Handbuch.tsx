import type { Handbuch as HandbuchDaten } from "../api";
import stil from "./Bombe.module.css";

function muster(stellung: boolean[]) {
  return stellung.map((oben) => (oben ? "▲" : "▼")).join(" ");
}

/** Das Handbuch: drei Kapitel. Wer es liest, sieht das Gerät nicht. */
export function Handbuch({ buch }: { buch: HandbuchDaten }) {
  return (
    <div className={stil.handbuch}>
      <section aria-label="Drähte" className={stil.kapitel}>
        <h3 className={stil.titel}>Drähte</h3>
        <p>Genau einen Draht schneiden. Erst zählen, dann die erste Regel, die passt.</p>
        {buch.draehte.map(([anzahl, regeln]) => (
          <div key={anzahl}>
            <h4 className={stil.unter}>{anzahl} Drähte</h4>
            <ol className={stil.regeln}>
              {regeln.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ol>
          </div>
        ))}
      </section>
      <section aria-label="Wortschloss" className={stil.kapitel}>
        <h3 className={stil.titel}>Wortschloss</h3>
        <p>Das Wort genau buchstabieren lassen - manche klingen gleich.</p>
        <dl className={stil.tabelle}>
          {buch.woerter.map(([wort, zahl]) => (
            <div key={wort}>
              <dt>{wort}</dt>
              <dd>{zahl}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section aria-label="Schalter" className={stil.kapitel}>
        <h3 className={stil.titel}>Schalter</h3>
        <p>
          Nach der Farbe der Lampe und der letzten Ziffer der Seriennummer - gerade oder
          ungerade. ▲ heißt oben.
        </p>
        <dl className={`${stil.tabelle} ${stil.breit}`}>
          {buch.schalter.map((s) => (
            <div key={s.lampe}>
              <dt>{s.lampe}</dt>
              <dd className={stil.muster}>
                <span>gerade {muster(s.gerade)}</span>
                <span>ungerade {muster(s.ungerade)}</span>
              </dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}
