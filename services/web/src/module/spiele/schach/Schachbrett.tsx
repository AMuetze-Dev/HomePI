import type { SchachSicht } from "../api";
import { Druckflaeche } from "../../../ui";
import { feldname, figurName, figurZeichen, reihenfolge } from "./figuren";
import stil from "./Schach.module.css";

/** Was das Brett zum Malen braucht - Schach und Tandemschach haben es beide. */
export type Brettbild = Pick<SchachSicht, "felder" | "letzter" | "schach" | "notation">;

interface Props {
  sicht: Brettbild;
  /** Wie das Brett heißt, wenn mehrere auf der Seite stehen. */
  name?: string;
  weissUnten: boolean;
  /** Ohne `onTipp` ist das Brett nur zum Ansehen - ein Bild je Feld. */
  onTipp?: ((feld: string) => void) | undefined;
  /** Felder, die gerade angetippt werden dürfen. */
  frei?: ReadonlySet<string>;
  /** Die angetippte Figur. */
  gewaehlt?: string | null;
  /** Wohin sie ziehen kann - bekommt einen Punkt. */
  ziele?: ReadonlySet<string>;
  /** Figuren, die man antippen kann - nur sie sagen, ob sie gewählt sind. */
  waehlbar?: ReadonlySet<string>;
}

/**
 * Das Schachbrett. Jedes Feld sagt seinen Namen und was darauf steht
 * („e2: weißer Bauer"), damit es sich auch ohne Hinsehen bedienen lässt.
 * Am Rand stehen Buchstaben und Zahlen, im Feld - so bleibt kein Platz
 * für eine Achse übrig, der auf 375 px fehlen würde.
 */
export function Schachbrett({
  sicht,
  name = "Schachbrett",
  weissUnten,
  onTipp,
  frei,
  gewaehlt = null,
  ziele,
  waehlbar,
}: Props) {
  const letzter = new Set(sicht.letzter ?? []);
  const felder = reihenfolge(weissUnten).map((i, stelle) => {
    const name = feldname(i);
    const figur = sicht.felder[i] ?? "";
    const beschriftung = figur ? `${name}: ${figurName(figur)}` : name;
    const daten = {
      "data-hell": (Math.floor(i / 8) + (i % 8)) % 2 === 1 || undefined,
      "data-neu": letzter.has(name) || undefined,
      "data-ziel": ziele?.has(name) || undefined,
      "data-gewaehlt": gewaehlt === name || undefined,
      "data-schach":
        (sicht.schach && figur === (sicht.notation.length % 2 === 0 ? "wK" : "bK")) ||
        undefined,
    };
    const inhalt = (
      <>
        {figur && (
          <span className={stil.figur} data-farbe={figur[0]} aria-hidden="true">
            {figurZeichen(figur)}
          </span>
        )}
        {stelle % 8 === 0 && (
          <span className={stil.zahl} aria-hidden="true">
            {name[1]}
          </span>
        )}
        {stelle >= 56 && (
          <span className={stil.buchstabe} aria-hidden="true">
            {name[0]}
          </span>
        )}
      </>
    );
    return onTipp ? (
      <Druckflaeche
        key={name}
        className={stil.feld}
        {...daten}
        aria-label={beschriftung}
        aria-pressed={waehlbar?.has(name) ? gewaehlt === name : undefined}
        disabled={!frei?.has(name)}
        onClick={() => onTipp(name)}
      >
        {inhalt}
      </Druckflaeche>
    ) : (
      <span
        key={name}
        role="img"
        className={stil.feld}
        {...daten}
        aria-label={beschriftung}
      >
        {inhalt}
      </span>
    );
  });
  return (
    <div className={stil.brett} role="group" aria-label={name}>
      {felder}
    </div>
  );
}
