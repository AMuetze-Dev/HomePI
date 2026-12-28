import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { BasarSicht, Ware } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { Stand, Zuletzt } from "./Teile";
import { erloes, WAREN, WARENBILD, WARENNAME, wer } from "./zocken";
import stil from "./Zocken.module.css";

function Muenzen({
  sicht,
  sitz,
  namen,
}: {
  sicht: BasarSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Münzen"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.muenzen[p - 1]} Münzen`}
      unter={(p) => `${sicht.karten[p - 1]} Karten auf der Hand`}
    />
  );
}

function Kachel({
  ware,
  gewaehlt,
  onClick,
  gesperrt,
}: {
  ware: Ware;
  gewaehlt?: boolean;
  onClick?: (() => void) | undefined;
  gesperrt?: boolean;
}) {
  const inhalt = (
    <>
      <span aria-hidden="true">{WARENBILD[ware]}</span>
      <span>{WARENNAME[ware]}</span>
    </>
  );
  if (!onClick) {
    return <span className={abend.ware}>{inhalt}</span>;
  }
  return (
    <Druckflaeche
      className={abend.ware}
      data-gewaehlt={gewaehlt || undefined}
      aria-pressed={gewaehlt}
      disabled={gesperrt}
      onClick={onClick}
    >
      {inhalt}
    </Druckflaeche>
  );
}

function Preise({ sicht }: { sicht: BasarSicht }) {
  return (
    <section className={stil.bereich} aria-label="Preise">
      <p className={stil.titel}>Preise - der nächste Verkauf bekommt die vorderen</p>
      <ul className={abend.preise}>
        {WAREN.map((w) => (
          <li key={w}>
            <span>
              {WARENBILD[w]} {WARENNAME[w]}
            </span>
            <span>
              {sicht.preise[w].length ? sicht.preise[w].join(" · ") : "ausverkauft"}
            </span>
          </li>
        ))}
      </ul>
      <p className={stil.leise}>Noch {sicht.stapel} Karten im Stapel.</p>
    </section>
  );
}

/** Basar am Handy: Markt und Hand antippen, dann nehmen, tauschen oder verkaufen. */
export function BasarSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<BasarSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [markt, setMarkt] = useState<number[]>([]);
  const [hand, setHand] = useState<number[]>([]);
  const dran = sicht.dran === sitz;
  const meine = sicht.hand ?? [];
  const anderer = sitz === 1 ? 2 : 1;

  function umschalten(liste: number[], i: number): number[] {
    return liste.includes(i) ? liste.filter((j) => j !== i) : [...liste, i];
  }
  async function los(zug: Parameters<typeof sende>[0]) {
    if (await sende(zug)) {
      setMarkt([]);
      setHand([]);
    }
  }

  const verkaeuflich = WAREN.filter((w) => {
    const n = meine.filter((k) => k === w).length;
    return n >= (w === "safran" || w === "seide" ? 2 : 1) && sicht.preise[w].length > 0;
  });

  return (
    <div className={brett.spiel}>
      <Muenzen sicht={sicht} sitz={sitz} namen={namen} />
      <p className={brett.auftrag} role="status">
        {dran
          ? "Nimm eine Ware vom Markt, tausch mehrere - oder verkauf."
          : `${wer(anderer, sitz, namen)} ist dran.`}
      </p>
      <section className={stil.bereich} aria-label="Markt">
        <p className={stil.titel}>Markt</p>
        <div className={abend.stapelreihe}>
          {sicht.markt.map((w, i) => (
            <Kachel
              key={i}
              ware={w}
              gewaehlt={markt.includes(i)}
              gesperrt={!dran || arbeitet}
              onClick={() => setMarkt((m) => umschalten(m, i))}
            />
          ))}
        </div>
      </section>
      <section className={stil.bereich} aria-label="Deine Hand">
        <p className={stil.titel}>Deine Hand ({meine.length} von 7)</p>
        <div className={abend.stapelreihe}>
          {meine.map((w, i) => (
            <Kachel
              key={`${i}-${w}`}
              ware={w}
              gewaehlt={hand.includes(i)}
              gesperrt={!dran || arbeitet}
              onClick={() => setHand((h) => umschalten(h, i))}
            />
          ))}
        </div>
      </section>
      {dran && (
        <Knopfzeile>
          {markt.length === 1 && hand.length === 0 && (
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              disabled={meine.length >= 7}
              onClick={() => void los({ art: "nehmen", index: markt[0] })}
            >
              {WARENNAME[sicht.markt[markt[0] ?? 0] ?? "tee"]} nehmen
            </Knopf>
          )}
          {markt.length >= 2 && hand.length === markt.length && (
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void los({ art: "tauschen", hand, markt })}
            >
              {hand.length} tauschen
            </Knopf>
          )}
          {verkaeuflich.map((w) => {
            const n = meine.filter((k) => k === w).length;
            return (
              <Knopf
                key={w}
                arbeitet={arbeitet}
                onClick={() => void los({ art: "verkaufen", ware: w, anzahl: n })}
              >
                {n} {WARENNAME[w]} verkaufen (+{erloes(sicht.preise[w], n)})
              </Knopf>
            );
          })}
        </Knopfzeile>
      )}
      {dran && markt.length >= 2 && hand.length !== markt.length && (
        <p className={stil.leise}>
          Zum Tauschen gleich viele Karten aus deiner Hand antippen ({hand.length} von{" "}
          {markt.length}).
        </p>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Zuletzt letztes={sicht.letztes} sitz={sitz} namen={namen} />
      <Preise sicht={sicht} />
    </div>
  );
}

export function BasarTafel({ sicht, namen }: TafelProps<BasarSicht>) {
  return (
    <div className={karten.fernseher}>
      <Muenzen sicht={sicht} sitz={null} namen={namen} />
      <section className={stil.bereich} aria-label="Markt">
        <p className={stil.titel}>Markt</p>
        <div className={abend.stapelreihe}>
          {sicht.markt.map((w, i) => (
            <Kachel key={i} ware={w} />
          ))}
        </div>
      </section>
      <Zuletzt letztes={sicht.letztes} sitz={null} namen={namen} />
      <Preise sicht={sicht} />
    </div>
  );
}
