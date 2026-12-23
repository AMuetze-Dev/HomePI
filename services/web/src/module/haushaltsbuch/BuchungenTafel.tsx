import { useCallback, useEffect, useState } from "react";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Aufklappung,
  Dateiwahl,
  Feld,
  Hinweis,
  Knopf,
  Platzhalter,
  useAufklappung,
  useBestaetigung,
} from "../../ui";
import {
  aendereBankkonto,
  entferneBankkonto,
  entferneBudget,
  entferneRegel,
  ladeBankkonten,
  ladeBudgets,
  ladeOffeneBuchungen,
  ladeRegeln,
  liesAuszugEin,
  ordneBuchungZu,
  setzeBudget,
  type Bankkonto,
  type Budget,
  type Buchung,
  type Einleseergebnis,
  type Regel,
  type Regelfeld,
} from "./api";
import { betragAusEingabe, datum, euro, ibanLesbar, kurzdatum } from "./anzeige";
import { Bankverbindung } from "./Bank";
import stil from "./Buchungen.module.css";
import type { Daten } from "./daten";
import { Verwaltend } from "./nurLesen";
import { useNurLesen } from "./nurLesenKontext";
import { Auswahl } from "./PostenTafel";

interface Props {
  daten: Daten;
  aktion: (was: () => Promise<unknown>) => Promise<boolean>;
}

interface Bestand {
  bankkonten: Bankkonto[];
  offen: Buchung[];
  regeln: Regel[];
  budgets: Budget[];
}

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; bestand: Bestand }
  | { phase: "fehler"; nachricht: string };

/**
 * Wo die echten Umsätze hereinkommen und ihren Platz bekommen.
 *
 * Von oben nach unten in der Reihenfolge, wie oft man es braucht: was offen
 * blieb zuordnen und Budgets setzen jede Woche, Bank und Kontoauszug einmal
 * im Monat, Konten und Regeln nur, wenn etwas nicht stimmt. Vorher standen
 * Bank und Auszug oben, und die offenen Buchungen lagen unter dem Rand.
 */
export function BuchungenTafel({ daten, aktion }: Props) {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const [bankkonten, offen, regeln, budgets] = await Promise.all([
        ladeBankkonten(signal),
        ladeOffeneBuchungen(signal),
        ladeRegeln(signal),
        ladeBudgets(signal),
      ]);
      setZustand({ phase: "fertig", bestand: { bankkonten, offen, regeln, budgets } });
    } catch (grund) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(grund) });
    }
  }, []);

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    return () => abbruch.abort();
  }, [laden]);

  /** Wie die Hülle, nur dass danach auch diese Fläche neu lädt. */
  const tun = useCallback(
    async (was: () => Promise<unknown>) => {
      const geklappt = await aktion(was);
      if (geklappt) await laden();
      return geklappt;
    },
    [aktion, laden],
  );

  if (zustand.phase === "laedt") {
    return (
      <div className={stil.laden} role="status" aria-label="Buchungen werden geladen">
        <Platzhalter breite="100%" hoehe="8rem" />
        <Platzhalter breite="100%" hoehe="12rem" />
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

  const { bestand } = zustand;
  return (
    <div className={stil.flaeche}>
      <Offen buchungen={bestand.offen} daten={daten} tun={tun} />
      <Verwaltend>
        <Budgets budgets={bestand.budgets} daten={daten} tun={tun} />
      </Verwaltend>
      {/* Die Bank bleibt auf dieser Adresse: Sie ist bei Enable Banking als
          Rückkehradresse eingetragen (Bank.tsx). Sie steht nur weiter unten. */}
      <Bankverbindung tun={tun} onGeaendert={() => void laden()} />
      <Verwaltend>
        <Einlesen bankkonten={bestand.bankkonten} tun={tun} />
      </Verwaltend>
      <Bankkonten bankkonten={bestand.bankkonten} daten={daten} tun={tun} />
      <Regeln regeln={bestand.regeln} daten={daten} tun={tun} />
    </div>
  );
}

type Tun = (was: () => Promise<unknown>) => Promise<boolean>;

// ----------------------------------------------------------------- Einlesen

function alsBase64(datei: File): Promise<string> {
  return new Promise((fertig, fehler) => {
    const leser = new FileReader();
    leser.onload = () =>
      fertig(
        typeof leser.result === "string" ? (leser.result.split(",", 2)[1] ?? "") : "",
      );
    leser.onerror = () => fehler(new Error("Die Datei ließ sich nicht lesen."));
    leser.readAsDataURL(datei);
  });
}

function Einlesen({ bankkonten, tun }: { bankkonten: Bankkonto[]; tun: Tun }) {
  const [datei, setDatei] = useState<File | null>(null);
  const [konto, setKonto] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  const [ergebnis, setErgebnis] = useState<Einleseergebnis | null>(null);
  const einlesenAuf = useAufklappung();

  async function einlesen() {
    if (!datei) return;
    setLaeuft(true);
    setErgebnis(null);
    let antwort: Einleseergebnis | null = null;
    await tun(async () => {
      antwort = await liesAuszugEin({
        dateiname: datei.name,
        inhalt: await alsBase64(datei),
        bankkonto_id: konto || null,
      });
    });
    setErgebnis(antwort);
    setLaeuft(false);
  }

  return (
    <Abschnitt titel="Kontoauszug" beiwort="CSV oder camt.053, ohne Bankverbindung">
      <div>
        <Knopf {...einlesenAuf.knopf}>Kontoauszug einlesen</Knopf>
      </div>
      <Aufklappung {...einlesenAuf.bereich} titel="Kontoauszug einlesen">
        <div className={stil.einlesen}>
          <p className={stil.satz}>
            Im Onlinebanking die Umsätze als CSV exportieren - DKB, Consorsbank und C24
            können das, Trade Republic unter Profil → Kontoauszüge - oder als camt.053
            (XML). Zwölf Monate reichen. Dieselbe Datei zweimal ergibt keine doppelten
            Buchungen.
          </p>
          <div className={stil.einlesezeile}>
            <Dateiwahl
              beschriftung="Kontoauszug"
              accept=".csv,.txt,.xml,text/csv,application/xml"
              onDateien={(dateien) => setDatei(dateien[0] ?? null)}
            />
            <Auswahl
              beschriftung="Zu welchem Konto"
              value={konto}
              onChange={setKonto}
              optionen={[
                ["", "an der IBAN in der Datei erkennen"],
                ...bankkonten.map((k) => [k.id, k.name] as const),
              ]}
            />
            <Knopf
              auspraegung="primaer"
              onClick={() => void einlesen()}
              disabled={!datei || laeuft}
            >
              Einlesen
            </Knopf>
          </div>
          {ergebnis && <Bericht ergebnis={ergebnis} />}
        </div>
      </Aufklappung>
    </Abschnitt>
  );
}

function Bericht({ ergebnis: e }: { ergebnis: Einleseergebnis }) {
  const zeitraum = e.von && e.bis ? ` · ${datum(e.von)} bis ${datum(e.bis)}` : "";
  const teile = [`${e.neu} neu`, `${e.doppelt} schon vorhanden`];
  if (e.uebersprungen > 0) teile.push(`${e.uebersprungen} übersprungen`);
  return (
    <div role="status" aria-label="Ergebnis des Einlesens" className={stil.bericht}>
      <strong>{e.bankkonto}</strong>: {teile.join(", ")}
      {e.neu > 0 && ` · ${e.zugeordnet} zugeordnet, ${e.offen} offen`}
      {zeitraum}
    </div>
  );
}

// -------------------------------------------------------------------- Offen

function Offen({
  buchungen,
  daten,
  tun,
}: {
  buchungen: Buchung[];
  daten: Daten;
  tun: Tun;
}) {
  const [offen, setOffen] = useState<string | null>(null);
  const nurLesen = useNurLesen();

  return (
    <Abschnitt titel="Noch ohne Kategorie" beiwort={`${buchungen.length} offen`}>
      {buchungen.length === 0 ? (
        <p className={stil.leise}>
          Alles zugeordnet. Was künftig nicht von selbst erkannt wird, steht hier.
        </p>
      ) : (
        <ul className={stil.raster} aria-label="Offene Buchungen">
          {buchungen.map((b) => (
            <li key={b.id} className={stil.offenzeile}>
              <button
                type="button"
                className={stil.offenkopf}
                aria-expanded={offen === b.id}
                disabled={nurLesen}
                onClick={() => setOffen((alt) => (alt === b.id ? null : b.id))}
              >
                <span className={stil.leise}>{kurzdatum(b.tag)}</span>
                <span className={stil.name}>{b.name || "ohne Namen"}</span>
                <span className={stil.leise}>{b.zweck}</span>
                <span className={stil.zahl}>{euro(b.betrag)}</span>
              </button>
              {offen === b.id && (
                <Zuordnen
                  buchung={b}
                  daten={daten}
                  tun={async (was) => {
                    const geklappt = await tun(was);
                    if (geklappt) setOffen(null);
                    return geklappt;
                  }}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </Abschnitt>
  );
}

function Zuordnen({
  buchung: b,
  daten,
  tun,
}: {
  buchung: Buchung;
  daten: Daten;
  tun: Tun;
}) {
  const [kategorie, setKategorie] = useState("");
  const [posten, setPosten] = useState("");
  const [merken, setMerken] = useState<"" | Regelfeld>(
    b.glaeubiger_id ? "glaeubiger" : "",
  );

  const merkwahl: [string, string][] = [["", "nur diese Buchung"]];
  if (b.glaeubiger_id)
    merkwahl.push(["glaeubiger", "jede Lastschrift dieses Gläubigers"]);
  if (b.iban) merkwahl.push(["iban", "alles von und an diese IBAN"]);
  if (b.name) merkwahl.push(["text", `alles mit „${b.name}“`]);

  return (
    <div className={stil.zuordnen}>
      <Auswahl
        beschriftung="Kategorie"
        value={kategorie}
        onChange={setKategorie}
        optionen={[["", "—"], ...daten.kategorien.map((k) => [k.id, k.name] as const)]}
      />
      <Auswahl
        beschriftung="Fester Posten"
        value={posten}
        onChange={setPosten}
        optionen={[
          ["", "keiner"],
          ...daten.posten.filter((p) => p.aktiv).map((p) => [p.id, p.name] as const),
        ]}
      />
      <Auswahl
        beschriftung="Künftig genauso"
        value={merken}
        onChange={(wert) => setMerken(wert as "" | Regelfeld)}
        optionen={merkwahl}
      />
      <Knopf
        auspraegung="primaer"
        disabled={!kategorie && !posten}
        onClick={() =>
          void tun(() =>
            ordneBuchungZu(b.id, {
              kategorie_id: kategorie || null,
              posten_id: posten || null,
              merken: merken || null,
            }),
          )
        }
      >
        Zuordnen
      </Knopf>
    </div>
  );
}

// ------------------------------------------------------------------ Budgets

function alsEingabe(betrag: string): string {
  return betrag.replace(".", ",");
}

function Budgets({ budgets, daten, tun }: { budgets: Budget[]; daten: Daten; tun: Tun }) {
  const bisher = new Map(budgets.map((b) => [b.kategorie_id, b.betrag]));
  const [werte, setWerte] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      daten.kategorien.map((k) => [k.id, alsEingabe(bisher.get(k.id) ?? "")]),
    ),
  );
  const [fehler, setFehler] = useState("");

  async function speichern() {
    setFehler("");
    const schritte: (() => Promise<unknown>)[] = [];
    for (const k of daten.kategorien) {
      const eingabe = werte[k.id] ?? "";
      const alt = bisher.get(k.id);
      const neu = betragAusEingabe(eingabe);
      if (eingabe.trim() !== "" && neu === null) {
        setFehler(`„${eingabe}“ bei ${k.name} ist kein Betrag.`);
        return;
      }
      if (neu === null && alt !== undefined) schritte.push(() => entferneBudget(k.id));
      if (neu !== null && neu !== alt) schritte.push(() => setzeBudget(k.id, neu));
    }
    if (schritte.length === 0) return;
    await tun(async () => {
      for (const schritt of schritte) await schritt();
    });
  }

  if (daten.kategorien.length === 0) {
    return (
      <Abschnitt titel="Budgets im Monat">
        <p className={stil.leise}>
          Budgets gelten je Kategorie. Lege unter „Konten &amp; Personen“ zuerst
          Kategorien an.
        </p>
      </Abschnitt>
    );
  }

  return (
    <Abschnitt titel="Budgets im Monat">
      <p className={stil.satz}>
        Was im Monat für den Alltag ausgegeben werden darf - feste Posten wie die Miete
        zählen hier nicht mit. Leer heißt: kein Budget.
      </p>
      <div className={stil.budgetraster}>
        {daten.kategorien.map((k) => (
          <Feld
            key={k.id}
            beschriftung={k.name}
            aria-label={`Budget für ${k.name}`}
            inputMode="decimal"
            placeholder="—"
            value={werte[k.id] ?? ""}
            onChange={(e) => setWerte((alt) => ({ ...alt, [k.id]: e.target.value }))}
          />
        ))}
      </div>
      {fehler && <Hinweis ton="fehler">{fehler}</Hinweis>}
      <div className={stil.knopfzeile}>
        <Knopf onClick={() => void speichern()}>Budgets speichern</Knopf>
      </div>
    </Abschnitt>
  );
}

// --------------------------------------------------------------- Bankkonten

function Bankkonten({
  bankkonten,
  daten,
  tun,
}: {
  bankkonten: Bankkonto[];
  daten: Daten;
  tun: Tun;
}) {
  const [bestaetige, bestaetigung] = useBestaetigung();
  return (
    <Abschnitt titel="Bankkonten" beiwort={`${bankkonten.length}`}>
      {bestaetigung}
      {bankkonten.length === 0 ? (
        <p className={stil.leise}>
          Noch keins. Ein Konto entsteht mit seinem ersten Auszug - erkannt an der IBAN.
        </p>
      ) : (
        <ul className={stil.raster} aria-label="Bankkonten">
          {bankkonten.map((k) => (
            <li key={k.id} className={stil.kontozeile} aria-label={k.name}>
              <div className={stil.kontokopf}>
                <span className={stil.name}>{k.name}</span>
                <span className={stil.leise}>
                  {[k.bank, k.iban ? ibanLesbar(k.iban) : ""].filter(Boolean).join(" · ")}
                </span>
              </div>
              <div className={stil.kontostand}>
                <span className={stil.zahl}>
                  {k.saldo === null ? "—" : euro(k.saldo)}
                </span>
                <span className={stil.leise}>
                  {k.saldo_am ? `Stand ${datum(k.saldo_am)} · ` : ""}
                  {k.buchungen} Buchungen
                  {k.letzte_buchung ? `, zuletzt ${datum(k.letzte_buchung)}` : ""}
                </span>
              </div>
              <Verwaltend>
                <div className={stil.kontoaktionen}>
                  <Auswahl
                    beschriftung="Konto im Plan"
                    value={k.konto_id ?? ""}
                    onChange={(wert) =>
                      void tun(() => aendereBankkonto(k.id, { konto_id: wert || null }))
                    }
                    optionen={[
                      ["", "keins"],
                      ...daten.konten.map((p) => [p.id, p.name] as const),
                    ]}
                  />
                  <Knopf
                    groesse="sm"
                    auspraegung="leise"
                    onClick={() =>
                      void bestaetige({
                        titel: `${k.name} entfernen?`,
                        text: `Mit allen ${k.buchungen} Buchungen. Das lässt sich nicht rückgängig machen.`,
                        ja: "Entfernen",
                        gefaehrlich: true,
                      }).then((ja) => ja && tun(() => entferneBankkonto(k.id)))
                    }
                  >
                    Entfernen
                  </Knopf>
                </div>
              </Verwaltend>
            </li>
          ))}
        </ul>
      )}
    </Abschnitt>
  );
}

// ------------------------------------------------------------------- Regeln

const REGELWORT: Record<Regelfeld, string> = {
  glaeubiger: "Gläubiger-ID",
  iban: "IBAN",
  text: "Name enthält",
};

function Regeln({ regeln, daten, tun }: { regeln: Regel[]; daten: Daten; tun: Tun }) {
  const kategorie = new Map(daten.kategorien.map((k) => [k.id, k.name]));
  const posten = new Map(daten.posten.map((p) => [p.id, p.name]));

  return (
    <Abschnitt titel="Regeln" beiwort={`${regeln.length}`}>
      {regeln.length === 0 ? (
        <p className={stil.leise}>
          Noch keine. Eine Regel entsteht, wenn du beim Zuordnen „Künftig genauso“ wählst.
        </p>
      ) : (
        <ul className={stil.raster} aria-label="Regeln">
          {regeln.map((r) => (
            <li key={r.id} className={stil.regelzeile}>
              <span className={stil.leise}>{REGELWORT[r.feld]}</span>
              <span className={stil.name}>
                {r.feld === "iban" ? ibanLesbar(r.muster) : r.muster}
                {r.mandat && ` (Mandat ${r.mandat})`}
              </span>
              <span>
                →{" "}
                {r.posten_id
                  ? posten.get(r.posten_id)
                  : kategorie.get(r.kategorie_id ?? "")}
              </span>
              <Verwaltend>
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  onClick={() => void tun(() => entferneRegel(r.id))}
                >
                  Entfernen
                </Knopf>
              </Verwaltend>
            </li>
          ))}
        </ul>
      )}
    </Abschnitt>
  );
}
