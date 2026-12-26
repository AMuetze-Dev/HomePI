import type { LotsenSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import type { SpielerProps, TafelProps } from "../katalog";
import { Knopf } from "../../../ui";
import { useZug } from "../useZug";
import stil from "./Zusammen.module.css";

const PFEIL: Record<string, string> = {
  hoch: "↑",
  runter: "↓",
  links: "←",
  rechts: "→",
  halt: "✋",
};
const WORT: Record<string, string> = {
  hoch: "nach oben",
  runter: "nach unten",
  links: "nach links",
  rechts: "nach rechts",
  halt: "Halt!",
};

function See({ sicht }: { sicht: LotsenSicht }) {
  const riffe = new Set(sicht.riffe);
  const spur = new Set(sicht.spur);
  return (
    <Feldbrett
      name="Seekarte"
      breite={sicht.breite}
      hoehe={sicht.breite}
      feldname={(x, y) => `Zeile ${y + 1}, Spalte ${x + 1}`}
      brettKlasse={stil.see}
      feldKlasse={stil.wasser}
      feld={(i) => {
        if (i === sicht.boot)
          return { zustand: "Boot", inhalt: "⛵", daten: { spur: true } };
        if (i === sicht.hafen)
          return { zustand: "Hafen", inhalt: "⚓", daten: { hafen: true } };
        if (riffe.has(i)) return { zustand: "Riff", inhalt: "▲", daten: { riff: true } };
        if (spur.has(i)) return { zustand: "schon befahren", daten: { spur: true } };
        return {};
      }}
    />
  );
}

function Stand({ sicht }: { sicht: LotsenSicht }) {
  return (
    <p className={stil.zahl} role="status">
      Schrammen: {sicht.schrammen} von {sicht.schrammen_max} · {sicht.zuege} Züge
    </p>
  );
}

/**
 * Lotse: Wer steuert, sieht nur Boot, Hafen und die Riffe, auf die er schon
 * gelaufen ist. Der Lotse sieht alle - und schickt Zeichen statt zu steuern.
 */
export function LotseSpieler({ sicht, namen, ziehe }: SpielerProps<LotsenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const name = (p: number) => namen[p - 1] ?? `Platz ${p}`;
  const laeuft = sicht.boot !== sicht.hafen && sicht.schrammen < sicht.schrammen_max;
  const lotse = sicht.rolle === "lotse";
  const richtungen = lotse
    ? ["hoch", "links", "halt", "rechts", "runter"]
    : ["hoch", "links", "rechts", "runter"];
  return (
    <div className={brett.spiel}>
      <p className={brett.auftrag}>
        {lotse
          ? `Du bist Lotse: Du siehst die Riffe. Sag ${name(sicht.steuer)} an, wohin - oder schick Zeichen.`
          : `Du steuerst. Die Riffe sieht nur ${name(sicht.lotse)} - hör auf den Lotsen.`}
      </p>
      <Stand sicht={sicht} />
      <See sicht={sicht} />
      {!lotse && sicht.zeichen && (
        <p className={stil.zeichen} aria-live="polite" key={sicht.zeichen[1]}>
          {name(sicht.lotse)}: {PFEIL[sicht.zeichen[0]]} {WORT[sicht.zeichen[0]]}
        </p>
      )}
      {laeuft && sicht.rolle && (
        <div
          className={stil.ruder}
          role="group"
          aria-label={lotse ? "Zeichen geben" : "Steuern"}
        >
          {richtungen.map((r) => (
            <Knopf
              key={r}
              data-richtung={r}
              auspraegung={lotse ? "leise" : "primaer"}
              disabled={arbeitet}
              aria-label={lotse ? `Zeichen: ${WORT[r]}` : `Fahren ${WORT[r]}`}
              onClick={() =>
                void sende(
                  lotse
                    ? { art: "zeichen", richtung: r }
                    : { art: "fahren", richtung: r },
                )
              }
            >
              {PFEIL[r]}
            </Knopf>
          ))}
        </div>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function LotseTafel({ sicht, namen }: TafelProps<LotsenSicht>) {
  const name = (p: number) => namen[p - 1] ?? `Platz ${p}`;
  return (
    <div className={brett.tafel}>
      <p className={brett.auftrag}>
        {name(sicht.steuer)} steuert, {name(sicht.lotse)} lotst.
      </p>
      <Stand sicht={sicht} />
      <See sicht={sicht} />
      {sicht.zeichen && (
        <p className={stil.zeichen}>
          {PFEIL[sicht.zeichen[0]]} {WORT[sicht.zeichen[0]]}
        </p>
      )}
    </div>
  );
}
