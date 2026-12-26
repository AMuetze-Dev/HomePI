import { useEffect, useState } from "react";

import { Druckflaeche, Kaestchen, Knopf, Wahl } from "../../ui";
import type { BlockSicht, StatistikSicht, Tafelansicht } from "./api";
import { jokerName, useJokerKatalog } from "./jokerkatalog";
import { Symbol } from "./Symbol";
import stil from "./Quiz.module.css";

interface Ansicht {
  wert: Tafelansicht;
  name: string;
  erklaerung: string;
}

const QR_ANSICHT: Ansicht = {
  wert: "qr",
  name: "QR-Code",
  erklaerung: "Groß zum Mitspielen, bis zur nächsten Frage",
};

const ANSICHTEN: Ansicht[] = [
  { wert: "live", name: "Live", erklaerung: "Frage, Countdown und Rangliste" },
  { wert: "bloecke", name: "Blöcke", erklaerung: "Wer welchen Themenblock gewonnen hat" },
  {
    wert: "statistik",
    name: "Statistik",
    erklaerung: "Quoten, Punkteverlauf, schwerste Frage",
  },
];

function prozent(quote: number | null): string {
  return quote === null ? "–" : `${Math.round(quote * 100)} %`;
}

// ================================================================ Reiter

/** Oben auf der Tafel: wer sie auf dem eigenen Gerät hat, schaltet selbst um. */
export function TafelReiter({
  ansicht,
  waehlen,
}: {
  ansicht: Tafelansicht;
  waehlen: (ansicht: Tafelansicht) => void;
}) {
  return (
    <div role="tablist" aria-label="Was die Tafel zeigt" className={stil.tafelreiter}>
      {ANSICHTEN.map((a) => (
        <Druckflaeche
          key={a.wert}
          role="tab"
          aria-selected={ansicht === a.wert}
          className={stil.tafelreiterKnopf}
          onClick={() => waehlen(a.wert)}
        >
          {a.name}
        </Druckflaeche>
      ))}
    </div>
  );
}

// ================================================================ Blöcke

export function Bloeckeansicht({ bloecke }: { bloecke: BlockSicht[] }) {
  if (bloecke.length === 0) {
    return (
      <div className={stil.gleich}>
        <p className={stil.gleichText}>Noch keine Themenblöcke.</p>
      </div>
    );
  }
  return (
    <div className={stil.bloecke}>
      {bloecke.map((b, i) => {
        const vorn = b.rangliste.filter((p) => p.rang === 1 && p.punkte > 0);
        return (
          <section
            key={`${b.titel}-${i}`}
            className={stil.blockkarte}
            data-fertig={b.fertig || undefined}
            aria-label={`Block ${b.titel}`}
          >
            <header className={stil.blockkopf}>
              <h3>{b.titel}</h3>
              <span className={stil.nebensache}>
                {b.gespielt === 0 ? "noch offen" : `${b.gespielt} von ${b.anzahl} Fragen`}
              </span>
            </header>
            {b.gespielt > 0 && (
              <>
                {vorn.length > 0 && (
                  <p className={stil.blocksieger}>
                    <Symbol name="pokal" /> {vorn.map((p) => p.name).join(" & ")}
                    <span className={stil.nebensache}> {vorn[0]!.punkte} P.</span>
                  </p>
                )}
                <ol className={stil.blockliste}>
                  {b.rangliste
                    .filter((p) => p.rang > 1 || p.punkte === 0)
                    .slice(0, 4)
                    .map((p) => (
                      <li key={p.name}>
                        <span>{p.rang}.</span> {p.name}
                        <span>{p.punkte}</span>
                      </li>
                    ))}
                </ol>
              </>
            )}
          </section>
        );
      })}
    </div>
  );
}

/** Nach der letzten Frage eines Blocks: wer ihn gewonnen hat - eine Zeile. */
export function BlockEnde({ block }: { block: BlockSicht }) {
  const vorn = block.rangliste.filter((p) => p.punkte > 0).slice(0, 3);
  return (
    <div
      className={stil.blockende}
      role="status"
      aria-label={`Block ${block.titel} geschafft`}
    >
      <span className={stil.kapitaelchen}>Block {block.titel} geschafft</span>
      {vorn.length === 0 ? (
        <span className={stil.nebensache}>Niemand hat hier gepunktet.</span>
      ) : (
        <ol>
          {vorn.map((p) => (
            <li key={p.name} data-rang={p.rang}>
              {p.rang === 1 && <Symbol name="pokal" />} {p.name} <span>+{p.punkte}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

// ================================================================ Statistik

const REIHEN = 5;

export function Statistikansicht({ s }: { s: StatistikSicht }) {
  return (
    <section className={stil.statistik} aria-label="Statistik">
      <dl className={stil.kennzahlen}>
        <div>
          <dt>Fragen</dt>
          <dd>{s.je_frage.length}</dd>
        </div>
        <div>
          <dt>Richtig</dt>
          <dd>{prozent(s.quote)}</dd>
        </div>
        <div>
          <dt>Joker</dt>
          <dd>{s.joker}</dd>
        </div>
      </dl>
      <div className={stil.extreme}>
        {s.schwerste && (
          <div className={stil.extrem}>
            <span className={stil.kapitaelchen}>Schwerste Frage</span>
            <strong>{s.schwerste.text}</strong>
            <span className={stil.nebensache}>
              Frage {s.schwerste.nummer} · {prozent(s.schwerste.quote)} richtig
            </span>
          </div>
        )}
        {s.leichteste && (
          <div className={stil.extrem}>
            <span className={stil.kapitaelchen}>Leichteste Frage</span>
            <strong>{s.leichteste.text}</strong>
            <span className={stil.nebensache}>
              Frage {s.leichteste.nummer} · {prozent(s.leichteste.quote)} richtig
            </span>
          </div>
        )}
      </div>
      <Verlauf verlauf={s.verlauf} />
      <table className={stil.quotentabelle} aria-label="Quote je Frage">
        <thead>
          <tr>
            <th scope="col">Nr.</th>
            <th scope="col">Frage</th>
            <th scope="col">Richtig</th>
          </tr>
        </thead>
        <tbody>
          {s.je_frage.map((q) => (
            <tr key={q.nummer}>
              <td>{q.nummer}</td>
              <td>{q.text}</td>
              <td>
                <span className={stil.quotenbalken} aria-hidden="true">
                  <span style={{ width: `${Math.round((q.quote ?? 0) * 100)}%` }} />
                </span>
                {prozent(q.quote)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/**
 * Punkteverlauf der besten fünf: eine Linie je Name, der Name steht am
 * Ende der Linie. Farbe folgt dem Namen (alphabetisch), nicht dem Platz.
 */
function Verlauf({ verlauf }: { verlauf: Record<string, number[]> }) {
  const [hervor, setHervor] = useState<string | null>(null);
  const beste = Object.entries(verlauf)
    .filter(([, werte]) => werte.length > 0)
    .sort((a, b) => (b[1].at(-1) ?? 0) - (a[1].at(-1) ?? 0) || a[0].localeCompare(b[0]))
    .slice(0, REIHEN)
    .sort((a, b) => a[0].localeCompare(b[0]));
  const schritte = beste[0]?.[1].length ?? 0;
  if (beste.length === 0 || schritte < 2) return null;

  const B = 640;
  const H = 240;
  const rand = { links: 32, rechts: 96, oben: 12, unten: 28 };
  const hoechst = Math.max(1, ...beste.flatMap(([, w]) => w));
  const x = (i: number) =>
    rand.links + (i / (schritte - 1)) * (B - rand.links - rand.rechts);
  const y = (v: number) => H - rand.unten - (v / hoechst) * (H - rand.oben - rand.unten);
  const raster = [0, 0.5, 1].map((t) => Math.round(t * hoechst));

  return (
    <figure className={stil.verlaufsfigur}>
      <figcaption className={stil.kapitaelchen}>Punkteverlauf</figcaption>
      <ul className={stil.legende} aria-label="Legende">
        {beste.map(([name], i) => (
          <li key={name} data-reihe={i + 1}>
            {name}
          </li>
        ))}
      </ul>
      <svg
        viewBox={`0 0 ${B} ${H}`}
        role="img"
        aria-label={`Punkteverlauf über ${schritte} Fragen: ${beste
          .map(([n, w]) => `${n} ${w.at(-1)}`)
          .join(", ")}`}
        className={stil.verlaufsbild}
      >
        {raster.map((v) => (
          <g key={v}>
            <line
              x1={rand.links}
              x2={B - rand.rechts}
              y1={y(v)}
              y2={y(v)}
              className={stil.raster}
            />
            <text
              x={rand.links - 8}
              y={y(v)}
              className={stil.achse}
              textAnchor="end"
              dominantBaseline="middle"
            >
              {v}
            </text>
          </g>
        ))}
        {Array.from({ length: schritte }, (_, i) => i)
          .filter(
            (i) =>
              schritte <= 12 || i % Math.ceil(schritte / 12) === 0 || i === schritte - 1,
          )
          .map((i) => (
            <text key={i} x={x(i)} y={H - 8} className={stil.achse} textAnchor="middle">
              {i + 1}
            </text>
          ))}
        {beste.map(([name, werte], i) => {
          const leise = hervor !== null && hervor !== name;
          return (
            <g
              key={name}
              data-reihe={i + 1}
              data-leise={leise || undefined}
              className={stil.reihe}
              onMouseEnter={() => setHervor(name)}
              onMouseLeave={() => setHervor(null)}
            >
              <polyline points={werte.map((v, j) => `${x(j)},${y(v)}`).join(" ")} />
              <circle cx={x(werte.length - 1)} cy={y(werte.at(-1) ?? 0)} r={4} />
              <text
                x={x(werte.length - 1) + 10}
                y={y(werte.at(-1) ?? 0)}
                dominantBaseline="middle"
              >
                {name}
              </text>
              {werte.map((v, j) => (
                <circle
                  key={j}
                  cx={x(j)}
                  cy={y(v)}
                  r={10}
                  className={stil.trefferflaeche}
                >
                  <title>{`${name} nach Frage ${j + 1}: ${v} Punkte`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

// ================================================================ Leitung

/** Was die Tafel zeigt - drei Möglichkeiten, eine gilt für alle Tafeln. */
export function TafelWahl({
  ansicht,
  waehlen,
  mitQr,
}: {
  ansicht: Tafelansicht;
  waehlen: (ansicht: Tafelansicht) => void;
  /** Nur solange jemand beitreten kann. */
  mitQr: boolean;
}) {
  // Sofort zeigen, was gewählt ist - die Antwort des Servers kommt gleich nach.
  const [gewaehlt, setGewaehlt] = useState(ansicht);
  useEffect(() => setGewaehlt(ansicht), [ansicht]);
  return (
    <fieldset className={stil.tafelwahl}>
      <legend className={stil.nebensache}>
        Gilt für jede geöffnete Tafel. Wer sie auf dem eigenen Gerät hat, kann dort
        trotzdem selbst umschalten.
      </legend>
      {(mitQr ? [...ANSICHTEN, QR_ANSICHT] : ANSICHTEN).map((a) => (
        <Kaestchen
          key={a.wert}
          className={stil.tafelwahlOption}
          art="punkt"
          name="tafelansicht"
          checked={gewaehlt === a.wert}
          onChange={() => {
            setGewaehlt(a.wert);
            waehlen(a.wert);
          }}
        >
          <span>
            <strong>{a.name}</strong>
            <span className={stil.nebensache}> - {a.erklaerung}</span>
          </span>
        </Kaestchen>
      ))}
    </fieldset>
  );
}

/** Auf der Bühne, wenn ein Block vorbei ist: Sieger, und ein Joker als Preis. */
export function BlockEndeLeitung({
  block,
  pool,
  schenken,
}: {
  block: BlockSicht;
  pool: string[];
  schenken: (joker: string, spielerId: string) => void;
}) {
  const { nach } = useJokerKatalog();
  const sieger = block.rangliste.filter((p) => p.rang === 1 && p.punkte > 0);
  const [wahl, setWahl] = useState<Record<string, string>>({});
  return (
    <section
      className={stil.blockendeLeitung}
      aria-label={`Block ${block.titel} geschafft`}
    >
      <p>
        <Symbol name="pokal" /> Block <strong>{block.titel}</strong> geschafft
        {sieger.length > 0
          ? ` - vorn: ${sieger.map((p) => `${p.name} (${p.punkte} P.)`).join(", ")}`
          : " - niemand hat gepunktet."}
      </p>
      {pool.length > 0 &&
        sieger
          .filter((p) => p.spieler_id)
          .map((p) => (
            <div key={p.name} className={stil.steuerzeile}>
              <Wahl
                aria-label={`Joker für ${p.name}`}
                value={wahl[p.name] ?? ""}
                onChange={(e) => setWahl({ ...wahl, [p.name]: e.target.value })}
              >
                <option value="">Joker als Preis …</option>
                {pool.map((k) => (
                  <option key={k} value={k}>
                    {jokerName(nach, k)}
                  </option>
                ))}
              </Wahl>
              <Knopf
                groesse="sm"
                auspraegung="sekundaer"
                disabled={!wahl[p.name]}
                onClick={() => {
                  schenken(wahl[p.name]!, p.spieler_id!);
                  setWahl({ ...wahl, [p.name]: "" });
                }}
              >
                {p.name} schenken
              </Knopf>
            </div>
          ))}
    </section>
  );
}
