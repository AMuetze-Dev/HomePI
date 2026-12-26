import type { KennenSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Aufgedeckt, Punkte } from "./Teile";
import stil from "./Kennen.module.css";

export function KennenTafel({ sicht, namen }: TafelProps<KennenSicht>) {
  return (
    <div className={stil.tafel}>
      <p className={stil.zaehler}>
        Frage {sicht.runde} von {sicht.runden}
      </p>
      <h3 className={stil.frage}>{sicht.frage}</h3>
      {sicht.phase === "aufgedeckt" ? (
        <Aufgedeckt sicht={sicht} sitz={null} namen={namen} />
      ) : (
        <ul className={stil.aufgedeckt} aria-label="Wer ist fertig">
          {sicht.beantwortet
            .map((_, i) => i + 1)
            .map((p) => (
              <li key={p} className={stil.antwort}>
                {namen[p - 1]}:{" "}
                {sicht.beantwortet[p - 1] ? "hat geantwortet ✓" : "überlegt …"}
              </li>
            ))}
        </ul>
      )}
      <Punkte sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
