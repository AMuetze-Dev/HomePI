import { useCallback, useEffect, useState, type FormEvent } from "react";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  KnopfVerweis,
  Leerzustand,
  Platzhalter,
  Reihe,
  Segmentwahl,
  Statuspunkt,
  Tabelle,
  Tafel,
  Zelle,
} from "../../ui";
import {
  aendereMannschaft,
  fuegeSpielHinzu,
  holeSpiele,
  ladeAuftrag,
  ladeUeberblick,
  legeMannschaftAn,
  loescheMannschaft,
  loescheSpiel,
  loescheZugang,
  pruefeGegner,
  pruefeSpiel,
  setzeZugang,
  type Altersklasse,
  type Auftrag,
  type Gesamt,
  type Mannschaft,
  type Spiel,
  type Ueberblick,
} from "./api";
import { Ergebnis } from "./Ergebnis";
import { GegnerErgebnis } from "./Gegner";
import stil from "./SpielrechtSeite.module.css";
import { hatBegonnen, istVorbei } from "./zeit";

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; ueberblick: Ueberblick }
  | { phase: "fehler"; nachricht: string };

function offen(auftrag: Auftrag | undefined | null): auftrag is Auftrag {
  return !!auftrag && (auftrag.zustand === "angefordert" || auftrag.zustand === "laeuft");
}

function datumDeutsch(iso: string): string {
  const [jahr, monat, tag] = iso.split("-");
  return `${tag}.${monat}.${jahr}`;
}

const WOCHENTAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

function wochentag(iso: string): string {
  return WOCHENTAG[new Date(`${iso}T12:00:00`).getDay()] ?? "";
}

function mitAuftrag(ueberblick: Ueberblick, auftrag: Auftrag): Ueberblick {
  return {
    ...ueberblick,
    auftraege: [auftrag, ...ueberblick.auftraege.filter((a) => a.id !== auftrag.id)],
  };
}

export function SpielrechtSeite() {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const [zugangAendern, setZugangAendern] = useState(false);
  const [anlegen, setAnlegen] = useState(false);
  const [aktionsfehler, setAktionsfehler] = useState("");

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setZustand({ phase: "fertig", ueberblick: await ladeUeberblick(signal) });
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

  // Solange der Prüfdienst arbeitet, jede Sekunde nachsehen. Ist er fertig,
  // den ganzen Überblick neu holen - dort steht dann das Ergebnis.
  const laufender =
    zustand.phase === "fertig" ? zustand.ueberblick.auftraege.find(offen) : undefined;
  const laufenderId = laufender?.id;
  useEffect(() => {
    if (!laufenderId) return;
    const controller = new AbortController();
    const takt = window.setInterval(() => {
      void ladeAuftrag(laufenderId, controller.signal)
        .then((auftrag) => {
          if (offen(auftrag)) {
            setZustand((z) =>
              z.phase === "fertig"
                ? { phase: "fertig", ueberblick: mitAuftrag(z.ueberblick, auftrag) }
                : z,
            );
          } else {
            void laden();
          }
        })
        .catch(() => undefined);
    }, 1000);
    return () => {
      window.clearInterval(takt);
      controller.abort();
    };
  }, [laufenderId, laden]);

  /** true, wenn es geklappt hat. */
  async function handeln(aktion: () => Promise<unknown>): Promise<boolean> {
    setAktionsfehler("");
    try {
      await aktion();
      await laden();
      return true;
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
      return false;
    }
  }

  async function auftragStarten(start: () => Promise<Auftrag>) {
    setAktionsfehler("");
    try {
      const auftrag = await start();
      setZustand((z) =>
        z.phase === "fertig"
          ? { phase: "fertig", ueberblick: mitAuftrag(z.ueberblick, auftrag) }
          : z,
      );
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
    }
  }

  if (zustand.phase === "laedt") {
    return (
      <div role="status" aria-label="Wird geladen" className={stil.stapel}>
        <Platzhalter hoehe="3rem" />
        <Platzhalter hoehe="6rem" />
        <Platzhalter hoehe="6rem" />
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

  const { ueberblick } = zustand;

  if (!ueberblick.zugang || zugangAendern) {
    return (
      <Tafel titel="Spielrechtsprüfung">
        <Zugang
          kennung={ueberblick.zugang ?? ""}
          erstesMal={!ueberblick.zugang}
          onGespeichert={(neu) => {
            setZugangAendern(false);
            setZustand({ phase: "fertig", ueberblick: neu });
          }}
          onAbbrechen={ueberblick.zugang ? () => setZugangAendern(false) : undefined}
        />
      </Tafel>
    );
  }

  const mannschaft =
    ueberblick.mannschaften.find((m) => m.id === gewaehlt) ?? ueberblick.mannschaften[0];

  async function abmelden() {
    if (!window.confirm("DFBnet-Zugang hier löschen? Mannschaften und Spiele bleiben.")) {
      return;
    }
    await handeln(loescheZugang);
  }

  return (
    <Tafel titel="Spielrechtsprüfung" beiwort={mannschaft ? mannschaft.name : undefined}>
      <div className={stil.stapel}>
        {aktionsfehler && (
          <Hinweis ton="fehler" dringend>
            {aktionsfehler}
          </Hinweis>
        )}

        {anlegen && !mannschaft && (
          <MannschaftAnlegen
            altersklassen={ueberblick.altersklassen}
            onAngelegt={(neu) => {
              setAnlegen(false);
              setGewaehlt(neu.id);
              void laden();
            }}
            onAbbrechen={() => setAnlegen(false)}
          />
        )}

        {!mannschaft && !anlegen && (
          <Leerzustand
            titel="Noch keine Mannschaft"
            aktion={
              <Knopf auspraegung="primaer" onClick={() => setAnlegen(true)}>
                Mannschaft anlegen
              </Knopf>
            }
          >
            Leg die Mannschaft an, die du trainierst - mit dem Namen, wie er in DFBnet
            steht. Trainierst du mehrere, legst du jede einzeln an; sie bleiben getrennt.
          </Leerzustand>
        )}

        {ueberblick.mannschaften.length > 1 && mannschaft && (
          <Mannschaftswahl
            mannschaften={ueberblick.mannschaften}
            wert={mannschaft.id}
            onWahl={setGewaehlt}
          />
        )}

        {mannschaft && (
          <MannschaftFlaeche
            key={mannschaft.id}
            mannschaft={mannschaft}
            ueberblick={ueberblick}
            onHandeln={handeln}
            onSpieleHolen={() => void auftragStarten(() => holeSpiele(mannschaft.id))}
            onPruefen={(s) => void auftragStarten(() => pruefeSpiel(s.id))}
            onGegnerPruefen={(s) => void auftragStarten(() => pruefeGegner(s.id))}
          />
        )}

        {anlegen && mannschaft && (
          <MannschaftAnlegen
            altersklassen={ueberblick.altersklassen}
            onAngelegt={(neu) => {
              setAnlegen(false);
              setGewaehlt(neu.id);
              void laden();
            }}
            onAbbrechen={() => setAnlegen(false)}
          />
        )}

        {mannschaft && !anlegen && (
          <div className={stil.knoepfe}>
            <Knopf groesse="sm" auspraegung="leise" onClick={() => setAnlegen(true)}>
              Weitere Mannschaft anlegen
            </Knopf>
          </div>
        )}

        <p className={stil.fuss}>
          DFBnet-Kennung <strong>{ueberblick.zugang}</strong> ·{" "}
          <Knopf groesse="sm" auspraegung="leise" onClick={() => setZugangAendern(true)}>
            Zugang ändern
          </Knopf>{" "}
          <Knopf groesse="sm" auspraegung="leise" onClick={() => void abmelden()}>
            Zugang entfernen
          </Knopf>
        </p>
      </div>
    </Tafel>
  );
}

// ── Zugang ────────────────────────────────────────────────────────────────

function Zugang({
  kennung,
  erstesMal,
  onGespeichert,
  onAbbrechen,
}: {
  kennung: string;
  erstesMal: boolean;
  onGespeichert: (u: Ueberblick) => void;
  onAbbrechen?: (() => void) | undefined;
}) {
  const [benutzer, setBenutzer] = useState(kennung);
  const [passwort, setPasswort] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);

  async function absenden(e: FormEvent) {
    e.preventDefault();
    setFehler("");
    setSendet(true);
    try {
      onGespeichert(await setzeZugang(benutzer, passwort));
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <div className={stil.stapel}>
      {erstesMal && (
        <div className={stil.stapelEng}>
          <p>
            Prüf vor dem Anpfiff, ob jeder auf deinem Spielberichtsbogen spielen darf -
            nach denselben Regeln, nach denen die Staffelleitung hinterher prüft.
          </p>
          <ol className={stil.anleitung} aria-label="So geht es">
            <li>DFBnet-Zugang des Vereins hinterlegen.</li>
            <li>Deine Mannschaft anlegen, so wie sie in DFBnet heißt.</li>
            <li>
              Aufstellung in DFBnet anlegen, dann hier das Spiel wählen und prüfen lassen.
            </li>
          </ol>
        </div>
      )}
      <Karte>
        <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
          <div>
            <h2 className={stil.titel}>
              {erstesMal ? "DFBnet verbinden" : "DFBnet-Zugang ändern"}
            </h2>
            <p className={stil.leise}>
              Mit dieser Kennung liest HomePI die Aufstellung aus dem Spielbericht. Es
              wird nur gelesen, nie etwas eingetragen. Das Passwort liegt verschlüsselt
              auf dem Pi und wird nie wieder angezeigt.
            </p>
          </div>
          {fehler && (
            <Hinweis ton="fehler" dringend>
              {fehler}
            </Hinweis>
          )}
          <Feld
            beschriftung="Benutzerkennung"
            autoComplete="username"
            value={benutzer}
            onChange={(e) => setBenutzer(e.target.value)}
            required
          />
          <Feld
            beschriftung="Passwort"
            type="password"
            autoComplete="current-password"
            value={passwort}
            onChange={(e) => setPasswort(e.target.value)}
            required
          />
          <div className={stil.knoepfe}>
            <Knopf
              type="submit"
              auspraegung="primaer"
              disabled={sendet || !benutzer || !passwort}
            >
              {sendet ? "Wird gespeichert …" : "Zugang speichern"}
            </Knopf>
            {onAbbrechen && (
              <Knopf auspraegung="leise" onClick={onAbbrechen} disabled={sendet}>
                Abbrechen
              </Knopf>
            )}
          </div>
        </form>
      </Karte>
    </div>
  );
}

// ── Mannschaften ──────────────────────────────────────────────────────────

function Mannschaftswahl({
  mannschaften,
  wert,
  onWahl,
}: {
  mannschaften: Mannschaft[];
  wert: string;
  onWahl: (id: string) => void;
}) {
  // Bis vier nebeneinander; wer mehr trainiert, bekommt eine Auswahlliste -
  // zehn Segmente passen auf kein Telefon.
  if (mannschaften.length <= 4) {
    return (
      <Segmentwahl
        beschriftung="Mannschaft"
        optionen={mannschaften.map((m) => ({ wert: m.id, wort: m.name }))}
        wert={wert}
        beiWahl={onWahl}
      />
    );
  }
  return (
    <label className={stil.wahl}>
      <span className={stil.wahlName}>Mannschaft</span>
      <select
        className={stil.auswahl}
        value={wert}
        onChange={(e) => onWahl(e.target.value)}
      >
        {mannschaften.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
      </select>
    </label>
  );
}

function Altersklassenwahl({
  altersklassen,
  wert,
  onWahl,
}: {
  altersklassen: Altersklasse[];
  wert: string;
  onWahl: (w: string) => void;
}) {
  const gewaehlt = altersklassen.find((k) => k.schluessel === wert);
  return (
    <label className={stil.wahl}>
      <span className={stil.wahlName}>Altersklasse</span>
      <select
        className={stil.auswahl}
        value={wert}
        onChange={(e) => onWahl(e.target.value)}
      >
        {altersklassen.map((k) => (
          <option key={k.schluessel} value={k.schluessel} disabled={!k.freigegeben}>
            {k.freigegeben ? k.name : `${k.name} - folgt`}
          </option>
        ))}
      </select>
      {gewaehlt?.hinweis && <span className={stil.leise}>{gewaehlt.hinweis}</span>}
      {altersklassen.some((k) => !k.freigegeben) && (
        <span className={stil.leise}>
          Frauen und Jugend folgen - ihre Regeln sind noch nicht hinterlegt.
        </span>
      )}
    </label>
  );
}

function spieltageAus(text: string): number | null {
  const zahl = Number.parseInt(text, 10);
  return Number.isFinite(zahl) && zahl > 0 ? zahl : null;
}

function MannschaftAnlegen({
  altersklassen,
  onAngelegt,
  onAbbrechen,
}: {
  altersklassen: Altersklasse[];
  onAngelegt: (m: Mannschaft) => void;
  onAbbrechen: () => void;
}) {
  const [name, setName] = useState("");
  const [altersklasse, setAltersklasse] = useState(
    altersklassen.find((k) => k.freigegeben)?.schluessel ?? "herren",
  );
  const [spieltage, setSpieltage] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);

  async function absenden(e: FormEvent) {
    e.preventDefault();
    setFehler("");
    setSendet(true);
    try {
      onAngelegt(
        await legeMannschaftAn({
          name,
          altersklasse,
          spieltage: spieltageAus(spieltage),
        }),
      );
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Karte>
      <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
        <h2 className={stil.titel}>Mannschaft anlegen</h2>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <Feld
          beschriftung="Name, genau wie in DFBnet"
          hinweis="Etwa „SV Musterstadt II“ - daran erkennt HomePI deine Seite im Spielbericht."
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          minLength={2}
        />
        <Altersklassenwahl
          altersklassen={altersklassen}
          wert={altersklasse}
          onWahl={setAltersklasse}
        />
        <Feld
          beschriftung="Spieltage der Saison"
          hinweis="Für die U23-Regel: in den letzten vier Spieltagen gilt sie nicht."
          type="number"
          inputMode="numeric"
          min={1}
          max={60}
          value={spieltage}
          onChange={(e) => setSpieltage(e.target.value)}
        />
        <div className={stil.knoepfe}>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={sendet || name.trim().length < 2}
          >
            {sendet ? "Wird angelegt …" : "Anlegen"}
          </Knopf>
          <Knopf auspraegung="leise" onClick={onAbbrechen} disabled={sendet}>
            Abbrechen
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}

function MannschaftBearbeiten({
  mannschaft,
  altersklassen,
  onHandeln,
}: {
  mannschaft: Mannschaft;
  altersklassen: Altersklasse[];
  onHandeln: (aktion: () => Promise<unknown>) => Promise<boolean>;
}) {
  const [name, setName] = useState(mannschaft.name);
  const [altersklasse, setAltersklasse] = useState(mannschaft.altersklasse);
  const [spieltage, setSpieltage] = useState(
    mannschaft.spieltage === null ? "" : String(mannschaft.spieltage),
  );

  async function speichern(e: FormEvent) {
    e.preventDefault();
    await onHandeln(() =>
      aendereMannschaft(mannschaft.id, {
        name,
        altersklasse,
        spieltage: spieltageAus(spieltage),
      }),
    );
  }

  async function loeschen() {
    if (
      !window.confirm(
        `„${mannschaft.name}“ samt ihren Spielen und Prüfungen löschen? Das lässt sich nicht rückgängig machen.`,
      )
    ) {
      return;
    }
    await onHandeln(() => loescheMannschaft(mannschaft.id));
  }

  return (
    <details className={stil.aufklapp}>
      <summary>Mannschaft bearbeiten</summary>
      <form className={stil.formular} onSubmit={(e) => void speichern(e)}>
        <Feld
          beschriftung="Name, genau wie in DFBnet"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          minLength={2}
        />
        <Altersklassenwahl
          altersklassen={altersklassen}
          wert={altersklasse}
          onWahl={setAltersklasse}
        />
        <Feld
          beschriftung="Spieltage der Saison"
          type="number"
          inputMode="numeric"
          min={1}
          max={60}
          value={spieltage}
          onChange={(e) => setSpieltage(e.target.value)}
        />
        <div className={stil.knoepfe}>
          <Knopf type="submit">Speichern</Knopf>
          <Knopf auspraegung="leise" onClick={() => void loeschen()}>
            Mannschaft löschen
          </Knopf>
        </div>
      </form>
    </details>
  );
}

// ── Höhere Mannschaften ───────────────────────────────────────────────────

/**
 * Für die Stammspielerregel zählt, wer oben regelmäßig spielt. Welche
 * Mannschaften „oben“ sind, weiß DFBnet nicht sicher - der Trainer schon.
 * Bis er es bestätigt, wird aus den Namen geraten und das Ergebnis heißt
 * vorläufig.
 */
function HoehereMannschaften({
  mannschaft,
  onHandeln,
}: {
  mannschaft: Mannschaft;
  onHandeln: (aktion: () => Promise<unknown>) => Promise<boolean>;
}) {
  const [bearbeiten, setBearbeiten] = useState(!mannschaft.hoehere_bestaetigt);
  const [liste, setListe] = useState<string[]>(
    mannschaft.hoehere.length > 0 ? mannschaft.hoehere : mannschaft.vorschlag,
  );
  const [neu, setNeu] = useState("");
  const [sendet, setSendet] = useState(false);

  if (!bearbeiten) {
    return (
      <p className={stil.fuss}>
        Höhere Mannschaften:{" "}
        <strong>
          {mannschaft.hoehere.length > 0 ? mannschaft.hoehere.join(", ") : "keine"}
        </strong>{" "}
        (bestätigt) ·{" "}
        <Knopf groesse="sm" auspraegung="leise" onClick={() => setBearbeiten(true)}>
          Ändern
        </Knopf>
      </p>
    );
  }

  function hinzufuegen() {
    const name = neu.trim().replace(/\s+/g, " ");
    if (name && !liste.includes(name)) setListe([...liste, name]);
    setNeu("");
  }

  async function bestaetigen(hoehere: string[]) {
    setSendet(true);
    const geklappt = await onHandeln(() =>
      aendereMannschaft(mannschaft.id, { hoehere, hoehere_bestaetigt: true }),
    );
    setSendet(false);
    if (geklappt) setBearbeiten(false);
  }

  return (
    <Karte>
      <div className={stil.formular}>
        <div>
          <h2 className={stil.titel}>Höhere Mannschaften bestätigen</h2>
          <p className={stil.leise}>
            Für die Stammspielerregel (§ 68) zählt, wer in einer höheren Mannschaft des
            Vereins regelmäßig spielt. Welche das sind, sagst du - bis dahin ist jedes
            Ergebnis vorläufig.
            {mannschaft.vorschlag.length > 0 &&
              " Der Vorschlag stammt aus dem letzten Abruf."}
          </p>
        </div>
        {liste.length > 0 ? (
          <ul className={stil.hoehere} aria-label="Höhere Mannschaften">
            {liste.map((name) => (
              <li key={name} className={stil.hoehereEintrag}>
                <span>{name}</span>
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  aria-label={`${name} entfernen`}
                  onClick={() => setListe(liste.filter((n) => n !== name))}
                >
                  Entfernen
                </Knopf>
              </li>
            ))}
          </ul>
        ) : (
          <p className={stil.leise}>Noch keine eingetragen.</p>
        )}
        <form
          className={stil.zeile}
          onSubmit={(e) => {
            e.preventDefault();
            hinzufuegen();
          }}
        >
          <Feld
            beschriftung="Weitere höhere Mannschaft"
            value={neu}
            onChange={(e) => setNeu(e.target.value)}
          />
          <Knopf type="submit" disabled={!neu.trim()}>
            Hinzufügen
          </Knopf>
        </form>
        <div className={stil.knoepfe}>
          <Knopf
            auspraegung="primaer"
            disabled={sendet}
            onClick={() => void bestaetigen(liste)}
          >
            So stimmt es
          </Knopf>
          {liste.length > 0 && (
            <Knopf
              auspraegung="leise"
              disabled={sendet}
              onClick={() => void bestaetigen([])}
            >
              Es gibt keine höhere Mannschaft
            </Knopf>
          )}
          {mannschaft.hoehere_bestaetigt && (
            <Knopf
              auspraegung="leise"
              disabled={sendet}
              onClick={() => setBearbeiten(false)}
            >
              Abbrechen
            </Knopf>
          )}
        </div>
      </div>
    </Karte>
  );
}

// ── Spiele ────────────────────────────────────────────────────────────────

const SCHRITTE: Record<Auftrag["art"], { bis: number; wort: string }[]> = {
  pruefung: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 85, wort: "Aufstellung aus DFBnet holen" },
    { bis: 95, wort: "Regeln anwenden" },
    { bis: 100, wort: "Fertig" },
  ],
  gegner: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 85, wort: "Aufstellung des Gegners holen" },
    { bis: 95, wort: "Regeln anwenden" },
    { bis: 100, wort: "Fertig" },
  ],
  spiele: [
    { bis: 15, wort: "Bei DFBnet anmelden" },
    { bis: 90, wort: "Spiele suchen" },
    { bis: 100, wort: "Fertig" },
  ],
};

function Ablauf({
  auftrag,
  pruefdienst,
}: {
  auftrag: Auftrag;
  pruefdienst: Ueberblick["pruefdienst"];
}) {
  const schritte = SCHRITTE[auftrag.art];
  return (
    <div className={stil.stapelEng}>
      <div
        className={stil.balken}
        role="progressbar"
        aria-label="Fortschritt"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={auftrag.fortschritt}
      >
        <div
          className={stil.balkenFuellung}
          style={{
            transform: `scaleX(${Math.min(100, Math.max(0, auftrag.fortschritt)) / 100})`,
          }}
        />
      </div>
      <ol className={stil.schritte} aria-label="Ablauf">
        {schritte.map((s, i) => {
          const vorher = i === 0 ? 0 : (schritte[i - 1]?.bis ?? 0);
          const erledigt = auftrag.fortschritt >= s.bis;
          const aktiv = !erledigt && auftrag.fortschritt >= vorher;
          return (
            <li key={s.wort} className={aktiv ? stil.schrittAktiv : stil.schritt}>
              <Statuspunkt
                ton={erledigt ? "gut" : aktiv ? "akzent" : "neutral"}
                laedt={aktiv}
              />
              <span>{s.wort}</span>
            </li>
          );
        })}
      </ol>
      {auftrag.schritt && (
        <p className={stil.leise} aria-live="polite">
          {auftrag.schritt}
        </p>
      )}
      {auftrag.zustand === "angefordert" && pruefdienst !== "bereit" && (
        <Hinweis ton="warnung">
          {pruefdienst === "fehlt"
            ? "Auf diesem HomePI ist kein Prüfdienst eingerichtet - der Auftrag wird nicht abgeholt."
            : "Der Prüfdienst hat sich seit über einer Minute nicht gemeldet. Läuft sein Container?"}
        </Hinweis>
      )}
    </div>
  );
}

const STAND: Record<
  Gesamt,
  { wort: string; ton: "gut" | "warnung" | "fehler" | "neutral" }
> = {
  zulaessig: { wort: "alle spielberechtigt", ton: "gut" },
  pruefen: { wort: "selbst prüfen", ton: "warnung" },
  nicht_zulaessig: { wort: "Verstoß", ton: "fehler" },
  keine_aufstellung: { wort: "keine Aufstellung", ton: "neutral" },
};

/** „3 nicht spielberechtigt“ sagt mehr als „Verstoß“ - wenn es Spieler trifft. */
function stand(pruefung: NonNullable<Spiel["pruefung"]>): {
  wort: string;
  ton: (typeof STAND)[Gesamt]["ton"];
} {
  const gesperrt = pruefung.spieler.filter(
    (s) => s.urteil === "nicht_spielberechtigt",
  ).length;
  if (gesperrt > 0) return { wort: `${gesperrt} nicht spielberechtigt`, ton: "fehler" };
  return STAND[pruefung.gesamt];
}

/** Der Spielbericht in der Spielbericht-App - dort ändert der Trainer die Aufstellung. */
function dfbnetAdresse(kennung: string): string {
  return `https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/${encodeURIComponent(kennung)}`;
}

function nachDatum(a: Spiel, b: Spiel): number {
  // Ohne Datum ist das Spiel gerade erst hinzugekommen: nach vorn.
  return (a.datum ?? "").localeCompare(b.datum ?? "");
}

function paarung(spiel: Spiel): string {
  if (spiel.heim || spiel.gast) return `${spiel.heim || "?"} – ${spiel.gast || "?"}`;
  return `Spiel ${spiel.kennung.slice(-8)}`;
}

function MannschaftFlaeche({
  mannschaft,
  ueberblick,
  onHandeln,
  onSpieleHolen,
  onPruefen,
  onGegnerPruefen,
}: {
  mannschaft: Mannschaft;
  ueberblick: Ueberblick;
  onHandeln: (aktion: () => Promise<unknown>) => Promise<boolean>;
  onSpieleHolen: () => void;
  onPruefen: (s: Spiel) => void;
  onGegnerPruefen: (s: Spiel) => void;
}) {
  const spiele = ueberblick.spiele.filter((s) => s.mannschaft_id === mannschaft.id);
  const auftraege = ueberblick.auftraege.filter((a) => a.mannschaft_id === mannschaft.id);
  const naechstes = ueberblick.naechste[mannschaft.id];
  const laufend = auftraege.find(offen);
  const abruf = auftraege.find((a) => a.art === "spiele");
  const [aufgeklappt, setAufgeklappt] = useState<string | null>(
    laufend?.spiel_id ?? naechstes ?? null,
  );
  const [linkOffen, setLinkOffen] = useState(false);

  // Kommende Spiele zuerst, das früheste oben; gespielte eingeklappt dahinter.
  const vorbei = (s: Spiel) => s.id !== naechstes && istVorbei(s.datum);
  const kommende = spiele.filter((s) => !vorbei(s)).sort(nachDatum);
  const fruehere = spiele.filter(vorbei).sort((a, b) => nachDatum(b, a));

  function zeile(s: Spiel) {
    const istOffen = aufgeklappt === s.id;
    const pruefauftrag = auftraege.find(
      (a) => a.art === "pruefung" && a.spiel_id === s.id,
    );
    const gegnerauftrag = auftraege.find(
      (a) => a.art === "gegner" && a.spiel_id === s.id,
    );
    const etikett = s.pruefung ? stand(s.pruefung) : null;
    return (
      <Reihe
        key={s.id}
        betont={s.id === naechstes}
        onKlick={() => setAufgeklappt(istOffen ? null : s.id)}
        offen={istOffen}
        ausklappung={
          <SpielDetail
            spiel={s}
            auftrag={pruefauftrag}
            gegnerauftrag={gegnerauftrag}
            pruefdienst={ueberblick.pruefdienst}
            onPruefen={() => onPruefen(s)}
            onGegnerPruefen={() => onGegnerPruefen(s)}
            onEntfernen={() => {
              if (window.confirm(`${paarung(s)} aus der Liste entfernen?`)) {
                void onHandeln(() => loescheSpiel(s.id));
              }
            }}
          />
        }
      >
        <Zelle>
          <span className={stil.spielZelle}>
            <span className={stil.paarung}>{paarung(s)}</span>
            <span className={stil.leise}>
              {s.datum
                ? `${wochentag(s.datum)} ${datumDeutsch(s.datum)}${s.uhrzeit ? `, ${s.uhrzeit} Uhr` : ""}`
                : "Datum folgt mit der Prüfung"}
              {s.spieltag ? ` · ${s.spieltag}. Spieltag` : ""}
            </span>
          </span>
        </Zelle>
        <Zelle rechts>
          <span className={stil.etiketten}>
            {s.id === naechstes && <Etikett ton="akzent">Nächstes Spiel</Etikett>}
            {offen(pruefauftrag) || offen(gegnerauftrag) ? (
              <Etikett ton="akzent">wird geprüft</Etikett>
            ) : etikett ? (
              <Etikett ton={etikett.ton}>{etikett.wort}</Etikett>
            ) : (
              <Etikett>nicht geprüft</Etikett>
            )}
          </span>
        </Zelle>
      </Reihe>
    );
  }

  return (
    <div className={stil.stapel}>
      <HoehereMannschaften
        key={`${mannschaft.id}-${String(mannschaft.hoehere_bestaetigt)}-${mannschaft.vorschlag.join("|")}`}
        mannschaft={mannschaft}
        onHandeln={onHandeln}
      />

      <Abschnitt
        id={`spiele-${mannschaft.id}`}
        titel="Spiele"
        beiwort={spiele.length > 0 ? `${spiele.length}` : undefined}
      >
        <div className={stil.stapel}>
          {abruf && offen(abruf) && (
            <Karte>
              <Ablauf auftrag={abruf} pruefdienst={ueberblick.pruefdienst} />
            </Karte>
          )}
          {abruf?.zustand === "gescheitert" && (
            <Hinweis ton="fehler" dringend>
              Abruf gescheitert: {abruf.meldung || "ohne Angabe von Gründen"}
            </Hinweis>
          )}

          {spiele.length === 0 ? (
            <Leerzustand
              titel="Noch kein Spiel"
              aktion={
                <Knopf auspraegung="primaer" onClick={onSpieleHolen} disabled={!!laufend}>
                  Spiele aus DFBnet holen
                </Knopf>
              }
            >
              Hol die Spiele deiner Mannschaft aus DFBnet - die letzte Woche und die
              nächsten fünf. Ein einzelnes Spiel geht auch per Link aus der
              Spielbericht-App.
            </Leerzustand>
          ) : (
            kommende.length > 0 && (
              <Tabelle beschriftung="Spiele" raster="minmax(0, 1fr) auto" rechtsBuendig>
                {kommende.map(zeile)}
              </Tabelle>
            )
          )}

          {linkOffen && (
            <SpielHinzufuegen
              mannschaft={mannschaft}
              onFertig={(neu) => {
                setLinkOffen(false);
                setAufgeklappt(neu.id);
                void onHandeln(() => Promise.resolve());
              }}
              onAbbrechen={() => setLinkOffen(false)}
            />
          )}

          <div className={stil.knoepfe}>
            {spiele.length > 0 && (
              <Knopf groesse="sm" onClick={onSpieleHolen} disabled={!!laufend}>
                Spiele aus DFBnet holen
              </Knopf>
            )}
            <Knopf
              groesse="sm"
              auspraegung="leise"
              onClick={() => setLinkOffen(true)}
              disabled={linkOffen}
            >
              Spiel per Link hinzufügen
            </Knopf>
          </div>

          {fruehere.length > 0 && (
            <details className={stil.aufklapp}>
              <summary>Frühere Spiele ({fruehere.length})</summary>
              <Tabelle
                beschriftung="Frühere Spiele"
                raster="minmax(0, 1fr) auto"
                rechtsBuendig
              >
                {fruehere.map(zeile)}
              </Tabelle>
            </details>
          )}
        </div>
      </Abschnitt>

      <MannschaftBearbeiten
        key={`${mannschaft.id}-${mannschaft.name}-${mannschaft.altersklasse}-${String(mannschaft.spieltage)}`}
        mannschaft={mannschaft}
        altersklassen={ueberblick.altersklassen}
        onHandeln={onHandeln}
      />
    </div>
  );
}

function SpielDetail({
  spiel,
  auftrag,
  gegnerauftrag,
  pruefdienst,
  onPruefen,
  onGegnerPruefen,
  onEntfernen,
}: {
  spiel: Spiel;
  auftrag: Auftrag | undefined;
  gegnerauftrag: Auftrag | undefined;
  pruefdienst: Ueberblick["pruefdienst"];
  onPruefen: () => void;
  onGegnerPruefen: () => void;
  onEntfernen: () => void;
}) {
  const laeuft = offen(auftrag);
  return (
    <div className={stil.detail}>
      <div className={stil.knoepfe}>
        <Knopf auspraegung="primaer" onClick={onPruefen} disabled={laeuft}>
          {laeuft
            ? "Prüfung läuft …"
            : spiel.pruefung
              ? "Neu prüfen"
              : "Aufstellung prüfen"}
        </Knopf>
        <KnopfVerweis
          href={dfbnetAdresse(spiel.kennung)}
          target="_blank"
          rel="noopener noreferrer"
        >
          In DFBnet öffnen<span aria-hidden="true"> ↗</span>
        </KnopfVerweis>
        <Knopf
          auspraegung="leise"
          onClick={onEntfernen}
          disabled={laeuft || offen(gegnerauftrag)}
        >
          Spiel entfernen
        </Knopf>
      </div>
      {!spiel.pruefung && !laeuft && (
        <p className={stil.leise}>
          Erst die Aufstellung in DFBnet anlegen - geprüft wird, was dort auf dem
          Spielberichtsbogen steht, Bank eingeschlossen.
        </p>
      )}
      {spiel.pruefung?.gesamt === "nicht_zulaessig" && !laeuft && (
        <p className={stil.leise}>Aufstellung in DFBnet ändern, dann neu prüfen.</p>
      )}
      {laeuft && <Ablauf auftrag={auftrag} pruefdienst={pruefdienst} />}
      {auftrag?.zustand === "gescheitert" && (
        <Hinweis ton="fehler" dringend>
          Prüfung gescheitert: {auftrag.meldung || "ohne Angabe von Gründen"}
        </Hinweis>
      )}
      {spiel.pruefung && <Ergebnis pruefung={spiel.pruefung} />}
      {hatBegonnen(spiel.datum, spiel.uhrzeit) && (
        <Gegenpruefung
          spiel={spiel}
          auftrag={gegnerauftrag}
          pruefdienst={pruefdienst}
          onPruefen={onGegnerPruefen}
        />
      )}
    </div>
  );
}

/** Nach dem Anpfiff: dieselben Regeln, auf die Aufstellung des Gegners. */
function Gegenpruefung({
  spiel,
  auftrag,
  pruefdienst,
  onPruefen,
}: {
  spiel: Spiel;
  auftrag: Auftrag | undefined;
  pruefdienst: Ueberblick["pruefdienst"];
  onPruefen: () => void;
}) {
  const laeuft = offen(auftrag);
  return (
    <section className={stil.stapel} aria-label="Gegner">
      <h3 className={stil.untertitel}>Gegner</h3>
      <div className={stil.knoepfe}>
        <Knopf onClick={onPruefen} disabled={laeuft}>
          {laeuft
            ? "Prüfung läuft …"
            : spiel.gegner
              ? "Gegner neu prüfen"
              : "Gegner prüfen"}
        </Knopf>
      </div>
      {laeuft && <Ablauf auftrag={auftrag} pruefdienst={pruefdienst} />}
      {auftrag?.zustand === "gescheitert" && (
        <Hinweis ton="fehler" dringend>
          Gegenprüfung gescheitert: {auftrag.meldung || "ohne Angabe von Gründen"}
        </Hinweis>
      )}
      {spiel.gegner && <GegnerErgebnis gegner={spiel.gegner} />}
    </section>
  );
}

function SpielHinzufuegen({
  mannschaft,
  onFertig,
  onAbbrechen,
}: {
  mannschaft: Mannschaft;
  onFertig: (s: Spiel) => void;
  onAbbrechen: () => void;
}) {
  const [link, setLink] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);

  async function absenden(e: FormEvent) {
    e.preventDefault();
    setFehler("");
    setSendet(true);
    try {
      onFertig(await fuegeSpielHinzu(mannschaft.id, link));
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Karte>
      <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <Feld
          beschriftung="Link aus der Spielbericht-App"
          hinweis="Oder nur die Spielkennung. Datum und Gegner kommen mit der ersten Prüfung."
          value={link}
          onChange={(e) => setLink(e.target.value)}
          required
        />
        <div className={stil.knoepfe}>
          <Knopf type="submit" auspraegung="primaer" disabled={sendet || !link.trim()}>
            {sendet ? "Wird hinzugefügt …" : "Hinzufügen"}
          </Knopf>
          <Knopf auspraegung="leise" onClick={onAbbrechen} disabled={sendet}>
            Abbrechen
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}
