import { Hinweis } from "../../ui";
import type { Gegner, GegnerGesamt } from "./api";
import { BefundZeile } from "./Ergebnis";
import stil from "./SpielrechtSeite.module.css";
import { wannGeprueft } from "./zeit";

const TON: Record<GegnerGesamt, "gut" | "warnung" | "fehler" | "neutral"> = {
  sauber: "gut",
  pruefen: "warnung",
  verstoss: "fehler",
  keine_aufstellung: "neutral",
};

/**
 * Was die Gegenprüfung ergab. Nur Befunde: wer vom Gegner nichts falsch
 * gemacht hat, steht hier nicht.
 */
export function GegnerErgebnis({
  gegner,
  jetzt = new Date(),
}: {
  gegner: Gegner;
  jetzt?: Date;
}) {
  const wann = wannGeprueft(gegner.geprueft, jetzt);
  return (
    <div className={stil.stapel}>
      <Hinweis ton={TON[gegner.gesamt]} beschriftung="Ergebnis Gegner">
        {gegner.gegner && `${gegner.gegner}: `}
        <strong>{gegner.zusammenfassung}</strong>
        {wann && <span className={stil.leise}> Geprüft {wann}.</span>}
      </Hinweis>

      {gegner.luecken.length > 0 && (
        <Hinweis ton="warnung">
          {gegner.luecken.map((text) => (
            <p key={text}>{text}</p>
          ))}
        </Hinweis>
      )}

      {gegner.befunde.length > 0 && (
        <ul className={stil.spieler} aria-label="Befunde beim Gegner">
          {gegner.befunde.map((b, i) => (
            <li key={`${b.regel}-${i}`} className={stil.spielerZeile}>
              {b.person && <span className={stil.spielerName}>{b.person}</span>}
              <BefundZeile befund={b} />
            </li>
          ))}
        </ul>
      )}

      <p className={stil.leise}>
        {gegner.hoehere.length > 0
          ? `Vorläufig: Höhere Mannschaften aus dem Namen abgeleitet - ${gegner.hoehere.join(", ")}.`
          : "Vorläufig: Aus dem Namen ist keine höhere Mannschaft zu erkennen."}
      </p>
    </div>
  );
}
