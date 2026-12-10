import type { ReactNode } from "react";

import type { Verkaeufer } from "./api";
import stil from "./Bestellungen.module.css";
import { Taste } from "./Taste";
import { auswahlText, gewaehlt } from "./zahl";

interface Props {
  verkaeufer: Verkaeufer[];
  onOeffnen: (id: string) => void;
  onNeu: () => void;
  onEinlesen: () => void;
  onAnleitung: () => void;
  /** Meldungen und „Rückgängig" über der Liste. */
  oben?: ReactNode;
}

export function Start({
  verkaeufer,
  onOeffnen,
  onNeu,
  onEinlesen,
  onAnleitung,
  oben,
}: Props) {
  const leer = verkaeufer.length === 0;
  return (
    <div className={stil.seite}>
      <header className={stil.kopf}>
        <h1 className={stil.titel}>
          {leer ? "Noch kein Verkäufer" : "Bei wem bestellen?"}
        </h1>
        {!leer && (
          <Taste taste="verkaeufer-neu" onClick={onNeu}>
            + Verkäufer
          </Taste>
        )}
      </header>
      {oben}
      {leer ? (
        <div className={stil.erstes}>
          <p>Lies deine Excel-Liste ein oder lege den ersten Verkäufer von Hand an.</p>
          <Taste art="haupt" onClick={onEinlesen}>
            Excel-Liste einlesen
          </Taste>
          <Taste onClick={onNeu}>+ Verkäufer</Taste>
        </div>
      ) : (
        <ul className={stil.kacheln}>
          {verkaeufer.map((v) => {
            const anzahl = gewaehlt(v.produkte);
            return (
              <li key={v.id}>
                <Taste
                  taste={`verkaeufer:${v.id}`}
                  className={stil.kachel}
                  data-drin={anzahl > 0 || undefined}
                  onClick={() => onOeffnen(v.id)}
                >
                  <strong>{v.name}</strong>
                  <span className={stil.leise}>{auswahlText(anzahl)}</span>
                </Taste>
              </li>
            );
          })}
        </ul>
      )}
      <div className={stil.werkzeuge}>
        {!leer && (
          <Taste taste="einlesen" onClick={onEinlesen}>
            Excel-Liste einlesen
          </Taste>
        )}
        <Taste taste="anleitung" onClick={onAnleitung}>
          Anleitung
        </Taste>
      </div>
    </div>
  );
}
