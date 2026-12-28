import { useId, useState, type ReactNode } from "react";

import { Druckflaeche, Knopf, Segmentwahl, Zeichen, type ZeichenName } from "../../ui";
import { Anleitung } from "./Anleitung";
import type { Familie, Modus, SpielInfo } from "./api";
import stil from "./Spielesammlung.module.css";

const MODI: readonly { wert: Modus; wort: string; satz: string }[] = [
  { wert: "einzel", wort: "Allein", satz: "Ein Handy, kein Gegner." },
  { wert: "duell", wort: "Duell", satz: "Einer gegen einen - jeder am eigenen Handy." },
  { wert: "gemeinsam", wort: "Teamwork", satz: "Zusammen gegen das Spiel." },
  { wert: "teams", wort: "2 gegen 2", satz: "Zwei Teams, vier Handys." },
];

const FAMILIEN: readonly { wert: Familie; wort: string; zeichen: ZeichenName }[] = [
  { wert: "brett", wort: "Brettspiele", zeichen: "figur" },
  { wert: "karten", wort: "Karten & Würfel", zeichen: "karten" },
  { wert: "raten", wort: "Rätsel & Worte", zeichen: "gluehbirne" },
];

const ZEICHEN = Object.fromEntries(FAMILIEN.map((f) => [f.wert, f.zeichen])) as Record<
  Familie,
  ZeichenName
>;

/** Die zuletzt gewählte Spielart - für den Abend, nicht für immer. */
const MERKER = "spiele.modus";

/** Was an diesem Abend schon gewählt wurde - `null`, solange nichts. */
function gemerkt(): Modus | null {
  try {
    return sessionStorage.getItem(MERKER) as Modus | null;
  } catch {
    return null;
  }
}

/** Warum ein Spiel gerade nicht geht - `null`, wenn es geht. */
type Grund = (spiel: SpielInfo) => string | null;

function Kachel({
  spiel,
  onWahl,
  gesperrt,
  grund,
}: {
  spiel: SpielInfo;
  onWahl: ((kennung: string) => void) | undefined;
  gesperrt: boolean;
  grund: string | null;
}) {
  const inhalt: ReactNode = (
    <>
      <span className={stil.zeichen} data-familie={spiel.familie}>
        <Zeichen name={ZEICHEN[spiel.familie]} />
      </span>
      <span className={stil.text}>
        <span className={stil.titel}>{spiel.titel}</span>
        <span className={stil.beschreibung}>{spiel.beschreibung}</span>
        {grund && onWahl && <span className={stil.grund}>{grund}</span>}
      </span>
    </>
  );
  return (
    <li className={stil.eintrag}>
      {onWahl ? (
        <Druckflaeche
          className={stil.kachel}
          disabled={gesperrt || grund !== null}
          onClick={() => onWahl(spiel.kennung)}
        >
          {inhalt}
        </Druckflaeche>
      ) : (
        <div className={stil.kachel}>{inhalt}</div>
      )}
      {/* Daneben, nicht darin: ein Knopf in einem Knopf ginge nicht. */}
      <span className={stil.info}>
        <Anleitung spiel={spiel} />
      </span>
    </li>
  );
}

function Familiengruppe({
  familie,
  spiele,
  onWahl,
  gesperrt,
  grund,
}: {
  familie: { wort: string };
  spiele: SpielInfo[];
  onWahl: ((kennung: string) => void) | undefined;
  gesperrt: boolean;
  grund: Grund;
}) {
  const id = useId();
  return (
    <section className={stil.familie} aria-labelledby={id}>
      <h3 id={id} className={stil.familienkopf}>
        {familie.wort}
        <span className={stil.anzahl}>{spiele.length}</span>
      </h3>
      <ul className={stil.kacheln}>
        {spiele.map((s) => (
          <Kachel
            key={s.kennung}
            spiel={s}
            onWahl={onWahl}
            gesperrt={gesperrt}
            grund={grund(s)}
          />
        ))}
      </ul>
    </section>
  );
}

/**
 * Alle Spiele, erst nach Spielart (Duell, Teamwork, später allein oder
 * 2 gegen 2), darin nach Familie. Eine Spielart ohne Spiel erscheint nicht -
 * kommt das erste dazu, ist sie von selbst da.
 *
 * Mit `onWahl` ist jede Kachel ein Knopf (am Tisch), ohne ist die Sammlung
 * nur zum Ansehen (auf der Startseite). Das i geht in beiden Fällen. Was
 * am Tisch gerade nicht geht, sagt `grund` - die Kachel bleibt sichtbar und
 * erklärt sich, statt zu verschwinden.
 */
export function Spielesammlung({
  spiele,
  onWahl,
  onZufall,
  gesperrt = false,
  grund = () => null,
  vorschlag = "duell",
}: {
  spiele: SpielInfo[];
  onWahl?: (kennung: string) => void;
  /** Ein Spiel per Los aus der gewählten Spielart. */
  onZufall?: (modus: Modus) => void;
  gesperrt?: boolean;
  grund?: Grund;
  /** Die Spielart, die ohne gemerkte Wahl zuerst offen ist. */
  vorschlag?: Modus;
}) {
  // Ohne eigene Wahl folgt die Sammlung dem Vorschlag: Wer allein am Tisch
  // sitzt, sieht die Einzelspiele - kommt jemand dazu, die Duelle.
  const [gewaehlt, setGewaehlt] = useState<Modus | null>(gemerkt);
  const vorhanden = MODI.filter((m) => spiele.some((s) => s.modus === m.wert));
  const modus = vorhanden.find((m) => m.wert === (gewaehlt ?? vorschlag)) ?? vorhanden[0];
  if (!modus) return null;
  const imModus = spiele.filter((s) => s.modus === modus.wert);
  const losbar = imModus.some((s) => grund(s) === null);
  // Spiele des Tages zuerst: dasselbe Rätsel für beide, gespielt, wann jeder
  // will - deshalb auch unter „Allein", wer sie mittags für sich spielt.
  const heute = (
    modus.wert === "einzel"
      ? spiele.filter(
          (s) => s.tagesgebunden && (s.modus === "einzel" || s.modus === "duell"),
        )
      : imModus.filter((s) => s.tagesgebunden)
  ).sort((a, b) => Number(a.modus === "einzel") - Number(b.modus === "einzel"));
  const sonst = imModus.filter((s) => !s.tagesgebunden);

  function waehle(wert: Modus) {
    setGewaehlt(wert);
    try {
      sessionStorage.setItem(MERKER, wert);
    } catch {
      // Ohne Speicher gilt die Wahl eben nur bis zum Neuladen.
    }
  }

  return (
    <div className={stil.sammlung}>
      <div className={stil.kopf}>
        {vorhanden.length > 1 && (
          <Segmentwahl
            beschriftung="Spielart"
            optionen={vorhanden.map(({ wert, wort }) => ({ wert, wort }))}
            wert={modus.wert}
            beiWahl={waehle}
          />
        )}
        <p className={stil.satz}>{modus.satz}</p>
        {onZufall && onWahl && (
          <Knopf
            groesse="sm"
            disabled={gesperrt || !losbar}
            onClick={() => onZufall(modus.wert)}
          >
            Zufallsspiel
          </Knopf>
        )}
      </div>
      {heute.length > 0 && (
        <Familiengruppe
          familie={{ wort: "Spiele des Tages" }}
          spiele={heute}
          onWahl={onWahl}
          gesperrt={gesperrt}
          grund={grund}
        />
      )}
      {FAMILIEN.map((f) => {
        const liste = sonst.filter((s) => s.familie === f.wert);
        return liste.length > 0 ? (
          <Familiengruppe
            key={f.wert}
            familie={f}
            spiele={liste}
            onWahl={onWahl}
            gesperrt={gesperrt}
            grund={grund}
          />
        ) : null;
      })}
    </div>
  );
}
