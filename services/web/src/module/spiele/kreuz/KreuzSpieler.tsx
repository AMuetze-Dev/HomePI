import { useState, type FormEvent } from "react";

import { Druckflaeche, Feld, Knopf, Knopfzeile } from "../../../ui";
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

/**
 * Kreuzwort am Handy: Wort wählen - im Gitter oder in der Liste -, dann
 * eintippen. Die Hälfte der Hinweise hat der andere.
 */
export function KreuzSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<KreuzSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const [text, setText] = useState("");
  const vorbei = sicht.loesung !== null;
  const wort = gewaehlt === null ? null : (sicht.woerter[gewaehlt] ?? null);

  function waehle(i: number) {
    setGewaehlt(i);
    setText("");
  }

  function tippe(feld: number) {
    const treffer = sicht.woerter.flatMap((w, i) =>
      wortZellen(w, sicht.breite).includes(feld) ? [i] : [],
    );
    // Ein zweiter Tipp auf eine Kreuzung wechselt die Richtung.
    const naechstes =
      gewaehlt !== null && treffer.includes(gewaehlt)
        ? (treffer.find((i) => i !== gewaehlt) ?? gewaehlt)
        : treffer[0];
    if (naechstes !== undefined) waehle(naechstes);
  }

  async function eintragen(e: FormEvent) {
    e.preventDefault();
    if (gewaehlt === null) return;
    if (await sende({ art: "wort", wort: gewaehlt, text })) setText("");
  }

  return (
    <div className={stil.spiel}>
      <p className={stil.auftrag} aria-live="polite">
        {vorbei ? "Die Lösung steht im Gitter." : fertigSatz(sicht)}
      </p>
      <Kreuzgitter
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        wort={gewaehlt}
        gesperrt={vorbei}
        onTipp={tippe}
      />
      {wort && !vorbei ? (
        <form className={eigen.eingabe} onSubmit={(e) => void eintragen(e)}>
          <p className={eigen.gewaehlt}>
            <strong>{wortName(wort)}</strong>, {wort.laenge} Buchstaben:{" "}
            {wort.hinweis ?? `den Hinweis hat ${namen[wort.sitz - 1] ?? "der andere"}.`}
          </p>
          <Feld
            beschriftung="Wort"
            hinweis="Ein ? lässt ein Feld, wie es ist."
            value={text}
            maxLength={wort.laenge}
            autoCapitalize="characters"
            autoComplete="off"
            spellCheck={false}
            onChange={(e) => setText(e.target.value)}
          />
          <Knopfzeile>
            <Knopf type="submit" disabled={arbeitet || !text.trim()}>
              Eintragen
            </Knopf>
            <Knopf
              type="button"
              auspraegung="leise"
              disabled={arbeitet}
              onClick={() => void sende({ art: "leeren", wort: gewaehlt })}
            >
              Leeren
            </Knopf>
          </Knopfzeile>
        </form>
      ) : (
        !vorbei && <p className={eigen.leise}>Feld oder Hinweis antippen.</p>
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
          onWahl={waehle}
        />
        <Liste
          sicht={sicht}
          namen={namen}
          richtung="senkrecht"
          gewaehlt={gewaehlt}
          onWahl={waehle}
        />
      </div>
    </div>
  );
}
