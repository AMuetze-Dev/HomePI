import { Druckflaeche } from "../../../ui";
import { istJoker, kartenname, rang, rot, SYMBOL, farbe } from "./karten";
import stil from "./Karten.module.css";

interface Bild {
  karte: string | null;
  groesse?: "sm" | "md" | "lg" | undefined;
}

/** Was auf der Karte steht - Rang oben, Farbe groß in der Mitte. */
function Gesicht({ karte }: { karte: string }) {
  if (istJoker(karte)) {
    return (
      <>
        <span className={stil.rang}>J</span>
        <span className={stil.symbol}>★</span>
      </>
    );
  }
  return (
    <>
      <span className={stil.rang}>{rang(karte)}</span>
      <span className={stil.symbol}>{SYMBOL[farbe(karte)]}</span>
    </>
  );
}

/**
 * Eine Karte zum Ansehen. `null` ist die Rückseite - die Hand des anderen
 * oder der Stapel.
 */
export function Karte({ karte, groesse = "md" }: Bild) {
  return (
    <span
      className={stil.karte}
      data-groesse={groesse}
      data-rot={(karte !== null && rot(karte)) || undefined}
      data-joker={(karte !== null && istJoker(karte)) || undefined}
      data-verdeckt={karte === null || undefined}
      role="img"
      aria-label={karte === null ? "verdeckte Karte" : kartenname(karte)}
    >
      {karte !== null && <Gesicht karte={karte} />}
    </span>
  );
}

interface Knopf {
  karte: string;
  groesse?: "sm" | "md" | "lg" | undefined;
  gewaehlt?: boolean | undefined;
  /** Spielbar - sonst ist die Karte gedämpft und nicht antippbar. */
  frei?: boolean | undefined;
  onClick: () => void;
}

/** Eine Karte, die man antippt: auswählen oder legen. */
export function KartenKnopf({
  karte,
  groesse = "md",
  gewaehlt,
  frei = true,
  onClick,
}: Knopf) {
  return (
    <Druckflaeche
      className={stil.karte}
      data-groesse={groesse}
      data-rot={rot(karte) || undefined}
      data-joker={istJoker(karte) || undefined}
      data-gewaehlt={gewaehlt || undefined}
      aria-label={kartenname(karte)}
      aria-pressed={gewaehlt === undefined ? undefined : gewaehlt}
      disabled={!frei}
      onClick={onClick}
    >
      <Gesicht karte={karte} />
    </Druckflaeche>
  );
}
