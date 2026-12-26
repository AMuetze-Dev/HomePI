import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { FluchtSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import type { SpielerProps, TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import stil from "./Zusammen.module.css";

const ART: Record<string, string> = {
  land: "Land",
  nass: "nass - wird als Nächstes überflutet",
  wasser: "Wasser",
  damm: "Sandsack",
  turm: "Turm",
};

function nachbarn(feld: number, breite: number): number[] {
  const x = feld % breite;
  const y = Math.floor(feld / breite);
  return [
    [x + 1, y],
    [x - 1, y],
    [x, y + 1],
    [x, y - 1],
  ]
    .filter(
      ([a, b]) =>
        a !== undefined &&
        b !== undefined &&
        a >= 0 &&
        b >= 0 &&
        a < breite &&
        b < breite,
    )
    .map(([a, b]) => (b ?? 0) * breite + (a ?? 0));
}

function Insel({
  sicht,
  namen,
  ziele,
  onTipp,
}: {
  sicht: FluchtSicht;
  namen: string[];
  ziele?: ReadonlySet<number>;
  onTipp?: (feld: number) => void;
}) {
  return (
    <Feldbrett
      name="Insel"
      breite={sicht.breite}
      hoehe={sicht.breite}
      feldname={(x, y) => `Zeile ${y + 1}, Spalte ${x + 1}`}
      brettKlasse={stil.insel}
      feldKlasse={stil.boden}
      onTipp={onTipp}
      frei={ziele}
      feld={(i) => {
        const wer = sicht.figuren
          .map((f, s) => (f === i ? s + 1 : 0))
          .filter((s) => s > 0 && !(sicht.gerettet[s - 1] && i !== sicht.turm));
        const art = sicht.felder[i] ?? "land";
        const zustand = [ART[art], ...wer.map((s) => namen[s - 1] ?? `Platz ${s}`)].join(
          ", ",
        );
        return {
          zustand,
          daten: { art, ziel: ziele?.has(i) },
          inhalt:
            wer.length > 0 ? (
              wer.map((s) => (
                <span key={s} className={stil.figur} data-sitz={s} aria-hidden="true">
                  {(namen[s - 1] ?? String(s)).slice(0, 1)}
                </span>
              ))
            ) : art === "turm" ? (
              <span aria-hidden="true">🗼</span>
            ) : art === "damm" ? (
              <span aria-hidden="true">▦</span>
            ) : null,
        };
      }}
    />
  );
}

/**
 * Flucht: Wer dran ist, tippt ein Nachbarfeld an, um dorthin zu gehen - oder
 * schaltet auf Sandsack und tippt das Feld an, das trocken bleiben soll.
 */
export function FluchtSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<FluchtSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [sack, setSack] = useState(false);
  const dran = sicht.dran === sitz && !arbeitet;
  const hier = sicht.figuren[sitz - 1] ?? 0;
  const um = nachbarn(hier, sicht.breite);
  const ziele = new Set(
    !dran
      ? []
      : sack
        ? [hier, ...um].filter((f) => ["land", "nass"].includes(sicht.felder[f] ?? ""))
        : um.filter((f) => sicht.felder[f] !== "wasser"),
  );
  const uebrig = sicht.aktionen_max - sicht.aktionen;
  const saecke = sicht.saecke[sitz - 1] ?? 0;

  async function tippe(feld: number) {
    await sende({ art: sack ? "damm" : "gehen", feld });
    setSack(false);
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <p className={stil.zahl} role="status">
        {sicht.gerettet[sitz - 1]
          ? "Du bist am Turm - jetzt muss der andere es schaffen."
          : `${uebrig} von ${sicht.aktionen_max} Aktionen · ${saecke} Sandsäcke`}
      </p>
      <Insel sicht={sicht} namen={namen} ziele={ziele} onTipp={(f) => void tippe(f)} />
      {sicht.dran === sitz && (
        <Knopfzeile>
          <Knopf
            groesse="sm"
            auspraegung={sack ? "primaer" : "leise"}
            aria-pressed={sack}
            disabled={saecke === 0 || arbeitet}
            onClick={() => setSack(!sack)}
          >
            ▦ Sandsack legen
          </Knopf>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            disabled={arbeitet}
            onClick={() => void sende({ art: "fertig" })}
          >
            Zug beenden
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function FluchtTafel({ sicht, namen }: TafelProps<FluchtSicht>) {
  return (
    <div className={brett.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Insel sicht={sicht} namen={namen} />
    </div>
  );
}
