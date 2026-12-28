import type { CSSProperties } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { LudoSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Wuerfel, Zuletzt } from "../zocken/Teile";
import { wer } from "../zocken/zocken";
import { FARBNAME, HAUS, RING, ZIEL, type Zelle, ortsname, zelle } from "./brett";
import stil from "./Ludo.module.css";

function lage([spalte, zeile]: Zelle): CSSProperties {
  return { gridColumn: spalte + 1, gridRow: zeile + 1 };
}

/** Das Brett mit allen Figuren; die ziehbaren hüpfen und sind Knöpfe. */
function Brett({
  sicht,
  onZiehen,
  gesperrt,
}: {
  sicht: LudoSicht;
  onZiehen?: ((figur: number) => void) | undefined;
  gesperrt?: boolean;
}) {
  const benutzt = new Set(sicht.farben);
  const starts = new Map([0, 1, 2, 3].map((f) => [10 * f, f]));
  return (
    <div className={stil.brett} role="group" aria-label="Ludo-Brett">
      {RING.map((z, i) => (
        <span
          key={`r${i}`}
          className={stil.feld}
          style={lage(z)}
          data-farbe={starts.get(i)}
        />
      ))}
      {ZIEL.flatMap((felder, f) =>
        felder.map((z, i) => (
          <span
            key={`z${f}-${i}`}
            className={stil.feld}
            style={lage(z)}
            data-farbe={f}
            data-leer={!benutzt.has(f) || undefined}
          />
        )),
      )}
      {HAUS.flatMap((felder, f) =>
        felder.map((z, i) => (
          <span
            key={`h${f}-${i}`}
            className={stil.feld}
            style={lage(z)}
            data-farbe={f}
            data-leer={!benutzt.has(f) || undefined}
          />
        )),
      )}
      {sicht.figuren.flatMap((figuren, f) =>
        (figuren ?? []).map((stand, i) => {
          const name = `${FARBNAME[f]} ${i + 1}, ${ortsname(stand)}`;
          const ziehbar = onZiehen && f === sicht.farbe && String(i) in sicht.ziele;
          return ziehbar ? (
            <Druckflaeche
              key={`f${f}-${i}`}
              className={stil.figur}
              style={lage(zelle(f, i, stand))}
              data-farbe={f}
              disabled={gesperrt}
              aria-label={`${name} ziehen`}
              onClick={() => onZiehen(i)}
            />
          ) : (
            <span
              key={`f${f}-${i}`}
              className={stil.figur}
              style={lage(zelle(f, i, stand))}
              data-farbe={f}
              role="img"
              aria-label={name}
            />
          );
        }),
      )}
    </div>
  );
}

function Farbe({ farbe }: { farbe: number }) {
  return (
    <>
      <span className={stil.marke} data-farbe={farbe} aria-hidden="true" />{" "}
      {FARBNAME[farbe]}
    </>
  );
}

function Wurf({ sicht }: { sicht: LudoSicht }) {
  if (sicht.wurf === null) return null;
  return (
    <span className={stil.wurf}>
      <Wuerfel augen={sicht.wurf} name={`Gewürfelt: ${sicht.wurf}`} />
    </span>
  );
}

/** Ludo am Handy: würfeln, dann eine der hüpfenden Figuren antippen. */
export function LudoSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<LudoSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const dran = sicht.dran === sitz;
  const eigene = sicht.farben[sitz - 1] ?? 0;
  return (
    <div className={brett.spiel}>
      <p className={brett.auftrag}>
        Du spielst <Farbe farbe={eigene} />
        {sicht.farbe !== null && dran && sicht.farbe !== eigene && (
          <>
            {" "}
            - und ziehst jetzt <Farbe farbe={sicht.farbe} /> für deinen Partner
          </>
        )}
      </p>
      <p className={brett.auftrag} role="status">
        {dran
          ? sicht.phase === "wuerfeln"
            ? sicht.versuche > 0
              ? `Noch einmal würfeln (Versuch ${sicht.versuche + 1} von 3).`
              : "Du bist dran - würfle."
            : "Tipp die Figur an, die ziehen soll."
          : sicht.dran !== null
            ? `${wer(sicht.dran, sitz, namen)} ist dran.`
            : ""}
      </p>
      <Brett
        sicht={sicht}
        onZiehen={dran ? (figur) => void sende({ art: "ziehen", figur }) : undefined}
        gesperrt={arbeitet}
      />
      <div className={brett.auftrag}>
        <Wurf sicht={sicht} />
      </div>
      {dran && sicht.phase === "wuerfeln" && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "wuerfeln" })}
          >
            Würfeln
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Zuletzt letztes={sicht.letztes} sitz={sitz} namen={namen} />
    </div>
  );
}

export function LudoTafel({ sicht, namen }: TafelProps<LudoSicht>) {
  return (
    <div className={karten.fernseher}>
      <ul className={brett.auftrag} aria-label="Farben">
        {sicht.farben.map((f, i) => (
          <li key={f}>
            <Farbe farbe={f} />: {namen[i] ?? `Spieler ${i + 1}`}
            {sicht.dran === i + 1 ? " - ist dran" : ""}
          </li>
        ))}
      </ul>
      <Brett sicht={sicht} />
      <Wurf sicht={sicht} />
      <Zuletzt letztes={sicht.letztes} sitz={null} namen={namen} />
    </div>
  );
}
