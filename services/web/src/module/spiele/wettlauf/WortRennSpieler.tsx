import type { WortRennSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Wortraster } from "../wort/Raster";
import { Worteingabe } from "../wort/WortSpieler";
import { Gegnerstand } from "./Gegnerstand";

/**
 * Wortrennen und Tageswort am Handy: dasselbe Wort für beide, jeder rät
 * für sich. Vom anderen sieht man nur, wie viele Versuche er hat.
 */
export function WortRennSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  allein = false,
}: SpielerProps<WortRennSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const meine = sicht.versuche[sitz - 1] ?? [];
  const fertig = sicht.fertig[sitz - 1] ?? false;
  const erraten = sicht.erraten.includes(sitz);
  const vorbei = sicht.wort !== null;

  return (
    <div className={brett.spiel}>
      {(sicht.tageswort || allein) && (
        <p className={brett.auftrag}>
          {allein
            ? "Das Wort des Tages - morgen gibt es ein neues."
            : "Das Tageswort - heute für alle dasselbe."}
        </p>
      )}
      {!allein && <Gegnerstand sicht={sicht} namen={namen} sitz={sitz} />}
      <p className={brett.auftrag} aria-live="polite">
        {vorbei
          ? `Das Wort war ${sicht.wort}.`
          : erraten
            ? `Geschafft in ${meine.length} ${meine.length === 1 ? "Versuch" : "Versuchen"} - warte auf die anderen.`
            : fertig
              ? "Keine Versuche mehr - warte auf die anderen."
              : `Noch ${sicht.hoechstens - meine.length} von ${sicht.hoechstens} Versuchen.`}
      </p>
      <Wortraster
        versuche={meine}
        grenze={fertig ? meine.length : sicht.hoechstens}
        laenge={sicht.laenge}
        name="Deine Versuche"
      />
      {!fertig && !vorbei && (
        <Worteingabe
          laenge={sicht.laenge}
          beschriftung="Dein Versuch"
          knopf="Raten"
          arbeitet={arbeitet}
          onSende={(wort) => sende({ art: "raten", wort })}
        />
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
