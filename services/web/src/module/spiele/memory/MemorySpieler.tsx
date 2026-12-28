import type { MemorySicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import type { SpielerProps, TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import stil from "./Memory.module.css";
import { motiv } from "./motive";

function Karten({
  sicht,
  namen,
  frei,
  onTipp,
}: {
  sicht: MemorySicht;
  namen: string[];
  frei?: ReadonlySet<number>;
  onTipp?: (feld: number) => void;
}) {
  const offen = new Set(sicht.offen);
  const daneben = sicht.offen.length === 2;
  return (
    <Feldbrett
      name="Memory-Karten"
      breite={sicht.spalten}
      hoehe={sicht.karten.length / sicht.spalten}
      feldname={(x, y) => `Karte ${y * sicht.spalten + x + 1}`}
      brettKlasse={stil.brett}
      feldKlasse={stil.karte}
      frei={frei}
      onTipp={onTipp}
      feld={(i) => {
        const nummer = sicht.karten[i];
        const besitzer = sicht.besitzer[i] ?? 0;
        if (nummer === null || nummer === undefined) {
          return { zustand: "verdeckt", daten: { verdeckt: true } };
        }
        const bild = motiv(nummer);
        const von =
          besitzer && !sicht.allein
            ? `, gefunden von ${namen[besitzer - 1] ?? `Spieler ${besitzer}`}`
            : "";
        return {
          zustand: `${bild.name}${offen.has(i) ? ", aufgedeckt" : ""}${von}`,
          daten: {
            besitzer: besitzer || undefined,
            frisch: offen.has(i),
            daneben: daneben && offen.has(i),
          },
          inhalt: (
            <span className={stil.bild} aria-hidden="true">
              {bild.zeichen}
            </span>
          ),
        };
      }}
    />
  );
}

/** Je Spieler ein Häufchen gefundener Paare - zu zählen, ohne lesen zu können. */
function Stapel({ sicht, namen }: { sicht: MemorySicht; namen: string[] }) {
  if (sicht.allein) {
    return (
      <p className={stil.zahl} role="status">
        {sicht.zuege === 1 ? "1 Zug" : `${sicht.zuege} Züge`}
      </p>
    );
  }
  return (
    <div className={stil.stapel}>
      {[1, 2].map((platz) => {
        const gefunden = [
          ...new Set(
            sicht.karten.flatMap((k, i) =>
              k !== null && sicht.besitzer[i] === platz ? [k] : [],
            ),
          ),
        ];
        const paare = sicht.paare[platz - 1] ?? 0;
        const name = namen[platz - 1] ?? `Spieler ${platz}`;
        return (
          <div key={platz} className={stil.haeufchen} data-platz={platz}>
            <span className={stil.name} aria-hidden="true">
              {name}
            </span>
            <ul
              className={stil.gefunden}
              aria-label={`${name}: ${paare} ${paare === 1 ? "Paar" : "Paare"}`}
            >
              {gefunden.map((k) => (
                <li key={k}>{motiv(k).zeichen}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Memory: Karten antippen, zwei gleiche gehören dem Finder. Passen zwei nicht,
 * bleiben sie offen, bis der Nächste tippt - keine Uhr, die sie zu früh
 * umdreht. Bilder statt Text: Wer noch nicht lesen kann, spielt mit.
 */
export function MemorySpieler({ sicht, sitz, namen, ziehe }: SpielerProps<MemorySicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const dran = sicht.dran === sitz;
  const einzeln = sicht.offen.length === 1 ? sicht.offen[0] : undefined;
  const frei = new Set(
    dran && !arbeitet
      ? sicht.besitzer.flatMap((b, i) => (b === 0 && i !== einzeln ? [i] : []))
      : [],
  );
  const daneben = sicht.offen.length === 2;

  return (
    <div className={brett.spiel}>
      {!sicht.allein && <Dran dran={sicht.dran} sitz={sitz} namen={namen} />}
      <Stapel sicht={sicht} namen={namen} />
      {daneben && sicht.dran !== null && (
        <p className={brett.auftrag}>Passt nicht - merk sie dir.</p>
      )}
      <Karten
        sicht={sicht}
        namen={namen}
        frei={frei}
        onTipp={(feld) => void sende({ art: "aufdecken", feld })}
      />
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function MemoryTafel({ sicht, namen }: TafelProps<MemorySicht>) {
  return (
    <div className={brett.tafel}>
      {!sicht.allein && <Dran dran={sicht.dran} sitz={null} namen={namen} />}
      <Stapel sicht={sicht} namen={namen} />
      <Karten sicht={sicht} namen={namen} />
    </div>
  );
}
