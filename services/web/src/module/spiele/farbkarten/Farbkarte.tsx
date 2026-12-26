import { Druckflaeche } from "../../../ui";
import { FARBZEICHEN, farbeVon, kartenname, wertBild, wertVon } from "./farbkarten";
import stil from "./Farbkarten.module.css";

type Groesse = "sm" | "md" | "lg";

interface Bild {
  /** `null` ist die Rückseite. */
  karte: string | null;
  groesse?: Groesse | undefined;
  /** Statt des Namens aus der Karte - etwa „Deine Karte 3, Rot". */
  name?: string | undefined;
  /** Nur die Farbe zeigen (Blindflug: Wert unbekannt). */
  farbe?: string | null | undefined;
  wert?: string | null | undefined;
}

function Gesicht({ farbe, wert }: { farbe: string | null; wert: string | null }) {
  return (
    <>
      <span className={stil.wert}>{wert === null ? "?" : wertBild(wert)}</span>
      <span className={stil.zeichen} aria-hidden="true">
        {farbe === null ? "" : (FARBZEICHEN[farbe] ?? "")}
      </span>
    </>
  );
}

function teile(karte: string | null, farbe?: string | null, wert?: string | null) {
  if (karte !== null) return { f: farbeVon(karte), w: wertVon(karte) };
  return { f: farbe ?? null, w: wert ?? null };
}

/** Eine Farbkarte zum Ansehen. */
export function Farbkarte({ karte, groesse = "md", name, farbe, wert }: Bild) {
  const { f, w } = teile(karte, farbe, wert);
  const verdeckt = karte === null && f === null && w === null;
  return (
    <span
      className={stil.karte}
      data-groesse={groesse}
      data-farbe={f ?? undefined}
      data-verdeckt={verdeckt || undefined}
      role="img"
      aria-label={name ?? (karte === null ? "verdeckte Karte" : kartenname(karte))}
    >
      {!verdeckt && <Gesicht farbe={f} wert={w} />}
    </span>
  );
}

/** Eine Farbkarte zum Antippen. */
export function FarbkartenKnopf({
  karte,
  groesse = "md",
  name,
  farbe,
  wert,
  frei = true,
  gewaehlt,
  onClick,
}: Bild & {
  frei?: boolean;
  gewaehlt?: boolean | undefined;
  onClick: () => void;
}) {
  const { f, w } = teile(karte, farbe, wert);
  return (
    <Druckflaeche
      className={stil.karte}
      data-groesse={groesse}
      data-farbe={f ?? undefined}
      data-gewaehlt={gewaehlt || undefined}
      aria-label={name ?? (karte === null ? "verdeckte Karte" : kartenname(karte))}
      aria-pressed={gewaehlt === undefined ? undefined : gewaehlt}
      disabled={!frei}
      onClick={onClick}
    >
      <Gesicht farbe={f} wert={w} />
    </Druckflaeche>
  );
}

/** Eine Reihe Farbkarten; mit `onTipp` antippbar, `frei` sagt welche. */
export function Farbhand({
  karten,
  name = "Deine Hand",
  frei,
  gewaehlt,
  onTipp,
  groesse = "md",
}: {
  karten: string[];
  name?: string;
  frei?: ReadonlySet<string> | undefined;
  gewaehlt?: string | null | undefined;
  onTipp?: ((karte: string) => void) | undefined;
  groesse?: Groesse;
}) {
  return (
    <div className={stil.hand} role="group" aria-label={name}>
      {karten.map((k) =>
        onTipp ? (
          <FarbkartenKnopf
            key={k}
            karte={k}
            groesse={groesse}
            frei={frei ? frei.has(k) : true}
            gewaehlt={gewaehlt === undefined ? undefined : gewaehlt === k}
            onClick={() => onTipp(k)}
          />
        ) : (
          <Farbkarte key={k} karte={k} groesse={groesse} />
        ),
      )}
    </div>
  );
}
