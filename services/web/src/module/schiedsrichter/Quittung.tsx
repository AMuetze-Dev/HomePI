import { useEffect, useRef, useState } from "react";

import { Feld, Hinweis, Karte, Knopf, Platzhalter, Segmentwahl } from "../../ui";
import {
  berechne,
  ladeStrecken,
  ladeVorgaben,
  quittungPdf,
  type Abrechnung,
  type Kopf,
  type PersonEingabe,
  type Posten,
  type Rolle,
  type Saetze,
  type Spiel,
  type Strecke,
  type Verkehrsmittel,
  type Vorgaben,
} from "./api";
import {
  ROLLENNAME,
  datumDeutsch,
  eingabe,
  euro,
  feldwert,
  kopfAus,
  mitStrecken,
  moeglicheFahrer,
  personenAus,
  wechsle,
  wochentag,
  zuordnen,
} from "./vorlage";
import stil from "./SchiedsrichterSeite.module.css";

function meldung(fehler: unknown): string {
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}

const MITTEL = [
  { wert: "oepnv", wort: "ÖPNV" },
  { wert: "kfz", wort: "Pkw" },
  { wert: "mitfahrer", wort: "Mitfahrer" },
] as const;

interface Stand {
  vorgaben: Vorgaben;
  kopf: Kopf;
  saetze: Saetze;
  personen: PersonEingabe[];
}

export function Quittung({ spiel, onZurueck }: { spiel: Spiel; onZurueck: () => void }) {
  const [stand, setStand] = useState<Stand | null>(null);
  const [ladefehler, setLadefehler] = useState("");
  const [strecken, setStrecken] = useState<Strecke[] | null>(null);
  const [streckenfehler, setStreckenfehler] = useState("");
  const [abrechnung, setAbrechnung] = useState<Abrechnung | null>(null);
  const [rechenfehler, setRechenfehler] = useState("");
  const [pdfLaeuft, setPdfLaeuft] = useState(false);
  const [pdfFehler, setPdfFehler] = useState("");
  /** Felder, die jemand angefasst hat - die überschreibt keine Strecke mehr. */
  const geaendert = useRef(new Set<string>());

  // Vorgaben sind sofort da, Strecken brauchen ein, zwei Sekunden. Das
  // Formular wartet nur auf die Vorgaben.
  useEffect(() => {
    const controller = new AbortController();
    ladeVorgaben(spiel.id, controller.signal)
      .then((vorgaben) =>
        setStand({
          vorgaben,
          kopf: kopfAus(spiel, vorgaben),
          saetze: vorgaben.saetze,
          personen: personenAus(spiel, vorgaben),
        }),
      )
      .catch((f: unknown) => {
        if (!controller.signal.aborted) setLadefehler(meldung(f));
      });
    ladeStrecken(spiel.id, false, controller.signal)
      .then(setStrecken)
      .catch((f: unknown) => {
        if (controller.signal.aborted) return;
        setStreckenfehler(meldung(f));
        setStrecken([]);
      });
    return () => controller.abort();
  }, [spiel]);

  // Strecken eintragen, sobald beides da ist.
  const eingetragen = useRef(false);
  useEffect(() => {
    if (!stand || !strecken || eingetragen.current) return;
    eingetragen.current = true;
    setStand({
      ...stand,
      personen: mitStrecken(stand.personen, strecken, geaendert.current),
    });
  }, [stand, strecken]);

  // Rechnen: kurz nach jeder Änderung, im Backend.
  useEffect(() => {
    if (!stand) return;
    const controller = new AbortController();
    const zeit = window.setTimeout(() => {
      berechne(eingabe(stand.kopf, stand.saetze, stand.personen), controller.signal)
        .then((a) => {
          setAbrechnung(a);
          setRechenfehler("");
        })
        .catch((f: unknown) => {
          if (!controller.signal.aborted) setRechenfehler(meldung(f));
        });
    }, 120);
    return () => {
      window.clearTimeout(zeit);
      controller.abort();
    };
  }, [stand]);

  function person(rolle: Rolle, felder: Partial<PersonEingabe>) {
    for (const name of Object.keys(felder)) geaendert.current.add(`${rolle}.${name}`);
    setStand(
      (s) =>
        s && {
          ...s,
          personen: zuordnen(
            s.personen.map((p) => (p.rolle === rolle ? { ...p, ...felder } : p)),
          ),
        },
    );
  }

  async function pdf() {
    if (!stand) return;
    setPdfFehler("");
    setPdfLaeuft(true);
    try {
      const datei = await quittungPdf(eingabe(stand.kopf, stand.saetze, stand.personen));
      const adresse = URL.createObjectURL(datei);
      const verweis = document.createElement("a");
      verweis.href = adresse;
      verweis.download =
        `SR-Quittung ${stand.kopf.datum} ${stand.kopf.heim} - ${stand.kopf.gast}.pdf`.replace(
          /[\\/:*?"<>|]+/g,
          " ",
        );
      document.body.append(verweis);
      verweis.click();
      verweis.remove();
      window.setTimeout(() => URL.revokeObjectURL(adresse), 10_000);
    } catch (f) {
      setPdfFehler(meldung(f));
    } finally {
      setPdfLaeuft(false);
    }
  }

  return (
    <div className={stil.stapel}>
      <div>
        <Knopf groesse="sm" auspraegung="leise" onClick={onZurueck}>
          ← Alle Spiele
        </Knopf>
      </div>

      <header className={stil.spielkopf}>
        <h2 className={stil.titel}>
          {spiel.heim} – {spiel.gast}
        </h2>
        <p className={stil.leise}>
          {wochentag(spiel.datum)} {datumDeutsch(spiel.datum)}, {spiel.uhrzeit} Uhr ·{" "}
          {spiel.spielstaette.name}
          {spiel.spielklasse && ` · ${spiel.spielklasse}`}
        </p>
      </header>

      {ladefehler && (
        <Hinweis ton="fehler" dringend>
          {ladefehler}
        </Hinweis>
      )}

      {!stand ? (
        !ladefehler && (
          <div
            role="status"
            aria-label="Quittung wird vorbereitet"
            className={stil.stapel}
          >
            <Platzhalter hoehe="14rem" />
            <Platzhalter hoehe="14rem" />
          </div>
        )
      ) : (
        <>
          <Vorgabehinweis vorgaben={stand.vorgaben} />
          {streckenfehler && (
            <Hinweis ton="warnung">
              Fahrtkosten konnten nicht gerechnet werden ({streckenfehler}) - bitte je
              Person von Hand eintragen.
            </Hinweis>
          )}

          {stand.personen.map((p) => (
            <PersonKarte
              key={p.rolle}
              person={p}
              alle={stand.personen}
              strecke={strecken?.find((s) => s.rolle === p.rolle)}
              streckenLaden={strecken === null}
              saetze={stand.saetze}
              posten={abrechnung?.personen.find((x) => x.rolle === p.rolle)}
              onAendern={(felder) => person(p.rolle, felder)}
              onMittel={(mittel) =>
                setStand(
                  (s) =>
                    s && {
                      ...s,
                      personen: wechsle(
                        s.personen,
                        p.rolle,
                        mittel,
                        strecken?.find((x) => x.rolle === p.rolle)?.km ?? null,
                      ),
                    },
                )
              }
            />
          ))}

          <Angaben
            kopf={stand.kopf}
            saetze={stand.saetze}
            onKopf={(kopf) => setStand((s) => s && { ...s, kopf })}
            onSaetze={(saetze) => setStand((s) => s && { ...s, saetze })}
          />

          <div className={stil.leiste}>
            <div aria-live="polite">
              {rechenfehler ? (
                <span className={stil.fehlertext}>{rechenfehler}</span>
              ) : (
                <>
                  <span className={stil.leise}>Gesamt Team</span>{" "}
                  <strong className={stil.summe}>
                    {abrechnung ? euro(abrechnung.gesamt) : "…"}
                  </strong>
                </>
              )}
            </div>
            <Knopf
              arbeitet={pdfLaeuft}
              arbeitsText="PDF entsteht …"
              auspraegung="primaer"
              onClick={() => void pdf()}
              disabled={pdfLaeuft || !!rechenfehler}
            >
              PDF herunterladen
            </Knopf>
          </div>
          {pdfFehler && (
            <Hinweis ton="fehler" dringend>
              {pdfFehler}
            </Hinweis>
          )}
        </>
      )}
    </div>
  );
}

function Vorgabehinweis({ vorgaben }: { vorgaben: Vorgaben }) {
  const art = vorgaben.km_abrechnung
    ? "Spiel auf Landesebene: Abrechnung nach Kilometern."
    : "Spiel im Stadtverband: Abrechnung mit dem ÖPNV-Fahrpreis.";
  if (!vorgaben.spesen) {
    return (
      <Hinweis ton="warnung">
        {art} Für diese Spielklasse steht kein Satz in der SVFD-Tabelle - bitte die Spesen
        je Person eintragen.
      </Hinweis>
    );
  }
  return (
    <p className={stil.leise}>
      {art} Spesen nach SVFD-Tabelle „{vorgaben.spesen.klasse}“: SR{" "}
      {euro(vorgaben.spesen.sr)}, SRA {euro(vorgaben.spesen.sra)}.
    </p>
  );
}

// ── Eine Person ───────────────────────────────────────────────────────────

function PersonKarte({
  person,
  alle,
  strecke,
  streckenLaden,
  saetze,
  posten,
  onAendern,
  onMittel,
}: {
  person: PersonEingabe;
  alle: PersonEingabe[];
  strecke: Strecke | undefined;
  streckenLaden: boolean;
  saetze: Saetze;
  posten: Posten | undefined;
  onAendern: (felder: Partial<PersonEingabe>) => void;
  onMittel: (mittel: Verkehrsmittel) => void;
}) {
  const r = person.rolle;
  const fahrer = moeglicheFahrer(alle, r);
  const vonHand = person.fahrtkosten_von_hand !== null;
  const rechnet = streckenLaden ? "wird gerechnet …" : undefined;

  return (
    <Karte>
      <section className={stil.person} aria-label={`${ROLLENNAME[r]} ${person.name}`}>
        <div className={stil.personKopf}>
          <div>
            <p className={stil.rolle}>{ROLLENNAME[r]}</p>
            <p className={stil.name}>{person.name || "Name fehlt"}</p>
            <p className={stil.leise}>
              {[person.strasse, person.wohnort].filter(Boolean).join(", ") ||
                "Anschrift fehlt"}
            </p>
          </div>
          <p className={stil.personSumme}>
            <span className={stil.leise}>Gesamt</span>
            <strong>{posten ? euro(posten.gesamt) : "…"}</strong>
          </p>
        </div>

        <details className={stil.aufklapp}>
          <summary>Name und Anschrift ändern</summary>
          <div className={stil.raster}>
            <Feld
              beschriftung="Vor- und Zuname"
              value={person.name}
              onChange={(e) => onAendern({ name: e.target.value })}
            />
            <Feld
              beschriftung="Straße"
              value={person.strasse}
              onChange={(e) => onAendern({ strasse: e.target.value })}
            />
            <Feld
              beschriftung="Wohnort"
              value={person.wohnort}
              onChange={(e) => onAendern({ wohnort: e.target.value })}
            />
          </div>
        </details>

        <Segmentwahl
          beschriftung={`Anreise ${ROLLENNAME[r]}`}
          optionen={MITTEL}
          wert={person.verkehrsmittel}
          beiWahl={onMittel}
        />

        {person.verkehrsmittel === "oepnv" && (
          <div className={stil.raster}>
            <Feld
              beschriftung="Fahrpreis hin und zurück (€)"
              inputMode="decimal"
              value={feldwert(person.oepnv_betrag)}
              hinweis={rechnet ?? oepnvHinweis(strecke)}
              onChange={(e) => onAendern({ oepnv_betrag: e.target.value })}
            />
            <Feld
              beschriftung="Fahrschein (steht auf der Quittung)"
              value={person.oepnv_text}
              onChange={(e) => onAendern({ oepnv_text: e.target.value })}
            />
          </div>
        )}

        {person.verkehrsmittel === "kfz" && (
          <div className={stil.raster}>
            <Feld
              beschriftung="Kilometer hin und zurück"
              inputMode="decimal"
              value={feldwert(person.km_selbst)}
              hinweis={rechnet ?? kmHinweis(strecke, saetze)}
              onChange={(e) => onAendern({ km_selbst: e.target.value })}
            />
          </div>
        )}

        {person.verkehrsmittel === "mitfahrer" && (
          <div className={stil.stapelEng}>
            {fahrer.length === 0 ? (
              <Hinweis ton="warnung">
                Niemand im Gespann fährt selbst. Wähle zuerst bei einer Person „Pkw“.
              </Hinweis>
            ) : (
              <div className={stil.zeile}>
                <span className={stil.leise}>fährt mit bei</span>
                <Segmentwahl
                  beschriftung={`${ROLLENNAME[r]} fährt mit bei`}
                  optionen={fahrer.map((f) => ({ wert: f, wort: f }))}
                  wert={person.mitfahrt_bei ?? fahrer[0] ?? "SR"}
                  beiWahl={(f) => onAendern({ mitfahrt_bei: f })}
                />
              </div>
            )}
            <div className={stil.raster}>
              <Feld
                beschriftung="Kilometer mitgefahren"
                inputMode="decimal"
                value={feldwert(person.km_mit)}
                hinweis={`Bringt dem Fahrer ${euro(saetze.mitfahrer_km)} je km`}
                onChange={(e) => onAendern({ km_mit: e.target.value })}
              />
              <Feld
                beschriftung="Davon selbst gefahren (km)"
                inputMode="decimal"
                value={feldwert(person.km_selbst)}
                hinweis={`Bekommst du selbst, ${euro(saetze.fahrer_km)} je km`}
                onChange={(e) => onAendern({ km_selbst: e.target.value })}
              />
            </div>
          </div>
        )}

        {strecke && (
          <p className={stil.verweise}>
            <a href={strecke.google_kfz} target="_blank" rel="noreferrer">
              Route in Google Maps
            </a>
            <a href={strecke.google_oepnv} target="_blank" rel="noreferrer">
              ÖPNV in Google Maps
            </a>
            <a
              href="https://www.dvb.de/de-de/fahrplan/verbindungsauskunft"
              target="_blank"
              rel="noreferrer"
            >
              dvb.de
            </a>
          </p>
        )}

        <div className={stil.raster}>
          <Feld
            beschriftung="Fahrtkosten (€)"
            inputMode="decimal"
            value={
              vonHand
                ? feldwert(person.fahrtkosten_von_hand)
                : feldwert(posten?.berechnet)
            }
            hinweis={
              vonHand
                ? `Von Hand. Gerechnet wären ${posten ? euro(posten.berechnet) : "…"}.`
                : fahrtHinweis(posten)
            }
            onChange={(e) => onAendern({ fahrtkosten_von_hand: e.target.value })}
          />
          <Feld
            beschriftung="Spesen (€)"
            inputMode="decimal"
            value={feldwert(person.spesen)}
            onChange={(e) => onAendern({ spesen: e.target.value })}
          />
        </div>
        {vonHand && (
          <div>
            <Knopf
              groesse="sm"
              auspraegung="leise"
              onClick={() => onAendern({ fahrtkosten_von_hand: null })}
            >
              Fahrtkosten wieder rechnen lassen
            </Knopf>
          </div>
        )}
        {strecke?.hinweis && !streckenLaden && (
          <p className={stil.leise}>{strecke.hinweis}</p>
        )}
      </section>
    </Karte>
  );
}

function oepnvHinweis(strecke: Strecke | undefined): string | undefined {
  const o = strecke?.oepnv;
  if (!o) return undefined;
  const zonen =
    o.zonen === 1
      ? "1 Tarifzone"
      : o.zonen >= 99
        ? "Verbundraum"
        : `${o.zonen} Tarifzonen`;
  const grund = o.grund ? ` - höherer Tarif: ${o.grund}` : "";
  return `${o.minuten} Min. Fahrt, ${zonen}${grund}`;
}

function kmHinweis(strecke: Strecke | undefined, saetze: Saetze): string {
  const satz = `${euro(saetze.fahrer_km)} je km`;
  return strecke?.km ? `${satz} · Route: ${feldwert(strecke.km)} km` : satz;
}

function fahrtHinweis(posten: Posten | undefined): string | undefined {
  if (!posten) return undefined;
  if (Number(posten.mitfahrer_km) > 0) {
    return `Darin ${euro(posten.mitfahrer_betrag)} für ${feldwert(posten.mitfahrer_km)} Mitfahrer-km. Eintippen überschreibt die Rechnung.`;
  }
  return "Gerechnet. Eintippen überschreibt die Rechnung.";
}

// ── Kopf und Sätze ────────────────────────────────────────────────────────

function Angaben({
  kopf,
  saetze,
  onKopf,
  onSaetze,
}: {
  kopf: Kopf;
  saetze: Saetze;
  onKopf: (k: Kopf) => void;
  onSaetze: (s: Saetze) => void;
}) {
  return (
    <Karte>
      <details className={stil.aufklapp}>
        <summary>Weitere Angaben auf der Quittung</summary>
        <div className={stil.raster}>
          <Feld
            beschriftung="Spielort"
            value={kopf.spielort}
            onChange={(e) => onKopf({ ...kopf, spielort: e.target.value })}
          />
          <Feld
            beschriftung="Platzverein"
            value={kopf.heim}
            onChange={(e) => onKopf({ ...kopf, heim: e.target.value })}
          />
          <Feld
            beschriftung="Gastverein"
            value={kopf.gast}
            onChange={(e) => onKopf({ ...kopf, gast: e.target.value })}
          />
          <Feld
            beschriftung="Ort und Datum"
            value={kopf.ort_und_datum}
            onChange={(e) => onKopf({ ...kopf, ort_und_datum: e.target.value })}
          />
          <Feld
            beschriftung="Satz Fahrer (€ je km)"
            inputMode="decimal"
            value={feldwert(saetze.fahrer_km)}
            onChange={(e) => onSaetze({ ...saetze, fahrer_km: e.target.value })}
          />
          <Feld
            beschriftung="Satz Mitfahrer (€ je km)"
            inputMode="decimal"
            value={feldwert(saetze.mitfahrer_km)}
            onChange={(e) => onSaetze({ ...saetze, mitfahrer_km: e.target.value })}
          />
        </div>
      </details>
    </Karte>
  );
}
