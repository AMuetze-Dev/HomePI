import { Druckflaeche } from "../../../ui";
import type { PokerFeld, PokerSicht } from "../api";
import { FELDNAME, OBEN, UNTEN } from "./poker";
import stil from "./Poker.module.css";

interface Props {
  sicht: PokerSicht;
  namen: string[];
  /** Wer hier eintragen darf - nur dessen freie Felder werden Knöpfe. */
  sitz?: number | null;
  gesperrt?: boolean;
  onEintragen?: (feld: PokerFeld) => void;
}

/**
 * Der Block beider Spieler nebeneinander. Wer dran ist und gewürfelt hat,
 * sieht in seinen freien Feldern, was der Wurf dort brächte - ein Tipp
 * trägt ein.
 */
export function Block({
  sicht,
  namen,
  sitz = null,
  gesperrt = false,
  onEintragen,
}: Props) {
  const darf =
    onEintragen !== undefined && sitz !== null && sicht.dran === sitz && sicht.wurf > 0;
  const letzter = sicht.letzter;

  function zelle(feld: PokerFeld, platz: number) {
    const wert = sicht.bloecke[platz - 1]?.[feld] ?? null;
    const moeglich = sicht.moeglich[feld];
    const frisch = letzter !== null && letzter[0] === platz && letzter[1] === feld;
    if (darf && platz === sitz && wert === null && moeglich !== undefined) {
      return (
        <td key={platz}>
          <Druckflaeche
            className={stil.eintragen}
            data-null={moeglich === 0 || undefined}
            disabled={gesperrt}
            aria-label={`${FELDNAME[feld]}: ${moeglich} eintragen`}
            onClick={() => onEintragen(feld)}
          >
            {moeglich}
          </Druckflaeche>
        </td>
      );
    }
    return (
      <td key={platz} data-frisch={frisch || undefined}>
        {wert ?? ""}
      </td>
    );
  }

  function zeile(feld: PokerFeld) {
    return (
      <tr key={feld}>
        <th scope="row">{FELDNAME[feld]}</th>
        {[1, 2].map((p) => zelle(feld, p))}
      </tr>
    );
  }

  return (
    <table className={stil.block}>
      <caption className={stil.unsichtbar}>Spielblock</caption>
      <thead>
        <tr>
          <th scope="col">
            <span className={stil.unsichtbar}>Feld</span>
          </th>
          {[1, 2].map((p) => (
            <th key={p} scope="col" data-sitz={p}>
              {p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {OBEN.map(zeile)}
        <tr className={stil.zwischen}>
          <th scope="row">Bonus (ab 63)</th>
          {[0, 1].map((i) => (
            <td key={i}>
              {sicht.bonus[i] ? sicht.bonus[i] : `${sicht.oben[i] ?? 0} / 63`}
            </td>
          ))}
        </tr>
        {UNTEN.map(zeile)}
      </tbody>
      <tfoot>
        <tr>
          <th scope="row">Summe</th>
          {[0, 1].map((i) => (
            <td key={i}>{sicht.summen[i] ?? 0}</td>
          ))}
        </tr>
      </tfoot>
    </table>
  );
}
