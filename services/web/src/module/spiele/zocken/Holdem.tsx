import { Knopf, Knopfzeile } from "../../../ui";
import type { HoldemSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Reihe, Stand } from "./Teile";
import { erhoehungen, wer } from "./zocken";
import stil from "./Zocken.module.css";

const STRASSE: Record<HoldemSicht["strasse"], string> = {
  preflop: "Vor dem Flop",
  flop: "Flop",
  turn: "Turn",
  river: "River",
  aus: "Aufgedeckt",
};

function Chips({
  sicht,
  sitz,
  namen,
}: {
  sicht: HoldemSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Chips"
      sitz={sitz}
      namen={namen}
      zahl={(p) => `${sicht.stapel_chips[p - 1]} Chips`}
      unter={(p) => {
        const teile = [];
        if (sicht.knopf === p) teile.push("Knopf");
        const aktion = sicht.aktion[p - 1];
        if (aktion) teile.push(aktion);
        return teile.join(" · ") || " ";
      }}
    />
  );
}

function Mitte({ sicht }: { sicht: HoldemSicht }) {
  return (
    <section className={stil.bereich} aria-label="Mitte">
      <p className={stil.titel}>
        {STRASSE[sicht.strasse]} · Hand {sicht.hand} von {sicht.haende_max} · Blinds{" "}
        {sicht.blinds[0]}/{sicht.blinds[1]}
      </p>
      <div className={stil.mitte}>
        <span className={stil.pott} role="status" aria-label={`Pott ${sicht.pott}`}>
          Pott {sicht.pott}
        </span>
      </div>
      {sicht.board.length > 0 ? (
        <Reihe karten={sicht.board} name="Karten in der Mitte" groesse="lg" />
      ) : (
        <p className={stil.leise}>Noch keine Karten in der Mitte.</p>
      )}
    </section>
  );
}

function Ausgang({
  sicht,
  sitz,
  namen,
}: {
  sicht: HoldemSicht;
  sitz: number | null;
  namen: string[];
}) {
  const a = sicht.ausgang;
  if (!a) return null;
  const satz =
    a.gewinner === null
      ? `Geteilt - je ${a.pott / 2} Chips.`
      : a.gewinner === sitz
        ? `Du gewinnst ${a.pott} Chips.`
        : `${wer(a.gewinner, sitz, namen)} gewinnt ${a.pott} Chips.`;
  return (
    <section className={stil.bereich} aria-label="Ausgang der Hand" role="status">
      <p className={stil.gross}>{satz}</p>
      <p className={stil.leise}>{a.grund}</p>
    </section>
  );
}

/** Poker am Handy: die eigenen zwei Karten, die Mitte, und was man setzt. */
export function HoldemSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<HoldemSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = sitz === 1 ? 2 : 1;
  const dran = sicht.am_zug.includes(sitz) && sicht.strasse !== "aus";
  const gezeigt = sicht.ausgang?.gezeigt ?? false;
  const betraege = dran ? erhoehungen(sicht) : [];

  return (
    <div className={brett.spiel}>
      <Chips sicht={sicht} sitz={sitz} namen={namen} />
      <section
        className={stil.bereich}
        aria-label={`Karten von ${wer(anderer, sitz, namen)}`}
      >
        <p className={stil.titel}>
          {wer(anderer, sitz, namen)}
          {gezeigt && sicht.ausgang ? ` - ${sicht.ausgang.haende[anderer - 1]}` : ""}
        </p>
        <Reihe
          karten={sicht.haende[anderer - 1] ?? []}
          name={`Hand von ${wer(anderer, sitz, namen)}`}
          groesse="sm"
        />
      </section>
      <Mitte sicht={sicht} />
      <Ausgang sicht={sicht} sitz={sitz} namen={namen} />

      {dran && (
        <section className={stil.bereich} aria-label="Dein Zug">
          <p className={stil.gross}>Du bist dran</p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "mitgehen" })}
            >
              {sicht.zu_zahlen > 0 ? `Mitgehen (${sicht.zu_zahlen})` : "Checken"}
            </Knopf>
            {sicht.zu_zahlen > 0 && (
              <Knopf
                disabled={arbeitet}
                onClick={() => void sende({ art: "aussteigen" })}
              >
                Aussteigen
              </Knopf>
            )}
          </Knopfzeile>
          {betraege.length > 0 && (
            <>
              <p className={stil.titel}>Erhöhen auf</p>
              <Knopfzeile>
                {betraege.map((b) => (
                  <Knopf
                    key={b}
                    disabled={arbeitet}
                    onClick={() => void sende({ art: "erhoehen", auf: b })}
                  >
                    {b === sicht.max_auf ? `Alles (${b})` : `${b}`}
                  </Knopf>
                ))}
              </Knopfzeile>
            </>
          )}
        </section>
      )}
      {!dran && sicht.strasse !== "aus" && (
        <p className={brett.auftrag} role="status">
          {wer(anderer, sitz, namen)} ist dran.
        </p>
      )}
      {sicht.strasse === "aus" && sicht.am_zug.length > 0 && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "weiter" })}
          >
            Nächste Hand
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>

      <section className={stil.bereich} aria-label="Deine Karten">
        <p className={stil.titel}>Du{sicht.meine_hand ? ` - ${sicht.meine_hand}` : ""}</p>
        <Reihe karten={sicht.haende[sitz - 1] ?? []} name="Deine Hand" groesse="lg" />
      </section>
    </div>
  );
}

export function HoldemTafel({ sicht, namen }: TafelProps<HoldemSicht>) {
  const gezeigt = sicht.ausgang?.gezeigt ?? false;
  return (
    <div className={karten.fernseher}>
      <Chips sicht={sicht} sitz={null} namen={namen} />
      <Mitte sicht={sicht} />
      <Ausgang sicht={sicht} sitz={null} namen={namen} />
      {[1, 2].map((p) => (
        <section
          key={p}
          className={stil.bereich}
          aria-label={`Karten von ${namen[p - 1]}`}
        >
          <p className={stil.titel}>
            {namen[p - 1]}
            {gezeigt && sicht.ausgang ? ` - ${sicht.ausgang.haende[p - 1]}` : ""}
          </p>
          <Reihe karten={sicht.haende[p - 1] ?? []} name={`Hand von ${namen[p - 1]}`} />
        </section>
      ))}
    </div>
  );
}
