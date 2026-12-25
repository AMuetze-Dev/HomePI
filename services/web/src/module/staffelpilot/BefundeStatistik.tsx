import { Kennzahl, Kennzahlen, Leerzustand, Saeulen } from "../../ui";
import type { Auswertung, Posten } from "./api";
import { BefundeListe } from "./BefundeTafel";
import stil from "./Statistik.module.css";
import { Kasten } from "./StatistikTeile";
import { useGekuerzt } from "./useGekuerzt";
import { alsMonat, alsMonatKurz } from "./zahlen";

const SCHWERE_WORT: Record<string, string> = {
  kritisch: "kritisch",
  warnung: "Warnung",
  hinweis: "Hinweis",
};

/** Nur die Schwere hat eine eigene Farbe. */
const SCHWERE_BALKEN: Record<string, string | undefined> = {
  kritisch: stil.balkenFehler,
  warnung: stil.balkenWarnung,
};

/** Was der Prüfung aufgefallen ist - gezählt, und auf Wunsch einzeln. */
export function BefundeStatistik({
  werte,
  regelnamen,
  staffelId,
}: {
  werte: Auswertung;
  /** Schlüssel → Name. „yellow_red_card" ist kein Wort für eine Rangliste. */
  regelnamen: Record<string, string>;
  staffelId: string;
}) {
  return (
    <div className={stil.ansicht}>
      <Kennzahlen beschriftung="Befunde im Überblick">
        <Kennzahl
          wert={werte.ohne_befund}
          bezeichnung="Spiele ohne Befund"
          zusatz={`von ${werte.spiele}`}
        />
        <Kennzahl wert={werte.befunde} bezeichnung="Befunde" />
        <Kennzahl wert={werte.offen} bezeichnung="noch offen" />
        <Kennzahl
          wert={werte.abgehakt}
          bezeichnung="Spiele abgehakt"
          zusatz={`von ${werte.spiele}`}
        />
      </Kennzahlen>

      {werte.befunde === 0 ? (
        <Leerzustand titel="Keine Befunde">
          Bei keinem der geprüften Spiele ist etwas aufgefallen.
        </Leerzustand>
      ) : (
        <>
          <div className={stil.raster}>
            <div className={stil.kartenspalte}>
              <Rangliste
                titel="Nach Schwere"
                posten={werte.nach_schwere}
                name={(p) => SCHWERE_WORT[p] ?? p}
                balken={SCHWERE_BALKEN}
              />
              <Rangliste
                titel="Nach Regel"
                posten={werte.nach_regel}
                name={(p) => regelnamen[p] ?? p}
              />
            </div>
            <div className={stil.kartenspalte}>
              <Kasten titel="Im Verlauf">
                <Saeulen
                  beschriftung="Im Verlauf"
                  reihen={[{ name: "Befunde", farbe: "akzent" }]}
                  saeulen={werte.nach_monat.map((p) => ({
                    kurz: alsMonatKurz(p.name),
                    wort: alsMonat(p.name),
                    werte: [p.anzahl],
                    zusatz: `${p.offen} offen`,
                  }))}
                />
              </Kasten>
              <Rangliste titel="Nach Mannschaft" posten={werte.nach_mannschaft} />
            </div>
          </div>

          {/* Die Zahlen sagen „wie oft“; wer wissen will „welche“, klappt
              die Liste auf. */}
          <BefundeListe staffelId={staffelId || undefined} />
        </>
      )}
    </div>
  );
}

function Rangliste({
  titel,
  posten,
  name = (wert) => wert,
  balken = {},
}: {
  titel: string;
  posten: Posten[];
  name?: (wert: string) => string;
  balken?: Record<string, string | undefined>;
}) {
  const { sichtbar, knopf } = useGekuerzt(posten);
  if (posten.length === 0) return null;
  // Der längste Balken ist voll, der Rest im Verhältnis dazu. Gegen die
  // Gesamtzahl wäre bei zwanzig Regeln jeder Balken ein Strich.
  const groesster = Math.max(...posten.map((p) => p.anzahl), 1);

  return (
    <Kasten titel={titel}>
      <ul className={stil.rang} aria-label={titel}>
        {sichtbar.map((p) => (
          <li key={p.name}>
            <span className={stil.rangName}>{name(p.name)}</span>
            <span className={stil.rangZahl}>
              {p.offen > 0 && <span className={stil.rangOffen}>{p.offen} offen · </span>}
              <span>{p.anzahl}</span>
            </span>
            <span className={stil.bahn} aria-hidden="true">
              {p.anzahl > 0 && (
                <span
                  className={balken[p.name] ?? stil.balkenNeutral}
                  style={{ width: `${(p.anzahl / groesster) * 100}%` }}
                />
              )}
            </span>
          </li>
        ))}
      </ul>
      {knopf}
    </Kasten>
  );
}
