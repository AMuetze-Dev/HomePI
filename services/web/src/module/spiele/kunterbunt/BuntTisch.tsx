import type { BuntSicht } from "../api";
import { Farbkarte } from "../farbkarten/Farbkarte";
import { FARBNAME, FARBZEICHEN, farbeVon } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import { anzahl } from "../karten/karten";

/** Stapel, Ablage, die geltende Farbe und eine offene Strafe - was alle sehen. */
export function BuntTisch({ sicht }: { sicht: BuntSicht }) {
  const gewuenscht = farbeVon(sicht.oben) === "bunt";
  return (
    <div className={stil.mitte}>
      <Farbkarte karte={null} groesse="lg" name={`Stapel: ${anzahl(sicht.stapel)}`} />
      <Farbkarte karte={sicht.oben} groesse="lg" />
      <div className={stil.wahl}>
        {gewuenscht && (
          <span className={stil.marke} role="status">
            Gewünscht: {FARBZEICHEN[sicht.farbe]} {FARBNAME[sicht.farbe]}
          </span>
        )}
        {sicht.strafe > 0 && (
          <span className={stil.marke} data-dringend role="status">
            {sicht.strafe} ziehen
          </span>
        )}
      </div>
    </div>
  );
}
