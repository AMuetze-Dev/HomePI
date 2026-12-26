import type { SchiebeSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import stil from "./Raetsel.module.css";

function Brett({
  sicht,
  onTipp,
  frei,
}: {
  sicht: SchiebeSicht;
  onTipp?: (i: number) => void;
  frei?: ReadonlySet<number>;
}) {
  return (
    <Feldbrett
      name="Schiebepuzzle"
      breite={sicht.seite}
      hoehe={sicht.seite}
      feldname={(x, y) => `Zeile ${y + 1}, Spalte ${x + 1}`}
      brettKlasse={stil.schiebe}
      feldKlasse={stil.stein}
      onTipp={onTipp}
      frei={frei}
      feld={(i) => {
        const zahl = sicht.felder[i] ?? 0;
        return zahl === 0
          ? { zustand: "Lücke" }
          : {
              zustand: String(zahl),
              inhalt: zahl,
              daten: { stein: true, richtig: zahl === i + 1 },
            };
      }}
    />
  );
}

/** Schiebepuzzle: einen Stein in der Reihe oder Spalte der Lücke antippen. */
export function SchiebepuzzleSpieler({ sicht, ziehe }: SpielerProps<SchiebeSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const frei = new Set(arbeitet ? [] : sicht.schiebbar);
  return (
    <div className={brett.spiel}>
      <p className={stil.zahl} role="status">
        {sicht.richtig} von {sicht.felder.length - 1} am Platz · {sicht.zuege} Züge
      </p>
      <Brett
        sicht={sicht}
        frei={frei}
        onTipp={(feld) => void sende({ art: "schieben", feld })}
      />
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function SchiebepuzzleTafel({ sicht }: TafelProps<SchiebeSicht>) {
  return (
    <div className={brett.tafel}>
      <p className={stil.zahl}>{sicht.zuege} Züge</p>
      <Brett sicht={sicht} />
    </div>
  );
}
