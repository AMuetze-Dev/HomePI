import { Kaestchen } from "../../../ui";
import type { TatortSicht } from "../api";
import eigen from "./Tatort.module.css";

/** Was immer gilt - steht über den Hinweisen des Falls. */
export function Regeln({ sicht }: { sicht: TatortSicht }) {
  const opfer = sicht.personen[sicht.opfer] ?? "das Opfer";
  return (
    <ul className={eigen.regeln} aria-label="Was fest steht">
      <li>In jeder Zeile und jeder Spalte stand genau eine Person.</li>
      <li>Auf Tischen, Pflanzen und Regalen stand niemand.</li>
      <li>Der Täter war allein mit {opfer} in einem Raum.</li>
    </ul>
  );
}

/**
 * Die Hinweise des Falls. Am Handy lässt sich jeder abhaken - beide sehen
 * dieselben Haken. Auf der Tafel sind sie nur durchgestrichen.
 */
export function Hinweise({
  sicht,
  onHaken,
  gesperrt = false,
}: {
  sicht: TatortSicht;
  onHaken?: (hinweis: number) => void;
  gesperrt?: boolean;
}) {
  const ab = new Set(sicht.abgehakt);
  return (
    <ol className={eigen.hinweise} aria-label="Hinweise">
      {sicht.hinweise.map((text, i) => (
        <li key={text} data-ab={ab.has(i) || undefined}>
          {onHaken ? (
            <Kaestchen
              checked={ab.has(i)}
              disabled={gesperrt}
              onChange={() => onHaken(i)}
            >
              {text}
            </Kaestchen>
          ) : (
            text
          )}
        </li>
      ))}
    </ol>
  );
}
