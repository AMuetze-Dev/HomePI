import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import { Eingabe } from "../../quiz/Eingabe";
import {
  alsEingabe,
  leererEntwurf,
  vollstaendig,
  type Entwurf,
} from "../../quiz/entwurf";
import type { OeffentlicheFrage } from "../../quiz/api";
import type { QuizTagSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { uhrzeit, useVerstrichen } from "./tag";
import stil from "./Tag.module.css";

function name(p: number, namen: string[]) {
  return namen[p - 1] || `Platz ${p}`;
}

/** Wer heute schon gespielt hat - mit Zeit, und den Punkten, wenn beide fertig sind. */
function Heute({
  sicht,
  sitz,
  namen,
}: {
  sicht: QuizTagSicht;
  sitz: number | null;
  namen: string[];
}) {
  const laeuft = sitz !== null && sicht.stand[sitz - 1] === "laeuft";
  const verstrichen = useVerstrichen(sicht.start, laeuft);
  return (
    <ul className={stil.wertung} aria-label="Heute">
      {[1, 2].map((p) => {
        const i = p - 1;
        const ich = p === sitz;
        const fertig = sicht.stand[i] === "fertig";
        let stand: string;
        if (fertig) {
          const zeit = uhrzeit(sicht.dauer[i] ?? 0);
          stand = sicht.punkte
            ? `${sicht.punkte[i]} von ${sicht.anzahl} · ${zeit}`
            : `✓ ${zeit}`;
        } else if (ich && laeuft) stand = uhrzeit(verstrichen ?? 0);
        else if (sicht.stand[i] === "laeuft") stand = "spielt gerade";
        else stand = "noch nicht gespielt";
        return (
          <li
            key={p}
            className={stil.zeile}
            data-platz={p}
            data-fertig={fertig || undefined}
          >
            <span className={stil.wer}>{ich ? "Du" : name(p, namen)}</span>
            <span className={stil.stand} role={ich && laeuft ? "timer" : undefined}>
              {stand}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function Frage({
  frage,
  arbeitet,
  antworte,
}: {
  frage: OeffentlicheFrage;
  arbeitet: boolean;
  antworte: (antwort: Record<string, unknown>) => Promise<boolean>;
}) {
  const [entwurf, setEntwurf] = useState<Entwurf>(() => leererEntwurf(frage));
  const { eingeloggt: _, ...antwort } = alsEingabe(frage, entwurf);
  return (
    <section
      className={brett.spiel}
      aria-label={`Frage ${frage.nummer} von ${frage.anzahl}`}
    >
      <p className={brett.auftrag}>
        Frage {frage.nummer} von {frage.anzahl} · {frage.kategorie}
      </p>
      <p className={stil.vorgelegt}>{frage.text}</p>
      <Eingabe
        frage={frage}
        entwurf={entwurf}
        aendern={setEntwurf}
        bildAdresse={null}
        gesperrt={arbeitet}
      />
      <Knopfzeile>
        <Knopf
          auspraegung="primaer"
          arbeitet={arbeitet}
          disabled={!vollstaendig(frage, entwurf)}
          onClick={() => void antworte(antwort)}
        >
          {frage.nummer === frage.anzahl ? "Antworten und fertig" : "Antworten"}
        </Knopf>
      </Knopfzeile>
    </section>
  );
}

function Zeichen({ richtig }: { richtig: boolean | null }) {
  if (richtig === null) return <span>(offen)</span>;
  return <span>{richtig ? "✓ richtig" : "✗ falsch"}</span>;
}

function Auswertung({
  sicht,
  sitz,
  namen,
}: {
  sicht: QuizTagSicht;
  sitz: number;
  namen: string[];
}) {
  const anderer = name(sitz === 1 ? 2 : 1, namen);
  return (
    <ol className={brett.spiel} aria-label="Deine Antworten">
      {sicht.auswertung.map((r) => (
        <li key={r.frage.nummer} className={stil.zeile} data-platz={sitz}>
          <span className={stil.wer}>{r.frage.text}</span>
          <span>Richtig: {r.frage.loesung?.anzeige}</span>
          <span className={stil.stand}>
            Du: {r.meine} - <Zeichen richtig={r.richtig} />
          </span>
          {r.andere !== null && (
            <span className={stil.stand}>
              {anderer}: {r.andere} - <Zeichen richtig={r.andere_richtig} />
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

/** Quiz des Tages am Handy: Los, drei Fragen wie im Quiz, dann die Auflösung. */
export function QuizTagSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
}: SpielerProps<QuizTagSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const mein = sicht.stand[sitz - 1];
  const anderer = sitz === 1 ? 2 : 1;
  const frage = sicht.frage;
  return (
    <div className={brett.spiel}>
      <Heute sicht={sicht} sitz={sitz} namen={namen} />
      {mein === "offen" && (
        <>
          <p className={brett.auftrag}>
            {sicht.anzahl} Fragen, für euch beide dieselben. Sobald du auf Los tippst,
            läuft deine Uhr. Mehr richtige gewinnen - bei Gleichstand die kürzere Zeit.
          </p>
          {sicht.quelle === "vorrat" && (
            <p className={stil.stand}>Heute aus dem eingebauten Fragenvorrat.</p>
          )}
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "los" })}
            >
              Los
            </Knopf>
          </Knopfzeile>
        </>
      )}
      {mein === "laeuft" && frage && (
        <Frage
          key={frage.nummer}
          frage={frage}
          arbeitet={arbeitet}
          antworte={(antwort) => sende({ art: "antwort", nummer: frage.nummer, antwort })}
        />
      )}
      {mein === "fertig" && (
        <>
          {sicht.stand[anderer - 1] !== "fertig" && (
            <p className={brett.auftrag} role="status">
              Fertig! Sobald {name(anderer, namen)} gespielt hat, steht fest, wer gewinnt
              - und wer bei der Schätzfrage näher dran war.
            </p>
          )}
          <Auswertung sicht={sicht} sitz={sitz} namen={namen} />
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function QuizTagTafel({ sicht, namen }: TafelProps<QuizTagSicht>) {
  return (
    <div className={brett.tafel}>
      <p className={brett.auftrag}>Quiz des Tages · {sicht.anzahl} Fragen</p>
      <Heute sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
