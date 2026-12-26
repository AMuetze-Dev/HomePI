import { Knopf, Knopfzeile } from "../../../ui";
import type { RateSicht } from "../api";
import { useRestzeit } from "../bombe/zeit";
import brett from "../Brettspiel.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Blatt } from "./Blatt";
import { useAblauf, wer } from "./party";
import stil from "./Party.module.css";
import { Rueckblick, Stand, Uhr } from "./Runde";

/**
 * Begriffe und Zeichnen am Handy. Wer dran ist, startet die Uhr und sieht
 * das Wort; wer rät, sieht es nie. Die Gegner sehen es und passen auf.
 */
export function RateSpieler({ sicht, namen, ziehe }: SpielerProps<RateSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const laeuft = sicht.phase === "laeuft";
  const rest = useRestzeit(sicht.frist, !laeuft);
  useAblauf(rest, laeuft, ziehe);
  const malen = sicht.spiel === "zeichnen";
  const ich = sicht.rolle === "erklaeren";
  const e = wer(sicht.erklaerer, namen);
  const p = wer(sicht.partner, namen);
  const tun = malen ? "malt" : "erklärt";

  let auftrag: string;
  if (!laeuft) {
    auftrag = ich
      ? `Du bist dran: ${malen ? "Mal" : "Erklär"} ${p} so viele Begriffe wie möglich.`
      : `${e} ${tun} gleich, ${sicht.rolle === "raten" ? "du rätst" : `${p} rät`}.`;
  } else if (ich) {
    auftrag = malen
      ? "Mal das - ohne Buchstaben und Zahlen:"
      : "Erklär das - ohne das Wort zu sagen:";
  } else if (sicht.rolle === "raten") {
    auftrag = malen ? `Was malt ${e}? Ruf es laut!` : `Rate, was ${e} erklärt!`;
  } else {
    auftrag = `${e} ${tun}, ${p} rät. Pass auf, dass nicht geschummelt wird:`;
  }

  return (
    <div className={brett.spiel}>
      <div className={stil.kopf}>
        <Uhr sicht={sicht} rest={rest} />
        <Stand sicht={sicht} namen={namen} />
      </div>
      <p className={brett.auftrag}>{auftrag}</p>
      {laeuft && sicht.begriff && (
        <p className={stil.begriff} aria-live="polite">
          {sicht.begriff}
        </p>
      )}
      {!laeuft && ich && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "start" })}
          >
            Uhr starten
          </Knopf>
        </Knopfzeile>
      )}
      {malen && laeuft && (
        <Blatt
          striche={sicht.striche}
          onStrich={ich ? (punkte) => void sende({ art: "strich", punkte }) : undefined}
        />
      )}
      {laeuft && ich && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            disabled={arbeitet}
            onClick={() => void sende({ art: "richtig" })}
          >
            ✓ Richtig
          </Knopf>
          <Knopf disabled={arbeitet} onClick={() => void sende({ art: "passe" })}>
            Passen
          </Knopf>
          {malen && (
            <Knopf
              auspraegung="leise"
              disabled={arbeitet || sicht.striche.length === 0}
              onClick={() => void sende({ art: "loeschen" })}
            >
              Wegwischen
            </Knopf>
          )}
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {laeuft ? (
        <Rueckblick woerter={sicht.diese_runde} titel="Diese Runde" />
      ) : (
        <Rueckblick woerter={sicht.zuletzt} titel="Letzte Runde" />
      )}
    </div>
  );
}

/** Auf dem Fernseher: Uhr, Stand und beim Zeichnen das Bild - nie das Wort. */
export function RateTafel({ sicht, namen }: TafelProps<RateSicht>) {
  const laeuft = sicht.phase === "laeuft";
  const rest = useRestzeit(sicht.frist, !laeuft);
  const malen = sicht.spiel === "zeichnen";
  const e = wer(sicht.erklaerer, namen);
  const p = wer(sicht.partner, namen);
  const erraten = sicht.diese_runde.filter(([, ok]) => ok).length;
  return (
    <div className={brett.tafel}>
      <div className={stil.kopf}>
        <Uhr sicht={sicht} rest={rest} />
        <Stand sicht={sicht} namen={namen} />
      </div>
      <p className={brett.auftrag}>
        {laeuft
          ? `${e} ${malen ? "malt" : "erklärt"}, ${p} rät - ${erraten} erraten`
          : `Gleich ${malen ? "malt" : "erklärt"} ${e}, ${p} rät.`}
      </p>
      {malen && laeuft && <Blatt striche={sicht.striche} gross />}
      {!laeuft && <Rueckblick woerter={sicht.zuletzt} titel="Letzte Runde" />}
    </div>
  );
}
