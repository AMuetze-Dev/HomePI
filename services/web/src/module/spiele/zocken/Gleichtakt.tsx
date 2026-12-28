import { Knopf, Knopfzeile } from "../../../ui";
import type { TaktSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { wer } from "./zocken";
import stil from "./Zocken.module.css";

function Kopf({ sicht }: { sicht: TaktSicht }) {
  return (
    <div className={abend.leiste}>
      <strong>
        Stufe {sicht.stufe} von {sicht.stufen}
      </strong>
      <span aria-label={`${sicht.leben} Leben`}>
        {"♥".repeat(sicht.leben)} {sicht.leben} Leben
      </span>
    </div>
  );
}

function Stapel({
  sicht,
  sitz,
  namen,
}: {
  sicht: TaktSicht;
  sitz: number | null;
  namen: string[];
}) {
  const oben = sicht.ablage.at(-1);
  return (
    <section className={stil.bereich} aria-label="Gelegt">
      <div className={abend.stapelreihe}>
        {oben === undefined ? (
          <span className={abend.zahlkarte} data-gross>
            –
          </span>
        ) : (
          <span className={abend.zahlkarte} data-gross aria-label={`Oben liegt ${oben}`}>
            {oben}
          </span>
        )}
        {sicht.ablage.slice(0, -1).map((k) => (
          <span key={k} className={abend.zahlkarte} aria-hidden="true">
            {k}
          </span>
        ))}
      </div>
      {sicht.fehler && (
        <p className={brett.fehler} role="status">
          Zu früh! {wer(sicht.fehler.wer, sitz, namen)} legte {sicht.fehler.karte} -
          darunter lag noch {sicht.fehler.verworfen.join(", ")}. Ein Leben weg.
        </p>
      )}
      {sicht.geschafft !== null && sicht.phase === "bereit" && (
        <p className={brett.auftrag}>Stufe {sicht.geschafft} geschafft!</p>
      )}
    </section>
  );
}

/** Gleichtakt am Handy: die eigenen Zahlen und ein großer Knopf zum Legen. */
export function TaktSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<TaktSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const meine = sicht.meine ?? [];
  const anderer = sitz === 1 ? 2 : 1;
  const bereit = sicht.bereit[sitz - 1] ?? false;
  return (
    <div className={brett.spiel}>
      <Kopf sicht={sicht} />
      <Stapel sicht={sicht} sitz={sitz} namen={namen} />
      <section className={stil.bereich} aria-label="Deine Karten">
        <p className={stil.titel}>
          Deine Karten · {wer(anderer, sitz, namen)} hat noch {sicht.karten[anderer - 1]}
        </p>
        <div className={abend.stapelreihe}>
          {meine.map((k) => (
            <span key={k} className={abend.zahlkarte}>
              {k}
            </span>
          ))}
          {meine.length === 0 && <span className={stil.leise}>Keine mehr.</span>}
        </div>
      </section>
      {sicht.phase === "bereit" ? (
        <>
          <p className={brett.auftrag} role="status">
            {bereit
              ? `Warte auf ${wer(anderer, sitz, namen)} …`
              : "Schau dir deine Karten an. Bereit? Ab dann wird nicht mehr geredet."}
          </p>
          {!bereit && (
            <Knopfzeile>
              <Knopf
                auspraegung="primaer"
                arbeitet={arbeitet}
                onClick={() => void sende({ art: "bereit" })}
              >
                Bereit
              </Knopf>
            </Knopfzeile>
          )}
        </>
      ) : (
        meine.length > 0 && (
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "legen" })}
            >
              {meine[0]} legen
            </Knopf>
          </Knopfzeile>
        )
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function TaktTafel({ sicht, namen }: TafelProps<TaktSicht>) {
  return (
    <div className={karten.fernseher}>
      <Kopf sicht={sicht} />
      <Stapel sicht={sicht} sitz={null} namen={namen} />
      <p className={brett.auftrag} role="status">
        {sicht.phase === "bereit"
          ? "Wenn beide „Bereit“ gedrückt haben, geht es los."
          : `Noch in der Hand: ${namen[0] ?? "Spieler 1"} ${sicht.karten[0]}, ${namen[1] ?? "Spieler 2"} ${sicht.karten[1]}.`}
      </p>
    </div>
  );
}
