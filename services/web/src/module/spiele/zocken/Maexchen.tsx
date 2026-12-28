import { Knopf, Knopfzeile } from "../../../ui";
import type { MaexSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { Stand, Wuerfel } from "./Teile";
import { wer, wurfname } from "./zocken";
import stil from "./Zocken.module.css";

function Leben({
  sicht,
  sitz,
  namen,
}: {
  sicht: MaexSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Leben"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.leben[p - 1]} Leben`}
      unter={(p) => "♥".repeat(sicht.leben[p - 1] ?? 0)}
    />
  );
}

function Aufgedeckt({
  sicht,
  sitz,
  namen,
}: {
  sicht: MaexSicht;
  sitz: number | null;
  namen: string[];
}) {
  const l = sicht.letzte;
  if (!l) return null;
  return (
    <section className={stil.bereich} aria-label="Letzte Runde">
      <p className={stil.titel}>Letzte Runde</p>
      <p>
        {wer(l.ansager, sitz, namen)} sagte {wurfname(l.ansage)}.{" "}
        {wer(l.verlierer, sitz, namen)} {l.grund} - {l.leben === 1 ? "ein" : "zwei"} Leben
        weg.
      </p>
      {l.wurf && (
        <div className={abend.paar}>
          {l.wurf.map((w, i) => (
            <span key={i} className={abend.klein}>
              <Wuerfel augen={w} name={`Unter dem Becher: ${w}`} />
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

/** Mäxchen am Handy: Unter den Becher schauen, ansagen - oder entscheiden. */
export function MaexSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<MaexSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const dran = sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  return (
    <div className={brett.spiel}>
      <Leben sicht={sicht} sitz={sitz} namen={namen} />
      {sicht.ansage !== null && sicht.ansager !== null && (
        <p className={stil.gross}>
          {wer(sicht.ansager, sitz, namen)} {sicht.ansager === sitz ? "hast" : "sagt"}{" "}
          {wurfname(sicht.ansage)}
          {sicht.ansager === sitz ? " angesagt" : ""}.
        </p>
      )}
      {dran && sicht.phase === "ansagen" && sicht.mein_wurf && (
        <>
          <section className={stil.bereich} aria-label="Unter deinem Becher">
            <p className={stil.titel}>Unter deinem Becher - nur du siehst es</p>
            <div className={abend.wuerfelreihe} data-anzahl="2">
              {sicht.mein_wurf.map((w, i) => (
                <Wuerfel key={i} augen={w} name={`Dein Würfel: ${w}`} />
              ))}
            </div>
            <p className={stil.gross}>{wurfname(wurfwert(sicht.mein_wurf))}</p>
          </section>
          <p className={brett.auftrag}>Was sagst du an?</p>
          <div className={abend.ansagen} role="group" aria-label="Ansagen">
            {sicht.moeglich.map((w) => (
              <Knopf
                key={w}
                groesse="sm"
                auspraegung={
                  w === wurfwert(sicht.mein_wurf ?? []) ? "primaer" : "sekundaer"
                }
                arbeitet={arbeitet}
                onClick={() => void sende({ art: "ansagen", wert: w })}
              >
                {wurfname(w)}
              </Knopf>
            ))}
          </div>
        </>
      )}
      {dran && sicht.phase === "entscheiden" && (
        <>
          <p className={brett.auftrag}>Glaubst du das?</p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "glauben" })}
            >
              {sicht.ansage === 21 ? "Glauben (kostet ein Leben)" : "Glauben und weiter"}
            </Knopf>
            <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "aufdecken" })}>
              Aufdecken
            </Knopf>
          </Knopfzeile>
        </>
      )}
      {!dran && sicht.dran !== null && (
        <p className={brett.auftrag} role="status">
          {wer(anderer, sitz, namen)}{" "}
          {sicht.phase === "ansagen"
            ? "schaut unter den Becher …"
            : "überlegt, ob das stimmt …"}
        </p>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Aufgedeckt sicht={sicht} sitz={sitz} namen={namen} />
    </div>
  );
}

/** Der Wert zweier Würfel: höherer als Zehner, 2-1 ist das Mäxchen. */
function wurfwert(wurf: number[]): number {
  const [a = 0, b = 0] = wurf;
  const hoch = Math.max(a, b);
  const tief = Math.min(a, b);
  return hoch === 2 && tief === 1 ? 21 : 10 * hoch + tief;
}

export function MaexTafel({ sicht, namen }: TafelProps<MaexSicht>) {
  return (
    <div className={karten.fernseher}>
      <Leben sicht={sicht} sitz={null} namen={namen} />
      <p className={stil.gross} role="status">
        {sicht.ansage !== null && sicht.ansager !== null
          ? `${wer(sicht.ansager, null, namen)} sagt ${wurfname(sicht.ansage)}.`
          : sicht.dran !== null
            ? `${wer(sicht.dran, null, namen)} würfelt.`
            : ""}
      </p>
      <Aufgedeckt sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
