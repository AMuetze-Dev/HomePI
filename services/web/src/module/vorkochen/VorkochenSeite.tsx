import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useDarf } from "../../anmeldung/kontext";
import {
  Abschnitt,
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Segmentwahl,
  Tafel,
} from "../../ui";
import type { ModulProps } from "../typen";
import * as api from "./api";
import { ARTNAME, type Art, type Plan, type Rezept, type Stand } from "./api";
import { dauer, euro, gramm, makros, meldung, tagLesbar } from "./darstellung";
import { Boxansicht } from "./Boxansicht";
import { Einstellungsseite } from "./Einstellungsseite";
import { ADRESSE, ID, useStand } from "./gemeinsam";
import { Kochanzeige } from "./Kochanzeige";
import { Rezeptseite } from "./Rezeptseite";
import stil from "./VorkochenSeite.module.css";
import { Zutatenseite } from "./Zutatenseite";

/** `box/<plan>/<nummer>` hinter der Woche: die Adresse aus dem QR-Code einer Dose. */
function alsBox(pfad: string | undefined): { planId: string; nummer: number } | null {
  const teile = /^box\/([^/]+)\/(\d+)$/.exec(pfad ?? "");
  return teile?.[1] && teile[2] ? { planId: teile[1], nummer: Number(teile[2]) } : null;
}

export function VorkochenSeite({ unterseite = "woche", pfad }: ModulProps) {
  if (unterseite === "kochen") return <Kochanzeige />;
  if (unterseite === "rezepte") return <Rezeptseite rezeptId={pfad} />;
  if (unterseite === "zutaten") return <Zutatenseite />;
  if (unterseite === "einstellungen") return <Einstellungsseite />;
  const box = alsBox(pfad);
  if (box) return <Boxansicht key={pfad} {...box} />;
  return <Wochenseite />;
}

function Wochenseite() {
  const { zustand, laden, setZustand } = useStand();
  const darf = useDarf(ID, "nutzer");
  const [fehler, setFehler] = useState("");

  async function tu(was: () => Promise<unknown>): Promise<boolean> {
    setFehler("");
    try {
      await was();
      await laden();
      return true;
    } catch (f) {
      setFehler(meldung(f));
      return false;
    }
  }

  if (zustand.phase === "laedt") {
    return (
      <Tafel titel="Vorkochen">
        <div className={stil.stapel} role="status" aria-label="Woche wird geladen">
          <Platzhalter hoehe="6rem" />
          <Platzhalter hoehe="14rem" />
        </div>
      </Tafel>
    );
  }
  if (zustand.phase === "fehler") {
    return (
      <Tafel titel="Vorkochen">
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  const { stand } = zustand;
  const plan = stand.plan;
  const ersetzePlan = (neu: Plan) =>
    setZustand({ phase: "da", stand: { ...stand, plan: neu } });

  return (
    <Tafel
      titel="Vorkochen"
      beiwort={plan ? `Kochtag ${tagLesbar(plan.kochtag)}` : undefined}
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {!stand.eingerichtet && <Erstzustand darf={darf} />}

      {stand.bewerten.length > 0 && darf && (
        <Bewerten eintraege={stand.bewerten} tu={tu} />
      )}

      {plan && stand.eingerichtet && (
        <Woche
          plan={plan}
          darf={darf}
          tu={tu}
          ersetze={ersetzePlan}
          setFehler={setFehler}
        />
      )}

      <Probieren stand={stand} darf={darf} tu={tu} />
    </Tafel>
  );
}

function Erstzustand({ darf }: { darf: boolean }) {
  const navigate = useNavigate();
  return (
    <Leerzustand
      titel="Noch keine Rezepte"
      aktion={
        darf ? (
          <Knopf
            auspraegung="primaer"
            onClick={() => void navigate(`${ADRESSE}/einstellungen`)}
          >
            Einrichten
          </Knopf>
        ) : undefined
      }
    >
      Tragt ein, wer wie viele Boxen braucht und mit welchem Ziel. Danach holt das
      Vorkochen Rezeptideen zum Probieren - oder ihr legt unter „Rezepte“ eigene an, die
      ihr schon kennt.
    </Leerzustand>
  );
}

// --- Bewerten ------------------------------------------------------------------------

function Bewerten({
  eintraege,
  tu,
}: {
  eintraege: Stand["bewerten"];
  tu: (was: () => Promise<unknown>) => Promise<boolean>;
}) {
  return (
    <Abschnitt titel="Wie war's?" beiwort="Ein Tipp genügt">
      <ul className={stil.zeilen}>
        {eintraege.map(({ plan_id, rezept, probe }) => (
          <li key={`${plan_id}-${rezept.id}`} className={stil.zeile}>
            <span className={stil.zeilenname}>
              {rezept.name}
              <span className={stil.leise}> · {ARTNAME[rezept.art]}</span>
            </span>
            {probe && <Etikett ton="warnung">Probe</Etikett>}
            <span className={stil.knoepfe}>
              <Knopf
                groesse="sm"
                auspraegung="sekundaer"
                onClick={() => void tu(() => api.bewerte(rezept.id, true, plan_id))}
              >
                Gut
              </Knopf>
              <Knopf
                groesse="sm"
                auspraegung="leise"
                onClick={() => void tu(() => api.bewerte(rezept.id, false, plan_id))}
              >
                Nicht nochmal
              </Knopf>
            </span>
          </li>
        ))}
      </ul>
    </Abschnitt>
  );
}

// --- Woche ---------------------------------------------------------------------------

interface WocheProps {
  plan: Plan;
  darf: boolean;
  tu: (was: () => Promise<unknown>) => Promise<boolean>;
  ersetze: (plan: Plan) => void;
  setFehler: (text: string) => void;
}

function Woche({ plan, darf, tu, ersetze, setFehler }: WocheProps) {
  const navigate = useNavigate();
  const offen = plan.status === "entwurf";
  // Vorrat ist abgewaehlt, alles andere gewaehlt - es sei denn, man hat es umgestellt.
  const [umgestellt, setUmgestellt] = useState<Map<string, boolean>>(() => new Map());
  const gewaehlt = (p: Plan["einkauf"][number]) =>
    umgestellt.get(p.zutat_id) ?? !p.vorrat;
  const [traegtEin, setTraegtEin] = useState(false);
  // Schon eingetragen, falls die Liste mittendrin abbrach - sonst stünde beim
  // zweiten Versuch alles doppelt da.
  const eingetragen = useRef(new Set<string>());

  const leer = plan.boxen.length === 0 && plan.gerichte.length === 0;
  const posten = plan.einkauf.filter(gewaehlt);

  async function aufDieListe() {
    setTraegtEin(true);
    setFehler("");
    try {
      for (const p of posten) {
        const schluessel = `${plan.id}:${p.zutat_id}`;
        if (eingetragen.current.has(schluessel)) continue;
        await api.aufDieListe(p.text, p.packungen);
        eingetragen.current.add(schluessel);
      }
      await tu(() => api.setzePlanStatus(plan.id, "einkauf"));
    } catch (f) {
      const geschafft = posten.filter((p) =>
        eingetragen.current.has(`${plan.id}:${p.zutat_id}`),
      );
      setFehler(
        `${meldung(f)} ${geschafft.length} von ${posten.length} Posten stehen schon auf der Liste; ` +
          "ein neuer Versuch trägt nur den Rest ein.",
      );
    } finally {
      setTraegtEin(false);
    }
  }

  async function ersetzeMit(was: () => Promise<Plan>) {
    setFehler("");
    try {
      ersetze(await was());
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  const baukasten = [...new Set(plan.boxen.map((b) => b.person))];
  const ueberBudget = plan.kosten_einkauf > plan.budget_woche;
  const zuLang = plan.dauer_min > plan.zeit_max_min;

  return (
    <Abschnitt
      titel={plan.status === "einkauf" ? "Eingekauft" : "Nächste Woche"}
      beiwort={
        leer
          ? undefined
          : `${plan.boxen.length + plan.gerichte.reduce((s, g) => s + g.portionen, 0)} Portionen · ${dauer(plan.dauer_min)} Kochen`
      }
    >
      {plan.luecken.map((l) => (
        <Hinweis key={`${l.person}-${l.art}`} ton="neutral">
          {l.text}
        </Hinweis>
      ))}

      {!leer && (
        <>
          <p className={stil.kennzahlen}>
            <span>
              Einkauf {euro(plan.kosten_einkauf)}
              {plan.preise_fehlen && " und mehr"}
            </span>
            <span className={ueberBudget ? stil.warnung : stil.leise}>
              Budget {euro(plan.budget_woche)}
            </span>
            {zuLang && (
              <span className={stil.warnung}>länger als {dauer(plan.zeit_max_min)}</span>
            )}
          </p>

          {darf && offen && (
            <div className={stil.handlung}>
              <Knopf
                auspraegung="primaer"
                onClick={() => void aufDieListe()}
                disabled={traegtEin || posten.length === 0}
              >
                {traegtEin ? "Trägt ein …" : `Auf die Einkaufsliste (${posten.length})`}
              </Knopf>
              <Knopf
                auspraegung="leise"
                onClick={() => void ersetzeMit(() => api.wuerfle(plan.id))}
              >
                Andere Zusammenstellung
              </Knopf>
            </div>
          )}
          {darf && plan.status === "einkauf" && (
            <div className={stil.handlung}>
              <Knopf
                auspraegung="primaer"
                onClick={() => void navigate(`${ADRESSE}/kochen`)}
              >
                {plan.schritt > 0 ? "Weiterkochen" : "Kochen starten"}
              </Knopf>
              <Knopf
                auspraegung="leise"
                onClick={() => void tu(() => api.setzePlanStatus(plan.id, "entwurf"))}
              >
                Einkauf zurücknehmen
              </Knopf>
            </div>
          )}

          {baukasten.map((person) => (
            <Baukasten
              key={person}
              person={person}
              plan={plan}
              tausche={
                darf && offen
                  ? (rid) => void ersetzeMit(() => api.tausche(plan.id, rid))
                  : undefined
              }
            />
          ))}

          {plan.gerichte.length > 0 && (
            <Gerichte
              plan={plan}
              tausche={
                darf && offen
                  ? (rid) => void ersetzeMit(() => api.tausche(plan.id, rid))
                  : undefined
              }
            />
          )}

          <details className={stil.ausklapp}>
            <summary>Einkauf ansehen ({plan.einkauf.length} Posten)</summary>
            <ul className={stil.zeilen}>
              {plan.einkauf.map((p) => (
                <li key={p.zutat_id} className={stil.zeile}>
                  <label className={stil.wahl}>
                    <input
                      type="checkbox"
                      checked={gewaehlt(p)}
                      disabled={!offen}
                      onChange={(e) =>
                        setUmgestellt(
                          new Map(umgestellt).set(p.zutat_id, e.target.checked),
                        )
                      }
                    />
                    <span className={stil.zeilenname}>
                      {p.packungen > 1 ? `${p.packungen} × ` : ""}
                      {p.text}
                    </span>
                  </label>
                  <span className={stil.leise}>
                    {p.vorrat
                      ? "Vorrat"
                      : p.kosten !== null
                        ? euro(p.kosten)
                        : `${gramm(p.gramm)}`}
                  </span>
                </li>
              ))}
            </ul>
            <p className={stil.fussnote}>
              Vorrat wie Salz und Öl ist abgewählt. Haken setzen, wenn er ausgeht.
            </p>
          </details>
        </>
      )}
    </Abschnitt>
  );
}

function Baukasten({
  person,
  plan,
  tausche,
}: {
  person: string;
  plan: Plan;
  tausche: ((rezept: string) => void) | undefined;
}) {
  const boxen = plan.boxen.filter((b) => b.person === person);
  const bausteine = new Map<
    string,
    { name: string; art: Art; gramm: number; probe: boolean }
  >();
  for (const box of boxen) {
    for (const t of box.teile) {
      const da = bausteine.get(t.rezept_id);
      bausteine.set(t.rezept_id, {
        name: t.name,
        art: t.art,
        gramm: (da?.gramm ?? 0) + t.gramm,
        probe: (da?.probe ?? false) || box.probe,
      });
    }
  }
  const ersteBox = boxen[0];
  return (
    <section className={stil.block} aria-label={`Boxen für ${person}`}>
      <h3 className={stil.blocktitel}>
        {person} <span className={stil.leise}>· {boxen.length} Boxen</span>
      </h3>
      {ersteBox && (
        <p className={stil.leise}>Je Box etwa {makros(ersteBox.naehrwerte)}</p>
      )}
      <ul className={stil.zeilen}>
        {[...bausteine.entries()].map(([rid, b]) => (
          <li key={rid} className={stil.zeile}>
            <span className={stil.art}>{ARTNAME[b.art]}</span>
            <span className={stil.zeilenname}>{b.name}</span>
            {b.probe && <Etikett ton="warnung">Probe</Etikett>}
            <span className={stil.leise}>{gramm(b.gramm)}</span>
            {tausche && (
              <Knopf groesse="sm" auspraegung="leise" onClick={() => tausche(rid)}>
                Tauschen
              </Knopf>
            )}
          </li>
        ))}
      </ul>
      <details className={stil.ausklapp}>
        <summary>Boxen einzeln</summary>
        <ol className={stil.zeilen}>
          {boxen.map((b) => (
            <li key={b.nummer} className={stil.box}>
              <span className={stil.art}>Tag {b.tag}</span>
              <Link
                className={stil.zeilenlink}
                to={`${ADRESSE}/woche/box/${plan.id}/${b.nummer}`}
              >
                {b.teile.map((t) => `${t.name} ${gramm(t.gramm)}`).join(" · ")}
              </Link>
              <span className={stil.leise}>{makros(b.naehrwerte)}</span>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}

function Gerichte({
  plan,
  tausche,
}: {
  plan: Plan;
  tausche: ((rezept: string) => void) | undefined;
}) {
  const personen = [...new Set(plan.gerichte.map((g) => g.person))];
  return (
    <>
      {personen.map((person) => (
        <section
          key={person}
          className={stil.block}
          aria-label={`Gerichte für ${person}`}
        >
          <h3 className={stil.blocktitel}>{person}</h3>
          <ul className={stil.zeilen}>
            {plan.gerichte
              .filter((g) => g.person === person)
              .map((g) => (
                <li key={`${g.rezept_id}-${g.probe}`} className={stil.zeile}>
                  <span className={stil.art}>{g.portionen} ×</span>
                  <span className={stil.zeilenname}>{g.name}</span>
                  {g.probe && <Etikett ton="warnung">Probe</Etikett>}
                  <span className={stil.leise}>{makros(g.naehrwerte)}</span>
                  {tausche && (
                    <Knopf
                      groesse="sm"
                      auspraegung="leise"
                      onClick={() => tausche(g.rezept_id)}
                    >
                      Tauschen
                    </Knopf>
                  )}
                </li>
              ))}
          </ul>
        </section>
      ))}
    </>
  );
}

// --- Probieren -----------------------------------------------------------------------

const ARTEN: { wert: Art; wort: string }[] = [
  { wert: "gericht", wort: "Gericht" },
  { wert: "eiweiss", wort: "Eiweiß" },
  { wert: "beilage", wort: "Beilage" },
  { wert: "gemuese", wort: "Gemüse" },
  { wert: "sosse", wort: "Soße" },
];

function Probieren({
  stand,
  darf,
  tu,
}: {
  stand: Stand;
  darf: boolean;
  tu: (was: () => Promise<unknown>) => Promise<boolean>;
}) {
  const [formOffen, setFormOffen] = useState(false);
  const [art, setArt] = useState<Art>("gericht");
  const [freitext, setFreitext] = useState("");
  const offeneAuftraege = stand.auftraege
    .filter((a) => a.zustand !== "fertig")
    .slice(0, 3);

  async function bestelle() {
    if (await tu(() => api.bestelle([{ art, anzahl: 2 }], freitext))) {
      setFreitext("");
      setFormOffen(false);
    }
  }

  return (
    <Abschnitt
      titel="Zum Probieren"
      beiwort={
        stand.proben.length > 0
          ? `${stand.proben.length} kommen in die nächste Woche`
          : undefined
      }
    >
      {stand.eingerichtet && !stand.schluessel && (
        <Hinweis ton="neutral" beschriftung="Neue Ideen">
          Für Ideen von Gemini fehlt ein Schlüssel. Er steht in der Verwaltung unter
          „Schlüssel &amp; Dienste“. Eigene Rezepte gehen auch ohne.
        </Hinweis>
      )}

      {stand.hindernis && offeneAuftraege.length > 0 && (
        <Hinweis ton="warnung">{stand.hindernis}</Hinweis>
      )}

      {offeneAuftraege.map((a) => (
        <p key={a.id} className={stil.auftrag}>
          <span>
            {a.wuensche.map((w) => `${w.anzahl} × ${ARTNAME[w.art]}`).join(", ")}
            {a.freitext && ` - „${a.freitext}“`}
          </span>
          {a.zustand === "gescheitert" ? (
            <>
              <span className={stil.warnung}>{a.fehler}</span>
              {darf && (
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  onClick={() => void tu(() => api.nochmal(a.id))}
                >
                  Nochmal
                </Knopf>
              )}
            </>
          ) : (
            <span className={stil.leise}>
              {a.zustand === "arbeitet" ? "Gemini denkt nach …" : "wartet"}
            </span>
          )}
        </p>
      ))}

      {stand.ideen.length === 0 &&
        stand.proben.length === 0 &&
        offeneAuftraege.length === 0 && (
          <p className={stil.leise}>
            Gerade nichts zum Probieren.
            {stand.schluessel && " Neue Ideen kommen von selbst, sobald welche fehlen."}
          </p>
        )}

      <ul className={stil.zeilen}>
        {stand.proben.map((r) => (
          <Idee key={r.id} rezept={r} darf={darf} tu={tu} />
        ))}
        {stand.ideen.map((r) => (
          <Idee key={r.id} rezept={r} darf={darf} tu={tu} />
        ))}
      </ul>

      {darf && stand.schluessel && !formOffen && (
        <div className={stil.handlung}>
          <Knopf auspraegung="sekundaer" onClick={() => setFormOffen(true)}>
            Ideen bestellen
          </Knopf>
        </div>
      )}
      {formOffen && (
        <form
          className={stil.formular}
          onSubmit={(e) => {
            e.preventDefault();
            void bestelle();
          }}
        >
          <Segmentwahl
            beschriftung="Was fehlt?"
            optionen={ARTEN}
            wert={art}
            beiWahl={setArt}
          />
          <Feld
            beschriftung="Wunsch"
            hinweis="Freiwillig, z. B. „mit Lachs“ oder „schnell“"
            value={freitext}
            maxLength={300}
            onChange={(e) => setFreitext(e.target.value)}
          />
          <div className={stil.handlung}>
            <Knopf auspraegung="primaer" type="submit">
              Zwei Ideen bestellen
            </Knopf>
            <Knopf auspraegung="leise" type="button" onClick={() => setFormOffen(false)}>
              Abbrechen
            </Knopf>
          </div>
        </form>
      )}
    </Abschnitt>
  );
}

function Idee({
  rezept,
  darf,
  tu,
}: {
  rezept: Rezept;
  darf: boolean;
  tu: (was: () => Promise<unknown>) => Promise<boolean>;
}) {
  const menge = rezept.art === "gericht" ? "je Portion" : "je 100 g";
  return (
    <li className={stil.idee}>
      <details className={stil.ausklapp}>
        <summary>
          <span className={stil.zeilenname}>{rezept.name}</span>
          <span className={stil.leise}>
            {" "}
            · {ARTNAME[rezept.art]} · {rezept.kueche} · {dauer(rezept.dauer_min)}
          </span>
          {rezept.status === "probe" && (
            <Etikett ton="warnung">In der nächsten Woche</Etikett>
          )}
        </summary>
        {rezept.beschreibung && <p>{rezept.beschreibung}</p>}
        <p className={stil.leise}>
          {makros(rezept.naehrwerte)} {menge}
          {rezept.kosten !== null && ` · ${euro(rezept.kosten)}`}
        </p>
        <ul className={stil.liste}>
          {rezept.zutaten.map((z) => (
            <li key={z.zutat_id}>
              {z.name} {gramm(z.gramm)}
            </li>
          ))}
        </ul>
      </details>
      {darf && (
        <span className={stil.knoepfe}>
          {rezept.status === "neu" ? (
            <Knopf
              groesse="sm"
              auspraegung="sekundaer"
              onClick={() => void tu(() => api.setzeStatus(rezept.id, "probe"))}
            >
              Probieren
            </Knopf>
          ) : (
            <Knopf
              groesse="sm"
              auspraegung="leise"
              onClick={() => void tu(() => api.setzeStatus(rezept.id, "neu"))}
            >
              Doch nicht
            </Knopf>
          )}
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() => void tu(() => api.setzeStatus(rezept.id, "bewaehrt"))}
          >
            Kenne ich
          </Knopf>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() => void tu(() => api.setzeStatus(rezept.id, "verworfen"))}
          >
            Weg
          </Knopf>
        </span>
      )}
    </li>
  );
}
