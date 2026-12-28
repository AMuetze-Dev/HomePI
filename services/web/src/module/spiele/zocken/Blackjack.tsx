import { Knopf, Knopfzeile } from "../../../ui";
import type { BJSicht, BJStatus } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Gewinn, Reihe, Stand } from "./Teile";
import { wer } from "./zocken";
import stil from "./Zocken.module.css";

function statusSatz(status: BJStatus, wert: number): string {
  switch (status) {
    case "setzt":
      return "setzt noch";
    case "spielt":
      return `hat ${wert}`;
    case "steht":
      return `steht bei ${wert}`;
    case "ueber":
      return `${wert} - über 21`;
    case "blackjack":
      return "Black Jack!";
  }
}

function Bank({ sicht }: { sicht: BJSicht }) {
  if (sicht.bank.length === 0) return null;
  const verdeckt = sicht.bank.includes(null);
  return (
    <section className={stil.bereich} aria-label="Bank">
      <p className={stil.titel}>
        Bank {verdeckt ? `zeigt ${sicht.bank_wert}` : `hat ${sicht.bank_wert}`}
      </p>
      <Reihe karten={sicht.bank} name="Karten der Bank" />
    </section>
  );
}

function Chips({
  sicht,
  sitz,
  namen,
}: {
  sicht: BJSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Chips"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.chips[p - 1]} Chips`}
      unter={(p) => {
        const i = p - 1;
        if (sicht.phase === "auswertung") return <Gewinn betrag={sicht.gewinn[i] ?? 0} />;
        if (sicht.phase === "setzen")
          return sicht.status[i] === "setzt" ? "setzt noch" : "hat gesetzt";
        return `Einsatz ${sicht.einsatz[i]} · ${statusSatz(sicht.status[i] ?? "spielt", sicht.werte[i] ?? 0)}`;
      }}
    />
  );
}

/** Blackjack am Handy: setzen, dann Karte, Stehen oder Verdoppeln. */
export function BJSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<BJSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const i = sitz - 1;
  const anderer = sitz === 1 ? 2 : 1;
  const ich = sicht.status[i];
  const hand = sicht.haende[i] ?? [];
  const darf = sicht.am_zug.includes(sitz);

  return (
    <div className={brett.spiel}>
      <p className={brett.auftrag}>
        Runde {sicht.runde} von {sicht.runden}
      </p>
      <Chips sicht={sicht} sitz={sitz} namen={namen} />
      <Bank sicht={sicht} />

      {sicht.phase === "setzen" &&
        (darf ? (
          <section className={stil.bereich} aria-label="Einsatz">
            <p className={stil.gross}>Wie viel setzt du?</p>
            <Knopfzeile>
              {sicht.einsaetze.map((e) => (
                <Knopf
                  key={e}
                  auspraegung="primaer"
                  arbeitet={arbeitet}
                  onClick={() => void sende({ art: "setzen", einsatz: e })}
                >
                  {e} setzen
                </Knopf>
              ))}
            </Knopfzeile>
          </section>
        ) : (
          <p className={brett.auftrag} role="status">
            Du setzt {sicht.einsatz[i]}. {wer(anderer, sitz, namen)} setzt noch.
          </p>
        ))}

      {sicht.phase !== "setzen" && (
        <>
          <section className={stil.bereich} aria-label="Deine Karten">
            <p className={stil.titel}>
              Du - {statusSatz(ich ?? "spielt", sicht.werte[i] ?? 0)}
            </p>
            <Reihe karten={hand} name="Deine Hand" groesse="lg" />
          </section>
          {sicht.phase === "spielen" && ich === "spielt" && (
            <Knopfzeile>
              <Knopf
                auspraegung="primaer"
                arbeitet={arbeitet}
                onClick={() => void sende({ art: "karte" })}
              >
                Karte
              </Knopf>
              <Knopf disabled={arbeitet} onClick={() => void sende({ art: "stehen" })}>
                Stehen
              </Knopf>
              {sicht.darf_doppeln && (
                <Knopf disabled={arbeitet} onClick={() => void sende({ art: "doppeln" })}>
                  Verdoppeln
                </Knopf>
              )}
            </Knopfzeile>
          )}
          {sicht.phase === "spielen" && ich !== "spielt" && (
            <p className={brett.auftrag} role="status">
              {wer(anderer, sitz, namen)} spielt noch - dann zieht die Bank.
            </p>
          )}
          <section
            className={stil.bereich}
            aria-label={`Karten von ${wer(anderer, sitz, namen)}`}
          >
            <p className={stil.titel}>
              {wer(anderer, sitz, namen)} -{" "}
              {statusSatz(
                sicht.status[anderer - 1] ?? "spielt",
                sicht.werte[anderer - 1] ?? 0,
              )}
            </p>
            <Reihe
              karten={sicht.haende[anderer - 1] ?? []}
              name={`Hand von ${wer(anderer, sitz, namen)}`}
              groesse="sm"
            />
          </section>
        </>
      )}

      {sicht.phase === "auswertung" && darf && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "weiter" })}
          >
            Nächste Runde
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function BJTafel({ sicht, namen }: TafelProps<BJSicht>) {
  return (
    <div className={karten.fernseher}>
      <p className={brett.auftrag}>
        Runde {sicht.runde} von {sicht.runden}
      </p>
      <Chips sicht={sicht} sitz={null} namen={namen} />
      <Bank sicht={sicht} />
      {sicht.phase !== "setzen" &&
        [1, 2].map((p) => (
          <section
            key={p}
            className={stil.bereich}
            aria-label={`Karten von ${namen[p - 1]}`}
          >
            <p className={stil.titel}>
              {namen[p - 1]} -{" "}
              {statusSatz(sicht.status[p - 1] ?? "spielt", sicht.werte[p - 1] ?? 0)}
            </p>
            <Reihe
              karten={sicht.haende[p - 1] ?? []}
              name={`Hand von ${namen[p - 1]}`}
              groesse="lg"
            />
          </section>
        ))}
    </div>
  );
}
