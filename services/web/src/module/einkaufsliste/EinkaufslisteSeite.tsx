import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { useDarf } from "../../anmeldung/kontext";
import {
  Abschnitt,
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Reihe,
  Segmentwahl,
  Statuspunkt,
  Tabelle,
  Tafel,
  Zelle,
} from "../../ui";
import type { ModulProps } from "../typen";
import * as api from "./api";
import stil from "./EinkaufslisteSeite.module.css";
import { euro, heute, tagLesbar, zeitLesbar } from "./darstellung";
import { istVerbindungsfehler } from "./offline";
import { useEinkauf } from "./useEinkauf";

const ID = "einkaufsliste";

function meldung(fehler: unknown): string {
  if (istVerbindungsfehler(fehler)) {
    return "Keine Verbindung. Abhaken und Melden gehen offline - das hier braucht Netz.";
  }
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}

// --- Seite --------------------------------------------------------------------

export function EinkaufslisteSeite({ unterseite = "liste" }: ModulProps) {
  if (unterseite === "meldungen") return <MeldungenSeite />;
  if (unterseite === "begriffe") return <BegriffeSeite />;
  return <ListenSeite />;
}

function ListenSeite() {
  const [tag, setTag] = useState(() => heute());
  const {
    zustand,
    laden,
    abhaken,
    melden,
    aendereAnzahl,
    entferne,
    entferneErledigte,
    eintragen,
    aktionsfehler: listenfehler,
  } = useEinkauf(tag);
  const darfSchreiben = useDarf(ID, "nutzer");
  const [formOffen, setFormOffen] = useState(false);
  const [aktionsfehler, setAktionsfehler] = useState("");
  const [ruftAb, setRuftAb] = useState(false);
  const [gleichtAb, setGleichtAb] = useState(false);

  /** Für alles, was eine Verbindung braucht. true, wenn es geklappt hat. */
  async function online(was: () => Promise<unknown>): Promise<boolean> {
    setAktionsfehler("");
    try {
      await was();
      await laden();
      return true;
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
      return false;
    }
  }

  async function neuAbrufen() {
    setRuftAb(true);
    await online(api.rufeNeuAb);
    setRuftAb(false);
  }

  async function alexaAbgleichen() {
    setGleichtAb(true);
    await online(api.gleicheAlexaAb);
    setGleichtAb(false);
  }

  if (zustand.phase === "laedt") {
    return (
      <Tafel titel="Einkaufsliste">
        <div className={stil.laden} role="status" aria-label="Einkaufsliste wird geladen">
          <Platzhalter breite="100%" hoehe="8rem" />
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Tafel>
    );
  }

  if (zustand.phase === "fehler") {
    return (
      <Tafel titel="Einkaufsliste">
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  const { stand } = zustand;
  const offen = stand.eintraege.filter((e) => !e.erledigt).length;

  return (
    <Tafel
      titel="Einkaufsliste"
      beiwort={offen === 1 ? "1 offen" : `${offen} offen`}
      aktionen={
        darfSchreiben && !formOffen ? (
          <Knopf auspraegung="primaer" onClick={() => setFormOffen(true)}>
            Eintragen
          </Knopf>
        ) : undefined
      }
    >
      <Verbindung
        offline={zustand.offline}
        geholt_am={zustand.geholt_am}
        wartend={zustand.wartend}
      />

      {(listenfehler || aktionsfehler) && (
        <Hinweis ton="fehler" dringend>
          {listenfehler || aktionsfehler}
        </Hinweis>
      )}

      {stand.alexa?.gestoert && (
        <Hinweis ton="warnung" beschriftung="Alexa">
          Was ihr Alexa ansagt, kommt gerade nicht an.{" "}
          {stand.alexa.letzter_erfolg
            ? `Zuletzt abgeglichen: ${zeitLesbar(stand.alexa.letzter_erfolg)}.`
            : "Noch kein Abgleich ist gelungen."}
        </Hinweis>
      )}

      {formOffen && darfSchreiben && (
        <Eintragen onEintragen={eintragen} onSchliessen={() => setFormOffen(false)} />
      )}

      <Liste
        eintraege={stand.eintraege}
        darfSchreiben={darfSchreiben}
        onAbhaken={(e, erledigt) => void abhaken(e, erledigt)}
        onAnzahl={aendereAnzahl}
        onEntfernen={(e) => void entferne(e)}
        onErledigteEntfernen={() => void entferneErledigte()}
      />

      {stand.alexa && (
        <AlexaZeile
          alexa={stand.alexa}
          darfSchreiben={darfSchreiben}
          offline={zustand.offline}
          gleichtAb={gleichtAb}
          onAbgleichen={() => void alexaAbgleichen()}
        />
      )}

      <Empfehlungen
        stand={stand}
        tag={tag}
        offline={zustand.offline}
        darfSchreiben={darfSchreiben}
        onTag={setTag}
        onMelden={(t) => void melden(t)}
        onAbrufen={() => void neuAbrufen()}
        ruftAb={ruftAb}
      />

      <Abrufe
        abrufe={stand.abrufe}
        darfSchreiben={darfSchreiben}
        ruftAb={ruftAb}
        offline={zustand.offline}
        onAbrufen={() => void neuAbrufen()}
      />
    </Tafel>
  );
}

function Verbindung({
  offline,
  geholt_am,
  wartend,
}: {
  offline: boolean;
  geholt_am: string;
  wartend: number;
}) {
  const warten =
    wartend === 0
      ? ""
      : wartend === 1
        ? " 1 Änderung wartet."
        : ` ${wartend} Änderungen warten.`;
  if (offline) {
    return (
      <Hinweis ton="warnung" beschriftung="Verbindung">
        Offline - du siehst den Stand vom {zeitLesbar(geholt_am)}. Abhaken und Melden
        gehen weiter und werden gesendet, sobald wieder Netz da ist.{warten}
      </Hinweis>
    );
  }
  if (wartend > 0) {
    return <Hinweis beschriftung="Verbindung">Wird gesendet …{warten}</Hinweis>;
  }
  return null;
}

// --- Eintragen ----------------------------------------------------------------

function Eintragen({
  onEintragen,
  onSchliessen,
}: {
  onEintragen: (text: string, anzahl: number) => Promise<boolean>;
  onSchliessen: () => void;
}) {
  const [text, setText] = useState("");
  const [anzahl, setAnzahl] = useState("1");
  const formular = useRef<HTMLFormElement>(null);

  // Nach dem Eintragen gleich das nächste: der Blick bleibt im Textfeld.
  const zumText = () =>
    formular.current?.querySelector<HTMLInputElement>("input")?.focus();
  useEffect(zumText, []);

  const zahl = Number(anzahl);
  const gueltig = text.trim() !== "" && Number.isInteger(zahl) && zahl >= 1 && zahl <= 99;

  async function absenden(ereignis: FormEvent) {
    ereignis.preventDefault();
    if (!gueltig) return;
    const eingabe = { text, anzahl };
    // Sofort leeren: der Eintrag steht schon in der Liste, das nächste kann
    // getippt werden.
    setText("");
    setAnzahl("1");
    zumText();
    const geklappt = await onEintragen(eingabe.text.trim(), zahl);
    // Abgelehnt - dann kommt die Eingabe zurück, sofern das Feld noch leer
    // ist. Wer schon das Nächste tippt, verliert es nicht.
    if (!geklappt) {
      setText((jetzt) => (jetzt === "" ? eingabe.text : jetzt));
      setAnzahl((jetzt) => (jetzt === "1" ? eingabe.anzahl : jetzt));
    }
  }

  return (
    <form
      ref={formular}
      className={stil.formular}
      onSubmit={(e) => void absenden(e)}
      aria-label="Eintragen"
    >
      <Feld
        beschriftung="Was?"
        hinweis="Ein Begriff wie „Milch“ findet H-Milch und Vollmilch, aber keine Milchschokolade."
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={100}
        autoComplete="off"
        required
      />
      <Feld
        beschriftung="Anzahl"
        type="number"
        inputMode="numeric"
        min={1}
        max={99}
        value={anzahl}
        onChange={(e) => setAnzahl(e.target.value)}
        className={stil.anzahlfeld}
      />
      <div className={stil.formknoepfe}>
        <Knopf type="submit" auspraegung="primaer" disabled={!gueltig}>
          Eintragen
        </Knopf>
        <Knopf type="button" auspraegung="leise" onClick={onSchliessen}>
          Fertig
        </Knopf>
      </div>
    </form>
  );
}

// --- Liste --------------------------------------------------------------------

function Liste({
  eintraege,
  darfSchreiben,
  onAbhaken,
  onAnzahl,
  onEntfernen,
  onErledigteEntfernen,
}: {
  eintraege: api.Eintrag[];
  darfSchreiben: boolean;
  onAbhaken: (e: api.Eintrag, erledigt: boolean) => void;
  onAnzahl: (e: api.Eintrag, anzahl: number) => void;
  onEntfernen: (e: api.Eintrag) => void;
  onErledigteEntfernen: () => void;
}) {
  const [offen, setOffen] = useState<string | null>(null);
  const erledigt = eintraege.filter((e) => e.erledigt).length;

  if (eintraege.length === 0) {
    return (
      <Abschnitt titel="Liste">
        <Leerzustand titel="Die Liste ist leer">
          {darfSchreiben
            ? "Trag ein, was ihr braucht - darunter steht dann, wo es diese Woche im Angebot ist."
            : "Noch hat niemand etwas eingetragen."}
        </Leerzustand>
      </Abschnitt>
    );
  }

  return (
    <Abschnitt titel="Liste" beiwort={erledigt > 0 ? `${erledigt} erledigt` : undefined}>
      {/* Eine eigene Liste statt der Tabelle: im Laden, auf dem Handy, soll
          jeder Eintrag eine Zeile bleiben - die Tabelle stapelt dort ihre
          Spalten untereinander. */}
      <ul className={stil.liste} aria-label="Einkaufsliste">
        {eintraege.map((eintrag) => (
          <li key={eintrag.id} className={stil.eintrag}>
            <div className={stil.zeile}>
              <label className={stil.abhaken}>
                <input
                  type="checkbox"
                  checked={eintrag.erledigt}
                  disabled={!darfSchreiben}
                  onChange={(e) => onAbhaken(eintrag, e.target.checked)}
                />
                <span className={eintrag.erledigt ? stil.erledigt : undefined}>
                  {eintrag.text}
                </span>
              </label>
              {eintrag.anzahl > 1 && (
                <span className={stil.menge}>{eintrag.anzahl}×</span>
              )}
              {darfSchreiben && (
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  aria-expanded={offen === eintrag.id}
                  aria-label={`${eintrag.text} ändern`}
                  onClick={() => setOffen(offen === eintrag.id ? null : eintrag.id)}
                >
                  Ändern
                </Knopf>
              )}
            </div>
            {offen === eintrag.id && (
              <div className={stil.ausklappung}>
                <Knopf
                  groesse="sm"
                  auspraegung="sekundaer"
                  disabled={eintrag.anzahl <= 1}
                  onClick={() => onAnzahl(eintrag, eintrag.anzahl - 1)}
                  aria-label={`${eintrag.text}: eins weniger`}
                >
                  −
                </Knopf>
                <span className={stil.zahl}>{eintrag.anzahl}</span>
                <Knopf
                  groesse="sm"
                  auspraegung="sekundaer"
                  disabled={eintrag.anzahl >= 99}
                  onClick={() => onAnzahl(eintrag, eintrag.anzahl + 1)}
                  aria-label={`${eintrag.text}: eins mehr`}
                >
                  +
                </Knopf>
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  onClick={() => {
                    setOffen(null);
                    onEntfernen(eintrag);
                  }}
                >
                  {eintrag.text} entfernen
                </Knopf>
              </div>
            )}
          </li>
        ))}
      </ul>
      {darfSchreiben && erledigt > 0 && (
        <div className={stil.fuss}>
          <Knopf auspraegung="sekundaer" groesse="sm" onClick={onErledigteEntfernen}>
            Erledigte entfernen
          </Knopf>
        </div>
      )}
    </Abschnitt>
  );
}

// --- Alexa --------------------------------------------------------------------

function AlexaZeile({
  alexa,
  darfSchreiben,
  offline,
  gleichtAb,
  onAbgleichen,
}: {
  alexa: api.Alexa;
  darfSchreiben: boolean;
  offline: boolean;
  gleichtAb: boolean;
  onAbgleichen: () => void;
}) {
  return (
    <div className={stil.alexa}>
      <span className={stil.status}>
        <span className={stil.leise}>
          {alexa.letzter_erfolg
            ? `Mit Alexa abgeglichen: ${zeitLesbar(alexa.letzter_erfolg)}`
            : "Noch nicht mit Alexa abgeglichen"}
        </span>
        {alexa.fehler && (
          <span className={stil.fehlertext}>Letzter Versuch: {alexa.fehler}</span>
        )}
      </span>
      {darfSchreiben && (
        <Knopf
          auspraegung="sekundaer"
          groesse="sm"
          onClick={onAbgleichen}
          disabled={gleichtAb || offline}
          grund={offline ? "Offline" : undefined}
        >
          {gleichtAb ? "Wird abgeglichen …" : "Alexa abgleichen"}
        </Knopf>
      )}
    </div>
  );
}

// --- Empfehlung ---------------------------------------------------------------

function Begruendung({ empfehlung }: { empfehlung: api.Empfehlung }) {
  const [erste, zweite] = empfehlung.rangliste;
  if (!erste || empfehlung.empfohlen === null) {
    return (
      <p className={stil.begruendung}>
        Keine Kette spart diesmal etwas an eurer Liste - die Treffer unten haben keinen
        Vergleichspreis.
      </p>
    );
  }
  const artikel =
    erste.treffer.length === 1 ? "1 Artikel" : `${erste.treffer.length} Artikeln`;
  return (
    <p className={stil.begruendung}>
      <strong>{erste.name}</strong> spart {euro(erste.ersparnis)} bei {artikel}
      {zweite
        ? ` - ${euro(erste.ersparnis - zweite.ersparnis)} mehr als ${zweite.name}.`
        : "."}
    </p>
  );
}

function Empfehlungen({
  stand,
  tag,
  offline,
  darfSchreiben,
  onTag,
  onMelden,
  onAbrufen,
  ruftAb,
}: {
  stand: api.Stand;
  tag: string;
  offline: boolean;
  darfSchreiben: boolean;
  onTag: (tag: string) => void;
  onMelden: (t: api.Treffer) => void;
  onAbrufen: () => void;
  ruftAb: boolean;
}) {
  const [offen, setOffen] = useState<string | null>(null);
  const { empfehlung } = stand;
  const offeneEintraege = stand.eintraege.some((e) => !e.erledigt);
  const nieAbgerufen = stand.abrufe.every((a) => a.letzter_erfolg === null);

  const tagwahl = (
    <Feld
      beschriftung="Einkaufstag"
      type="date"
      value={tag}
      disabled={offline}
      title={offline ? "Offline lässt sich der Tag nicht wechseln" : undefined}
      onChange={(e) => e.target.value && onTag(e.target.value)}
      className={stil.tagfeld}
    />
  );

  let inhalt;
  if (!offeneEintraege) {
    inhalt = (
      <Leerzustand titel="Nichts zu vergleichen">
        Sobald etwas offen auf der Liste steht, steht hier, wo es am {tagLesbar(tag)} am
        meisten spart.
      </Leerzustand>
    );
  } else if (nieAbgerufen) {
    inhalt = (
      <Leerzustand
        titel="Noch keine Angebote abgerufen"
        aktion={
          darfSchreiben ? (
            <Knopf
              auspraegung="sekundaer"
              onClick={onAbrufen}
              disabled={ruftAb || offline}
            >
              {ruftAb ? "Wird abgerufen …" : "Jetzt abrufen"}
            </Knopf>
          ) : undefined
        }
      >
        Die Prospekte werden jeden Morgen um 5 Uhr geholt.
      </Leerzustand>
    );
  } else {
    inhalt = (
      <>
        <Begruendung empfehlung={empfehlung} />
        {empfehlung.rangliste.length > 0 && (
          <Tabelle
            beschriftung="Rangliste der Ketten"
            raster="minmax(0, 1.2fr) minmax(0, 1fr) minmax(0, 1fr)"
            spalten={["Kette", "Ersparnis", "Treffer"]}
            rechtsBuendig
          >
            {empfehlung.rangliste.map((w) => (
              <Reihe
                key={w.kette}
                betont={w.kette === empfehlung.empfohlen}
                onKlick={() => setOffen(offen === w.kette ? null : w.kette)}
                offen={offen === w.kette}
                ausklappung={
                  <TrefferListe
                    treffer={w.treffer}
                    darfMelden={darfSchreiben}
                    onMelden={onMelden}
                  />
                }
              >
                <Zelle>
                  <span className={stil.kette}>
                    {w.name}
                    {w.kette === empfehlung.empfohlen && (
                      <Etikett ton="akzent">Empfehlung</Etikett>
                    )}
                  </span>
                </Zelle>
                <Zelle>{euro(w.ersparnis)}</Zelle>
                <Zelle rechts>
                  {w.treffer.length}
                  {w.ohne_ersparnis > 0 && (
                    <span className={stil.leise}>
                      {" "}
                      ({w.ohne_ersparnis} ohne Vergleich)
                    </span>
                  )}
                </Zelle>
              </Reihe>
            ))}
          </Tabelle>
        )}
        {empfehlung.ohne_treffer.length > 0 && (
          <p className={stil.leise}>
            Kein Angebot für: {empfehlung.ohne_treffer.join(", ")}
          </p>
        )}
      </>
    );
  }

  return (
    <>
      <Abschnitt titel="Wo einkaufen?" beiwort={`Angebote am ${tagLesbar(tag)}`} regel>
        <div className={stil.tagzeile}>{tagwahl}</div>
        {inhalt}
      </Abschnitt>
      {offeneEintraege &&
        empfehlung.ohne_rangliste.map((w) => (
          <Abschnitt
            key={w.kette}
            titel={w.name}
            beiwort="nennt keine Streichpreise - deshalb nicht in der Rangliste"
          >
            <TrefferListe
              treffer={w.treffer}
              darfMelden={darfSchreiben}
              onMelden={onMelden}
            />
          </Abschnitt>
        ))}
    </>
  );
}

function Grundpreis({ angebot }: { angebot: api.Angebot }) {
  if (angebot.grundpreis === null) return null;
  return (
    <span>
      {euro(angebot.grundpreis)}/{angebot.grundeinheit ?? "?"}
    </span>
  );
}

function TrefferListe({
  treffer,
  darfMelden,
  onMelden,
}: {
  treffer: api.Treffer[];
  darfMelden: boolean;
  onMelden: (t: api.Treffer) => void;
}) {
  return (
    <ul className={stil.treffer} aria-label="Treffer">
      {treffer.map((t) => {
        const a = t.angebot;
        return (
          <li key={`${t.eintrag_id}-${a.titel}`} className={stil.treffereintrag}>
            <div className={stil.trefferkopf}>
              <span className={stil.leise}>
                {t.eintrag}
                {t.anzahl > 1 ? ` (${t.anzahl}×)` : ""}
              </span>
              <span className={stil.produkt}>
                {a.link ? (
                  <a href={a.link} target="_blank" rel="noreferrer">
                    {a.titel}
                  </a>
                ) : (
                  a.titel
                )}
              </span>
            </div>
            <div className={stil.preiszeile}>
              <strong>{euro(a.preis)}</strong>
              {a.streichpreis !== null && (
                <span className={stil.leise}>
                  {a.streichpreis_art === "UVP" ? "UVP" : "statt"} {euro(a.streichpreis)}
                </span>
              )}
              <Grundpreis angebot={a} />
              {a.menge && <span className={stil.leise}>{a.menge}</span>}
              {a.bedingung && <Etikett ton="neutral">{a.bedingung}</Etikett>}
              <span className={stil.leise}>bis {tagLesbar(a.gueltig_bis)}</span>
            </div>
            <div className={stil.trefferfuss}>
              <span>
                {t.ersparnis === null ? (
                  <span className={stil.leise}>ohne Vergleichspreis</span>
                ) : (
                  <>spart {euro(t.ersparnis)}</>
                )}
              </span>
              {t.gemeldet ? (
                <Etikett ton="warnung">als falsch gemeldet</Etikett>
              ) : (
                darfMelden && (
                  <Knopf
                    groesse="sm"
                    auspraegung="leise"
                    onClick={() => onMelden(t)}
                    aria-label={`${a.titel} passt nicht zu ${t.begriff}`}
                  >
                    Passt nicht
                  </Knopf>
                )
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

// --- Abrufe -------------------------------------------------------------------

function Abrufe({
  abrufe,
  darfSchreiben,
  ruftAb,
  offline,
  onAbrufen,
}: {
  abrufe: api.Abruf[];
  darfSchreiben: boolean;
  ruftAb: boolean;
  offline: boolean;
  onAbrufen: () => void;
}) {
  return (
    <Abschnitt titel="Prospekte" beiwort="werden jeden Morgen um 5 Uhr geholt">
      <Tabelle beschriftung="Abrufstatus je Kette" raster="minmax(0, 1fr) minmax(0, 2fr)">
        {abrufe.map((a) => (
          <Reihe key={a.kette}>
            <Zelle>
              <span className={stil.kette}>
                <Statuspunkt
                  ton={a.fehler ? "warnung" : a.letzter_erfolg ? "gut" : "neutral"}
                  laedt={ruftAb}
                />
                {a.name}
              </span>
            </Zelle>
            <Zelle>
              <span className={stil.status}>
                {a.letzter_erfolg
                  ? `${a.anzahl} Angebote · Stand ${zeitLesbar(a.letzter_erfolg)}`
                  : "noch nicht abgerufen"}
                {a.fehler && (
                  <span className={stil.fehlertext}>Letzter Versuch: {a.fehler}</span>
                )}
              </span>
            </Zelle>
          </Reihe>
        ))}
      </Tabelle>
      {darfSchreiben && (
        <div className={stil.fuss}>
          <Knopf
            auspraegung="sekundaer"
            groesse="sm"
            onClick={onAbrufen}
            disabled={ruftAb || offline}
            grund={offline ? "Offline" : undefined}
          >
            {ruftAb ? "Wird abgerufen …" : "Neu abrufen"}
          </Knopf>
        </div>
      )}
    </Abschnitt>
  );
}

// --- Meldungen ----------------------------------------------------------------

const STATUS: readonly { wert: api.Meldungsstatus; wort: string }[] = [
  { wert: "offen", wort: "Offen" },
  { wert: "bestaetigt", wort: "Bestätigt" },
  { wert: "abgelehnt", wort: "Abgelehnt" },
];

const KETTEN: Record<string, string> = {
  penny: "Penny",
  aldi_nord: "Aldi Nord",
  kaufland: "Kaufland",
  netto: "Netto",
};

function useLaden<T>(holen: (signal?: AbortSignal) => Promise<T>) {
  const [zustand, setZustand] = useState<
    | { phase: "laedt" }
    | { phase: "fertig"; daten: T }
    | { phase: "fehler"; nachricht: string }
  >({ phase: "laedt" });
  const laden = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const daten = await holen(signal);
        if (!signal?.aborted) setZustand({ phase: "fertig", daten });
      } catch (fehler) {
        if (!signal?.aborted) setZustand({ phase: "fehler", nachricht: meldung(fehler) });
      }
    },
    [holen],
  );
  useEffect(() => {
    const steuerung = new AbortController();
    void laden(steuerung.signal);
    return () => steuerung.abort();
  }, [laden]);
  return { zustand, laden };
}

function MeldungenSeite() {
  const [status, setStatus] = useState<api.Meldungsstatus>("offen");
  const holen = useCallback(
    (signal?: AbortSignal) => api.ladeMeldungen(status, signal),
    [status],
  );
  const { zustand, laden } = useLaden(holen);
  const darfVerwalten = useDarf(ID, "verwalter");
  const [aktionsfehler, setAktionsfehler] = useState("");

  async function entscheide(m: api.Meldung, wie: "bestaetigen" | "ablehnen") {
    setAktionsfehler("");
    try {
      await api.entscheide(m.id, wie);
      await laden();
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
    }
  }

  const anzahl = zustand.phase === "fertig" ? zustand.daten.length : null;

  return (
    <Tafel
      titel="Meldungen"
      beiwort={
        anzahl === null
          ? undefined
          : `${anzahl} ${STATUS.find((s) => s.wert === status)?.wort.toLowerCase()}`
      }
    >
      <p className={stil.erklaerung}>
        „Passt nicht“ an einem Treffer landet hier. Bis ein Verwalter bestätigt, zählt die
        Zuordnung weiter; danach fällt das Produkt für diesen Begriff dauerhaft weg.
      </p>
      <Segmentwahl
        beschriftung="Welche Meldungen"
        optionen={STATUS}
        wert={status}
        beiWahl={setStatus}
      />
      {aktionsfehler && (
        <Hinweis ton="fehler" dringend>
          {aktionsfehler}
        </Hinweis>
      )}
      {zustand.phase === "laedt" && (
        <div role="status" aria-label="Meldungen werden geladen">
          <Platzhalter breite="100%" hoehe="6rem" />
        </div>
      )}
      {zustand.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      )}
      {zustand.phase === "fertig" && zustand.daten.length === 0 && (
        <Leerzustand titel={status === "offen" ? "Nichts zu prüfen" : "Keine Meldungen"}>
          {status === "offen"
            ? "Niemand hat eine Zuordnung als falsch gemeldet."
            : "Hier steht noch nichts."}
        </Leerzustand>
      )}
      {zustand.phase === "fertig" && zustand.daten.length > 0 && (
        <Tabelle
          beschriftung="Meldungen"
          raster={
            darfVerwalten && status === "offen"
              ? "minmax(0, 1fr) minmax(0, 2fr) auto"
              : "minmax(0, 1fr) minmax(0, 2fr)"
          }
        >
          {zustand.daten.map((m) => (
            <Reihe key={m.id}>
              <Zelle>
                <strong>{m.begriff}</strong>
              </Zelle>
              <Zelle>
                <span className={stil.status}>
                  {m.produkt}
                  <span className={stil.leise}>
                    {KETTEN[m.kette] ?? m.kette} · gemeldet von {m.gemeldet_von} am{" "}
                    {zeitLesbar(m.gemeldet_am)}
                    {m.entschieden_von && ` · entschieden von ${m.entschieden_von}`}
                  </span>
                </span>
              </Zelle>
              {darfVerwalten && status === "offen" && (
                <Zelle rechts>
                  <span className={stil.knoepfe}>
                    <Knopf
                      groesse="sm"
                      auspraegung="sekundaer"
                      onClick={() => void entscheide(m, "bestaetigen")}
                      aria-label={`${m.produkt} bei ${m.begriff} aussortieren`}
                    >
                      Bestätigen
                    </Knopf>
                    <Knopf
                      groesse="sm"
                      auspraegung="leise"
                      onClick={() => void entscheide(m, "ablehnen")}
                      aria-label={`${m.produkt} bei ${m.begriff} behalten`}
                    >
                      Ablehnen
                    </Knopf>
                  </span>
                </Zelle>
              )}
            </Reihe>
          ))}
        </Tabelle>
      )}
    </Tafel>
  );
}

// --- Begriffe -----------------------------------------------------------------

function liste(text: string): string[] {
  return text
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
}

function BegriffFormular({
  begriff,
  onSpeichern,
  onEntfernen,
  onAbbrechen,
}: {
  begriff?: api.Begriff;
  onSpeichern: (daten: api.BegriffEingabe) => Promise<boolean>;
  onEntfernen?: () => void;
  onAbbrechen: () => void;
}) {
  const [name, setName] = useState(begriff?.name ?? "");
  const [unter, setUnter] = useState(begriff?.unterbegriffe.join(", ") ?? "");
  const [aus, setAus] = useState(begriff?.ausschluesse.join(", ") ?? "");
  const [laeuft, setLaeuft] = useState(false);

  async function absenden(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || laeuft) return;
    setLaeuft(true);
    await onSpeichern({
      name: name.trim(),
      unterbegriffe: liste(unter),
      ausschluesse: liste(aus),
    });
    setLaeuft(false);
  }

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => void absenden(e)}
      aria-label={begriff ? `${begriff.name} bearbeiten` : "Begriff anlegen"}
    >
      <Feld
        beschriftung="Begriff"
        value={name}
        onChange={(e) => setName(e.target.value)}
        maxLength={60}
        required
      />
      <Feld
        beschriftung="Unterbegriffe"
        hinweis="Mit Komma getrennt, etwa: H-Milch, Vollmilch"
        value={unter}
        onChange={(e) => setUnter(e.target.value)}
      />
      <Feld
        beschriftung="Ausschlüsse"
        hinweis="Was nur so aussieht, etwa: Buttermilch, Kokosmilch"
        value={aus}
        onChange={(e) => setAus(e.target.value)}
      />
      <div className={stil.formknoepfe}>
        <Knopf type="submit" auspraegung="primaer" disabled={!name.trim() || laeuft}>
          {laeuft ? "Wird gespeichert …" : "Speichern"}
        </Knopf>
        {onEntfernen && (
          <Knopf type="button" auspraegung="sekundaer" onClick={onEntfernen}>
            Entfernen
          </Knopf>
        )}
        <Knopf type="button" auspraegung="leise" onClick={onAbbrechen}>
          Abbrechen
        </Knopf>
      </div>
    </form>
  );
}

function BegriffeSeite() {
  const { zustand, laden } = useLaden(api.ladeBegriffe);
  const darfVerwalten = useDarf(ID, "verwalter");
  const [neu, setNeu] = useState(false);
  const [offen, setOffen] = useState<string | null>(null);
  const [aktionsfehler, setAktionsfehler] = useState("");

  async function aktion(was: () => Promise<unknown>): Promise<boolean> {
    setAktionsfehler("");
    try {
      await was();
      await laden();
      return true;
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
      return false;
    }
  }

  const anzahl = zustand.phase === "fertig" ? zustand.daten.length : null;

  return (
    <Tafel
      titel="Begriffe"
      beiwort={anzahl === null ? undefined : `${anzahl} Begriffe`}
      aktionen={
        darfVerwalten && !neu ? (
          <Knopf auspraegung="primaer" onClick={() => setNeu(true)}>
            Begriff anlegen
          </Knopf>
        ) : undefined
      }
    >
      <p className={stil.erklaerung}>
        Ein Eintrag wie „Milch“ findet jedes Angebot, dessen Name auf Milch endet oder
        einen Unterbegriff enthält - „Vollmilch“ ja, „Milchschokolade“ nein. Ausschlüsse
        fangen ab, was nur so aussieht. Was nicht hier steht, wird als Freitext gesucht.
      </p>
      {aktionsfehler && (
        <Hinweis ton="fehler" dringend>
          {aktionsfehler}
        </Hinweis>
      )}
      {neu && (
        <BegriffFormular
          onSpeichern={async (daten) => {
            const geklappt = await aktion(() => api.legeBegriffAn(daten));
            if (geklappt) setNeu(false);
            return geklappt;
          }}
          onAbbrechen={() => setNeu(false)}
        />
      )}
      {zustand.phase === "laedt" && (
        <div role="status" aria-label="Begriffe werden geladen">
          <Platzhalter breite="100%" hoehe="10rem" />
        </div>
      )}
      {zustand.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      )}
      {zustand.phase === "fertig" && (
        <Tabelle
          beschriftung="Begriffe"
          raster="minmax(0, 1fr) minmax(0, 3fr)"
          spalten={["Begriff", "Unterbegriffe"]}
        >
          {zustand.daten.map((b) => (
            <Reihe
              key={b.id}
              {...(darfVerwalten
                ? { onKlick: () => setOffen(offen === b.id ? null : b.id) }
                : {})}
              offen={offen === b.id}
              ausklappung={
                darfVerwalten ? (
                  <BegriffFormular
                    begriff={b}
                    onSpeichern={async (daten) => {
                      const geklappt = await aktion(() =>
                        api.aendereBegriff(b.id, daten),
                      );
                      if (geklappt) setOffen(null);
                      return geklappt;
                    }}
                    onEntfernen={() => {
                      setOffen(null);
                      void aktion(() => api.entferneBegriff(b.id));
                    }}
                    onAbbrechen={() => setOffen(null)}
                  />
                ) : undefined
              }
            >
              <Zelle>
                <strong>{b.name}</strong>
              </Zelle>
              <Zelle>
                <span className={stil.status}>
                  {b.unterbegriffe.join(", ") || "-"}
                  {b.ausschluesse.length > 0 && (
                    <span className={stil.leise}>nicht: {b.ausschluesse.join(", ")}</span>
                  )}
                </span>
              </Zelle>
            </Reihe>
          ))}
        </Tabelle>
      )}
    </Tafel>
  );
}
