import { useCallback, useEffect, useState } from "react";

import { meldung } from "../../api/client";
import {
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Reihe,
  Tabelle,
  Tafel,
  Zelle,
} from "../../ui";
import {
  ladeFremddienste,
  pruefeFremddienst,
  setzeFremddienst,
  type Fremddienst,
  type Fremddienste,
  type Fremdwert,
} from "./api";
import stil from "./VerwaltungSeite.module.css";

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; daten: Fremddienste }
  | { phase: "fehler"; nachricht: string };

const schluessel = (d: Fremddienst) => `${d.artefakt}/${d.id}`;
const istDa = (w: Fremdwert) => w.quelle === "oberflaeche" || w.quelle === "umgebung";
//: Nur das lässt sich hier entfernen - die .env ändert diese Seite nicht.
const istEintrag = (w: Fremdwert) =>
  w.quelle === "oberflaeche" || w.quelle === "unlesbar";

function Stand({ werte }: { werte: Fremdwert[] }) {
  if (werte.some((w) => w.quelle === "unlesbar")) {
    return <Etikett ton="warnung">unlesbar</Etikett>;
  }
  if (werte.every(istDa)) return <Etikett ton="gut">eingetragen</Etikett>;
  if (werte.some(istDa)) return <Etikett ton="warnung">unvollständig</Etikett>;
  return <Etikett>nicht eingetragen</Etikett>;
}

function datum(zeit: string): string {
  return new Date(zeit).toLocaleDateString("de-DE", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

/** Was über den geltenden Wert zu sagen ist, ohne ihn zu zeigen. */
function herkunft(w: Fremdwert): string {
  const ende = w.geheim && w.anzeige ? `, endet auf ${w.anzeige}` : "";
  switch (w.quelle) {
    case "fehlt":
      return "Noch nicht eingetragen.";
    case "umgebung":
      return `Kommt aus der .env${ende}. Ein Eintrag hier geht vor.`;
    case "unlesbar":
      return "Nicht mehr lesbar, weil der Hauptschlüssel des Servers gewechselt hat. Trag ihn neu ein.";
    case "oberflaeche": {
      const wann = w.geaendert ? ` am ${datum(w.geaendert)}` : "";
      return `Hier eingetragen${ende}. Geändert${wann} von ${w.geaendert_von}.`;
    }
  }
}

/**
 * Schlüssel und Adressen fremder Dienste, im laufenden Betrieb änderbar.
 *
 * Ein gespeicherter Schlüssel kommt nie zurück: Das Feld bleibt leer, daneben
 * steht nur sein Ende. Welche Dienste es gibt, sagen die Artefakte - eine
 * Liste gibt es hier nicht.
 */
export function FremddiensteTafel() {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [offen, setOffen] = useState<string | null>(null);

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const daten = await ladeFremddienste(signal);
      setZustand({ phase: "fertig", daten });
    } catch (fehler) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(fehler) });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  if (zustand.phase === "laedt") {
    return (
      <Tafel titel="Schlüssel & Dienste">
        <div className={stil.laden} role="status" aria-label="Dienste werden geladen">
          <Platzhalter breite="100%" hoehe="4rem" />
          <Platzhalter breite="100%" hoehe="14rem" />
        </div>
      </Tafel>
    );
  }
  if (zustand.phase === "fehler") {
    return (
      <Tafel titel="Schlüssel & Dienste">
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  const { dienste, hindernis } = zustand.daten;

  function ersetze(neu: Fremddienst) {
    setZustand((alt) =>
      alt.phase === "fertig"
        ? {
            phase: "fertig",
            daten: {
              ...alt.daten,
              dienste: alt.daten.dienste.map((d) =>
                schluessel(d) === schluessel(neu) ? neu : d,
              ),
            },
          }
        : alt,
    );
  }

  return (
    <Tafel
      titel="Schlüssel & Dienste"
      beiwort={
        dienste.length > 0 &&
        `${dienste.filter((d) => d.werte.every(istDa)).length} von ${dienste.length} eingetragen`
      }
    >
      {hindernis && <Hinweis ton="warnung">{hindernis}</Hinweis>}
      {dienste.length === 0 ? (
        <Leerzustand titel="Keine Dienste">
          Keine Anwendung auf diesem Server braucht gerade einen fremden Dienst.
        </Leerzustand>
      ) : (
        <>
          <p className={stil.leerhinweis}>
            Änderungen gelten sofort, ohne Neustart. Gespeicherte Schlüssel liegen
            verschlüsselt auf dem Pi und werden nicht wieder angezeigt.
          </p>
          <Tabelle
            beschriftung="Dienste"
            raster="1.6fr 1.1fr 1fr"
            spalten={["Dienst", "Zustand", "Für"]}
          >
            {dienste.map((d) => {
              const kennung = schluessel(d);
              return (
                <Reihe
                  key={kennung}
                  offen={offen === kennung}
                  onKlick={() => setOffen(offen === kennung ? null : kennung)}
                  ausklappung={
                    <Dienstformular
                      dienst={d}
                      gesperrt={hindernis !== null}
                      onGeaendert={ersetze}
                    />
                  }
                >
                  <Zelle>{d.titel}</Zelle>
                  <Zelle>
                    <Stand werte={d.werte} />
                  </Zelle>
                  <Zelle leise>{d.artefakt_titel}</Zelle>
                </Reihe>
              );
            })}
          </Tabelle>
        </>
      )}
    </Tafel>
  );
}

/** Offenes steht im Feld, Geheimes nie. */
function ausgangswerte(dienst: Fremddienst): Record<string, string> {
  return Object.fromEntries(dienst.werte.map((w) => [w.name, w.geheim ? "" : w.anzeige]));
}

type Rueckmeldung = { ton: "gut" | "warnung" | "fehler"; text: string };

function Dienstformular({
  dienst,
  gesperrt,
  onGeaendert,
}: {
  dienst: Fremddienst;
  gesperrt: boolean;
  onGeaendert: (neu: Fremddienst) => void;
}) {
  const [eingaben, setEingaben] = useState(() => ausgangswerte(dienst));
  const [passwort, setPasswort] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  const [rueckmeldung, setRueckmeldung] = useState<Rueckmeldung | null>(null);

  async function pruefen(vorweg = "") {
    const { ok, meldung: text } = await pruefeFremddienst(dienst.artefakt, dienst.id);
    setRueckmeldung({ ton: ok ? "gut" : "warnung", text: vorweg + text });
  }

  /** Eine Handlung zur Zeit; was schiefgeht, steht wörtlich da. */
  async function handle(aktion: () => Promise<void>) {
    if (laeuft) return;
    setLaeuft(true);
    setRueckmeldung(null);
    try {
      await aktion();
    } catch (fehler) {
      setRueckmeldung({ ton: "fehler", text: meldung(fehler) });
    } finally {
      setLaeuft(false);
    }
  }

  async function schicke(werte: Record<string, string | null>, danach: () => unknown) {
    if (Object.keys(werte).length === 0) {
      setRueckmeldung({ ton: "fehler", text: "Es wurde nichts geändert." });
      return;
    }
    if (passwort === "") {
      setRueckmeldung({
        ton: "fehler",
        text: "Gib zur Bestätigung dein Passwort für HomePI ein.",
      });
      return;
    }
    await handle(async () => {
      const neu = await setzeFremddienst(dienst.artefakt, dienst.id, passwort, werte);
      onGeaendert(neu);
      setEingaben(ausgangswerte(neu));
      setPasswort("");
      await danach();
    });
  }

  function speichern(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    const vorher = ausgangswerte(dienst);
    const geaendert = Object.fromEntries(
      Object.entries(eingaben).filter(
        ([name, wert]) => wert.trim() !== "" && wert !== vorher[name],
      ),
    );
    void schicke(geaendert, () => pruefen("Gespeichert. "));
  }

  function entfernen() {
    const weg = dienst.werte.filter(istEintrag).map((w) => [w.name, null] as const);
    void schicke(Object.fromEntries(weg), () =>
      setRueckmeldung({
        ton: "gut",
        text: "Entfernt. Steht in der .env ein Wert, gilt jetzt der.",
      }),
    );
  }

  return (
    <form className={stil.ausklappung} onSubmit={speichern}>
      {dienst.beschreibung && <p className={stil.leerhinweis}>{dienst.beschreibung}</p>}

      <div className={stil.dienstfelder}>
        {dienst.werte.map((w) => (
          <Feld
            key={w.name}
            beschriftung={w.titel}
            // Kein Passwortfeld: Neben dem eigenen Passwort hielte der
            // Browser das für einen Passwortwechsel und böte an, den
            // Schlüssel als neues Passwort zu merken.
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            placeholder={w.geheim && istDa(w) ? "unverändert" : undefined}
            hinweis={[herkunft(w), w.hinweis].filter(Boolean).join(" ")}
            value={eingaben[w.name] ?? ""}
            onChange={(e) => setEingaben((alt) => ({ ...alt, [w.name]: e.target.value }))}
          />
        ))}
        <Feld
          beschriftung="Dein Passwort"
          type="password"
          autoComplete="current-password"
          hinweis="Das von deinem HomePI-Konto, zur Bestätigung."
          value={passwort}
          onChange={(e) => setPasswort(e.target.value)}
        />
      </div>

      {rueckmeldung && (
        <Hinweis ton={rueckmeldung.ton} dringend={rueckmeldung.ton === "fehler"}>
          {rueckmeldung.text}
        </Hinweis>
      )}

      <div className={stil.aktionen}>
        <Knopf
          arbeitet={laeuft}
          arbeitsText="Einen Moment …"
          type="submit"
          groesse="sm"
          auspraegung="primaer"
          disabled={laeuft || gesperrt}
        >
          Speichern und prüfen
        </Knopf>
        <Knopf
          type="button"
          groesse="sm"
          disabled={laeuft}
          onClick={() => void handle(() => pruefen())}
        >
          Nur prüfen
        </Knopf>
        {dienst.werte.some(istEintrag) && (
          <Knopf
            type="button"
            groesse="sm"
            auspraegung="leise"
            disabled={laeuft}
            onClick={entfernen}
          >
            Einträge entfernen
          </Knopf>
        )}
      </div>
    </form>
  );
}
