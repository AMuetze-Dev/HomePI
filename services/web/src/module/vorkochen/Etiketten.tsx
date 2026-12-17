import { useState } from "react";

import { Hinweis, Knopf, KnopfVerweis } from "../../ui";
import * as api from "./api";
import { JE_BLATT } from "./api";
import { meldung } from "./darstellung";
import stil from "./VorkochenSeite.module.css";

interface Props {
  anzahl: number;
  /** Ein Drucker ist eingetragen. */
  drucker: boolean;
  darf: boolean;
  drucken: () => Promise<api.Druck>;
  pdf: string;
}

function blaetter(n: number): string {
  const b = Math.ceil(n / JE_BLATT);
  return b === 1 ? "1 Blatt A4" : `${b} Blatt A4`;
}

/**
 * QR-Etiketten für die Dosen: drucken, wenn der Pi einen Drucker kennt,
 * sonst als PDF. Beides zeigt dieselben Etiketten.
 */
export function Etiketten({ anzahl, drucker, darf, drucken, pdf }: Props) {
  const [lauf, setLauf] = useState<"ruht" | "druckt" | "gedruckt">("ruht");
  const [fehler, setFehler] = useState("");

  async function los() {
    setFehler("");
    setLauf("druckt");
    try {
      await drucken();
      setLauf("gedruckt");
    } catch (f) {
      setFehler(meldung(f));
      setLauf("ruht");
    }
  }

  return (
    <div className={stil.stapel}>
      <p className={stil.leise}>
        {anzahl === 1 ? "1 Etikett" : `${anzahl} Etiketten`} · {blaetter(anzahl)} · Ein
        Scan zeigt die Nährwerte.
      </p>
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      {lauf === "gedruckt" && (
        <Hinweis ton="gut">Ist beim Drucker. Ausschneiden und aufkleben.</Hinweis>
      )}
      <div className={stil.handlung}>
        {drucker && darf && (
          <Knopf
            auspraegung="primaer"
            disabled={lauf === "druckt"}
            onClick={() => void los()}
          >
            {lauf === "druckt"
              ? "Wird gesendet …"
              : lauf === "gedruckt"
                ? "Noch einmal drucken"
                : "Etiketten drucken"}
          </Knopf>
        )}
        <KnopfVerweis
          auspraegung={drucker && darf ? "leise" : "sekundaer"}
          href={pdf}
          target="_blank"
          rel="noopener"
        >
          Als PDF
        </KnopfVerweis>
      </div>
      {!drucker && darf && (
        <p className={stil.leise}>
          Mit einem Drucker in den Einstellungen druckt der Pi die Etiketten selbst.
        </p>
      )}
    </div>
  );
}
