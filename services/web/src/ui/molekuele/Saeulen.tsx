import stil from "./Saeulen.module.css";

/** Welche Farbe eine Reihe trägt. Sie gehört zur Bedeutung, nicht zum Rang. */
export type Reihenfarbe =
  "akzent" | "gelb" | "platzverweis" | "eins" | "zwei" | "neutral";

export interface Saeule {
  /** Steht unter der Säule - kurz, damit zehn nebeneinander passen. */
  kurz: string;
  /** Der volle Name, für die Ansage und das Fenster beim Zeigen. */
  wort: string;
  /** Ein Wert je Reihe, in deren Reihenfolge. */
  werte: readonly number[];
  /** Eine Zeile mehr beim Zeigen: „56 Spiele". */
  zusatz?: string;
}

interface Props {
  beschriftung: string;
  reihen: readonly { name: string; farbe: Reihenfarbe }[];
  saeulen: readonly Saeule[];
  /** Wie eine Zahl geschrieben wird. Ohne das steht sie da, wie sie ist. */
  format?: (wert: number) => string;
}

/**
 * Ein Säulendiagramm aus HTML - gestapelt, wenn es mehrere Reihen gibt.
 *
 * Keine Bibliothek: Fünf bis zwölf Säulen sind Kästen in einer Zeile. Die
 * Summe steht über jeder Säule, deshalb braucht es keine Achse und kein
 * Raster. Was in einer Säule steckt, zeigt das Fenster beim Zeigen - und
 * vorgelesen wird jede als ganzer Satz.
 */
export function Saeulen({ beschriftung, reihen, saeulen, format = String }: Props) {
  const summe = (s: Saeule) => s.werte.reduce((a, b) => a + b, 0);
  const groesste = Math.max(...saeulen.map(summe), 0);

  return (
    <div className={stil.diagramm}>
      {reihen.length > 1 && <Legende eintraege={reihen} />}
      <ul className={stil.saeulen} aria-label={beschriftung}>
        {saeulen.map((s) => {
          const teile = reihen.map((r, i) => ({ ...r, wert: s.werte[i] ?? 0 }));
          const satz = teile.map((t) => `${format(t.wert)} ${t.name}`);
          if (s.zusatz) satz.push(s.zusatz);
          return (
            <li
              key={s.wort}
              className={stil.saeule}
              aria-label={`${s.wort}: ${satz.join(", ")}`}
            >
              <span className={stil.fenster} aria-hidden="true">
                <strong>{s.wort}</strong>
                {satz.map((zeile) => (
                  <span key={zeile}>{zeile}</span>
                ))}
              </span>
              <span className={stil.bahn} aria-hidden="true">
                <span className={summe(s) === 0 ? stil.zahlLeer : stil.zahl}>
                  {format(summe(s))}
                </span>
                <span
                  className={stil.stapel}
                  style={{ height: `${groesste ? (summe(s) / groesste) * 100 : 0}%` }}
                >
                  {teile
                    .filter((t) => t.wert > 0)
                    .map((t) => (
                      <span
                        key={t.name}
                        className={stil[t.farbe]}
                        style={{ flexGrow: t.wert }}
                      />
                    ))}
                </span>
              </span>
              <span className={stil.kurz} aria-hidden="true">
                {s.kurz}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Legende({ eintraege }: { eintraege: Props["reihen"] }) {
  // Die Namen stehen in jeder Ansage schon dabei.
  return (
    <div className={stil.legende} aria-hidden="true">
      {eintraege.map((e) => (
        <span key={e.name}>
          <i className={stil[e.farbe]} />
          {e.name}
        </span>
      ))}
    </div>
  );
}

/**
 * Wie sich ein Ganzes verteilt: ein Streifen, darunter jedes Stück mit Namen,
 * Anteil und Zahl. Für zwei bis vier Stücke.
 */
export function Anteile({
  beschriftung,
  stuecke,
}: {
  beschriftung: string;
  stuecke: readonly { name: string; wert: number; farbe: Reihenfarbe }[];
}) {
  const gesamt = stuecke.reduce((a, s) => a + s.wert, 0);
  return (
    <div className={stil.anteile}>
      <div className={stil.streifen} aria-hidden="true">
        {stuecke
          .filter((s) => s.wert > 0)
          .map((s) => (
            <span key={s.name} className={stil[s.farbe]} style={{ flexGrow: s.wert }} />
          ))}
      </div>
      <ul className={stil.stuecke} aria-label={beschriftung}>
        {stuecke.map((s) => (
          <li key={s.name}>
            <i className={stil[s.farbe]} aria-hidden="true" />
            <span className={stil.stueckName}>{s.name}</span>
            <strong>{gesamt ? Math.round((s.wert / gesamt) * 100) : 0} %</strong>
            <span className={stil.stueckZahl}>{s.wert}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
