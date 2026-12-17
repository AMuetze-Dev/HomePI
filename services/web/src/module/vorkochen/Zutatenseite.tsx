import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useDarf } from "../../anmeldung/kontext";
import {
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Schalter,
  Tafel,
} from "../../ui";
import * as api from "./api";
import type { Lebensmittel, Zutat } from "./api";
import { euro, meldung } from "./darstellung";
import { ID } from "./gemeinsam";
import stil from "./VorkochenSeite.module.css";

const QUELLE: Record<Lebensmittel["quelle"], string> = {
  bls: "BLS",
  off: "Open Food Facts",
  hand: "Packung",
};

/** Was zuerst Aufmerksamkeit braucht: ohne Nährwerte, dann ohne Preis. */
function rang(z: Zutat): number {
  if (!z.lebensmittel && !z.vorrat) return 0;
  if (z.preis_je_kg === null && !z.vorrat) return 1;
  if (!z.geprueft) return 2;
  return 3;
}

export function Zutatenseite() {
  const [zutaten, setZutaten] = useState<Zutat[] | null>(null);
  const [fehler, setFehler] = useState("");
  const [suche, setSuche] = useState("");
  const darf = useDarf(ID, "nutzer");

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setZutaten(await api.ladeZutaten(signal));
    } catch (f) {
      if (!signal?.aborted) setFehler(meldung(f));
    }
  }, []);

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    return () => abbruch.abort();
  }, [laden]);

  const ersetze = (neu: Zutat) =>
    setZutaten((alt) => alt?.map((z) => (z.id === neu.id ? neu : z)) ?? null);

  const sichtbar = (zutaten ?? [])
    .filter((z) => z.name.toLowerCase().includes(suche.trim().toLowerCase()))
    .sort((a, b) => rang(a) - rang(b) || a.name.localeCompare(b.name, "de"));
  const ohnePreis = (zutaten ?? []).filter(
    (z) => z.preis_je_kg === null && !z.vorrat,
  ).length;

  return (
    <Tafel
      titel="Zutaten"
      beiwort={zutaten && ohnePreis > 0 ? `${ohnePreis} ohne Preis` : undefined}
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      <p className={stil.leise}>
        Mit Packungsgröße und Preis rechnet die Woche ihre Kosten und kauft ganze
        Packungen. Die Nährwerte sind geschätzt, bis ihr sie bestätigt.
      </p>
      <Feld
        beschriftung="Suchen"
        type="search"
        value={suche}
        onChange={(e) => setSuche(e.target.value)}
      />

      {zutaten === null ? (
        <div role="status" aria-label="Zutaten werden geladen">
          <Platzhalter hoehe="12rem" />
        </div>
      ) : zutaten.length === 0 ? (
        <Leerzustand titel="Noch keine Zutaten">
          Zutaten entstehen mit den Rezepten. Sobald es welche gibt, tragt ihr hier ein,
          was eine Packung kostet.
        </Leerzustand>
      ) : (
        <ul className={stil.zeilen}>
          {sichtbar.map((z) => (
            <ZutatZeile key={z.id} zutat={z} darf={darf} ersetze={ersetze} />
          ))}
        </ul>
      )}
    </Tafel>
  );
}

function ZutatZeile({
  zutat,
  darf,
  ersetze,
}: {
  zutat: Zutat;
  darf: boolean;
  ersetze: (z: Zutat) => void;
}) {
  const [packung, setPackung] = useState(zutat.packung_g ? String(zutat.packung_g) : "");
  const [preis, setPreis] = useState(
    zutat.packung_preis !== null ? String(zutat.packung_preis).replace(".", ",") : "",
  );
  const [netto, setNetto] = useState(zutat.preis_netto);
  const [vorrat, setVorrat] = useState(zutat.vorrat);
  const [fehler, setFehler] = useState("");
  const [gespeichert, setGespeichert] = useState(false);

  async function aendere(daten: Parameters<typeof api.aendereZutat>[1]) {
    setFehler("");
    setGespeichert(false);
    try {
      ersetze(await api.aendereZutat(zutat.id, daten));
      setGespeichert(true);
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  async function speichern(e: FormEvent) {
    e.preventDefault();
    const g = packung.trim() ? Number(packung) : null;
    const p = preis.trim() ? Number(preis.replace(",", ".")) : null;
    if ((g !== null && !(g > 0)) || (p !== null && !(p >= 0))) {
      setFehler("Packung in Gramm, Preis in Euro - zum Beispiel 2000 und 9,99.");
      return;
    }
    await aendere({ packung_g: g, packung_preis: p, preis_netto: netto, vorrat });
  }

  const lm = zutat.lebensmittel;
  return (
    <li className={stil.idee}>
      <details className={stil.ausklapp}>
        <summary>
          <span className={stil.zeilenname}>{zutat.name}</span>
          <span className={stil.leise}>
            {" "}
            ·{" "}
            {zutat.preis_je_kg !== null
              ? `${euro(zutat.preis_je_kg)}/kg`
              : zutat.vorrat
                ? "Vorrat"
                : "ohne Preis"}
          </span>
          {!lm && !zutat.vorrat && <Etikett ton="fehler">Nährwerte fehlen</Etikett>}
          {lm && !zutat.geprueft && <Etikett>geschätzt</Etikett>}
        </summary>

        <p className={stil.leise}>
          {lm
            ? `${QUELLE[lm.quelle]}: ${lm.name}${lm.naehrwerte ? ` - je 100 g ${Math.round(lm.naehrwerte.kcal)} kcal, ${lm.naehrwerte.eiweiss} g Eiweiß, ${lm.naehrwerte.fett} g Fett, ${lm.naehrwerte.kh} g Kohlenhydrate` : ""}`
            : zutat.vorrat
              ? "Ohne Nährwerte. Als Vorrat in kleinen Mengen zählt sie mit null - für Gewürze passt das."
              : "Ohne Nährwerte haben die Rezepte damit keine Kalorien und kein Eiweiß. Sucht unten nach dem Namen oder dem Strichcode."}
          {zutat.rezepte > 0 &&
            ` · in ${zutat.rezepte} Rezept${zutat.rezepte === 1 ? "" : "en"}`}
        </p>

        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}

        {darf && (
          <>
            <form className={stil.formular} onSubmit={(e) => void speichern(e)}>
              <div className={stil.raster}>
                <Feld
                  beschriftung="Packung (g)"
                  inputMode="numeric"
                  value={packung}
                  onChange={(e) => setPackung(e.target.value)}
                />
                <Feld
                  beschriftung="Preis (€)"
                  inputMode="decimal"
                  value={preis}
                  onChange={(e) => setPreis(e.target.value)}
                />
              </div>
              <Schalter
                beschriftung="Preis ohne Mehrwertsteuer (Großmarkt)"
                an={netto}
                beiWechsel={setNetto}
              />
              <Schalter
                beschriftung="Vorrat - nicht jede Woche kaufen"
                an={vorrat}
                beiWechsel={setVorrat}
              />
              <div className={stil.handlung}>
                <Knopf auspraegung="sekundaer" type="submit">
                  Speichern
                </Knopf>
                {lm && !zutat.geprueft && (
                  <Knopf
                    auspraegung="leise"
                    type="button"
                    onClick={() => void aendere({ lebensmittel: lm.code })}
                  >
                    Nährwerte stimmen
                  </Knopf>
                )}
                {gespeichert && (
                  <span className={stil.leise} role="status">
                    Gespeichert
                  </span>
                )}
              </div>
            </form>
            <Zuordnung
              zutat={zutat}
              waehle={(code) => void aendere({ lebensmittel: code })}
            />
          </>
        )}
      </details>
    </li>
  );
}

function Zuordnung({ zutat, waehle }: { zutat: Zutat; waehle: (code: string) => void }) {
  const [frage, setFrage] = useState(zutat.name);
  const [treffer, setTreffer] = useState<Lebensmittel[] | null>(null);
  const [fehler, setFehler] = useState("");
  const [sucht, setSucht] = useState(false);

  async function suche(e: FormEvent) {
    e.preventDefault();
    setFehler("");
    setSucht(true);
    try {
      const text = frage.trim();
      // Ein Strichcode geht an Open Food Facts, alles andere an die eigene Liste.
      setTreffer(
        /^\d{12,13}$/.test(text)
          ? [await api.holeProdukt(text)]
          : await api.sucheLebensmittel(text),
      );
    } catch (f) {
      setFehler(meldung(f));
      setTreffer(null);
    } finally {
      setSucht(false);
    }
  }

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => void suche(e)}
      aria-label={`Nährwerte für ${zutat.name}`}
    >
      <div className={stil.suchzeile}>
        <Feld
          beschriftung="Andere Nährwerte"
          hinweis="Name oder Strichcode von der Packung"
          value={frage}
          minLength={2}
          onChange={(e) => setFrage(e.target.value)}
        />
        <Knopf auspraegung="leise" type="submit" disabled={sucht}>
          Suchen
        </Knopf>
      </div>
      {fehler && <Hinweis ton="warnung">{fehler}</Hinweis>}
      {treffer && treffer.length === 0 && <p className={stil.leise}>Nichts gefunden.</p>}
      {treffer && treffer.length > 0 && (
        <ul className={stil.zeilen}>
          {treffer.map((t) => (
            <li key={t.code} className={stil.zeile}>
              <span className={stil.zeilenname}>
                {t.name}
                <span className={stil.leise}>
                  {" "}
                  · {QUELLE[t.quelle]}
                  {t.naehrwerte &&
                    ` · ${Math.round(t.naehrwerte.kcal)} kcal, ${t.naehrwerte.eiweiss} g Eiweiß`}
                </span>
              </span>
              <Knopf
                groesse="sm"
                auspraegung="sekundaer"
                type="button"
                onClick={() => {
                  waehle(t.code);
                  setTreffer(null);
                }}
              >
                Nehmen
              </Knopf>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}
