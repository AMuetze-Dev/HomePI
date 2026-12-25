import type { MauSicht } from "../api";
import { FARBNAME, SYMBOL, anzahl } from "../karten/karten";
import { Karte } from "../karten/Karte";
import stil from "../karten/Karten.module.css";

/** Stapel und Ablage, darunter Wunsch und Strafe - was beide sehen. */
export function MauTisch({ sicht }: { sicht: MauSicht }) {
  return (
    <div className={stil.tisch}>
      <div className={stil.platz}>
        <Karte karte={null} groesse="lg" />
        <span>Stapel: {anzahl(sicht.stapel)}</span>
      </div>
      <div className={stil.platz}>
        <Karte karte={sicht.oben} groesse="lg" />
        <span>Ablage</span>
      </div>
      {sicht.wunsch && (
        <p className={stil.platz} role="status">
          Gewünscht: {SYMBOL[sicht.wunsch]} {FARBNAME[sicht.wunsch]}
        </p>
      )}
      {sicht.strafe > 0 && (
        <p className={stil.platz} role="status">
          Sieben liegt: {sicht.strafe} ziehen
        </p>
      )}
    </div>
  );
}
