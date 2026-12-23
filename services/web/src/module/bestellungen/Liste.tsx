import { useState, type ReactNode } from "react";

import type { Produkt, Verkaeufer } from "./api";
import stil from "./Bestellungen.module.css";
import { ZuruecksetzenFrage } from "./Fenster";
import { Kopf } from "./Kopf";
import { Taste } from "./Taste";
import { auswahlText, gewaehlt, mehr, mengeText, weniger } from "./zahl";
import { Ziffernfeld } from "./Ziffernfeld";

interface Props {
  verkaeufer: Verkaeufer;
  onMenge: (produktId: string, menge: number) => void;
  onZurueck: () => void;
  onZugang: () => void;
  onNeu: () => void;
  onBearbeiten: () => void;
  onArchiv: () => void;
  onZuruecksetzen: () => void;
  onPdf: () => void;
  oben?: ReactNode;
}

/** Die Bestellliste eines Verkäufers. */
export function Liste({ verkaeufer, onMenge, oben, ...tun }: Props) {
  const [ziffern, setZiffern] = useState<Produkt | null>(null);
  const [frage, setFrage] = useState(false);
  const anzahl = gewaehlt(verkaeufer.produkte);

  return (
    <div className={stil.seite}>
      <Kopf
        titel={verkaeufer.name}
        unter={
          verkaeufer.kundennummer
            ? `Kundennummer ${verkaeufer.kundennummer}`
            : "Keine Kundennummer hinterlegt"
        }
        onZurueck={tun.onZurueck}
      >
        <Taste taste="zugang" onClick={tun.onZugang}>
          Zugangsdaten
        </Taste>
      </Kopf>
      {oben}

      {verkaeufer.produkte.length === 0 ? (
        <div className={stil.erstes}>
          <p>Hier ist noch kein Produkt.</p>
          <Taste art="haupt" onClick={tun.onNeu}>
            + Produkt
          </Taste>
        </div>
      ) : (
        <div className={stil.produktflaeche}>
          <ul className={stil.produkte} data-spalten="zwei">
            {verkaeufer.produkte.map((p) => (
              <li key={p.id} className={stil.reihe} data-drin={p.menge > 0 || undefined}>
                <div className={stil.produkt}>
                  <strong>{p.name}</strong>
                  <span className={stil.leise}>{p.packung}</span>
                </div>
                <div className={stil.menge}>
                  <Taste
                    zaehlt
                    taste={`minus:${p.id}`}
                    className={stil.schritt}
                    aria-label={`${p.name} weniger`}
                    disabled={p.menge <= 0}
                    onClick={() => onMenge(p.id, weniger(p.menge))}
                  >
                    −
                  </Taste>
                  <Taste
                    taste={`zahl:${p.id}`}
                    className={stil.zahl}
                    data-null={p.menge === 0 || undefined}
                    aria-label={`${p.name}: ${mengeText(p.menge)}, Menge eintippen`}
                    onClick={() => setZiffern(p)}
                  >
                    {mengeText(p.menge)}
                  </Taste>
                  <Taste
                    zaehlt
                    taste={`plus:${p.id}`}
                    className={stil.schritt}
                    aria-label={`${p.name} mehr`}
                    onClick={() => onMenge(p.id, mehr(p.menge))}
                  >
                    +
                  </Taste>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className={stil.werkzeuge}>
        <Taste taste="produkt-neu" onClick={tun.onNeu}>
          + Produkt
        </Taste>
        <Taste taste="bearbeiten" onClick={tun.onBearbeiten}>
          Liste bearbeiten
        </Taste>
        <Taste taste="archiv" onClick={tun.onArchiv}>
          Letzte Bestellungen
        </Taste>
      </div>

      <footer className={stil.fuss}>
        <Taste taste="leeren" disabled={anzahl === 0} onClick={() => setFrage(true)}>
          Zurücksetzen
        </Taste>
        <span className={stil.stand}>{auswahlText(anzahl)}</span>
        <Taste taste="pdf" art="haupt" disabled={anzahl === 0} onClick={tun.onPdf}>
          Bestellung als PDF
        </Taste>
      </footer>

      {ziffern && (
        <Ziffernfeld
          produkt={ziffern}
          onAbbrechen={() => setZiffern(null)}
          onFertig={(menge) => {
            onMenge(ziffern.id, menge);
            setZiffern(null);
          }}
        />
      )}
      {frage && (
        <ZuruecksetzenFrage
          verkaeufer={verkaeufer.name}
          onNein={() => setFrage(false)}
          onJa={() => {
            setFrage(false);
            tun.onZuruecksetzen();
          }}
        />
      )}
    </div>
  );
}
