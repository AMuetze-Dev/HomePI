import { Druckflaeche } from "../../../ui";
import type { BackgammonSicht } from "../api";
import { nummer, ort, steineSatz } from "./backgammon";
import stil from "./Backgammon.module.css";

type Quelle = number | "bar";

interface Props {
  sicht: BackgammonSicht;
  /** Wer schaut; die Tafel zeigt Platz 1 unten. */
  sitz: number | null;
  namen: string[];
  onTipp?: ((ort: Quelle) => void) | undefined;
  frei?: ReadonlySet<Quelle>;
  gewaehlt?: Quelle | null;
  ziele?: ReadonlySet<Quelle | "aus">;
}

const SICHTBAR = 5;

function Steine({ n, sitz }: { n: number; sitz: number }) {
  const zeigen = Math.min(n, SICHTBAR);
  return (
    <>
      {Array.from({ length: zeigen }, (_, k) => (
        <span key={k} className={stil.stein} data-sitz={sitz} aria-hidden="true">
          {k === zeigen - 1 && n > SICHTBAR ? n : ""}
        </span>
      ))}
    </>
  );
}

/**
 * Das Backgammonbrett aus Sicht dessen, der davor sitzt: sein Haus unten
 * rechts, gezogen wird gegen den Uhrzeigersinn. Jede Zunge sagt ihre Nummer
 * aus seiner Sicht und wessen Steine darauf liegen.
 */
export function Backgammonbrett({
  sicht,
  sitz,
  namen,
  onTipp,
  frei,
  gewaehlt = null,
  ziele,
}: Props) {
  const unten = sitz ?? 1;
  const name = (p: number) => namen[p - 1] ?? `Spieler ${p}`;
  const neu = new Set(sicht.letzte.flat());

  const zungen = sicht.brett.map((wert, i) => {
    const besitzer = wert > 0 ? 1 : wert < 0 ? 2 : 0;
    const n = Math.abs(wert);
    const { zeile, spalte } = ort(i, unten);
    const beschriftung = `Zunge ${nummer(i, unten)}: ${steineSatz(n, besitzer === sitz && sitz !== null, name(besitzer))}`;
    const daten = {
      "data-unten": zeile === 2 || undefined,
      "data-hell": i % 2 === 0 || undefined,
      "data-gewaehlt": gewaehlt === i || undefined,
      "data-ziel": ziele?.has(i) || undefined,
      "data-neu": neu.has(i) || undefined,
    };
    const platz = { gridRow: zeile, gridColumn: spalte };
    const inhalt = besitzer ? <Steine n={n} sitz={besitzer} /> : null;
    return onTipp ? (
      <Druckflaeche
        key={i}
        className={stil.zunge}
        style={platz}
        {...daten}
        aria-label={beschriftung}
        disabled={!frei?.has(i)}
        onClick={() => onTipp(i)}
      >
        {inhalt}
      </Druckflaeche>
    ) : (
      <span
        key={i}
        className={stil.zunge}
        style={platz}
        {...daten}
        role="img"
        aria-label={beschriftung}
      >
        {inhalt}
      </span>
    );
  });

  const oben = 3 - unten;
  const barOben = sicht.bar[oben - 1] ?? 0;
  const barUnten = sicht.bar[unten - 1] ?? 0;
  const barName =
    sitz === unten
      ? `Bar: ${steineSatz(barUnten, true, "")}`
      : `Bar von ${name(unten)}: ${steineSatz(barUnten, false, name(unten)).replace(/ von .*/, "")}`;

  return (
    <div className={stil.brett} role="group" aria-label="Backgammonbrett">
      {zungen}
      <div className={stil.bar}>
        <span
          className={stil.barplatz}
          role="img"
          aria-label={`Bar von ${name(oben)}: ${barOben === 0 ? "leer" : barOben}`}
        >
          <Steine n={barOben} sitz={oben} />
        </span>
        {onTipp && sitz === unten ? (
          <Druckflaeche
            className={stil.barplatz}
            data-gewaehlt={gewaehlt === "bar" || undefined}
            aria-label={barName}
            disabled={!frei?.has("bar")}
            onClick={() => onTipp("bar")}
          >
            <Steine n={barUnten} sitz={unten} />
          </Druckflaeche>
        ) : (
          <span className={stil.barplatz} role="img" aria-label={barName}>
            <Steine n={barUnten} sitz={unten} />
          </span>
        )}
      </div>
    </div>
  );
}
