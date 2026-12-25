import {
  Abschnitt,
  Anteile,
  Kennzahl,
  Kennzahlen,
  Leerzustand,
  Reihe,
  Saeulen,
  Tabelle,
  Zelle,
} from "../../ui";
import type { Partie, Saison } from "./api";
import stil from "./Statistik.module.css";
import { Kasten, Wert } from "./StatistikTeile";
import { useGekuerzt } from "./useGekuerzt";
import { alsMonat, alsMonatKurz, eineStelle, jeSpiel, kartenSumme } from "./zahlen";

function paarung(p: Partie): string {
  return `${p.heim} – ${p.gast}`;
}

/** Was auf dem Platz passiert ist: Ausgang, Tore, Staffeln nebeneinander. */
export function SpieleStatistik({ saison }: { saison: Saison }) {
  const { sichtbar, knopf } = useGekuerzt(saison.mannschaften);

  if (saison.mit_ergebnis === 0) {
    return (
      <Leerzustand titel="Noch kein Ergebnis">
        Ergebnisse kommen mit den Spielberichten aus dem Prüflauf.
      </Leerzustand>
    );
  }

  return (
    <div className={stil.ansicht}>
      <Kennzahlen beschriftung="Spiele im Überblick">
        <Kennzahl wert={saison.spiele} bezeichnung="Spiele" />
        <Kennzahl
          wert={jeSpiel(saison.tore, saison.mit_ergebnis)}
          bezeichnung="Tore je Spiel"
          zusatz={`${saison.tore} insgesamt`}
        />
        {saison.torreichstes && (
          <Kennzahl
            wert={saison.torreichstes.ergebnis}
            bezeichnung="Meiste Tore"
            zusatz={paarung(saison.torreichstes)}
          />
        )}
        {saison.hoechster_sieg && (
          <Kennzahl
            wert={saison.hoechster_sieg.ergebnis}
            bezeichnung="Höchster Sieg"
            zusatz={paarung(saison.hoechster_sieg)}
          />
        )}
      </Kennzahlen>

      <div className={stil.zweispaltig}>
        <div className={stil.spalte}>
          {saison.staffeln.length > 1 && (
            <Abschnitt titel="Staffeln im Vergleich">
              <Tabelle
                beschriftung="Staffeln im Vergleich"
                raster="minmax(0, 1fr) 4rem 6.5rem 7rem 5rem"
                spalten={[
                  "Staffel",
                  { wort: "Spiele", rechts: true },
                  { wort: "Tore/Spiel", rechts: true },
                  { wort: "Karten/Spiel", rechts: true },
                  { wort: "Befunde", rechts: true },
                ]}
              >
                {saison.staffeln.map((z) => (
                  <Reihe key={z.staffel}>
                    <Zelle>{z.staffel}</Zelle>
                    <Zelle rechts leise einheit="Spiele">
                      {z.spiele}
                    </Zelle>
                    <Zelle rechts einheit="Tore je Spiel">
                      {jeSpiel(z.tore, z.mit_ergebnis)}
                    </Zelle>
                    <Zelle rechts einheit="Karten je Spiel">
                      {jeSpiel(kartenSumme(z), z.spiele)}
                    </Zelle>
                    <Zelle rechts einheit="Befunde">
                      <Wert>{z.befunde}</Wert>
                    </Zelle>
                  </Reihe>
                ))}
              </Tabelle>
            </Abschnitt>
          )}

          <Abschnitt titel="Tore je Mannschaft">
            <Tabelle
              beschriftung="Tore je Mannschaft"
              raster="minmax(0, 1fr) 4rem 4rem 6rem 6rem"
              spalten={[
                "Mannschaft",
                { wort: "Spiele", rechts: true },
                { wort: "Tore", rechts: true },
                { wort: "Gegentore", rechts: true },
                { wort: "Tore/Spiel", rechts: true },
              ]}
            >
              {sichtbar.map((m) => (
                <Reihe key={m.mannschaft}>
                  <Zelle>{m.mannschaft}</Zelle>
                  <Zelle rechts leise einheit="Spiele">
                    {m.spiele}
                  </Zelle>
                  <Zelle rechts einheit="Tore">
                    <Wert>{m.tore}</Wert>
                  </Zelle>
                  <Zelle rechts einheit="Gegentore">
                    <Wert>{m.gegentore}</Wert>
                  </Zelle>
                  <Zelle rechts einheit="Tore je Spiel">
                    {jeSpiel(m.tore, m.spiele)}
                  </Zelle>
                </Reihe>
              ))}
            </Tabelle>
            {knopf}
          </Abschnitt>
        </div>

        <div className={stil.spalte}>
          <Kasten titel="Ausgang">
            <Anteile
              beschriftung="Ausgang der Spiele"
              stuecke={[
                { name: "Heimsiege", wert: saison.heimsiege, farbe: "eins" },
                { name: "Unentschieden", wert: saison.remis, farbe: "neutral" },
                { name: "Auswärtssiege", wert: saison.auswaertssiege, farbe: "zwei" },
              ]}
            />
          </Kasten>
          <Kasten titel="Tore je Spiel, nach Monat">
            <Saeulen
              beschriftung="Tore je Spiel nach Monat"
              reihen={[{ name: "Tore je Spiel", farbe: "akzent" }]}
              format={eineStelle}
              saeulen={saison.monate.map((m) => ({
                kurz: alsMonatKurz(m.monat),
                wort: alsMonat(m.monat),
                werte: [m.mit_ergebnis > 0 ? m.tore / m.mit_ergebnis : 0],
                zusatz: `${m.spiele} Spiele`,
              }))}
            />
          </Kasten>
        </div>
      </div>
    </div>
  );
}
