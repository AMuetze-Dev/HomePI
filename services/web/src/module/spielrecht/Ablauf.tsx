import { Hinweis, Statuspunkt } from "../../ui";
import type { Auftrag, Pruefdienst } from "./api";
import stil from "./SpielrechtSeite.module.css";

const SCHRITTE: Record<Auftrag["art"], { bis: number; wort: string }[]> = {
  pruefung: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 85, wort: "Aufstellung aus DFBnet holen" },
    { bis: 95, wort: "Regeln anwenden" },
    { bis: 100, wort: "Fertig" },
  ],
  gegner: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 85, wort: "Aufstellung des Gegners holen" },
    { bis: 95, wort: "Regeln anwenden" },
    { bis: 100, wort: "Fertig" },
  ],
  kader: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 95, wort: "Spielerliste und Einsätze holen" },
    { bis: 100, wort: "Fertig" },
  ],
  simulation: [{ bis: 100, wort: "Regeln anwenden" }],
  spiele: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 90, wort: "Spiele suchen" },
    { bis: 100, wort: "Fertig" },
  ],
};

export function Ablauf({
  auftrag,
  pruefdienst,
}: {
  auftrag: Auftrag;
  pruefdienst: Pruefdienst;
}) {
  const schritte = SCHRITTE[auftrag.art];
  return (
    <div className={stil.stapelEng}>
      <div
        className={stil.balken}
        role="progressbar"
        aria-label="Fortschritt"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={auftrag.fortschritt}
      >
        <div
          className={stil.balkenFuellung}
          style={{
            transform: `scaleX(${Math.min(100, Math.max(0, auftrag.fortschritt)) / 100})`,
          }}
        />
      </div>
      <ol className={stil.schritte} aria-label="Ablauf">
        {schritte.map((s, i) => {
          const vorher = i === 0 ? 0 : (schritte[i - 1]?.bis ?? 0);
          const erledigt = auftrag.fortschritt >= s.bis;
          const aktiv = !erledigt && auftrag.fortschritt >= vorher;
          return (
            <li key={s.wort} className={aktiv ? stil.schrittAktiv : stil.schritt}>
              <Statuspunkt
                ton={erledigt ? "gut" : aktiv ? "akzent" : "neutral"}
                laedt={aktiv}
              />
              <span>{s.wort}</span>
            </li>
          );
        })}
      </ol>
      {auftrag.schritt && (
        <p className={stil.leise} aria-live="polite">
          {auftrag.schritt}
        </p>
      )}
      {auftrag.zustand === "angefordert" && pruefdienst !== "bereit" && (
        <Hinweis ton="warnung">
          {pruefdienst === "fehlt"
            ? "Auf diesem HomePI ist kein Prüfdienst eingerichtet - der Auftrag wird nicht abgeholt."
            : "Der Prüfdienst hat sich seit über einer Minute nicht gemeldet. Läuft sein Container?"}
        </Hinweis>
      )}
    </div>
  );
}
