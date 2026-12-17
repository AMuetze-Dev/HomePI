import { useEffect, useState, type ReactNode } from "react";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
} from "../../ui";
import {
  ignoriereVorschlag,
  ladeJahr,
  ladeStatistik,
  nimmVorschlagAn,
  type Auffaelligkeit,
  type Jahresstand,
  type Statistik,
  type Vorschlag,
} from "./api";
import { datum, euro } from "./anzeige";
import stil from "./Buchungen.module.css";
import type { Daten } from "./daten";
import { alsZahl, KURZE_MONATE, monatswort, rhythmus } from "./geld";
import { Verwaltend } from "./nurLesen";
import { Auswahl } from "./PostenTafel";

/** Wie die Hülle: true, wenn es geklappt hat. Das Formular leert sich nur dann. */
export type Tun = (was: () => Promise<unknown>) => Promise<boolean>;

export function Kennzahl({
  name,
  wert,
  children,
}: {
  name: string;
  wert: string;
  children: ReactNode;
}) {
  return (
    <Karte>
      <div className={stil.kennzahl}>
        <span className={stil.kennname}>{name}</span>
        <span className={stil.kennwert}>{wert}</span>
        <span className={stil.leise}>{children}</span>
      </div>
    </Karte>
  );
}

function prozent(wert: number | null): string {
  return wert === null ? "—" : `${wert} %`;
}

function mitVorzeichen(wert: number): string {
  return `${wert > 0 ? "+" : ""}${wert} %`;
}

// --------------------------------------------------------------- Vorschläge

const ARTWORT = {
  neu: "neu",
  geaendert: "Betrag geändert",
  entfallen: "entfallen",
} as const;

/**
 * Was die Buchungen über die festen Posten sagen - mit allen Belegen.
 *
 * Nichts davon passiert von selbst: Ein Vorschlag wird erst etwas, wenn ihn
 * jemand annimmt. Wer ihn ignoriert, sieht ihn nicht wieder, bis sich an den
 * Buchungen etwas ändert.
 */
export function Vorschlaege({
  vorschlaege,
  zahlen,
  daten,
  tun,
}: {
  vorschlaege: Vorschlag[];
  zahlen: boolean;
  daten: Daten;
  tun: Tun;
}) {
  return (
    <Abschnitt
      titel="Vorschläge für feste Posten"
      beiwort={
        vorschlaege.length === 0
          ? "keine"
          : `${vorschlaege.length} aus Rhythmus und Betrag erkannt`
      }
    >
      {vorschlaege.length === 0 ? (
        <p className={stil.leise}>
          Was regelmäßig abgebucht wird, steht schon im Plan. Neue Vorschläge kommen,
          sobald sich etwas mindestens dreimal im selben Rhythmus wiederholt.
        </p>
      ) : (
        <ul className={stil.vorschlagliste} aria-label="Vorschläge">
          {vorschlaege.map((v) => (
            <VorschlagZeile
              key={v.schluessel}
              vorschlag={v}
              zahlen={zahlen}
              daten={daten}
              tun={tun}
            />
          ))}
        </ul>
      )}
    </Abschnitt>
  );
}

function betragszeile(v: Vorschlag, zahlen: boolean): string {
  const takt = rhythmus(v.intervall_monate, []).replace(/ \(.*\)$/, "");
  if (!zahlen)
    return v.abweichung === null ? takt : `${takt} · ${v.abweichung} % Abweichung`;
  if (v.art === "neu") {
    const rate =
      v.monatsrate !== null ? ` · ${euro(v.monatsrate)} im Monat zurücklegen` : "";
    return `${euro(v.betrag)} ${takt}${rate}`;
  }
  if (v.art === "geaendert") {
    return `bisher ${euro(v.bisher)}, zuletzt ${euro(v.betrag)} (${mitVorzeichen(
      Math.sign(alsZahl(v.betrag ?? "0") - alsZahl(v.bisher ?? "0")) *
        (v.abweichung ?? 0),
    )})`;
  }
  return `bisher ${euro(v.bisher)} ${takt}`;
}

function VorschlagZeile({
  vorschlag: v,
  zahlen,
  daten,
  tun,
}: {
  vorschlag: Vorschlag;
  zahlen: boolean;
  daten: Daten;
  tun: Tun;
}) {
  const [offen, setOffen] = useState(false);
  const richtung = v.richtung === "einnahme" ? "Einnahme" : "Ausgabe";

  return (
    <li className={stil.vorschlag} aria-label={v.name}>
      <div className={stil.vorschlagkopf}>
        <span className={stil.name}>{v.name}</span>
        <Etikett
          ton={v.art === "neu" ? "akzent" : v.art === "geaendert" ? "warnung" : "neutral"}
        >
          {ARTWORT[v.art]}
        </Etikett>
      </div>
      <p className={stil.satz}>
        {richtung} · {betragszeile(v, zahlen)}
      </p>
      <p className={stil.leise}>{v.begruendung}</p>

      <details className={stil.belege}>
        <summary>Belege ({v.belege.length})</summary>
        <p className={stil.leise}>
          {v.abstand_tage !== null && `Abstand im Median ${v.abstand_tage} Tage · `}
          größte Abweichung vom Median {v.streuung} %
          {v.abbuchungstag !== null && ` · meist um den ${v.abbuchungstag}.`}
        </p>
        <ul className={stil.kurzliste} aria-label={`Belege ${v.name}`}>
          {v.belege.map((b) => (
            <li key={b.tag}>
              <span title={datum(b.tag)}>{datum(b.tag)}</span>
              {zahlen && <span className={stil.zahl}>{euro(b.betrag)}</span>}
            </li>
          ))}
        </ul>
      </details>

      <Verwaltend>
        {offen && v.art === "neu" ? (
          <Anlegen
            vorschlag={v}
            daten={daten}
            tun={tun}
            abbrechen={() => setOffen(false)}
          />
        ) : (
          <div className={stil.vorschlagaktionen}>
            {v.art === "neu" && (
              <Knopf auspraegung="primaer" groesse="sm" onClick={() => setOffen(true)}>
                Als Posten übernehmen
              </Knopf>
            )}
            {v.art === "geaendert" && (
              <Knopf
                auspraegung="primaer"
                groesse="sm"
                onClick={() =>
                  void tun(() => nimmVorschlagAn({ schluessel: v.schluessel }))
                }
              >
                Betrag übernehmen
              </Knopf>
            )}
            {v.art === "entfallen" && (
              <Knopf
                auspraegung="primaer"
                groesse="sm"
                onClick={() =>
                  void tun(() => nimmVorschlagAn({ schluessel: v.schluessel }))
                }
              >
                Posten stilllegen
              </Knopf>
            )}
            <Knopf
              auspraegung="leise"
              groesse="sm"
              onClick={() => void tun(() => ignoriereVorschlag(v.schluessel))}
            >
              Ignorieren
            </Knopf>
          </div>
        )}
      </Verwaltend>
    </li>
  );
}

function Anlegen({
  vorschlag: v,
  daten,
  tun,
  abbrechen,
}: {
  vorschlag: Vorschlag;
  daten: Daten;
  tun: Tun;
  abbrechen: () => void;
}) {
  const [name, setName] = useState(v.name);
  const [konto, setKonto] = useState("");
  const [kategorie, setKategorie] = useState(v.kategorie_id ?? "");

  return (
    <div className={stil.anlegen}>
      <Feld
        beschriftung="Name des Postens"
        value={name}
        maxLength={80}
        onChange={(e) => setName(e.target.value)}
      />
      <Auswahl
        beschriftung="Geht ab von"
        value={konto}
        onChange={setKonto}
        optionen={[
          ["", "Konto des Bankkontos"],
          ...daten.konten.map((k) => [k.id, k.name] as const),
        ]}
      />
      <Auswahl
        beschriftung="Kategorie"
        value={kategorie}
        onChange={setKategorie}
        optionen={[["", "—"], ...daten.kategorien.map((k) => [k.id, k.name] as const)]}
      />
      <div className={stil.vorschlagaktionen}>
        <Knopf
          auspraegung="primaer"
          groesse="sm"
          disabled={!name.trim()}
          onClick={() =>
            void tun(() =>
              nimmVorschlagAn({
                schluessel: v.schluessel,
                name: name.trim(),
                konto_id: konto || null,
                kategorie_id: kategorie || null,
              }),
            )
          }
        >
          Posten anlegen
        </Knopf>
        <Knopf auspraegung="leise" groesse="sm" onClick={abbrechen}>
          Abbrechen
        </Knopf>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------- Laden

type Laden<T> =
  | { phase: "laedt" }
  | { phase: "fertig"; wert: T }
  | { phase: "fehler"; nachricht: string };

function useGeladen<T>(
  hole: (signal: AbortSignal) => Promise<T>,
  abhaengig: readonly unknown[],
): Laden<T> {
  const [zustand, setZustand] = useState<Laden<T>>({ phase: "laedt" });
  useEffect(() => {
    const abbruch = new AbortController();
    hole(abbruch.signal)
      .then((wert) => setZustand({ phase: "fertig", wert }))
      .catch((grund: unknown) => {
        if (abbruch.signal.aborted) return;
        setZustand({ phase: "fehler", nachricht: meldung(grund) });
      });
    return () => abbruch.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `hole` ist je Aufruf neu
  }, abhaengig);
  return zustand;
}

function LadenOderFehler({ zustand, was }: { zustand: Laden<unknown>; was: string }) {
  if (zustand.phase === "laedt") {
    return (
      <div className={stil.laden} role="status" aria-label={`${was} wird geladen`}>
        <Platzhalter breite="100%" hoehe="7rem" />
        <Platzhalter breite="100%" hoehe="14rem" />
      </div>
    );
  }
  if (zustand.phase === "fehler") {
    return (
      <Hinweis ton="fehler" dringend>
        {zustand.nachricht}
      </Hinweis>
    );
  }
  return null;
}

// --------------------------------------------------------------------- Jahr

export function JahrAnsicht({ jahr, zahlen }: { jahr: number; zahlen: boolean }) {
  const zustand = useGeladen((signal) => ladeJahr(jahr, zahlen, signal), [jahr, zahlen]);
  if (zustand.phase !== "fertig") return <LadenOderFehler zustand={zustand} was="Jahr" />;
  const stand = zustand.wert;

  if (stand.monate_mit_buchungen === 0) {
    return (
      <Leerzustand titel={`Noch keine Buchungen für ${jahr}`}>
        Sobald Kontoauszüge aus diesem Jahr eingelesen sind, steht hier jeder Monat
        nebeneinander - mit Budgets und dem Vergleich zum Vorjahr.
      </Leerzustand>
    );
  }

  return (
    <>
      <div className={stil.kennzahlen}>
        {zahlen && (
          <>
            <Kennzahl name="Einnahmen" wert={euro(stand.einnahmen)}>
              in {stand.monate_mit_buchungen} Monaten mit Buchungen
            </Kennzahl>
            <Kennzahl name="Ausgaben" wert={euro(stand.ausgaben)}>
              davon fest {euro(stand.feste)}
            </Kennzahl>
          </>
        )}
        <Kennzahl
          name="Zum Vorjahr"
          wert={
            stand.veraenderung_ausgaben === null
              ? "—"
              : mitVorzeichen(stand.veraenderung_ausgaben)
          }
        >
          {stand.veraenderung_ausgaben === null
            ? "kein Vorjahr zum Vergleichen"
            : "Ausgaben, gleiche Monate"}
        </Kennzahl>
        <Kennzahl name="Sparquote" wert={prozent(stand.sparquote)}>
          Sparen an den Einnahmen
        </Kennzahl>
        <Kennzahl name="Fixkostenquote" wert={prozent(stand.fixkostenquote)}>
          feste Posten an den Einnahmen
        </Kennzahl>
      </div>

      <Abschnitt
        titel="Einnahmen und Ausgaben je Monat"
        beiwort={zahlen ? undefined : "Ausgaben in Prozent der Einnahmen"}
      >
        <Monatsdiagramm stand={stand} />
      </Abschnitt>

      <Abschnitt titel="Budgets über das Jahr" beiwort="Prozent des Monatsbudgets">
        <Heatmap stand={stand} />
      </Abschnitt>
    </>
  );
}

/**
 * Ausgaben als Balken, Einnahmen als Strich darüber - zwei Formen statt
 * zweier Farben, damit man sie auch ohne Farbsehen auseinanderhält.
 * Ohne Zahlen zeigt dieselbe Fläche die Ausgaben in Prozent der Einnahmen.
 */
function Monatsdiagramm({ stand }: { stand: Jahresstand }) {
  const werte = stand.monate.map((m) =>
    stand.zahlen
      ? {
          aus: m.ausgaben === null ? null : alsZahl(m.ausgaben),
          ein: m.einnahmen === null ? null : alsZahl(m.einnahmen),
        }
      : { aus: m.ausgabenquote, ein: m.ausgabenquote === null ? null : 100 },
  );
  const groesste = Math.max(1, ...werte.flatMap((w) => [w.aus ?? 0, w.ein ?? 0]));
  // Ohne Einnahmen ist ein Monat nicht "drüber", nur unvollständig - das
  // Gehalt des laufenden Monats kommt oft erst am Ende.
  const drueber = werte.map(
    (w) => w.aus !== null && w.ein !== null && w.ein > 0 && w.aus > w.ein,
  );

  function beschriftung(i: number): string {
    const m = stand.monate[i];
    if (!m?.hat_buchungen) return `${monatswort(i + 1)}: keine Buchungen`;
    const zusatz = drueber[i] ? ", mehr ausgegeben als eingenommen" : "";
    if (!stand.zahlen)
      return `${monatswort(i + 1)}: ${prozent(m.ausgabenquote)} der Einnahmen${zusatz}`;
    return `${monatswort(i + 1)}: Einnahmen ${euro(m.einnahmen)}, Ausgaben ${euro(m.ausgaben)}${zusatz}`;
  }

  return (
    <>
      <div className={stil.legende} aria-hidden="true">
        <span className={stil.legendeBalken} /> Ausgaben
        <span className={stil.legendeStrich} />{" "}
        {stand.zahlen ? "Einnahmen" : "100 % der Einnahmen"}
      </div>
      <ol className={stil.saeulen} aria-label="Monate">
        {werte.map((w, i) => (
          <li
            key={i}
            className={stil.saeule}
            aria-label={beschriftung(i)}
            title={beschriftung(i)}
          >
            <span className={stil.saeulenflaeche}>
              {w.aus !== null && (
                <span
                  className={drueber[i] ? stil.saeulenbalkenDrueber : stil.saeulenbalken}
                  style={{ height: `${(w.aus / groesste) * 100}%` }}
                />
              )}
              {w.ein !== null && (
                <span
                  className={stil.saeulenstrich}
                  style={{ bottom: `${(w.ein / groesste) * 100}%` }}
                />
              )}
            </span>
            <span className={stil.saeulenname} aria-hidden="true">
              {KURZE_MONATE[i]}
            </span>
          </li>
        ))}
      </ol>
      <details className={stil.belege}>
        <summary>Als Tabelle</summary>
        <table className={stil.tabelle} aria-label="Monate als Tabelle">
          <thead>
            <tr>
              <th scope="col">Monat</th>
              <th scope="col">Einnahmen</th>
              <th scope="col">Ausgaben</th>
              <th scope="col">davon fest</th>
              <th scope="col">Quote</th>
              <th scope="col">Vorjahr</th>
            </tr>
          </thead>
          <tbody>
            {stand.monate
              .filter((m) => m.hat_buchungen)
              .map((m) => (
                <tr key={m.monat}>
                  <th scope="row">{monatswort(m.monat)}</th>
                  <td>{euro(m.einnahmen)}</td>
                  <td>{euro(m.ausgaben)}</td>
                  <td>{euro(m.feste)}</td>
                  <td>{prozent(m.ausgabenquote)}</td>
                  <td>
                    {m.vorjahr_ausgaben === null && stand.zahlen
                      ? "—"
                      : euro(m.vorjahr_ausgaben)}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

function stufe(anteil: number | null): string | undefined {
  if (anteil === null) return stil.zelleLeer;
  if (anteil > 100) return stil.zelleDrueber;
  if (anteil >= 80) return stil.zelle3;
  if (anteil >= 50) return stil.zelle2;
  return stil.zelle1;
}

/** Kategorie × Monat. Eine Farbe in drei Stufen, Rot nur für "drüber". */
function Heatmap({ stand }: { stand: Jahresstand }) {
  if (stand.heatmap.length === 0) {
    return (
      <p className={stil.leise}>Weder Budgets noch Alltagsausgaben in diesem Jahr.</p>
    );
  }
  return (
    <table className={stil.heatmap} aria-label="Budgets je Monat">
      <thead>
        <tr>
          <th scope="col">Kategorie</th>
          {KURZE_MONATE.map((m, i) => (
            <th key={m} scope="col" title={monatswort(i + 1)}>
              <span className={stil.monatLang}>{m}</span>
              <span className={stil.monatKurz}>{m.charAt(0)}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {stand.heatmap.map((z) => (
          <tr key={z.kategorie_id ?? "ohne"}>
            <th scope="row" className={stil.name}>
              {z.name}
            </th>
            {z.anteil.map((anteil, i) => {
              const ist = z.ist[i] ?? null;
              const wort =
                anteil !== null
                  ? `${anteil} %`
                  : stand.zahlen && ist !== null
                    ? euro(ist)
                    : "—";
              return (
                <td
                  key={i}
                  className={stufe(anteil)}
                  title={`${z.name}, ${monatswort(i + 1)}: ${wort}`}
                  aria-label={`${monatswort(i + 1)}: ${wort}`}
                >
                  <span className={stil.zellwert}>{anteil !== null ? anteil : ""}</span>
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// ---------------------------------------------------------------- Statistik

const AUFFAELLIG_WORT: Record<Auffaelligkeit["art"], string> = {
  budget: "Budget",
  trend: "Trend",
  einzel: "Einzelbuchung",
  posten: "Posten",
};

export function StatistikAnsicht({ zahlen }: { zahlen: boolean }) {
  const zustand = useGeladen((signal) => ladeStatistik(zahlen, signal), [zahlen]);
  if (zustand.phase !== "fertig")
    return <LadenOderFehler zustand={zustand} was="Statistik" />;
  const stat: Statistik = zustand.wert;

  if (stat.monate === 0) {
    return (
      <Leerzustand titel="Noch zu wenig für eine Statistik">
        Gezählt werden nur volle Monate. Sobald ein ganzer Monat mit Buchungen eingelesen
        ist, stehen hier Median, Schwankung und Auffälligkeiten.
      </Leerzustand>
    );
  }

  const groesster = Math.max(1, ...stat.wochentage.map((w) => w.anteil));

  return (
    <>
      <p className={stil.satz}>
        Grundlage:{" "}
        {stat.monate === 1 ? "ein voller Monat" : `${stat.monate} volle Monate`}
        {stat.von && stat.bis && `, ${datum(stat.von)} bis ${datum(stat.bis)}`}. Der
        laufende Monat zählt nur bei den Auffälligkeiten.
      </p>

      <Abschnitt
        titel="Auffällig"
        beiwort={`${stat.auffaellig.length} nach festen Schwellen`}
      >
        {stat.auffaellig.length === 0 ? (
          <p className={stil.leise}>Nichts reißt eine der Schwellen.</p>
        ) : (
          <ul className={stil.raster} aria-label="Auffälligkeiten">
            {stat.auffaellig.map((a) => (
              <li
                key={`${a.art}-${a.kategorie_id ?? ""}-${a.buchung_id ?? ""}-${a.posten_id ?? ""}`}
                className={stil.auffaellig}
                aria-label={a.titel}
              >
                <Etikett ton={a.art === "budget" ? "fehler" : "warnung"}>
                  {AUFFAELLIG_WORT[a.art]}
                </Etikett>
                <span className={stil.auffaelligtext}>
                  <span className={stil.name}>{a.titel}</span>
                  <span className={stil.leise}>Regel: {a.regel}</span>
                </span>
                <span className={stil.zahl}>
                  {a.wert !== null && (a.art === "posten" || a.art === "trend")
                    ? mitVorzeichen(a.wert)
                    : prozent(a.wert)}
                  {zahlen && a.betrag !== null && ` · ${euro(a.betrag)}`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Abschnitt>

      <Abschnitt titel="Alltag je Kategorie" beiwort="Monatssummen">
        <ul className={stil.raster} aria-label="Kategorien">
          <li className={stil.statkopf} aria-hidden="true">
            <span>Kategorie</span>
            <span>Median</span>
            <span>P90</span>
            <span>Höchster</span>
            <span>Schwankung</span>
          </li>
          {stat.kategorien.map((k) => (
            <li
              key={k.kategorie_id ?? "ohne"}
              className={stil.statzeile}
              aria-label={k.name}
            >
              <span className={stil.name}>{k.name}</span>
              <span className={stil.zahl}>{euro(k.median)}</span>
              <span className={stil.zahl}>{euro(k.p90)}</span>
              <span className={stil.zahl}>{euro(k.maximum)}</span>
              <span className={stil.zahl}>{prozent(k.schwankung)}</span>
            </li>
          ))}
        </ul>
      </Abschnitt>

      <div className={stil.zweispaltig}>
        <Abschnitt titel="Wochentage" beiwort="Anteil am Alltag">
          <ul className={stil.balkenliste} aria-label="Wochentage">
            {stat.wochentage.map((w) => (
              <li key={w.tag} className={stil.balkenzeile} aria-label={w.name}>
                <div className={stil.balkenkopf}>
                  <span>{w.name}</span>
                  <span className={stil.leise}>
                    {w.anteil} % · {w.anzahl} Buchungen
                    {zahlen && ` · ${euro(w.summe)}`}
                  </span>
                </div>
                <div className={stil.bahnDuenn} aria-hidden="true">
                  <span
                    className={stil.fuellung}
                    style={{ width: `${(w.anteil / groesster) * 100}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </Abschnitt>

        <Abschnitt
          titel="Fixkostenquote"
          beiwort="feste Posten an den Einnahmen, 24 Monate"
        >
          <ol className={stil.quoten} aria-label="Fixkostenquote je Monat">
            {stat.fixkosten.map((q) => {
              const wort = `${monatswort(q.monat)} ${q.jahr}: ${prozent(q.fixkostenquote)}`;
              return (
                <li
                  key={`${q.jahr}-${q.monat}`}
                  className={stil.quote}
                  title={wort}
                  aria-label={wort}
                >
                  <span
                    className={stil.saeulenbalken}
                    style={{ height: `${Math.min(q.fixkostenquote ?? 0, 100)}%` }}
                  />
                </li>
              );
            })}
          </ol>
          <p className={stil.leise}>
            Zuletzt {prozent(stat.fixkosten.at(-1)?.fixkostenquote ?? null)}. Ein Monat
            ohne Einnahmen hat keine Quote.
          </p>
        </Abschnitt>
      </div>
    </>
  );
}
