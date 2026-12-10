import { useState, type ReactNode } from "react";

import type { Produkt, ProduktEingabe, Verkaeufer } from "./api";
import stil from "./Bestellungen.module.css";
import { EingabeFenster } from "./EingabeFenster";
import { Rueckfrage } from "./Fenster";
import { Kopf } from "./Kopf";
import { Taste } from "./Taste";

export function ProduktFenster({
  verkaeufer,
  produkt,
  onSpeichern,
  schliessen,
}: {
  verkaeufer: Verkaeufer;
  /** Fehlt bei einem neuen Produkt. */
  produkt?: Produkt | undefined;
  onSpeichern: (daten: ProduktEingabe) => Promise<unknown>;
  schliessen: () => void;
}) {
  const packungen = [...new Set(verkaeufer.produkte.map((p) => p.packung))].filter(
    Boolean,
  );
  return (
    <EingabeFenster
      titel={produkt ? "Produkt ändern" : "Neues Produkt"}
      angaben={[
        {
          id: "name",
          beschriftung: "Produkt",
          wert: produkt?.name ?? "",
          pflicht: true,
        },
        {
          id: "packung",
          beschriftung: "Verpackungsgröße",
          wert: produkt?.packung ?? "",
          hoechstens: 100,
          vorschlaege: packungen.slice(0, 8),
        },
      ]}
      onSpeichern={(w) => onSpeichern({ name: w.name ?? "", packung: w.packung ?? "" })}
      schliessen={schliessen}
    />
  );
}

/** Hier - und nur hier - lässt sich etwas entfernen: Beim Bestellen soll kein
 *  solcher Knopf neben dem Finger liegen. */
export function Bearbeiten({
  verkaeufer,
  oben,
  onFertig,
  onNeu,
  onAendern,
  onEntfernen,
  onUmbenennen,
  onVerkaeuferEntfernen,
}: {
  verkaeufer: Verkaeufer;
  oben?: ReactNode;
  onFertig: () => void;
  onNeu: () => void;
  onAendern: (produkt: Produkt, daten: ProduktEingabe) => Promise<unknown>;
  onEntfernen: (produkt: Produkt) => void;
  onUmbenennen: (name: string) => Promise<unknown>;
  onVerkaeuferEntfernen: () => void;
}) {
  const [aendern, setAendern] = useState<Produkt | null>(null);
  const [umbenennen, setUmbenennen] = useState(false);
  const [frage, setFrage] = useState(false);

  return (
    <div className={stil.seite}>
      <Kopf titel="Liste bearbeiten" unter={verkaeufer.name} onZurueck={onFertig} />
      {oben}
      <ul className={stil.produkte}>
        {verkaeufer.produkte.map((p) => (
          <li key={p.id} className={stil.reihe}>
            <div className={stil.produkt}>
              <strong>{p.name}</strong>
              <span className={stil.leise}>{p.packung}</span>
            </div>
            <div className={stil.menge}>
              <Taste aria-label={`${p.name} ändern`} onClick={() => setAendern(p)}>
                Ändern
              </Taste>
              <Taste
                art="gefahr"
                aria-label={`${p.name} entfernen`}
                onClick={() => onEntfernen(p)}
              >
                Entfernen
              </Taste>
            </div>
          </li>
        ))}
      </ul>
      <div className={stil.werkzeuge}>
        <Taste onClick={onNeu}>+ Produkt</Taste>
        <Taste onClick={() => setUmbenennen(true)}>Verkäufer umbenennen</Taste>
        <Taste art="gefahr" onClick={() => setFrage(true)}>
          Verkäufer entfernen
        </Taste>
      </div>

      {aendern && (
        <ProduktFenster
          verkaeufer={verkaeufer}
          produkt={aendern}
          onSpeichern={(daten) => onAendern(aendern, daten)}
          schliessen={() => setAendern(null)}
        />
      )}
      {umbenennen && (
        <EingabeFenster
          titel="Verkäufer umbenennen"
          angaben={[
            { id: "name", beschriftung: "Name", wert: verkaeufer.name, pflicht: true },
          ]}
          onSpeichern={(w) => onUmbenennen(w.name ?? "")}
          schliessen={() => setUmbenennen(false)}
        />
      )}
      {frage && (
        <Rueckfrage
          titel={`${verkaeufer.name} entfernen?`}
          ja="Ja, entfernen"
          onNein={() => setFrage(false)}
          onJa={() => {
            setFrage(false);
            onVerkaeuferEntfernen();
          }}
        >
          Alte Bestellungen bleiben erhalten. Du kannst es danach rückgängig machen.
        </Rueckfrage>
      )}
    </div>
  );
}
