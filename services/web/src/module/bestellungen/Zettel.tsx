import { useEffect, useState, type ReactNode } from "react";

import { meldung } from "../../api/client";
import { Hinweis, Platzhalter } from "../../ui";
import * as api from "./api";
import stil from "./Bestellungen.module.css";
import { ZuruecksetzenFrage } from "./Fenster";
import { Kopf } from "./Kopf";
import { PdfBlatt } from "./PdfBlatt";
import { Taste, TasteVerweis } from "./Taste";
import { datumText } from "./zahl";

/** Der Zettel mit seiner Fußleiste. Auch die Einführung zeigt ihn so. */
export function ZettelAnsicht({
  url,
  unter,
  onZurueck,
  kopf,
  oben,
  children,
}: {
  url: string;
  unter?: string;
  onZurueck: () => void;
  kopf?: ReactNode;
  oben?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className={stil.seite}>
      <Kopf titel="Bestellung als PDF" unter={unter} onZurueck={onZurueck}>
        {kopf}
      </Kopf>
      {oben}
      <PdfBlatt url={url} />
      <footer className={stil.fuss}>{children}</footer>
    </div>
  );
}

/** Eine Bestellung: gerade erzeugt oder aus den letzten. */
export function Bestellzettel({
  bestellungId,
  oben,
  onZurueck,
  onZuruecksetzen,
  onUebernehmen,
}: {
  bestellungId: string;
  oben?: ReactNode;
  onZurueck: (verkaeuferId: string | null) => void;
  onZuruecksetzen: (verkaeuferId: string) => void;
  onUebernehmen: (bestellung: api.Bestellung) => void;
}) {
  const [bestellung, setBestellung] = useState<api.Bestellung | null>(null);
  const [fehler, setFehler] = useState("");
  const [frage, setFrage] = useState(false);

  useEffect(() => {
    const steuerung = new AbortController();
    api
      .ladeBestellung(bestellungId, steuerung.signal)
      .then(setBestellung)
      .catch((e: unknown) => {
        if (!steuerung.signal.aborted) setFehler(meldung(e));
      });
    return () => steuerung.abort();
  }, [bestellungId]);

  const zurueck = () => onZurueck(bestellung?.verkaeufer_id ?? null);

  if (!bestellung) {
    return (
      <div className={stil.seite}>
        <Kopf titel="Bestellung als PDF" onZurueck={zurueck} />
        {fehler ? (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        ) : (
          <div role="status" aria-label="Wird geladen">
            <Platzhalter hoehe="24rem" />
          </div>
        )}
      </div>
    );
  }

  const url = api.zettelAdresse(bestellung.id);
  return (
    <>
      <ZettelAnsicht
        url={url}
        unter={`${bestellung.verkaeufer}, ${datumText(bestellung.datum)}`}
        onZurueck={zurueck}
        kopf={<TasteVerweis href={url}>Speichern / Drucken</TasteVerweis>}
        oben={oben}
      >
        {bestellung.offen ? (
          <>
            <Taste onClick={zurueck}>Noch etwas ändern</Taste>
            <Taste art="haupt" onClick={() => setFrage(true)}>
              Bestellt, zurücksetzen
            </Taste>
          </>
        ) : (
          bestellung.verkaeufer_aktiv && (
            <Taste art="haupt" onClick={() => onUebernehmen(bestellung)}>
              Mengen übernehmen
            </Taste>
          )
        )}
      </ZettelAnsicht>
      {frage && (
        <ZuruecksetzenFrage
          verkaeufer={bestellung.verkaeufer}
          onNein={() => setFrage(false)}
          onJa={() => {
            setFrage(false);
            onZuruecksetzen(bestellung.verkaeufer_id);
          }}
        />
      )}
    </>
  );
}
