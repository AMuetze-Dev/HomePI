import { useEffect, useState } from "react";

import { meldung } from "../../api/client";
import { Hinweis, Platzhalter } from "../../ui";
import * as api from "./api";
import stil from "./Bestellungen.module.css";
import { Kopf } from "./Kopf";
import { Taste } from "./Taste";
import { datumText } from "./zahl";

export function Archiv({
  verkaeufer,
  onZurueck,
  onOeffnen,
}: {
  verkaeufer: api.Verkaeufer;
  onZurueck: () => void;
  onOeffnen: (bestellungId: string) => void;
}) {
  const [bestellungen, setBestellungen] = useState<api.BestellungKurz[] | null>(null);
  const [fehler, setFehler] = useState("");

  useEffect(() => {
    const steuerung = new AbortController();
    api
      .ladeArchiv(verkaeufer.id, steuerung.signal)
      .then(setBestellungen)
      .catch((e: unknown) => {
        if (!steuerung.signal.aborted) setFehler(meldung(e));
      });
    return () => steuerung.abort();
  }, [verkaeufer.id]);

  return (
    <div className={stil.seite}>
      <Kopf titel="Letzte Bestellungen" unter={verkaeufer.name} onZurueck={onZurueck} />
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      {!fehler && !bestellungen && (
        <div role="status" aria-label="Wird geladen">
          <Platzhalter hoehe="12rem" />
        </div>
      )}
      {bestellungen?.length === 0 && (
        <div className={stil.erstes}>
          <p>Noch keine. Jede Bestellung steht hier, sobald ihr PDF erzeugt wurde.</p>
        </div>
      )}
      {bestellungen && bestellungen.length > 0 && (
        <ul className={stil.kacheln}>
          {bestellungen.map((b) => (
            <li key={b.id}>
              <Taste className={stil.kachel} onClick={() => onOeffnen(b.id)}>
                <strong>{datumText(b.datum)}</strong>
                <span className={stil.leise}>
                  {b.anzahl === 1 ? "1 Produkt" : `${b.anzahl} Produkte`}
                </span>
              </Taste>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
