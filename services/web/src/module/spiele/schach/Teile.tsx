import { figurName, figurZeichen } from "./figuren";
import stil from "./Schach.module.css";

/** Was vom Brett ging, nach Farbe sortiert. */
export function Geschlagen({ figuren }: { figuren: string[] }) {
  if (figuren.length === 0) return null;
  const sortiert = [...figuren].sort();
  return (
    <p className={stil.geschlagen}>
      {sortiert.map((f, i) => (
        <span
          key={`${f}${i}`}
          role="img"
          className={stil.figur}
          data-farbe={f[0]}
          aria-label={`Geschlagen: ${figurName(f)}`}
        >
          {figurZeichen(f)}
        </span>
      ))}
    </p>
  );
}

/** Die Partie zum Nachlesen, je Zeile ein Zug von Weiß und einer von Schwarz. */
export function Zugliste({
  notation,
  hoechstens,
}: {
  notation: string[];
  hoechstens?: number;
}) {
  const paare: [number, string, string | undefined][] = [];
  for (let i = 0; i < notation.length; i += 2) {
    paare.push([i / 2 + 1, notation[i] ?? "", notation[i + 1]]);
  }
  const sichtbar = hoechstens ? paare.slice(-hoechstens) : paare;
  return (
    <ol className={stil.zuege} aria-label="Züge">
      {sichtbar.map(([nummer, weiss, schwarz]) => (
        <li key={nummer}>
          <span className={stil.nummer}>{nummer}.</span>
          <span>{weiss}</span>
          {schwarz && <span>{schwarz}</span>}
        </li>
      ))}
    </ol>
  );
}
