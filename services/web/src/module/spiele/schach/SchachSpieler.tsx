import { useState } from "react";

import { meldung } from "../../../api/client";
import { Hinweis, Knopf, Knopfzeile } from "../../../ui";
import type { SchachSicht, Zug } from "../api";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { Schachbrett } from "./Schachbrett";
import stil from "./Schach.module.css";
import { Geschlagen, Zugliste } from "./Teile";

const UMWANDLUNG = [
  ["D", "Dame"],
  ["T", "Turm"],
  ["L", "Läufer"],
  ["S", "Springer"],
] as const;

/**
 * Schach am Handy: erst die Figur antippen, dann das Ziel. Welche Züge es
 * gibt, sagt der Server - antippen lässt sich nur, was auch geht, und
 * geprüft wird trotzdem dort.
 */
export function SchachSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<SchachSicht>) {
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const [umwandeln, setUmwandeln] = useState<{ von: string; nach: string } | null>(null);
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  const weiss = sicht.weiss === sitz;
  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";
  const laeuft = sicht.dran !== null;
  const dran = sicht.dran === sitz && !arbeitet;

  // Ein Zug des anderen kann die gewählte Figur schlagen oder fesseln.
  const zielListe = gewaehlt ? sicht.zuege[gewaehlt] : undefined;
  const aktiv = zielListe ? gewaehlt : null;
  const waehlbar = new Set(Object.keys(sicht.zuege));
  const ziele = new Set(aktiv ? (zielListe ?? []) : []);
  const frei = new Set(dran && !umwandeln ? [...waehlbar, ...ziele] : []);

  async function sende(zug: Zug) {
    setFehler("");
    setArbeitet(true);
    try {
      await ziehe(zug);
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  function tippe(feld: string) {
    if (aktiv && ziele.has(feld)) {
      const bauer = sicht.felder[feldIndex(aktiv)]?.[1] === "P";
      setGewaehlt(null);
      if (bauer && (feld[1] === "8" || feld[1] === "1")) {
        setUmwandeln({ von: aktiv, nach: feld });
        return;
      }
      void sende({ art: "zug", von: aktiv, nach: feld });
      return;
    }
    setGewaehlt(feld === aktiv ? null : feld);
  }

  function wandle(figur: string) {
    if (!umwandeln) return;
    setUmwandeln(null);
    void sende({ art: "zug", ...umwandeln, umwandlung: figur });
  }

  return (
    <div className={stil.spiel}>
      <div className={stil.kopf}>
        <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
        {laeuft && sicht.schach && <p className={stil.schach}>Schach!</p>}
      </div>
      <p className={stil.farbe}>Du spielst {weiss ? "Weiß" : "Schwarz"}</p>
      <Geschlagen figuren={sicht.geschlagen} />
      <Schachbrett
        sicht={sicht}
        weissUnten={weiss}
        onTipp={tippe}
        frei={frei}
        gewaehlt={aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
      />
      {umwandeln && (
        <div className={stil.umwandlung} role="group" aria-label="Umwandeln in">
          <p>Worin soll sich der Bauer umwandeln?</p>
          <Knopfzeile>
            {UMWANDLUNG.map(([kurz, name]) => (
              <Knopf key={kurz} groesse="sm" onClick={() => wandle(kurz)}>
                {name}
              </Knopf>
            ))}
            <Knopf auspraegung="leise" groesse="sm" onClick={() => setUmwandeln(null)}>
              Doch nicht
            </Knopf>
          </Knopfzeile>
        </div>
      )}
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      {laeuft && sicht.remis_angeboten === null && (
        <Knopfzeile>
          <Knopf
            auspraegung="leise"
            groesse="sm"
            disabled={arbeitet}
            onClick={() => void sende({ art: "remis_anbieten" })}
          >
            Remis anbieten
          </Knopf>
        </Knopfzeile>
      )}
      {laeuft && sicht.remis_angeboten === sitz && (
        <p className={stil.leise}>Remis angeboten – {anderer} entscheidet.</p>
      )}
      {laeuft && sicht.remis_angeboten !== null && sicht.remis_angeboten !== sitz && (
        <Hinweis
          aktion={
            <Knopfzeile>
              <Knopf
                groesse="sm"
                disabled={arbeitet}
                onClick={() => void sende({ art: "remis_annehmen" })}
              >
                Remis annehmen
              </Knopf>
              <Knopf
                auspraegung="leise"
                groesse="sm"
                disabled={arbeitet}
                onClick={() => void sende({ art: "remis_ablehnen" })}
              >
                Ablehnen
              </Knopf>
            </Knopfzeile>
          }
        >
          {anderer} bietet Remis an.
        </Hinweis>
      )}
      {sicht.notation.length > 0 && <Zugliste notation={sicht.notation} hoechstens={3} />}
    </div>
  );
}

function feldIndex(name: string): number {
  return (Number(name[1]) - 1) * 8 + "abcdefgh".indexOf(name[0] ?? "");
}
