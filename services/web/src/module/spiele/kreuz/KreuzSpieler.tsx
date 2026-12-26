import { useRef, useState, type KeyboardEvent } from "react";

import { Druckflaeche, Knopf, Knopfzeile, Tastaturfang } from "../../../ui";
import type { KreuzSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { fertigSatz, wortName, wortZellen } from "./kreuz";
import { Kreuzgitter } from "./Kreuzgitter";
import eigen from "./Kreuz.module.css";

/** Die Hinweise einer Richtung - die eigenen mit Text, die anderen beim anderen. */
function Liste({
  sicht,
  namen,
  richtung,
  gewaehlt,
  onWahl,
}: {
  sicht: KreuzSicht;
  namen: string[];
  richtung: "waagrecht" | "senkrecht";
  gewaehlt: number | null;
  onWahl: (wort: number) => void;
}) {
  return (
    <section
      className={eigen.liste}
      aria-label={richtung === "waagrecht" ? "Waagrecht" : "Senkrecht"}
    >
      <h3 className={eigen.kopf}>
        {richtung === "waagrecht" ? "Waagrecht" : "Senkrecht"}
      </h3>
      <ul>
        {sicht.woerter.map((w, i) =>
          w.richtung !== richtung ? null : (
            <li key={i}>
              <Druckflaeche
                className={eigen.eintrag}
                aria-pressed={gewaehlt === i}
                data-richtig={w.richtig || undefined}
                onClick={() => onWahl(i)}
              >
                <strong>{w.nummer}</strong>
                <span data-fremd={w.hinweis === null || undefined}>
                  {w.hinweis ?? `Hinweis bei ${namen[w.sitz - 1] ?? "dem anderen"}`}
                </span>
                {w.richtig && <span aria-label="gefunden">✓</span>}
              </Druckflaeche>
            </li>
          ),
        )}
      </ul>
    </section>
  );
}

const UMLAUTE: Record<string, string> = { Ä: "AE", Ö: "OE", Ü: "UE", ß: "SS" };

/** Was getippt wurde, als Buchstaben fürs Gitter: Umlaute werden zu zwei. */
function buchstaben(text: string): string[] {
  return [...text.toUpperCase()]
    .flatMap((z) => [...(UMLAUTE[z] ?? z)])
    .filter((z) => z >= "A" && z <= "Z");
}

/**
 * Kreuzwort am Handy: ein Feld antippen und lostippen - wie auf Papier.
 * Jeder Buchstabe geht sofort ins Gitter und die Schreibmarke ein Feld
 * weiter. Ein zweiter Tipp auf dasselbe Feld wechselt die Richtung. Die
 * Hälfte der Hinweise hat der andere.
 */
export function KreuzSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<KreuzSicht>) {
  const { sende, fehler } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  // Getippt, aber noch nicht vom Server zurück: sofort zeigen.
  const [entwurf, setEntwurf] = useState<ReadonlyMap<number, string>>(new Map());
  const eingabe = useRef<HTMLInputElement>(null);
  const vorbei = sicht.loesung !== null;
  const wort = gewaehlt === null ? null : (sicht.woerter[gewaehlt] ?? null);
  const zellen = wort ? wortZellen(wort, sicht.breite) : [];

  const felder = sicht.felder.map((f, i) =>
    entwurf.has(i) ? (entwurf.get(i) ?? "") : f,
  );
  const von = sicht.von.map((v, i) => (entwurf.has(i) ? (entwurf.get(i) ? sitz : 0) : v));
  const gezeigt = { ...sicht, felder, von };

  function tastaturAuf() {
    const feld = eingabe.current;
    if (!feld) return;
    feld.focus({ preventScroll: true });
  }

  function waehle(i: number, ziel?: number) {
    const w = sicht.woerter[i];
    if (!w) return;
    const z = wortZellen(w, sicht.breite);
    setGewaehlt(i);
    setCursor(ziel ?? z.find((f) => !felder[f]) ?? z[0] ?? null);
    tastaturAuf();
  }

  function tippe(feld: number) {
    const treffer = sicht.woerter.flatMap((w, i) =>
      wortZellen(w, sicht.breite).includes(feld) ? [i] : [],
    );
    // Dasselbe Feld noch einmal: an einer Kreuzung die andere Richtung.
    const naechstes =
      gewaehlt !== null && treffer.includes(gewaehlt)
        ? feld === cursor
          ? (treffer.find((i) => i !== gewaehlt) ?? gewaehlt)
          : gewaehlt
        : treffer[0];
    if (naechstes !== undefined) waehle(naechstes, feld);
  }

  function schreibe(feld: number, zeichen: string) {
    setEntwurf((alt) => new Map(alt).set(feld, zeichen));
    void sende({ art: "buchstabe", feld, zeichen }).then(() =>
      setEntwurf((alt) => {
        const neu = new Map(alt);
        neu.delete(feld);
        return neu;
      }),
    );
  }

  function tippen(text: string) {
    if (cursor === null) return;
    let stelle = zellen.indexOf(cursor);
    if (stelle < 0) return;
    for (const zeichen of buchstaben(text)) {
      const feld = zellen[stelle];
      if (feld === undefined) break;
      schreibe(feld, zeichen);
      stelle = Math.min(stelle + 1, zellen.length - 1);
    }
    setCursor(zellen[stelle] ?? cursor);
  }

  function zurueck() {
    if (cursor === null) return;
    const stelle = zellen.indexOf(cursor);
    // Auf einem leeren Feld: zurück und das vorige wegradieren.
    const ziel = felder[cursor] || stelle <= 0 ? cursor : (zellen[stelle - 1] ?? cursor);
    schreibe(ziel, "");
    setCursor(ziel);
  }

  function bewege(schritt: number) {
    if (cursor === null) return;
    const stelle = zellen.indexOf(cursor) + schritt;
    const ziel = zellen[Math.max(0, Math.min(stelle, zellen.length - 1))];
    if (ziel !== undefined) setCursor(ziel);
  }

  function taste(e: KeyboardEvent<HTMLInputElement>) {
    const waagrecht = wort?.richtung === "waagrecht";
    const schritte: Record<string, number> = waagrecht
      ? { ArrowLeft: -1, ArrowRight: 1 }
      : { ArrowUp: -1, ArrowDown: 1 };
    const schritt = schritte[e.key];
    if (schritt !== undefined) {
      e.preventDefault();
      bewege(schritt);
    }
  }

  return (
    <div className={stil.spiel}>
      <p className={stil.auftrag} aria-live="polite">
        {vorbei ? "Die Lösung steht im Gitter." : fertigSatz(sicht)}
      </p>
      <div className={eigen.schreibflaeche}>
        <Kreuzgitter
          sicht={gezeigt}
          sitz={sitz}
          namen={namen}
          wort={gewaehlt}
          cursor={vorbei ? null : cursor}
          gesperrt={vorbei}
          onTipp={tippe}
        />
        {!vorbei && (
          <Tastaturfang
            ref={eingabe}
            beschriftung={wort ? `Buchstaben für ${wortName(wort)}` : "Buchstaben"}
            onZeichen={tippen}
            onZurueck={zurueck}
            onTaste={taste}
          />
        )}
      </div>
      {wort && !vorbei ? (
        <div className={eigen.eingabe}>
          <p className={eigen.gewaehlt}>
            <strong>{wortName(wort)}</strong>, {wort.laenge} Buchstaben:{" "}
            {wort.hinweis ?? `den Hinweis hat ${namen[wort.sitz - 1] ?? "der andere"}.`}
          </p>
          <Knopfzeile>
            <Knopf
              groesse="sm"
              auspraegung="leise"
              onClick={() => void sende({ art: "leeren", wort: gewaehlt })}
            >
              Wort leeren
            </Knopf>
          </Knopfzeile>
        </div>
      ) : (
        !vorbei && (
          <p className={eigen.leise}>Feld oder Hinweis antippen und lostippen.</p>
        )
      )}
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <div className={eigen.listen}>
        <Liste
          sicht={sicht}
          namen={namen}
          richtung="waagrecht"
          gewaehlt={gewaehlt}
          onWahl={(i) => waehle(i)}
        />
        <Liste
          sicht={sicht}
          namen={namen}
          richtung="senkrecht"
          gewaehlt={gewaehlt}
          onWahl={(i) => waehle(i)}
        />
      </div>
    </div>
  );
}
