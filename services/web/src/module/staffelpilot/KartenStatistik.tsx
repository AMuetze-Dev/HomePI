import { useState } from "react";

import {
  Abschnitt,
  Etikett,
  Kennzahl,
  Kennzahlen,
  Leerzustand,
  Reihe,
  Saeulen,
  Segmentwahl,
  type Spalte,
  Tabelle,
  Zelle,
} from "../../ui";
import type { Kartenzahl, MannschaftKarten, Saison } from "./api";
import stil from "./Statistik.module.css";
import { Kasten, Wert } from "./StatistikTeile";
import { useGekuerzt } from "./useGekuerzt";
import { alsMonat, alsMonatKurz, jeSpiel, kartenSumme } from "./zahlen";

const SORTIERUNGEN = [
  { wert: "karten", wort: "Meiste Karten" },
  { wert: "schnitt", wort: "Je Spiel" },
  { wert: "fairness", wort: "Fairste" },
] as const;

type Sortierung = (typeof SORTIERUNGEN)[number]["wert"];

const KARTENSPALTEN: Spalte[] = [
  { wort: "Gelb", rechts: true },
  { wort: "Gelb-Rot", rechts: true },
  { wort: "Rot", rechts: true },
];

const REIHEN = [
  { name: "Gelb", farbe: "gelb" },
  { name: "Platzverweise", farbe: "platzverweis" },
] as const;

function saeulenwerte(k: Kartenzahl): number[] {
  return [k.gelb, k.gelbrot + k.rot];
}

function sortiert(zeilen: MannschaftKarten[], nach: Sortierung): MannschaftKarten[] {
  // So kommt die Liste vom Backend: die meisten Karten zuerst.
  if (nach === "karten") return zeilen;
  const schnitt = (z: MannschaftKarten, anzahl: number) => anzahl / Math.max(z.spiele, 1);
  return [...zeilen].sort((a, b) =>
    nach === "schnitt"
      ? schnitt(b, kartenSumme(b)) - schnitt(a, kartenSumme(a))
      : schnitt(a, a.fairness) - schnitt(b, b.fairness),
  );
}

/**
 * Die Karten der Saison.
 *
 * Gewünscht am 30.11.2026, ausgebaut am 25.12.2026. Oben steht, wer beim
 * nächsten Mal fehlt - das ist die Zahl, nach der ein Verein am Telefon
 * fragt, und vorher musste man dafür jede Mannschaft einzeln aufklappen.
 */
export function KartenStatistik({
  saison,
  mannschaften,
}: {
  saison: Saison;
  mannschaften: MannschaftKarten[];
}) {
  const [sortierung, setSortierung] = useState<Sortierung>("karten");
  const [offen, setOffen] = useState<string | null>(null);
  const { sichtbar, knopf } = useGekuerzt(sortiert(mannschaften, sortierung));

  const gesamt = kartenSumme(saison);
  if (gesamt === 0) {
    return (
      <Leerzustand titel="Noch keine Karten erfasst">
        Jeder Prüflauf trägt die Karten der gelesenen Spielberichte ein.
      </Leerzustand>
    );
  }

  const vorgewarnt = mannschaften
    .flatMap((m) =>
      m.spieler
        .filter((s) => s.vorwarnung)
        .map((s) => ({ ...s, mannschaft: m.mannschaft })),
    )
    .sort((a, b) => a.mannschaft.localeCompare(b.mannschaft, "de"));

  return (
    <div className={stil.ansicht}>
      <Kennzahlen beschriftung="Karten im Überblick">
        <Kennzahl wert={gesamt} bezeichnung="Karten" />
        <Kennzahl wert={jeSpiel(gesamt, saison.spiele)} bezeichnung="je Spiel" />
        <Kennzahl
          wert={saison.gelbrot + saison.rot}
          bezeichnung="Platzverweise"
          zusatz={`${saison.gelbrot} Gelb-Rot, ${saison.rot} Rot`}
        />
        <Kennzahl
          wert={saison.ohne_karte}
          bezeichnung="Spiele ohne Karte"
          zusatz={`von ${saison.spiele}`}
        />
      </Kennzahlen>

      <div className={stil.zweispaltig}>
        <div className={stil.spalte}>
          {vorgewarnt.length > 0 && (
            <Abschnitt
              titel="Nächste Gelbe sperrt"
              beiwort={`${vorgewarnt.length} Spieler`}
            >
              <Tabelle
                beschriftung="Nächste Gelbe sperrt"
                raster="minmax(0, 1fr) minmax(0, 1fr)"
              >
                {vorgewarnt.map((s) => (
                  <Reihe key={`${s.mannschaft} ${s.pass_nr || s.person}`}>
                    <Zelle>{s.person}</Zelle>
                    <Zelle leise>{s.mannschaft}</Zelle>
                  </Reihe>
                ))}
              </Tabelle>
            </Abschnitt>
          )}

          <Abschnitt
            titel="Je Mannschaft"
            aktionen={
              <Segmentwahl
                beschriftung="Sortierung"
                optionen={SORTIERUNGEN}
                wert={sortierung}
                beiWahl={setSortierung}
              />
            }
          >
            <Tabelle
              beschriftung="Karten je Mannschaft"
              raster="minmax(0, 1fr) 3.5rem 3rem 4.5rem 3rem 4.5rem 4.5rem"
              spalten={[
                "Mannschaft",
                { wort: "Spiele", rechts: true },
                ...KARTENSPALTEN,
                { wort: "Je Spiel", rechts: true },
                { wort: "Fairness", rechts: true },
              ]}
            >
              {sichtbar.map((z) => (
                <Reihe
                  key={z.mannschaft}
                  onKlick={() => setOffen(offen === z.mannschaft ? null : z.mannschaft)}
                  offen={offen === z.mannschaft}
                  ausklappung={<Spielerliste zeile={z} />}
                >
                  <Zelle>{z.mannschaft}</Zelle>
                  <Zelle rechts leise einheit="Spiele">
                    {z.spiele}
                  </Zelle>
                  <Kartenzellen zahl={z} />
                  <Zelle rechts einheit="je Spiel">
                    {jeSpiel(kartenSumme(z), z.spiele)}
                  </Zelle>
                  <Zelle rechts einheit="Fairnesspunkte">
                    {z.fairness}
                  </Zelle>
                </Reihe>
              ))}
            </Tabelle>
            {knopf}
            <p className={stil.fussnote}>
              Fairness: Gelb 1, Gelb-Rot 3, Rot 5 Punkte. Sortiert wird nach Punkten je
              Spiel, weniger ist fairer.
            </p>
          </Abschnitt>
        </div>

        <div className={stil.spalte}>
          <Kasten titel="Karten je Monat">
            <Saeulen
              beschriftung="Karten je Monat"
              reihen={REIHEN}
              saeulen={saison.monate.map((m) => ({
                kurz: alsMonatKurz(m.monat),
                wort: alsMonat(m.monat),
                werte: saeulenwerte(m),
                zusatz: `${m.spiele} Spiele`,
              }))}
            />
          </Kasten>
          <Kasten titel="Karten nach Spielminute">
            <Saeulen
              beschriftung="Karten nach Spielminute"
              reihen={REIHEN}
              saeulen={saison.abschnitte.map((a) => ({
                kurz: a.wort.replace("-", "–"),
                wort: a.wort.startsWith("ab ")
                  ? `Ab Minute ${a.wort.slice(3)}`
                  : `Minute ${a.wort.replace("-", "–")}`,
                werte: saeulenwerte(a),
              }))}
            />
          </Kasten>
        </div>
      </div>
    </div>
  );
}

function Kartenzellen({ zahl }: { zahl: Kartenzahl }) {
  return (
    <>
      <Zelle rechts einheit="Gelb">
        <Wert>{zahl.gelb}</Wert>
      </Zelle>
      <Zelle rechts einheit="Gelb-Rot">
        <Wert>{zahl.gelbrot}</Wert>
      </Zelle>
      <Zelle rechts einheit="Rot">
        <Wert>{zahl.rot}</Wert>
      </Zelle>
    </>
  );
}

function Spielerliste({ zeile }: { zeile: MannschaftKarten }) {
  return (
    <div className={stil.aufgeklappt}>
      {zeile.spieler.length === 0 ? (
        <p className={stil.fussnote}>Keine Karte in dieser Saison.</p>
      ) : (
        <Tabelle
          beschriftung={`Karten in ${zeile.mannschaft}`}
          raster="minmax(0, 1fr) 3rem 4.5rem 3rem 7rem"
          spalten={[
            "Spieler",
            ...KARTENSPALTEN,
            { wort: "Bis zur Sperre", rechts: true },
          ]}
        >
          {zeile.spieler.map((s) => (
            <Reihe key={s.pass_nr || s.person}>
              <Zelle>{s.person}</Zelle>
              <Kartenzellen zahl={s} />
              <Zelle rechts>
                {s.vorwarnung ? (
                  <Etikett ton="warnung">nächste Gelbe</Etikett>
                ) : (
                  `noch ${5 - s.verwarnungen} Gelbe`
                )}
              </Zelle>
            </Reihe>
          ))}
        </Tabelle>
      )}
    </div>
  );
}
