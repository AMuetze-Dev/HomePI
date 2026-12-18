import { useCallback, useEffect, useState, type ReactNode } from "react";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Schalter,
  Segmentwahl,
} from "../../ui";
import {
  ladeAnsicht,
  ladeBuchungen,
  ladeMonat,
  ladeVorschlaege,
  setzeAnsicht,
  type Ansicht,
  type Ansichtsart,
  type Buchung,
  type KategorieStand,
  type Monatsstand,
  type Vorschlag,
} from "./api";
import { datum, euro, kurzdatum, STATUSWORT, ZUORDNUNGSWORT } from "./anzeige";
import {
  JahrAnsicht,
  Kennzahl,
  StatistikAnsicht,
  Vorschlaege,
  type Tun,
} from "./Auswertung";
import { Freigabehinweis } from "./Bank";
import stil from "./Buchungen.module.css";
import type { Daten, Zeitraum } from "./daten";
import { alsProzent, monatswort } from "./geld";
import { Verwaltend, WeiterZu } from "./nurLesen";

const ANSICHTEN = [
  { wert: "einfach", wort: "Einfach" },
  { wert: "detailliert", wort: "Detailliert" },
] as const;

type Bereich = "monat" | "jahr" | "statistik";

const BEREICHE = [
  { wert: "monat", wort: "Monat" },
  { wert: "jahr", wort: "Jahr" },
  { wert: "statistik", wort: "Statistik" },
] as const;

type Stand =
  | { phase: "laedt" }
  | {
      phase: "fertig";
      stand: Monatsstand;
      buchungen: Buchung[];
      vorschlaege: Vorschlag[];
    }
  | { phase: "fehler"; nachricht: string };

interface Props {
  zeitraum: Zeitraum;
  daten: Daten;
  aktion: Tun;
}

/**
 * Der Stand des Monats aus echten Buchungen - in zwei Tiefen.
 *
 * Einfach: drei Sätze und ein Balken je Kategorie. Für den kurzen Blick am
 * Telefon, ohne dass man wissen muss, was eine Prognose ist.
 * Detailliert: dieselben Zahlen als Kennzahlen, Budgets mit Hochrechnung,
 * feste Posten und jede Buchung mit dem Grund ihrer Zuordnung.
 *
 * Die Ansicht und der Zahlenschalter gehören dem Benutzer, nicht dem
 * Haushalt: Wer "einfach" gewählt hat, bekommt das auf jedem Gerät wieder.
 * Ausgeblendete Zahlen fragt die Fläche beim Server gar nicht erst an.
 */
export function UeberblickTafel({ zeitraum, daten, aktion }: Props) {
  const [ansicht, setAnsicht] = useState<Ansicht | null>(null);
  // Nicht gemerkt: Monat, Jahr und Statistik sind Blickrichtungen, keine Vorliebe.
  const [bereich, setBereich] = useState<Bereich>("monat");
  const [stand, setStand] = useState<Stand>({ phase: "laedt" });
  const [fehler, setFehler] = useState("");

  useEffect(() => {
    const abbruch = new AbortController();
    ladeAnsicht(abbruch.signal)
      .then(setAnsicht)
      .catch((grund: unknown) => {
        if (abbruch.signal.aborted) return;
        setStand({ phase: "fehler", nachricht: meldung(grund) });
      });
    return () => abbruch.abort();
  }, []);

  const laden = useCallback(
    async (fuer: Ansicht, signal: AbortSignal) => {
      try {
        const [monat, buchungen, vorschlaege] = await Promise.all([
          ladeMonat(zeitraum, fuer.zahlen, signal),
          fuer.ansicht === "detailliert"
            ? ladeBuchungen(zeitraum, fuer.zahlen, signal)
            : Promise.resolve([]),
          ladeVorschlaege(fuer.zahlen, signal),
        ]);
        setStand({ phase: "fertig", stand: monat, buchungen, vorschlaege });
      } catch (grund) {
        if (signal.aborted) return;
        setStand({ phase: "fehler", nachricht: meldung(grund) });
      }
    },
    [zeitraum],
  );

  useEffect(() => {
    if (ansicht === null) return;
    const abbruch = new AbortController();
    void laden(ansicht, abbruch.signal);
    return () => abbruch.abort();
  }, [ansicht, laden]);

  /** Wie die Hülle - und danach lädt auch der Überblick neu. */
  const tun: Tun = async (was) => {
    const geklappt = await aktion(was);
    if (geklappt && ansicht) await laden(ansicht, new AbortController().signal);
    return geklappt;
  };

  function aendern(neu: Partial<Ansicht>) {
    setFehler("");
    setAnsicht((alt) => (alt ? { ...alt, ...neu } : alt));
    // Gemerkt wird nebenher: Die Fläche wechselt sofort, und wenn das
    // Speichern scheitert, gilt die Wahl eben nur bis zum Neuladen.
    setzeAnsicht(neu).catch((grund: unknown) => setFehler(meldung(grund)));
  }

  return (
    <div className={stil.flaeche}>
      {ansicht && (
        <div className={stil.werkzeug}>
          <Segmentwahl<Ansichtsart>
            beschriftung="Ansicht"
            optionen={ANSICHTEN}
            wert={ansicht.ansicht}
            beiWahl={(wert) => aendern({ ansicht: wert })}
          />
          <div className={stil.schalterzeile}>
            <Schalter
              beschriftung="Zahlen ausblenden"
              an={!ansicht.zahlen}
              beiWechsel={(an) => aendern({ zahlen: !an })}
            />
            <span aria-hidden="true">Zahlen ausblenden</span>
          </div>
        </div>
      )}

      {ansicht?.ansicht === "detailliert" && (
        <div className={stil.bereichswahl}>
          <Segmentwahl<Bereich>
            beschriftung="Bereich"
            optionen={BEREICHE}
            wert={bereich}
            beiWahl={setBereich}
          />
        </div>
      )}

      {fehler && <Hinweis ton="warnung">{fehler}</Hinweis>}

      <Freigabehinweis />

      {ansicht?.ansicht === "detailliert" && bereich === "jahr" && (
        <JahrAnsicht jahr={zeitraum.jahr} zahlen={ansicht.zahlen} />
      )}

      {ansicht?.ansicht === "detailliert" && bereich === "statistik" && (
        <StatistikAnsicht zahlen={ansicht.zahlen} />
      )}

      {(ansicht?.ansicht !== "detailliert" || bereich === "monat") && (
        <Monatsflaeche
          stand={stand}
          ansicht={ansicht}
          zeitraum={zeitraum}
          daten={daten}
          tun={tun}
          zuDetailliert={() => aendern({ ansicht: "detailliert" })}
        />
      )}
    </div>
  );
}

function Monatsflaeche({
  stand,
  ansicht,
  zeitraum,
  daten,
  tun,
  zuDetailliert,
}: {
  stand: Stand;
  ansicht: Ansicht | null;
  zeitraum: Zeitraum;
  daten: Daten;
  tun: Tun;
  zuDetailliert: () => void;
}) {
  return (
    <>
      {stand.phase === "laedt" && (
        <div className={stil.laden} role="status" aria-label="Überblick wird geladen">
          <Platzhalter breite="100%" hoehe="7rem" />
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      )}

      {stand.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {stand.nachricht}
        </Hinweis>
      )}

      {stand.phase === "fertig" && !stand.stand.hat_buchungen && (
        <Leerzustand
          titel={`Noch keine Buchungen für ${monatswort(zeitraum.monat)} ${zeitraum.jahr}`}
          aktion={
            <Verwaltend>
              <WeiterZu bereich="buchungen">Kontoauszug einlesen</WeiterZu>
            </Verwaltend>
          }
        >
          Lies einen Kontoauszug ein - als CSV aus dem Onlinebanking oder als camt.053.
          Dann steht hier, wie viel vom Monat schon ausgegeben ist und was noch kommt.
        </Leerzustand>
      )}

      {stand.phase === "fertig" &&
        stand.stand.hat_buchungen &&
        ansicht?.ansicht === "detailliert" && (
          <Detailliert stand={stand.stand} buchungen={stand.buchungen} daten={daten}>
            <Vorschlaege
              vorschlaege={stand.vorschlaege}
              zahlen={ansicht.zahlen}
              daten={daten}
              tun={tun}
            />
          </Detailliert>
        )}

      {stand.phase === "fertig" &&
        !stand.stand.hat_buchungen &&
        ansicht?.ansicht === "detailliert" && (
          <Vorschlaege
            vorschlaege={stand.vorschlaege}
            zahlen={ansicht.zahlen}
            daten={daten}
            tun={tun}
          />
        )}

      {stand.phase === "fertig" &&
        stand.stand.hat_buchungen &&
        ansicht?.ansicht !== "detailliert" && <Einfach stand={stand.stand} />}

      {stand.phase === "fertig" &&
        ansicht?.ansicht !== "detailliert" &&
        stand.vorschlaege.length > 0 && (
          <Hinweis beschriftung="Vorschläge">
            {stand.vorschlaege.length === 1
              ? "Die Buchungen legen eine Änderung an den festen Posten nahe."
              : `Die Buchungen legen ${stand.vorschlaege.length} Änderungen an den festen Posten nahe.`}{" "}
            <Knopf auspraegung="sekundaer" groesse="sm" onClick={zuDetailliert}>
              Ansehen
            </Knopf>
          </Hinweis>
        )}
    </>
  );
}

// ------------------------------------------------------------------ Einfach

function Einfach({ stand }: { stand: Monatsstand }) {
  const abgebucht = stand.feste.filter((f) => f.status !== "offen");
  const ausstehend = stand.feste.filter((f) => f.status === "offen");
  // Alles mit Budget oder Ausgaben - auch was noch ohne Kategorie ist.
  const mitBudget = stand.kategorien;

  return (
    <>
      <Karte>
        <div className={stil.held}>
          <p className={stil.heldsatz}>
            <Alltagssatz stand={stand} />
          </p>
          <Fortschritt stand={stand} />
          <p className={stil.lage}>{lagesatz(stand.kategorien)}</p>
        </div>
      </Karte>

      <div className={stil.zweispaltig}>
        <Abschnitt titel="Wofür">
          {mitBudget.length === 0 ? (
            <p className={stil.leise}>
              Noch kein Budget gesetzt. Unter Buchungen lässt sich je Kategorie eins
              eintragen.
            </p>
          ) : (
            <ul className={stil.balkenliste} aria-label="Kategorien">
              {mitBudget.map((k) => (
                <Kategoriebalken
                  key={k.kategorie_id ?? "ohne"}
                  kategorie={k}
                  zahlen={stand.zahlen}
                />
              ))}
            </ul>
          )}
        </Abschnitt>

        <Abschnitt titel="Feste Kosten">
          <p className={stil.satz}>
            {abgebucht.length} von {stand.feste.length} festen Posten abgebucht.
          </p>
          {ausstehend.length > 0 && (
            <ul className={stil.kurzliste} aria-label="Noch nicht abgebucht">
              {ausstehend.map((f) => (
                <li key={f.posten_id}>
                  <span>{f.name}</span>
                  <span className={stil.leise}>
                    {f.tag ? `zum ${f.tag}.` : "im Monat"}
                    {stand.zahlen && ` · ${euro(f.plan)}`}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {stand.zahlen && stand.frei_prognose !== null && (
            <p className={stil.satz}>
              Bleibt voraussichtlich: <strong>{euro(stand.frei_prognose)}</strong>
            </p>
          )}
        </Abschnitt>
      </div>

      <OffeneBuchungen anzahl={stand.offene_buchungen} />
    </>
  );
}

function Alltagssatz({ stand }: { stand: Monatsstand }) {
  if (!stand.zahlen) {
    return stand.alltag_anteil === null ? (
      <>Für den Alltag ist noch kein Budget gesetzt.</>
    ) : (
      <>
        <strong>{stand.alltag_anteil} %</strong> des Alltagsbudgets ausgegeben
      </>
    );
  }
  if (stand.alltag_anteil === null) {
    return (
      <>
        <strong>{euro(stand.alltag_ist)}</strong> für den Alltag ausgegeben
      </>
    );
  }
  return (
    <>
      <strong>{euro(stand.alltag_ist)}</strong> von {euro(stand.alltag_budget)} für den
      Alltag ausgegeben
    </>
  );
}

/** Zwei Längen übereinander: wie viel vom Monat vorbei ist, wie viel vom Geld. */
function Fortschritt({ stand }: { stand: Monatsstand }) {
  const anteil = stand.alltag_anteil;
  return (
    <div className={stil.fortschritt}>
      <div
        className={stil.bahn}
        role="meter"
        aria-label="Alltagsbudget ausgegeben"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.min(anteil ?? 0, 100)}
      >
        <span
          className={
            anteil !== null && anteil > 100 ? stil.fuellungDrueber : stil.fuellung
          }
          style={{ width: `${Math.min(anteil ?? 0, 100)}%` }}
        />
        <span
          className={stil.heute}
          style={{ left: `${stand.fortschritt}%` }}
          aria-hidden="true"
        />
      </div>
      <p className={stil.leise}>
        Tag {stand.tag} von {stand.tage}
        {anteil !== null &&
          ` · ${anteil} % ausgegeben, ${stand.fortschritt} % des Monats vorbei`}
      </p>
    </div>
  );
}

function lagesatz(kategorien: KategorieStand[]): string {
  const drueber = kategorien.filter((k) => k.status === "drueber").map((k) => k.name);
  if (drueber.length > 0) return `Drüber: ${drueber.join(", ")}.`;
  const zuegig = kategorien.filter((k) => k.status === "zuegig").map((k) => k.name);
  if (zuegig.length > 0)
    return `Läuft zügig: ${zuegig.join(", ")}. Der Rest ist im Rahmen.`;
  return "Alles im Rahmen.";
}

function Kategoriebalken({
  kategorie: k,
  zahlen,
}: {
  kategorie: KategorieStand;
  zahlen: boolean;
}) {
  const breite = Math.min(k.anteil ?? 0, 100);
  return (
    <li className={stil.balkenzeile} aria-label={k.name}>
      <div className={stil.balkenkopf}>
        <span className={stil.name}>{k.name}</span>
        <span className={stil.leise}>
          {zahlen &&
            (k.budget === null
              ? `${euro(k.ist)} · `
              : `${euro(k.ist)} von ${euro(k.budget)} · `)}
          {k.anteil !== null && `${k.anteil} % · `}
          <span className={stil[`status_${k.status}`]}>{STATUSWORT[k.status]}</span>
        </span>
      </div>
      <div className={stil.bahnDuenn} aria-hidden="true">
        <span
          className={k.status === "drueber" ? stil.fuellungDrueber : stil.fuellung}
          style={{ width: `${breite}%` }}
        />
      </div>
    </li>
  );
}

function OffeneBuchungen({ anzahl }: { anzahl: number }) {
  if (anzahl === 0) return null;
  return (
    <Hinweis beschriftung="Noch zuzuordnen">
      {anzahl === 1
        ? "Eine Buchung hat noch keine Kategorie und zählt"
        : `${anzahl} Buchungen haben noch keine Kategorie und zählen`}{" "}
      deshalb unter „Ohne Kategorie“.{" "}
      <Verwaltend>
        <WeiterZu bereich="buchungen">Zuordnen</WeiterZu>
      </Verwaltend>
    </Hinweis>
  );
}

// -------------------------------------------------------------- Detailliert

function Detailliert({
  stand,
  buchungen,
  daten,
  children,
}: {
  stand: Monatsstand;
  buchungen: Buchung[];
  daten: Daten;
  /** Steht zwischen den festen Posten und den Buchungen: die Vorschläge. */
  children: ReactNode;
}) {
  const kategorie = new Map(daten.kategorien.map((k) => [k.id, k.name]));
  const posten = new Map(daten.posten.map((p) => [p.id, p.name]));

  return (
    <>
      <div className={stil.kennzahlen}>
        <Kennzahl name="Einnahmen" wert={euro(stand.einnahmen_ist)}>
          geplant {euro(stand.einnahmen_plan)}
        </Kennzahl>
        <Kennzahl name="Feste Posten" wert={euro(stand.feste_gebucht)}>
          von {euro(stand.feste_plan)} geplant
        </Kennzahl>
        <Kennzahl name="Alltag" wert={euro(stand.alltag_ist)}>
          Budget {euro(stand.alltag_budget)} · Prognose {euro(stand.alltag_prognose)}
        </Kennzahl>
        <Kennzahl name="Frei nach Plan" wert={euro(stand.frei_plan)}>
          mit Prognose {euro(stand.frei_prognose)}
        </Kennzahl>
        <Kennzahl name="Sparquote" wert={alsProzent(stand.sparquote)}>
          feste Sparposten an den Einnahmen
        </Kennzahl>
      </div>

      <Abschnitt
        titel="Budgets"
        beiwort={`Tag ${stand.tag} von ${stand.tage} · ${stand.fortschritt} % des Monats`}
      >
        {stand.kategorien.length === 0 ? (
          <p className={stil.leise}>Weder Budgets noch Ausgaben in diesem Monat.</p>
        ) : (
          <ul className={stil.raster} aria-label="Budgets im Monat">
            <li className={stil.rasterkopf} aria-hidden="true">
              <span>Kategorie</span>
              <span>Ausgegeben</span>
              <span>Budget</span>
              <span>Anteil</span>
              <span>Prognose</span>
              <span>Zustand</span>
            </li>
            {stand.kategorien.map((k) => (
              <li
                key={k.kategorie_id ?? "ohne"}
                className={stil.rasterzeile}
                aria-label={k.name}
              >
                <span className={stil.name}>{k.name}</span>
                <span className={stil.zahl}>{euro(k.ist)}</span>
                <span className={stil.zahl}>
                  {k.budget === null && stand.zahlen ? "—" : euro(k.budget)}
                </span>
                <span className={stil.zahl}>
                  {k.anteil === null ? "—" : `${k.anteil} %`}
                </span>
                <span className={stil.zahl}>{euro(k.prognose)}</span>
                <span className={stil[`status_${k.status}`]}>{STATUSWORT[k.status]}</span>
              </li>
            ))}
          </ul>
        )}
      </Abschnitt>

      <Abschnitt titel="Feste Posten" beiwort={`${stand.feste.length} fällig`}>
        <ul className={stil.raster} aria-label="Feste Posten im Monat">
          {stand.feste.map((f) => (
            <li key={f.posten_id} className={stil.rasterzeileKurz} aria-label={f.name}>
              <span className={stil.name}>{f.name}</span>
              <span className={stil.leise}>{f.tag ? `zum ${f.tag}.` : "—"}</span>
              <span className={stil.zahl}>{euro(f.plan)}</span>
              <span className={stil.zahl}>
                {f.gebucht === null && stand.zahlen ? "—" : euro(f.gebucht)}
              </span>
              <span
                className={f.status === "abweichend" ? stil.status_zuegig : stil.leise}
              >
                {f.status === "gebucht"
                  ? "abgebucht"
                  : f.status === "offen"
                    ? "steht aus"
                    : "weicht ab"}
              </span>
            </li>
          ))}
        </ul>
      </Abschnitt>

      {children}

      <Abschnitt titel="Buchungen" beiwort={`${buchungen.length} im Monat`}>
        <ul className={stil.raster} aria-label="Buchungen im Monat">
          {buchungen.map((b) => (
            <li
              key={b.id}
              className={stil.rasterzeileBuchung}
              aria-label={b.name || "ohne Namen"}
            >
              <span className={stil.leise} title={datum(b.tag)}>
                {kurzdatum(b.tag)}
              </span>
              <span className={stil.name}>{b.name || "—"}</span>
              <span>
                {b.posten_id ? posten.get(b.posten_id) : null}
                {b.posten_id && b.kategorie_id ? " · " : null}
                {b.kategorie_id ? kategorie.get(b.kategorie_id) : null}
                {!b.posten_id &&
                  !b.kategorie_id &&
                  b.zuordnung !== "umbuchung" &&
                  "Ohne Kategorie"}
              </span>
              <span className={stil.leise}>{ZUORDNUNGSWORT[b.zuordnung]}</span>
              <span className={stil.zahl}>{euro(b.betrag)}</span>
            </li>
          ))}
        </ul>
      </Abschnitt>

      <OffeneBuchungen anzahl={stand.offene_buchungen} />
    </>
  );
}
