import { useState, type CSSProperties } from "react";

import { meldung } from "../../../api/client";
import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { NonoSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import stil from "./Raetsel.module.css";

const NAME = ["leer", "gefüllt", "bleibt leer"];
const WERT = ["leer", "voll", "kreuz"] as const;

type Werkzeug = "voll" | "kreuz";

function Raster({
  sicht,
  felder,
  onTipp,
  onZweitTipp,
}: {
  sicht: NonoSicht;
  felder: number[];
  onTipp?: ((i: number) => void) | undefined;
  onZweitTipp?: ((i: number) => void) | undefined;
}) {
  const { breite, hoehe } = sicht;
  const zellen = [];
  zellen.push(<span key="ecke" />);
  for (let x = 0; x < breite; x++) {
    zellen.push(
      <span
        key={`s${x}`}
        className={stil.oben}
        data-fertig={sicht.spalten_fertig[x] || undefined}
        aria-label={`Spalte ${x + 1}: ${sicht.spalten[x]?.join(", ") || "leer"}`}
      >
        {(sicht.spalten[x]?.length ? sicht.spalten[x] : [0])?.map((n, i) => (
          <span key={i}>{n}</span>
        ))}
      </span>,
    );
  }
  for (let y = 0; y < hoehe; y++) {
    zellen.push(
      <span
        key={`z${y}`}
        className={stil.links}
        data-fertig={sicht.zeilen_fertig[y] || undefined}
        aria-label={`Zeile ${y + 1}: ${sicht.zeilen[y]?.join(", ") || "leer"}`}
      >
        {(sicht.zeilen[y]?.length ? sicht.zeilen[y] : [0])?.map((n, i) => (
          <span key={i}>{n}</span>
        ))}
      </span>,
    );
    for (let x = 0; x < breite; x++) {
      const i = y * breite + x;
      const wert = felder[i] ?? 0;
      const daten = {
        "data-wert": wert,
        "data-loesung": (sicht.aufgeloest?.[i] === 1 && wert !== 1) || undefined,
        "data-erste-spalte": x === 0 || undefined,
        "data-erste-zeile": y === 0 || undefined,
        "data-fuenfte-spalte": (x % 5 === 4 && x < breite - 1) || undefined,
        "data-fuenfte-zeile": (y % 5 === 4 && y < hoehe - 1) || undefined,
      };
      const name = `Zeile ${y + 1}, Spalte ${x + 1}: ${NAME[wert] ?? ""}`;
      zellen.push(
        onTipp ? (
          <Druckflaeche
            key={i}
            className={stil.zelle}
            {...daten}
            aria-label={name}
            onClick={() => onTipp(i)}
            onContextMenu={(e) => {
              e.preventDefault();
              onZweitTipp?.(i);
            }}
          >
            {wert === 2 ? "×" : ""}
          </Druckflaeche>
        ) : (
          <span key={i} role="img" className={stil.zelle} {...daten} aria-label={name}>
            {wert === 2 ? "×" : ""}
          </span>
        ),
      );
    }
  }
  return (
    <div
      className={stil.nono}
      style={{ "--spalten": breite } as CSSProperties}
      role="group"
      aria-label="Nonogramm"
    >
      {zellen}
    </div>
  );
}

/**
 * Nonogramm: Feld antippen füllt es (oder macht es wieder leer). Mit dem
 * Kreuz markiert man, was sicher leer bleibt - lange drücken geht auch.
 * Jeder Tipp zählt sofort, ohne auf den Server zu warten.
 */
export function NonogrammSpieler({ sicht, sitz, ziehe }: SpielerProps<NonoSicht>) {
  const [werkzeug, setWerkzeug] = useState<Werkzeug>("voll");
  const [entwurf, setEntwurf] = useState<Record<number, number>>({});
  const [fehler, setFehler] = useState("");
  const darf =
    sicht.aufgeloest === null && (sicht.spieler === null || sicht.spieler === sitz);
  const felder = sicht.felder.map((w, i) => entwurf[i] ?? w);

  function setze(i: number, wert: number) {
    setEntwurf((e) => ({ ...e, [i]: wert }));
    setFehler("");
    ziehe({ art: "setzen", feld: i, wert: WERT[wert] ?? "leer" })
      .catch((f: unknown) => setFehler(meldung(f)))
      .finally(() =>
        setEntwurf((e) => {
          const rest = { ...e };
          delete rest[i];
          return rest;
        }),
      );
  }

  function tippe(i: number, mit: Werkzeug = werkzeug) {
    const ziel = mit === "voll" ? 1 : 2;
    setze(i, felder[i] === ziel ? 0 : ziel);
  }

  return (
    <div className={brett.spiel}>
      {darf && (
        <Knopfzeile>
          <Knopf
            groesse="sm"
            auspraegung={werkzeug === "voll" ? "primaer" : "leise"}
            aria-pressed={werkzeug === "voll"}
            onClick={() => setWerkzeug("voll")}
          >
            ■ Füllen
          </Knopf>
          <Knopf
            groesse="sm"
            auspraegung={werkzeug === "kreuz" ? "primaer" : "leise"}
            aria-pressed={werkzeug === "kreuz"}
            onClick={() => setWerkzeug("kreuz")}
          >
            × Bleibt leer
          </Knopf>
        </Knopfzeile>
      )}
      <Raster
        sicht={sicht}
        felder={felder}
        onTipp={darf ? (i) => tippe(i) : undefined}
        onZweitTipp={darf ? (i) => tippe(i, "kreuz") : undefined}
      />
      {sicht.aufgeloest && <p className={stil.zahl}>So hätte das Bild ausgesehen.</p>}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function NonogrammTafel({ sicht }: TafelProps<NonoSicht>) {
  return (
    <div className={brett.tafel}>
      <Raster sicht={sicht} felder={sicht.felder} />
    </div>
  );
}
