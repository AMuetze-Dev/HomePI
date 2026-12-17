import { useState } from "react";

import { Feld, Karte, Knopf, Leerzustand, Reihe, Tabelle, Zelle } from "../../ui";
import type { Art, Aufnahme, Knopf as GeraeteKnopf, Symbol, SymbolEingabe } from "./api";
import { Auswahl, Hoerprobe, Rueckfrage } from "./bausteine";
import stil from "./KinderzimmerSeite.module.css";
import { ARTEN, FARBEN, FORMEN, wortFuer } from "./texte";

interface Props {
  symbole: readonly Symbol[];
  aufnahmen: readonly Aufnahme[];
  knoepfe: readonly GeraeteKnopf[];
  darfAendern: boolean;
  /** Von außen gesteuert, damit der Knopf im Tafelkopf das Formular öffnet. */
  formular: SymbolEingabe | null;
  bearbeitet: Symbol | null;
  onFormular: (werte: SymbolEingabe | null, symbol?: Symbol | null) => void;
  onSpeichern: (werte: SymbolEingabe, id: string | null) => Promise<boolean>;
  onEntfernen: (symbol: Symbol) => void;
}

const OHNE = "";

/**
 * Die Plättchen für die Knöpfe: Bild vorn, Metall hinten, per Magnet
 * austauschbar.
 *
 * Hier steht nur, welches Bild welches Geräusch macht. Auf welchem Knopf es
 * gerade klebt, gehört zu den Knöpfen und steht deshalb in den
 * Einstellungen - dort lässt es sich auch neu mischen.
 */
export function SymboleTafel({
  symbole,
  aufnahmen,
  knoepfe,
  darfAendern,
  formular,
  bearbeitet,
  onFormular,
  onSpeichern,
  onEntfernen,
}: Props) {
  const [offen, setOffen] = useState<string | null>(null);
  const [frage, setFrage] = useState(false);
  const titel = new Map(aufnahmen.map((a) => [a.id, a.titel]));
  const knopfVon = new Map(
    knoepfe.filter((k) => k.symbol !== null).map((k) => [k.symbol, k.nummer]),
  );

  function klappe(id: string) {
    setFrage(false);
    setOffen(offen === id ? null : id);
  }

  return (
    <>
      {formular && (
        <Symbolformular
          key={bearbeitet?.id ?? "neu"}
          anfang={formular}
          bearbeitet={bearbeitet}
          aufnahmen={aufnahmen}
          onAbbrechen={() => onFormular(null)}
          onSpeichern={onSpeichern}
        />
      )}

      {symbole.length === 0 ? (
        <Leerzustand titel="Noch kein Symbol">
          Ein Symbol ist ein Plättchen für einen Knopf, etwa die Kuh. Legt es hier mit
          seinem Geräusch an und wählt danach unter „Einstellungen“, auf welchem Knopf es
          klebt.
        </Leerzustand>
      ) : (
        <Tabelle
          beschriftung="Symbole"
          raster="1.4fr 1fr 1.6fr 1fr"
          spalten={["Symbol", "Art", "Geräusch", "Klebt auf"]}
        >
          {symbole.map((symbol) => {
            const knopf = knopfVon.get(symbol.id);
            return (
              <Reihe
                key={symbol.id}
                onKlick={() => klappe(symbol.id)}
                offen={offen === symbol.id}
                ausklappung={
                  darfAendern && (
                    <div className={stil.ausklappung}>
                      {frage ? (
                        <Rueckfrage
                          frage={`„${symbol.name}“ entfernen? Das Geräusch bleibt unter „Aufnahmen“ erhalten.`}
                          bestaetigung="Ja, entfernen"
                          onJa={() => {
                            setFrage(false);
                            onEntfernen(symbol);
                          }}
                          onNein={() => setFrage(false)}
                        />
                      ) : (
                        <div className={stil.handlungen}>
                          <Knopf groesse="sm" onClick={() => onFormular(symbol, symbol)}>
                            „{symbol.name}“ ändern
                          </Knopf>
                          <Knopf
                            groesse="sm"
                            auspraegung="leise"
                            onClick={() => setFrage(true)}
                          >
                            „{symbol.name}“ entfernen …
                          </Knopf>
                        </div>
                      )}
                    </div>
                  )
                }
              >
                <Zelle>{symbol.name}</Zelle>
                <Zelle leise>{wortFuer(ARTEN, symbol.art)}</Zelle>
                <Zelle leise>
                  {symbol.klang === null ? "keins" : (titel.get(symbol.klang) ?? "?")}
                </Zelle>
                <Zelle leise>
                  {knopf === undefined ? "keinem Knopf" : `Knopf ${knopf}`}
                </Zelle>
              </Reihe>
            );
          })}
        </Tabelle>
      )}
    </>
  );
}

function Symbolformular({
  anfang,
  bearbeitet,
  aufnahmen,
  onAbbrechen,
  onSpeichern,
}: {
  anfang: SymbolEingabe;
  bearbeitet: Symbol | null;
  aufnahmen: readonly Aufnahme[];
  onAbbrechen: () => void;
  onSpeichern: (werte: SymbolEingabe, id: string | null) => Promise<boolean>;
}) {
  const [werte, setWerte] = useState<SymbolEingabe>(anfang);
  const [laeuft, setLaeuft] = useState(false);

  function setze<F extends keyof SymbolEingabe>(feld: F, wert: SymbolEingabe[F]) {
    setWerte((vorher) => ({ ...vorher, [feld]: wert }));
  }

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (laeuft) return;
    setLaeuft(true);
    // Schlägt es fehl, bleibt das Formular mit allen Eingaben stehen.
    const { name, art, farbe, form, menge, klang } = werte;
    await onSpeichern({ name, art, farbe, form, menge, klang }, bearbeitet?.id ?? null);
    setLaeuft(false);
  }

  // Geräusche zuerst - sie sind es fast immer. Eine Stimme bleibt wählbar,
  // falls jemand "Die Kuh macht muh" lieber selbst sagt.
  const klaenge: (readonly [string, string])[] = [
    [OHNE, "keins"],
    ...aufnahmen.filter((a) => a.art === "klang").map((a) => [a.id, a.titel] as const),
    ...aufnahmen
      .filter((a) => a.art === "stimme")
      .map((a) => [a.id, `${a.titel} (Stimme)`] as const),
  ];

  return (
    <Karte>
      <form onSubmit={(e) => void absenden(e)} className={stil.formular}>
        <div className={stil.zweispaltig}>
          <Feld
            beschriftung="Name"
            value={werte.name}
            onChange={(e) => setze("name", e.target.value)}
            placeholder="Kuh"
            autoComplete="off"
          />
          <Auswahl
            beschriftung="Art"
            wert={werte.art}
            optionen={ARTEN}
            beiWahl={(w: Art) => setze("art", w)}
          />
        </div>
        <div className={stil.klangwahl}>
          <Auswahl
            beschriftung="Geräusch beim Drücken"
            wert={werte.klang ?? OHNE}
            optionen={klaenge}
            beiWahl={(w) => setze("klang", w === OHNE ? null : w)}
          />
          <Hoerprobe aufnahme={werte.klang} was="Geräusch des Symbols" />
        </div>
        <p className={stil.nebensache}>
          Für spätere Spiele: Farbe, Form und Menge auf dem Bild. Für „Licht und Klang“
          braucht es sie noch nicht.
        </p>
        <div className={stil.zweispaltig}>
          <Auswahl
            beschriftung="Farbe"
            wert={werte.farbe ?? OHNE}
            optionen={[[OHNE, "keine"], ...FARBEN]}
            beiWahl={(w) => setze("farbe", w === OHNE ? null : w)}
          />
          <Auswahl
            beschriftung="Form"
            wert={werte.form ?? OHNE}
            optionen={[[OHNE, "keine"], ...FORMEN]}
            beiWahl={(w) => setze("form", w === OHNE ? null : w)}
          />
          <Feld
            beschriftung="Menge (Punkte)"
            type="number"
            min={1}
            max={10}
            value={werte.menge ?? ""}
            onChange={(e) =>
              setze("menge", e.target.value === "" ? null : Number(e.target.value))
            }
          />
        </div>
        <div className={stil.formularfuss}>
          <Knopf auspraegung="leise" onClick={onAbbrechen}>
            Abbrechen
          </Knopf>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={werte.name.trim() === "" || laeuft}
          >
            {laeuft
              ? "Wird gespeichert …"
              : bearbeitet
                ? "Änderung speichern"
                : "Plättchen anlegen"}
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}
