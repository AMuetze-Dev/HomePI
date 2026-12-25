import { useId, useState, type ReactNode } from "react";

import { Druckflaeche, Segmentwahl, Zeichen, type ZeichenName } from "../../ui";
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

function gemerkt(): Modus {
  try {
    return (sessionStorage.getItem(MERKER) as Modus | null) ?? "duell";
  } catch {
    return "duell";
  }
}

function Kachel({
  spiel,
  onWahl,
  gesperrt,
}: {
  spiel: SpielInfo;
  onWahl: ((kennung: string) => void) | undefined;
  gesperrt: boolean;
}) {
  const inhalt: ReactNode = (
    <>
      <span className={stil.zeichen} data-familie={spiel.familie}>
        <Zeichen name={ZEICHEN[spiel.familie]} />
      </span>
      <span className={stil.text}>
        <span className={stil.titel}>{spiel.titel}</span>
        <span className={stil.beschreibung}>{spiel.beschreibung}</span>
      </span>
    </>
  );
  return (
    <li className={stil.eintrag}>
      {onWahl ? (
        <Druckflaeche
          className={stil.kachel}
          disabled={gesperrt}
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
}: {
  familie: (typeof FAMILIEN)[number];
  spiele: SpielInfo[];
  onWahl: ((kennung: string) => void) | undefined;
  gesperrt: boolean;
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
          <Kachel key={s.kennung} spiel={s} onWahl={onWahl} gesperrt={gesperrt} />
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
 * nur zum Ansehen (auf der Startseite). Das i geht in beiden Fällen.
 */
export function Spielesammlung({
  spiele,
  onWahl,
  gesperrt = false,
}: {
  spiele: SpielInfo[];
  onWahl?: (kennung: string) => void;
  gesperrt?: boolean;
}) {
  const [gewaehlt, setGewaehlt] = useState<Modus>(gemerkt);
  const vorhanden = MODI.filter((m) => spiele.some((s) => s.modus === m.wert));
  const modus = vorhanden.find((m) => m.wert === gewaehlt) ?? vorhanden[0];
  if (!modus) return null;
  const imModus = spiele.filter((s) => s.modus === modus.wert);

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
      </div>
      {FAMILIEN.map((f) => {
        const liste = imModus.filter((s) => s.familie === f.wert);
        return liste.length > 0 ? (
          <Familiengruppe
            key={f.wert}
            familie={f}
            spiele={liste}
            onWahl={onWahl}
            gesperrt={gesperrt}
          />
        ) : null;
      })}
    </div>
  );
}
