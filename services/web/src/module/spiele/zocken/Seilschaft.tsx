import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { SeilAufgabe, SeilSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { Wuerfel, Zuletzt } from "./Teile";
import { wer } from "./zocken";
import stil from "./Zocken.module.css";

function Lage({ sicht }: { sicht: SeilSicht }) {
  const anteil = Math.min(100, Math.round((100 * sicht.hoehe) / sicht.ziel));
  return (
    <section className={stil.bereich} aria-label="Lage der Seilschaft">
      <p className={brett.auftrag}>
        Etappe {sicht.etappe} von {sicht.etappen} · {sicht.abschnitt}
      </p>
      <div
        className={abend.fortschritt}
        role="meter"
        aria-label="Seillängen"
        aria-valuemin={0}
        aria-valuemax={sicht.ziel}
        aria-valuenow={sicht.hoehe}
      >
        <span style={{ inlineSize: `${anteil}%` }} />
      </div>
      <div className={abend.leiste}>
        <span>
          <strong>{sicht.hoehe}</strong> von {sicht.ziel} Seillängen
        </span>
        <span>
          Seile: <strong>{sicht.seile}</strong>
        </span>
        <span>
          Haken: <strong>{sicht.haken}</strong>
        </span>
      </div>
    </section>
  );
}

function Platz({ augen, name }: { augen: number | null; name: string }) {
  if (augen === null) {
    return (
      <span className={abend.leer} role="img" aria-label={`${name}: noch nichts`}>
        ?
      </span>
    );
  }
  return (
    <span className={abend.klein}>
      <Wuerfel augen={augen} name={`${name}: ${augen}`} />
    </span>
  );
}

function Inhalt({
  aufgabe,
  sitz,
  namen,
}: {
  aufgabe: SeilAufgabe;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <>
      <span className={abend.aufgabentext}>{aufgabe.text}</span>
      {aufgabe.sicherung && <span className={abend.marke}>Sicherung</span>}
      <span className={abend.paar}>
        <Platz augen={aufgabe.wuerfel[0] ?? null} name={wer(1, sitz, namen)} />
        <Platz augen={aufgabe.wuerfel[1] ?? null} name={wer(2, sitz, namen)} />
        {aufgabe.erfuellt !== null && (
          <strong>{aufgabe.erfuellt ? "✓ geschafft" : "✗ daneben"}</strong>
        )}
      </span>
    </>
  );
}

function erfuellt(a: SeilAufgabe): "ja" | "nein" | undefined {
  if (a.erfuellt === null) return undefined;
  return a.erfuellt ? "ja" : "nein";
}

/** Seilschaft am Handy: eigene Würfel antippen, dann an eine Aufgabe legen. */
export function SeilSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<SeilSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const dran = sicht.phase === "legen" && sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  const meine = sicht.meine ?? [];
  const wahl = gewaehlt !== null && meine[gewaehlt] != null ? gewaehlt : null;
  const augen = wahl === null ? null : (meine[wahl] ?? null);

  async function legen(aufgabe: number) {
    if (wahl === null) return;
    if (await sende({ art: "legen", wuerfel: wahl, aufgabe })) setGewaehlt(null);
  }

  return (
    <div className={brett.spiel}>
      <Lage sicht={sicht} />
      {sicht.phase === "legen" ? (
        <p className={brett.auftrag} role="status">
          {dran
            ? wahl === null
              ? "Du bist dran: Tipp einen deiner Würfel an."
              : "Jetzt eine Aufgabe antippen, an die er soll."
            : `${wer(anderer, sitz, namen)} legt - kein Wort!`}
        </p>
      ) : (
        <p className={brett.auftrag} role="status">
          {sicht.letztes?.satz}. Jetzt dürft ihr reden.
        </p>
      )}
      <ul className={abend.aufgaben} aria-label="Aufgaben">
        {sicht.aufgaben.map((a, i) => {
          const frei = dran && wahl !== null && a.wuerfel[sitz - 1] === null;
          return (
            <li key={i}>
              {frei ? (
                <Druckflaeche
                  className={abend.aufgabe}
                  data-sicherung={a.sicherung || undefined}
                  disabled={arbeitet}
                  aria-label={`${augen} an ${a.text} legen`}
                  onClick={() => void legen(i)}
                >
                  <Inhalt aufgabe={a} sitz={sitz} namen={namen} />
                </Druckflaeche>
              ) : (
                <div
                  className={abend.aufgabe}
                  data-sicherung={a.sicherung || undefined}
                  data-erfuellt={erfuellt(a)}
                >
                  <Inhalt aufgabe={a} sitz={sitz} namen={namen} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {sicht.phase === "legen" && (
        <section className={stil.bereich} aria-label="Deine Würfel">
          <p className={stil.titel}>
            Deine Würfel · {wer(anderer, sitz, namen)} hat noch {sicht.offen[anderer - 1]}
          </p>
          <div className={abend.wuerfelreihe}>
            {meine.map((w, i) =>
              w === null ? null : (
                <Wuerfel
                  key={i}
                  augen={w}
                  name={`Dein Würfel: ${w}`}
                  gehalten={dran ? wahl === i : undefined}
                  gesperrt={!dran || arbeitet}
                  onClick={() => setGewaehlt(wahl === i ? null : i)}
                />
              ),
            )}
          </div>
          {dran && wahl !== null && sicht.haken > 0 && (
            <Knopfzeile>
              <Knopf
                arbeitet={arbeitet}
                disabled={(augen ?? 1) <= 1}
                onClick={() => void sende({ art: "haken", wuerfel: wahl, um: -1 })}
              >
                Haken: eins weniger
              </Knopf>
              <Knopf
                arbeitet={arbeitet}
                disabled={(augen ?? 6) >= 6}
                onClick={() => void sende({ art: "haken", wuerfel: wahl, um: 1 })}
              >
                Haken: eins mehr
              </Knopf>
            </Knopfzeile>
          )}
        </section>
      )}
      {sicht.phase === "auswertung" && sicht.am_zug.includes(sitz) && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "weiter", etappe: sicht.etappe })}
          >
            Nächste Etappe
          </Knopf>
        </Knopfzeile>
      )}
      {sicht.phase === "legen" && (
        <Zuletzt letztes={sicht.letztes} sitz={sitz} namen={namen} />
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function SeilTafel({ sicht, namen }: TafelProps<SeilSicht>) {
  return (
    <div className={karten.fernseher}>
      <Lage sicht={sicht} />
      <ul className={abend.aufgaben} aria-label="Aufgaben">
        {sicht.aufgaben.map((a, i) => (
          <li
            key={i}
            className={abend.aufgabe}
            data-sicherung={a.sicherung || undefined}
            data-erfuellt={erfuellt(a)}
          >
            <Inhalt aufgabe={a} sitz={null} namen={namen} />
          </li>
        ))}
      </ul>
      <p className={brett.auftrag} role="status">
        {sicht.phase === "legen" && sicht.dran !== null
          ? `${wer(sicht.dran, null, namen)} legt. Noch in der Hand: ${sicht.offen.join(" und ")}.`
          : sicht.letztes?.satz}
      </p>
    </div>
  );
}
