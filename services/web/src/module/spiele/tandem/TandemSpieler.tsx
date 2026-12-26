import { useState } from "react";

import { meldung } from "../../../api/client";
import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { TandemSicht, Zug } from "../api";
import type { SpielerProps } from "../katalog";
import { Schachbrett } from "../schach/Schachbrett";
import schach from "../schach/Schach.module.css";
import { figurName, figurZeichen } from "../schach/figuren";
import { Dran } from "../Teile";
import stil from "./Tandem.module.css";
import { brettname, dranAn, gezaehlt } from "./tandem";
import { Reserve } from "./Reserve";

const UMWANDLUNG = [
  ["D", "Dame"],
  ["T", "Turm"],
  ["L", "Läufer"],
  ["S", "Springer"],
] as const;

/** Figurcode → deutsche Abkürzung, wie der Server sie beim Einsetzen erwartet. */
const DEUTSCH: Record<string, string> = { Q: "D", R: "T", B: "L", N: "S", P: "B" };

/**
 * Tandemschach am Handy: das eigene Brett zum Ziehen, darunter die Reserve
 * zum Einsetzen - erst die Figur antippen, dann das Feld. Das Brett des
 * Partners steht klein daneben, damit man sieht, was bald kommt.
 */
export function TandemSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<TandemSicht>) {
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const [umwandeln, setUmwandeln] = useState<{ von: string; nach: string } | null>(null);
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  const eigenes = sicht.eigenes ?? 0;
  const brett = sicht.bretter[eigenes];
  const partnerBrett = sicht.bretter[1 - eigenes];
  if (!brett || !partnerBrett) return null;
  const weiss = sicht.weiss ?? true;
  const name = (p: number) => namen[p - 1] ?? `Platz ${p}`;
  const partner = weiss ? partnerBrett.schwarz : partnerBrett.weiss;
  const dranHier = dranAn(sicht, brett);
  const dran = dranHier === sitz && !arbeitet;

  // „@S" ist ein Springer aus der Reserve, „e2" eine Figur auf dem Brett.
  const setzt = gewaehlt?.startsWith("@") ? gewaehlt.slice(1) : null;
  const zielListe = setzt
    ? sicht.setzbar[setzt]
    : gewaehlt
      ? sicht.zuege[gewaehlt]
      : undefined;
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
      setGewaehlt(null);
      if (setzt) {
        void sende({ art: "setzen", figur: setzt, nach: feld });
        return;
      }
      const bauer = brett?.felder[feldIndex(aktiv)]?.[1] === "P";
      if (bauer && (feld[1] === "8" || feld[1] === "1")) {
        setUmwandeln({ von: aktiv, nach: feld });
        return;
      }
      void sende({ art: "zug", von: aktiv, nach: feld });
      return;
    }
    setGewaehlt(feld === aktiv ? null : feld);
  }

  const eigeneReserve = sicht.reserven[sitz - 1] ?? [];

  return (
    <div className={schach.spiel}>
      <div className={schach.kopf}>
        <Dran dran={dranHier} sitz={sitz} namen={namen} />
        {dranHier !== null && brett.schach && <p className={schach.schach}>Schach!</p>}
      </div>
      <p className={schach.farbe}>
        Du spielst {weiss ? "Weiß" : "Schwarz"} an {brettname(eigenes)} - mit{" "}
        {name(partner)}
      </p>
      <Schachbrett
        sicht={brett}
        name={brettname(eigenes)}
        weissUnten={weiss}
        onTipp={tippe}
        frei={frei}
        gewaehlt={setzt ? null : aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
      />
      <div role="group" aria-label="Deine Reserve" className={stil.reserve}>
        {eigeneReserve.length === 0 ? (
          <p className={stil.leer}>
            Deine Reserve ist leer - was {name(partner)} schlägt, landet hier.
          </p>
        ) : (
          gezaehlt(eigeneReserve).map(([code, n]) => {
            const kurz = DEUTSCH[code[1] ?? ""] ?? "";
            const kann = dran && !umwandeln && (sicht.setzbar[kurz]?.length ?? 0) > 0;
            return (
              <Druckflaeche
                key={code}
                className={stil.stein}
                aria-label={`${figurName(code).replace(/^\S+ /, "")} einsetzen${n > 1 ? ` (${n})` : ""}`}
                aria-pressed={gewaehlt === `@${kurz}`}
                disabled={!kann}
                onClick={() => setGewaehlt(gewaehlt === `@${kurz}` ? null : `@${kurz}`)}
              >
                <span className={schach.figur} data-farbe={code[0]} aria-hidden="true">
                  {figurZeichen(code)}
                </span>
                {n > 1 && (
                  <span className={stil.anzahl} aria-hidden="true">
                    {n}
                  </span>
                )}
              </Druckflaeche>
            );
          })
        )}
      </div>
      {umwandeln && (
        <div className={schach.umwandlung} role="group" aria-label="Umwandeln in">
          <p>Worin soll sich der Bauer umwandeln?</p>
          <Knopfzeile>
            {UMWANDLUNG.map(([kurz, langname]) => (
              <Knopf
                key={kurz}
                groesse="sm"
                onClick={() => {
                  setUmwandeln(null);
                  void sende({ art: "zug", ...umwandeln, umwandlung: kurz });
                }}
              >
                {langname}
              </Knopf>
            ))}
            <Knopf auspraegung="leise" groesse="sm" onClick={() => setUmwandeln(null)}>
              Doch nicht
            </Knopf>
          </Knopfzeile>
        </div>
      )}
      <p className={schach.fehler} role="alert">
        {fehler}
      </p>
      <section
        className={stil.partner}
        aria-label={`${brettname(1 - eigenes)} mit ${name(partner)}`}
      >
        <p className={stil.titel}>
          {brettname(1 - eigenes)}: {name(partner)} gegen{" "}
          {name(weiss ? partnerBrett.weiss : partnerBrett.schwarz)}
        </p>
        <Schachbrett
          sicht={partnerBrett}
          name={brettname(1 - eigenes)}
          weissUnten={!weiss}
        />
        <Reserve codes={sicht.reserven[partner - 1] ?? []} wer={name(partner)} />
      </section>
    </div>
  );
}

function feldIndex(name: string): number {
  return (Number(name[1]) - 1) * 8 + "abcdefgh".indexOf(name[0] ?? "");
}
