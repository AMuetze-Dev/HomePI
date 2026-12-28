import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { ZankSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { Karte, KartenKnopf } from "../karten/Karte";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { Stand, Zuletzt } from "./Teile";
import { naechsteKarte, wer } from "./zocken";
import stil from "./Zocken.module.css";

type Quelle = { von: "hand" | "vorrat" | "ablage"; index: number };

function Vorrat({
  sicht,
  sitz,
  namen,
}: {
  sicht: ZankSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Vorrat"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.vorrat[p - 1]} im Vorrat`}
      unter={(p) => `${sicht.karten[p - 1]} auf der Hand`}
    />
  );
}

function Oben({ karte, leer }: { karte: string | null; leer: string }) {
  return karte === null ? (
    <span className={abend.platzhalter}>{leer}</span>
  ) : (
    <Karte karte={karte} groesse="sm" />
  );
}

/** Die vier Baustapel in der Mitte - antippbar, wenn etwas gewählt ist. */
function Baustapel({
  sicht,
  onLegen,
  gesperrt,
}: {
  sicht: ZankSicht;
  onLegen?: ((ziel: number) => void) | undefined;
  gesperrt?: boolean;
}) {
  return (
    <section className={stil.bereich} aria-label="Baustapel">
      <p className={stil.titel}>Baustapel - von Ass bis Dame, König passt immer</p>
      <div className={abend.stapelreihe}>
        {sicht.bau.map((b, i) => {
          const inhalt = (
            <>
              <Oben karte={b.oben} leer="Ass" />
              <span className={stil.leise}>
                {b.wert === 0 ? "leer" : `als Nächstes ${naechsteKarte(b.wert)}`}
              </span>
            </>
          );
          return onLegen ? (
            <Druckflaeche
              key={i}
              className={abend.stapel}
              disabled={gesperrt}
              aria-label={`An Baustapel ${i + 1} legen`}
              onClick={() => onLegen(i)}
            >
              {inhalt}
            </Druckflaeche>
          ) : (
            <div key={i} className={abend.stapel}>
              {inhalt}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function FremdeAblagen({
  sicht,
  platz,
  name,
}: {
  sicht: ZankSicht;
  platz: number;
  name: string;
}) {
  return (
    <section className={stil.bereich} aria-label={`${name}: Vorrat und Ablagen`}>
      <p className={stil.titel}>{name}: Vorrat oben und Ablagen</p>
      <div className={abend.stapelreihe}>
        <div className={abend.stapel}>
          <Oben karte={sicht.vorrat_oben[platz - 1] ?? null} leer="leer" />
          <span className={stil.leise}>Vorrat</span>
        </div>
        {(sicht.ablagen[platz - 1] ?? []).map((a, i) => (
          <div key={i} className={abend.stapel}>
            <Oben karte={a.oben} leer="–" />
            <span className={stil.leise}>{a.anzahl}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

/** Zankstapel am Handy: Karte wählen, dann Baustapel oder Ablage antippen. */
export function ZankSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<ZankSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [wahl, setWahl] = useState<Quelle | null>(null);
  const dran = sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  const hand = sicht.hand ?? [];
  const ablagen = sicht.ablagen[sitz - 1] ?? [];
  const vorratOben = sicht.vorrat_oben[sitz - 1] ?? null;

  function waehle(q: Quelle) {
    setWahl((w) => (w && w.von === q.von && w.index === q.index ? null : q));
  }
  async function legen(ziel: number) {
    if (!wahl) return;
    if (await sende({ art: "legen", von: wahl.von, index: wahl.index, ziel }))
      setWahl(null);
  }
  async function abwerfen(ablage: number) {
    if (wahl?.von !== "hand") return;
    if (await sende({ art: "abwerfen", index: wahl.index, ablage })) setWahl(null);
  }
  const ist = (von: Quelle["von"], index = 0) =>
    wahl?.von === von && wahl.index === index;

  return (
    <div className={brett.spiel}>
      <Vorrat sicht={sicht} sitz={sitz} namen={namen} />
      <p className={brett.auftrag} role="status">
        {!dran
          ? `${wer(anderer, sitz, namen)} ist dran.`
          : wahl === null
            ? "Wähl eine Karte: aus der Hand, vom Vorrat oder von einer Ablage."
            : wahl.von === "hand"
              ? "An einen Baustapel legen - oder auf eine Ablage, dann ist der Zug vorbei."
              : "Jetzt einen Baustapel antippen."}
      </p>
      <Baustapel
        sicht={sicht}
        onLegen={dran && wahl ? (z) => void legen(z) : undefined}
        gesperrt={arbeitet}
      />
      <section className={stil.bereich} aria-label="Dein Vorrat und deine Ablagen">
        <p className={stil.titel}>Dein Vorrat und deine Ablagen</p>
        <div className={abend.stapelreihe}>
          <div className={abend.stapel}>
            {vorratOben && dran ? (
              <KartenKnopf
                karte={vorratOben}
                groesse="sm"
                gewaehlt={ist("vorrat")}
                onClick={() => waehle({ von: "vorrat", index: 0 })}
              />
            ) : (
              <Oben karte={vorratOben} leer="leer" />
            )}
            <span className={stil.leise}>Vorrat</span>
          </div>
          {ablagen.map((a, i) => {
            if (dran && wahl?.von === "hand") {
              return (
                <Druckflaeche
                  key={i}
                  className={abend.stapel}
                  disabled={arbeitet}
                  aria-label={`Auf Ablage ${i + 1} legen und Zug beenden`}
                  onClick={() => void abwerfen(i)}
                >
                  <Oben karte={a.oben} leer="frei" />
                  <span className={stil.leise}>{a.anzahl}</span>
                </Druckflaeche>
              );
            }
            return (
              <div key={i} className={abend.stapel}>
                {a.oben && dran ? (
                  <KartenKnopf
                    karte={a.oben}
                    groesse="sm"
                    gewaehlt={ist("ablage", i)}
                    onClick={() => waehle({ von: "ablage", index: i })}
                  />
                ) : (
                  <Oben karte={a.oben} leer="–" />
                )}
                <span className={stil.leise}>{a.anzahl}</span>
              </div>
            );
          })}
        </div>
      </section>
      <section className={stil.bereich} aria-label="Deine Hand">
        <p className={stil.titel}>Deine Hand</p>
        <div className={abend.stapelreihe}>
          {hand.map((k, i) => (
            <KartenKnopf
              key={`${i}-${k}`}
              karte={k}
              frei={dran}
              gewaehlt={dran ? ist("hand", i) : undefined}
              onClick={() => waehle({ von: "hand", index: i })}
            />
          ))}
        </div>
      </section>
      {dran && hand.length === 0 && (
        <Knopfzeile>
          <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "passen" })}>
            Keine Karten mehr - weitergeben
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Zuletzt letztes={sicht.letztes} sitz={sitz} namen={namen} />
      <FremdeAblagen sicht={sicht} platz={anderer} name={wer(anderer, sitz, namen)} />
    </div>
  );
}

export function ZankTafel({ sicht, namen }: TafelProps<ZankSicht>) {
  return (
    <div className={karten.fernseher}>
      <Vorrat sicht={sicht} sitz={null} namen={namen} />
      <Baustapel sicht={sicht} />
      <FremdeAblagen sicht={sicht} platz={1} name={wer(1, null, namen)} />
      <FremdeAblagen sicht={sicht} platz={2} name={wer(2, null, namen)} />
      <Zuletzt letztes={sicht.letztes} sitz={null} namen={namen} />
    </div>
  );
}
