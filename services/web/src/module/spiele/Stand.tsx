import stil from "./Spiele.module.css";

/** Je Platz eine Zeile: „Aaron: 12 Steine" - Farbe, Name, Zahl. */
export function Stand({
  namen,
  werte,
  name = "Stand",
}: {
  namen: string[];
  werte: string[];
  name?: string;
}) {
  return (
    <ul className={stil.stand} aria-label={name}>
      {werte.map((wert, i) => (
        <li key={i}>
          <span className={i === 0 ? stil.marke1 : stil.marke2} aria-hidden="true" />
          {`${namen[i] ?? `Spieler ${i + 1}`}: ${wert}`}
        </li>
      ))}
    </ul>
  );
}
