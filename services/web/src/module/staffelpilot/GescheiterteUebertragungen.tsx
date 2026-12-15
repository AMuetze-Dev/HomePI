import { useState } from "react";

import { Knopf, KnopfVerweis } from "../../ui";
import type { GescheiterteUebertragung, UebertragungAktion } from "./api";
import { alsDatum } from "./datum";
import stil from "./StaffelpilotSeite.module.css";

const AKTION_WORT: Record<UebertragungAktion, string> = {
  prueferfreigabe: "Prüferfreigabe",
  fallanlage: "Fallanlage",
};

/**
 * Was nicht in DFBnet ankam, je Spiel mit Grund und Weg dorthin.
 *
 * „Selbst geprüft“ gibt es nur an der Freigabe: ein ausgefallenes Spiel lässt
 * sich in DFBnet nicht freigeben, und ohne den Knopf bliebe der Fehler für
 * immer stehen. Einer selbst angelegten Fallanlage fehlte das Aktenzeichen.
 */
export function GescheiterteUebertragungen({
  zeilen,
  onSelbstGeprueft,
}: {
  zeilen: GescheiterteUebertragung[];
  onSelbstGeprueft: (id: string) => Promise<void>;
}) {
  return (
    <ul className={stil.gescheiterte} aria-label="Gescheiterte Übertragungen">
      {zeilen.map((u) => (
        <Zeile key={u.id} u={u} onSelbstGeprueft={onSelbstGeprueft} />
      ))}
    </ul>
  );
}

function Zeile({
  u,
  onSelbstGeprueft,
}: {
  u: GescheiterteUebertragung;
  onSelbstGeprueft: (id: string) => Promise<void>;
}) {
  const [laeuft, setLaeuft] = useState(false);
  const paarung = `${u.heim} – ${u.gast}`;

  async function bestaetigen() {
    setLaeuft(true);
    await onSelbstGeprueft(u.id);
    setLaeuft(false);
  }

  return (
    <li className={stil.gescheitert}>
      <h3 className={stil.gescheitertTitel}>{paarung}</h3>
      <p className={stil.vorgangHinweis}>
        {alsDatum(u.datum)} · {u.staffel} · {AKTION_WORT[u.aktion]}, {u.versuche}{" "}
        {u.versuche === 1 ? "Versuch" : "Versuche"}
      </p>
      <p className={stil.gescheitertGrund}>{u.grund}</p>

      <div className={stil.knoepfe}>
        <KnopfVerweis
          groesse="sm"
          href={u.dfbnet_adresse}
          target="_blank"
          rel="noreferrer"
          aria-label={`${paarung} in DFBnet öffnen`}
        >
          In DFBnet öffnen
        </KnopfVerweis>
        {u.aktion === "prueferfreigabe" && (
          <Knopf
            groesse="sm"
            auspraegung="sekundaer"
            disabled={laeuft}
            aria-label={`${paarung} selbst geprüft`}
            onClick={() => void bestaetigen()}
          >
            Selbst geprüft
          </Knopf>
        )}
      </div>

      {u.einzelheiten && (
        <details className={`${stil.saetze} ${stil.ohneLinie}`}>
          <summary className={stil.saetzeKopf}>
            <span aria-hidden="true" className={stil.saetzePfeil}>
              ▸
            </span>
            Technische Einzelheiten
          </summary>
          <p className={stil.einzelheiten}>{u.einzelheiten}</p>
        </details>
      )}
    </li>
  );
}
