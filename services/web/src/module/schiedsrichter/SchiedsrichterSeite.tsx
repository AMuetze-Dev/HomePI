import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import {
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Statuspunkt,
} from "../../ui";
import {
  holeSpiele,
  ladeAuftrag,
  ladeUeberblick,
  loescheZugang,
  setzeZugang,
  type Auftrag,
  type Spiel,
  type Ueberblick,
} from "./api";
import { Quittung } from "./Quittung";
import { datumDeutsch, wannGeholt, wochentag } from "./vorlage";
import stil from "./SchiedsrichterSeite.module.css";

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; ueberblick: Ueberblick }
  | { phase: "fehler"; nachricht: string };

function meldung(fehler: unknown): string {
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}

function offen(auftrag: Auftrag | null): auftrag is Auftrag {
  return (
    auftrag !== null &&
    (auftrag.zustand === "angefordert" || auftrag.zustand === "laeuft")
  );
}

/** Älter als das, und die Liste wird beim Öffnen von selbst neu geholt -
 *  angezeigt wird sie trotzdem sofort. */
const VERALTET_MS = 6 * 60 * 60 * 1000;

export function SchiedsrichterSeite() {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [gewaehlt, setGewaehlt] = useState<Spiel | null>(null);
  const [aktionsfehler, setAktionsfehler] = useState("");
  const [aendern, setAendern] = useState(false);
  const selbstGeholt = useRef(false);

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const ueberblick = await ladeUeberblick(signal);
      setZustand({ phase: "fertig", ueberblick });
      return ueberblick;
    } catch (fehler) {
      if (signal?.aborted) return null;
      setZustand({ phase: "fehler", nachricht: meldung(fehler) });
      return null;
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      const ueberblick = await laden(controller.signal);
      if (!ueberblick?.zugang || offen(ueberblick.auftrag) || selbstGeholt.current)
        return;
      const alt =
        !ueberblick.spiele_geholt ||
        Date.now() - new Date(ueberblick.spiele_geholt).getTime() > VERALTET_MS;
      if (!alt) return;
      selbstGeholt.current = true;
      try {
        const auftrag = await holeSpiele();
        setZustand({ phase: "fertig", ueberblick: { ...ueberblick, auftrag } });
      } catch {
        /* still: die alte Liste steht ja da */
      }
    })();
    return () => controller.abort();
  }, [laden]);

  // Solange ein Abruf läuft, jede Sekunde nachsehen.
  const laufend = zustand.phase === "fertig" && offen(zustand.ueberblick.auftrag);
  const auftragId =
    zustand.phase === "fertig" ? zustand.ueberblick.auftrag?.id : undefined;
  useEffect(() => {
    if (!laufend || !auftragId) return;
    const controller = new AbortController();
    const takt = window.setInterval(() => {
      void ladeAuftrag(auftragId, controller.signal)
        .then((auftrag) => {
          if (offen(auftrag)) {
            setZustand((z) =>
              z.phase === "fertig"
                ? { phase: "fertig", ueberblick: { ...z.ueberblick, auftrag } }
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
  }, [laufend, auftragId, laden]);

  async function abrufen() {
    setAktionsfehler("");
    try {
      const auftrag = await holeSpiele();
      setZustand((z) =>
        z.phase === "fertig"
          ? { phase: "fertig", ueberblick: { ...z.ueberblick, auftrag } }
          : z,
      );
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
    }
  }

  async function abmelden() {
    if (!window.confirm("DFBnet-Zugang und die geholten Spiele hier löschen?")) return;
    try {
      await loescheZugang();
      await laden();
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
    }
  }

  if (zustand.phase === "laedt") {
    return (
      <div role="status" aria-label="Wird geladen" className={stil.stapel}>
        <Platzhalter hoehe="4rem" />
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

  if (gewaehlt) {
    return <Quittung spiel={gewaehlt} onZurueck={() => setGewaehlt(null)} />;
  }

  if (!ueberblick.zugang || aendern) {
    return (
      <Zugang
        kennung={ueberblick.zugang ?? ""}
        onGespeichert={(neu) => {
          setAendern(false);
          setZustand({ phase: "fertig", ueberblick: neu });
        }}
        onAbbrechen={ueberblick.zugang ? () => setAendern(false) : undefined}
      />
    );
  }

  return (
    <div className={stil.stapel}>
      {aktionsfehler && (
        <Hinweis ton="fehler" dringend>
          {aktionsfehler}
        </Hinweis>
      )}
      <Abrufleiste ueberblick={ueberblick} onAbrufen={() => void abrufen()} />
      <Spielliste
        spiele={ueberblick.spiele}
        laeuft={offen(ueberblick.auftrag)}
        onWahl={setGewaehlt}
      />
      <ZugangFuss
        benutzer={ueberblick.zugang}
        onAendern={() => setAendern(true)}
        onAbmelden={() => void abmelden()}
      />
    </div>
  );
}

// ── Zugang ────────────────────────────────────────────────────────────────

/**
 * Zugang hinterlegen - zum ersten Mal oder geändert.
 *
 * Beim Ändern steht die Kennung schon drin, das Passwort nie: es liegt nur
 * verschlüsselt auf dem Pi. Gespeichert wird über denselben Weg, der den
 * Zugang überschreibt und neu holen lässt - die Spiele bleiben stehen.
 */
function Zugang({
  kennung,
  onGespeichert,
  onAbbrechen,
}: {
  kennung: string;
  onGespeichert: (u: Ueberblick) => void;
  /** Nur beim Ändern: zurück zur Liste. */
  onAbbrechen?: (() => void) | undefined;
}) {
  const aendern = Boolean(onAbbrechen);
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
    <Karte>
      <form className={stil.zugang} onSubmit={(e) => void absenden(e)}>
        <div>
          <h2 className={stil.titel}>
            {aendern ? "DFBnet-Zugang ändern" : "DFBnet verbinden"}
          </h2>
          <p className={stil.leise}>
            {aendern
              ? "Das gespeicherte Passwort wird nicht angezeigt. Trag das aktuelle ein - danach holt HomePI die Spiele neu und prüft damit gleich die Anmeldung. Die Liste bleibt erhalten."
              : "Mit deiner Schiri-Kennung holt HomePI deine Ansetzungen aus „Eigene Daten“ - samt Gespann, Anschriften und Spielort. Es wird nur gelesen, nie etwas eingetragen. Das Passwort liegt verschlüsselt auf dem Pi."}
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
            {sendet
              ? "Wird gespeichert …"
              : aendern
                ? "Speichern und Spiele holen"
                : "Verbinden und Spiele holen"}
          </Knopf>
          {onAbbrechen && (
            <Knopf auspraegung="leise" onClick={onAbbrechen} disabled={sendet}>
              Abbrechen
            </Knopf>
          )}
        </div>
      </form>
    </Karte>
  );
}

function ZugangFuss({
  benutzer,
  onAendern,
  onAbmelden,
}: {
  benutzer: string;
  onAendern: () => void;
  onAbmelden: () => void;
}) {
  return (
    <p className={stil.fuss}>
      DFBnet-Kennung <strong>{benutzer}</strong> ·{" "}
      <Knopf groesse="sm" auspraegung="leise" onClick={onAendern}>
        Zugang ändern
      </Knopf>{" "}
      <Knopf groesse="sm" auspraegung="leise" onClick={onAbmelden}>
        Zugang entfernen
      </Knopf>
    </p>
  );
}

// ── Abruf ─────────────────────────────────────────────────────────────────

const SCHRITTE: { bis: number; wort: string }[] = [
  { bis: 15, wort: "Bei DFBnet anmelden" },
  { bis: 35, wort: "Eigene Daten öffnen" },
  { bis: 99, wort: "Gespann und Spielorte lesen" },
  { bis: 100, wort: "Fertig" },
];

function Abrufleiste({
  ueberblick,
  onAbrufen,
}: {
  ueberblick: Ueberblick;
  onAbrufen: () => void;
}) {
  const { auftrag } = ueberblick;
  const laeuft = offen(auftrag);

  return (
    <div className={stil.abruf}>
      <div className={stil.abrufKopf}>
        <p className={stil.leise} aria-live="polite">
          {laeuft
            ? "Hole die Spiele aus DFBnet …"
            : ueberblick.spiele_geholt
              ? `Stand DFBnet: ${wannGeholt(ueberblick.spiele_geholt)}`
              : "Noch nicht aus DFBnet geholt"}
        </p>
        <Knopf groesse="sm" onClick={onAbrufen} disabled={laeuft}>
          {laeuft ? "Läuft …" : "Neu holen"}
        </Knopf>
      </div>

      {laeuft && (
        <Karte>
          <ol className={stil.schritte} aria-label="Ablauf">
            {SCHRITTE.map((s, i) => {
              const vorher = i === 0 ? 0 : (SCHRITTE[i - 1]?.bis ?? 0);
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
          {auftrag.schritt && <p className={stil.leise}>{auftrag.schritt}</p>}
          {auftrag.zustand === "angefordert" && ueberblick.pruefdienst !== "bereit" && (
            <Hinweis ton="warnung">
              {ueberblick.pruefdienst === "fehlt"
                ? "Auf diesem HomePI ist kein Prüfdienst eingerichtet - der Abruf wird nicht abgeholt."
                : "Der Prüfdienst hat sich seit über einer Minute nicht gemeldet. Läuft sein Container?"}
            </Hinweis>
          )}
        </Karte>
      )}

      {auftrag?.zustand === "gescheitert" && (
        <Hinweis ton="fehler" dringend>
          Abruf gescheitert: {auftrag.meldung || "ohne Angabe von Gründen"}
        </Hinweis>
      )}
    </div>
  );
}

// ── Spiele ────────────────────────────────────────────────────────────────

function Spielliste({
  spiele,
  laeuft,
  onWahl,
}: {
  spiele: Spiel[];
  laeuft: boolean;
  onWahl: (s: Spiel) => void;
}) {
  if (spiele.length === 0) {
    if (laeuft) {
      return (
        <div className={stil.stapel} aria-hidden>
          <Platzhalter hoehe="5rem" />
          <Platzhalter hoehe="5rem" />
        </div>
      );
    }
    return (
      <Leerzustand titel="Keine Spiele">
        In „Eigene Daten“ steht gerade kein Spiel. Neue Ansetzungen erscheinen hier,
        sobald du sie neu holst.
      </Leerzustand>
    );
  }

  const heute = new Date().toISOString().slice(0, 10);

  return (
    <ul className={stil.spiele} aria-label="Spiele">
      {spiele.map((spiel) => {
        const vorbei = spiel.datum < heute;
        return (
          <li key={spiel.id}>
            <button
              type="button"
              className={vorbei ? `${stil.spiel} ${stil.vorbei}` : stil.spiel}
              onClick={() => onWahl(spiel)}
              aria-label={`Quittung für ${spiel.heim} gegen ${spiel.gast} am ${datumDeutsch(spiel.datum)}`}
            >
              <span className={stil.wann}>
                <span className={stil.datum}>
                  {wochentag(spiel.datum)} {datumDeutsch(spiel.datum)}
                </span>
                <span className={stil.leise}>{spiel.uhrzeit} Uhr</span>
              </span>
              <span className={stil.paarung}>
                <span className={stil.mannschaft}>{spiel.heim}</span>
                <span className={stil.leise}>gegen</span>
                <span className={stil.mannschaft}>{spiel.gast}</span>
              </span>
              <span className={stil.mehr}>
                {spiel.spielklasse && <Etikett>{spiel.spielklasse}</Etikett>}
                <span className={stil.leise}>{spiel.spielstaette.name}</span>
                <span className={stil.leise}>
                  {spiel.gespann.map((p) => `${p.rolle} ${p.name}`).join(" · ")}
                </span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
