import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { Hinweis, Leerzustand } from "../../ui";
import type { Flussbild, Knoten, Knotenart } from "./api";
import { alsEuro, alsZahl } from "./geld";
import stil from "./HaushaltsbuchSeite.module.css";
import { baueFlussbild, type Platz, type Textmass } from "./sankey";

/** Ein Rand oben und unten, damit nichts an der Kante klebt. */
const RAND = 10;
/** Bis gemessen ist - und dort, wo es nichts zu messen gibt. */
const BREITE_UNGEMESSEN = 1040;

/** Summe, Rest und Fehlbetrag sagen schon mit ihrem Namen, was sie sind. */
const WORT: Partial<Record<Knotenart, string>> = {
  einnahme: "Einnahme",
  kategorie: "Kategorie",
  posten: "Posten",
};

function inWorten(knoten: Knoten): string {
  const wort = WORT[knoten.art];
  return wort ? `${wort} ${knoten.beschriftung}` : knoten.beschriftung;
}

/**
 * Das Flussbild - ein Sankey, von Hand gezeichnet.
 *
 * Es ist die eine Ansicht, die jemand versteht, ohne dieses Artefakt zu
 * kennen: links kommt Geld herein, in der Mitte steht, wie viel es zusammen
 * ist, rechts geht es weg. Wer davon welchen Teil zahlt, steht mit Absicht
 * nicht darin: Zwei Personen, die sich alles teilen, ergaben zwei Bänder je
 * Posten und damit ein Knäuel.
 */
export function FlussTafel({ bild }: { bild: Flussbild }) {
  if (bild.knoten.length === 0) {
    return (
      <Leerzustand titel="Noch nichts zu zeigen">
        Sobald unter <strong>Posten</strong> ein Einkommen und eine Ausgabe stehen,
        zeichnet diese Seite, wohin das Geld läuft.
      </Leerzustand>
    );
  }
  return <Bild bild={bild} />;
}

function Bild({ bild }: { bild: Flussbild }) {
  const [huelle, breite, textbreite] = useMass();
  const aufbau = useMemo(
    () => baueFlussbild(bild, breite, textbreite),
    [bild, breite, textbreite],
  );
  const hoehe = aufbau.hoehe + RAND * 2;

  return (
    <>
      <Fehlbetrag bild={bild} />

      <div className={stil.flussbild} ref={huelle}>
        <svg
          width={aufbau.breite}
          height={hoehe}
          viewBox={`0 0 ${aufbau.breite} ${hoehe}`}
          role="img"
          aria-label="Geldfluss eines Monats: alle Einnahmen, ihre Summe, die Kategorien und die einzelnen Posten"
        >
          <g transform={`translate(0 ${RAND})`}>
            {aufbau.baender.map((band) => (
              <path
                key={band.id}
                className={`${stil.band} ${
                  stil[`band_${band.nach.art === "summe" ? band.von.art : band.nach.art}`]
                }`}
                d={band.pfad}
              >
                <title>
                  {band.von.beschriftung} → {band.nach.beschriftung}:{" "}
                  {alsEuro(String(band.wert))}
                </title>
              </path>
            ))}

            {aufbau.plaetze.map((platz) => (
              <rect
                key={platz.id}
                className={stil[`knoten_${platz.knoten.art}`]}
                x={platz.x}
                y={platz.y}
                width={aufbau.balken}
                height={platz.hoehe}
                rx={Math.min(2, platz.hoehe / 2)}
              >
                <title>
                  {platz.knoten.beschriftung}: {alsEuro(String(platz.wert))}
                </title>
              </rect>
            ))}

            {/* Alle Namen zuletzt: Sonst läge das nächste Band über ihnen. */}
            {aufbau.plaetze.map((platz) => (
              <Name key={platz.id} platz={platz} />
            ))}
          </g>
        </svg>
      </div>

      <p className={stil.legende}>
        Von links nach rechts: jede Einnahme, ihre Summe, die Kategorien, die einzelnen
        Posten. Alle Beträge sind Monatsbeträge — was jährlich abgebucht wird, steht hier
        mit seiner monatlichen Rücklage. Wer wie viel davon zahlt, steht im{" "}
        <Link to="/modul/haushaltsbuch/uebersicht">Monatsplan</Link>.
      </p>

      {/* Das Bild selbst ist für einen Screenreader eine Fläche. Die Tabelle
          sagt dasselbe in Worten und steht deshalb hier, nicht als Ersatz
          irgendwo anders. In einer Hülle, weil eine Tabelle sich nicht auf
          1 px verkleinern lässt: Unsichtbar schob sie die Seite am Telefon
          trotzdem in die Breite. */}
      <div className="nur-vorlesen">
        <table>
          <caption>Geldfluss in Zahlen</caption>
          <thead>
            <tr>
              <th scope="col">von</th>
              <th scope="col">nach</th>
              <th scope="col">Betrag im Monat</th>
            </tr>
          </thead>
          <tbody>
            {aufbau.baender.map((band) => (
              <tr key={band.id}>
                <td>{inWorten(band.von)}</td>
                <td>{inWorten(band.nach)}</td>
                <td>{alsEuro(String(band.wert))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Name({ platz }: { platz: Platz }) {
  const { text, knoten } = platz;
  const betrag = alsEuro(String(platz.wert));

  return (
    <text
      className={`${stil.knotenname} ${knoten.art === "summe" ? stil.summenname : ""}`}
      x={text.x}
      // Zweizeilig sitzt die Mitte zwischen den Zeilen, also eine halbe höher.
      y={text.zweizeilig && knoten.art !== "summe" ? text.y - 6 : text.y}
      textAnchor={text.anker}
      dominantBaseline="middle"
    >
      {text.name}
      {text.zweizeilig ? (
        <tspan className={stil.knotenwert} x={text.x} dy="13">
          {betrag}
        </tspan>
      ) : (
        <tspan className={stil.knotenwert} dx="6">
          {betrag}
        </tspan>
      )}
    </text>
  );
}

/** Ein roter Balken allein sagt es nicht jedem - der Satz schon. */
function Fehlbetrag({ bild }: { bild: Flussbild }) {
  const fehlt = bild.knoten.find((k) => k.art === "fehlbetrag");
  const summe = bild.knoten.find((k) => k.art === "summe");
  if (!fehlt || !summe) return null;

  const einnahmen = alsZahl(summe.betrag) - alsZahl(fehlt.betrag);
  return (
    <Hinweis ton="warnung">
      Im Monat fehlen {alsEuro(fehlt.betrag)}: {alsEuro(String(einnahmen))} kommen herein,{" "}
      {alsEuro(summe.betrag)} gehen hinaus.
    </Hinweis>
  );
}

/**
 * Wie breit das Bild werden darf, und wie breit die Schrift darin ist.
 *
 * Gemessen vor dem ersten Malen, damit es nicht erst in der falschen Breite
 * aufblitzt.
 */
function useMass() {
  const huelle = useRef<HTMLDivElement>(null);
  const [breite, setBreite] = useState(BREITE_UNGEMESSEN);
  const [textbreite, setTextbreite] = useState<Textmass>();

  useLayoutEffect(() => {
    const element = huelle.current;
    if (!element) return;
    // ResizeObserver fehlt nur dort, wo auch nichts gezeichnet wird.
    if (typeof ResizeObserver === "undefined") return;

    const stift = document.createElement("canvas").getContext("2d");
    if (stift) {
      stift.font = `11px ${getComputedStyle(element).fontFamily}`;
      setTextbreite(() => (text: string) => stift.measureText(text).width);
    }

    const messen = () => {
      const neu = Math.floor(element.clientWidth);
      if (neu > 0) setBreite(neu);
    };
    messen();
    const beobachter = new ResizeObserver(messen);
    beobachter.observe(element);
    return () => beobachter.disconnect();
  }, []);

  return [huelle, breite, textbreite] as const;
}
