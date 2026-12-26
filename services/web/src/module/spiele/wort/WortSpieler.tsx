import { useState } from "react";

import { Feld, Knopf, Knopfzeile } from "../../../ui";
import type { WortSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Wortraster } from "./Raster";
import { VORRAT, vorschlag } from "./woerter";
import stil from "./Wort.module.css";

function gross(wort: string) {
  return wort.trim().toUpperCase();
}

/** Ein Wort eintippen und abschicken; die Eingabe bleibt stehen, wenn der Server ablehnt. */
export function Worteingabe({
  laenge,
  beschriftung,
  knopf,
  arbeitet,
  vorschlagen = false,
  onSende,
}: {
  laenge: number;
  beschriftung: string;
  knopf: string;
  arbeitet: boolean;
  vorschlagen?: boolean;
  onSende: (wort: string) => Promise<boolean>;
}) {
  const [wort, setWort] = useState("");
  const fertig = gross(wort).length === laenge;
  const unbekannt = fertig && vorschlagen && !VORRAT.has(gross(wort));

  async function sende() {
    if (fertig && (await onSende(gross(wort)))) setWort("");
  }

  return (
    <form
      className={stil.eingabe}
      onSubmit={(e) => {
        e.preventDefault();
        void sende();
      }}
    >
      <Feld
        beschriftung={beschriftung}
        value={wort}
        maxLength={laenge}
        autoComplete="off"
        autoCapitalize="characters"
        spellCheck={false}
        className={stil.feld}
        hinweis={
          unbekannt
            ? "Kenne ich nicht - geht aber trotzdem, wenn es ein echtes Wort ist."
            : `Genau ${laenge} Buchstaben`
        }
        onChange={(e) => setWort(e.target.value)}
      />
      <Knopfzeile>
        <Knopf auspraegung="primaer" type="submit" disabled={!fertig} arbeitet={arbeitet}>
          {knopf}
        </Knopf>
        {vorschlagen && (
          <Knopf type="button" onClick={() => setWort(vorschlag())}>
            Wort vorschlagen
          </Knopf>
        )}
      </Knopfzeile>
    </form>
  );
}

/**
 * Wortduell am Handy: erst ein Wort verstecken, dann das des anderen raten
 * - gleichzeitig, jeder in seinem Tempo.
 */
export function WortSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<WortSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";
  const meine = sicht.versuche[sitz - 1] ?? [];
  const deren = sicht.versuche[2 - sitz] ?? [];
  const ich = sicht.am_zug.includes(sitz);
  const eigenes = sicht.woerter[sitz - 1];

  return (
    <div className={brett.spiel}>
      {sicht.phase === "verstecken" &&
        (ich ? (
          <>
            <p className={brett.auftrag}>
              Versteck ein Wort - {anderer} versucht es zu erraten.
            </p>
            <Worteingabe
              laenge={sicht.laenge}
              beschriftung="Dein geheimes Wort"
              knopf="Wort verstecken"
              arbeitet={arbeitet}
              vorschlagen
              onSende={(wort) => sende({ art: "verstecken", wort })}
            />
          </>
        ) : (
          <p className={brett.auftrag}>Warte, bis {anderer} ein Wort versteckt hat …</p>
        ))}

      {sicht.phase !== "verstecken" && (
        <>
          <p className={brett.auftrag}>
            {sicht.phase === "ende"
              ? `${anderer}s Wort war ${sicht.woerter[2 - sitz] ?? "?"}.`
              : ich
                ? `Rate ${anderer}s Wort - noch ${sicht.grenze - meine.length} von ${sicht.grenze}.`
                : `Fertig - ${anderer} rät noch.`}
          </p>
          <Wortraster
            versuche={meine}
            grenze={ich && sicht.phase === "raten" ? sicht.grenze : meine.length}
            laenge={sicht.laenge}
            name="Deine Versuche"
          />
          {ich && sicht.phase === "raten" && (
            <Worteingabe
              laenge={sicht.laenge}
              beschriftung="Dein Versuch"
              knopf="Raten"
              arbeitet={arbeitet}
              onSende={(wort) => sende({ art: "raten", wort })}
            />
          )}
          <h3 className={stil.ueberschrift}>
            {anderer} rät {eigenes ? `dein Wort ${eigenes}` : "dein Wort"}
          </h3>
          <Wortraster
            versuche={deren}
            grenze={deren.length}
            laenge={sicht.laenge}
            name={`Versuche von ${anderer}`}
            klein
          />
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
