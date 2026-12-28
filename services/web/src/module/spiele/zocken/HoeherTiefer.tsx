import { Knopf } from "../../../ui";
import type { HTSicht, Richtung } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { Karte } from "../karten/Karte";
import { kartenname } from "../karten/karten";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Stand } from "./Teile";
import { wer } from "./zocken";
import stil from "./Zocken.module.css";

const WORT: Record<Richtung, string> = { hoeher: "höher", tiefer: "tiefer" };

function Punkte({
  sicht,
  sitz,
  namen,
}: {
  sicht: HTSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Punkte"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.punkte[p - 1]} richtig`}
      unter={(p) => {
        const l = sicht.letzte;
        if (sicht.am_zug.length > 0 && !sicht.am_zug.includes(p)) return "hat getippt";
        if (!l) return "tippt";
        return `zuletzt ${WORT[l.tipps[p - 1] ?? "hoeher"]} ${l.richtig[p - 1] ? "✓" : "✗"}`;
      }}
    />
  );
}

function Zuletzt({ sicht }: { sicht: HTSicht }) {
  const l = sicht.letzte;
  if (!l) return null;
  return (
    <p className={stil.leise}>
      Auf {kartenname(l.vorher)} kam {kartenname(l.karte)}.
    </p>
  );
}

/** Höher oder tiefer am Handy: die offene Karte und zwei große Knöpfe. */
export function HTSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<HTSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = sitz === 1 ? 2 : 1;
  const darf = sicht.am_zug.includes(sitz);
  return (
    <div className={brett.spiel}>
      <p className={brett.auftrag}>
        Karte {sicht.runde} von {sicht.runden}
      </p>
      <Punkte sicht={sicht} sitz={sitz} namen={namen} />
      <section className={stil.bereich} aria-label="Offene Karte">
        <Karte karte={sicht.offen} groesse="lg" />
        <Zuletzt sicht={sicht} />
      </section>
      {darf ? (
        <div className={stil.tipps}>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "tipp", richtung: "hoeher" })}
          >
            ▲ Höher
          </Knopf>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "tipp", richtung: "tiefer" })}
          >
            ▼ Tiefer
          </Knopf>
        </div>
      ) : (
        sicht.mein_tipp && (
          <p className={brett.auftrag} role="status">
            Dein Tipp: {WORT[sicht.mein_tipp]}. {wer(anderer, sitz, namen)} tippt noch.
          </p>
        )
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function HTTafel({ sicht, namen }: TafelProps<HTSicht>) {
  return (
    <div className={karten.fernseher}>
      <p className={brett.auftrag}>
        Karte {sicht.runde} von {sicht.runden}
      </p>
      <Punkte sicht={sicht} sitz={null} namen={namen} />
      <section className={stil.bereich} aria-label="Offene Karte">
        <Karte karte={sicht.offen} groesse="lg" />
        <Zuletzt sicht={sicht} />
      </section>
    </div>
  );
}
