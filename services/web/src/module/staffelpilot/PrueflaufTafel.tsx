import { useCallback, useEffect, useRef, useState } from "react";

import {
  Abschnitt,
  Etikett,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Tafel,
} from "../../ui";
import {
  type Auftrag,
  type AuftragArt,
  type AuftragZeile,
  type AuftragZustand,
  type Staffel,
  type UebertragungStand,
  bestaetigeSelbstGeprueft,
  brichAuftragAb,
  fordereAuftragAn,
  ladeAuftraege,
  ansichtAdresse,
  ladeAnsichten,
  ladeOffenenAuftrag,
  ladeUebertragung,
  setzeUebertragungPause,
  wiederholeUebertragung,
} from "./api";
import { GescheiterteUebertragungen } from "./GescheiterteUebertragungen";
import { ergebnisSatz, pruefdienstSatz, wartesatz } from "./ergebnis";
import stil from "./StaffelpilotSeite.module.css";
import { meldung } from "../../api/client";

const ZUSTAND_WORT: Record<AuftragZustand, string> = {
  angefordert: "Wartet",
  laeuft: "Läuft",
  fertig: "Fertig",
  abgebrochen: "Abgebrochen",
  gescheitert: "Gescheitert",
};

const ZUSTAND_TON: Record<AuftragZustand, "gut" | "warnung" | "fehler" | "neutral"> = {
  angefordert: "warnung",
  laeuft: "neutral",
  fertig: "gut",
  abgebrochen: "neutral",
  gescheitert: "fehler",
};

// Ausdrücklich getippt und nicht `as const`: so verlangt TypeScript für jede
// neue Auftragsart ein Wort. Ohne das stand in der Liste "undefined", sobald
// eine dazukam -- und zwar genau dort, wo jemand nachsieht, was gerade läuft.
const ART_WORT: Record<AuftragArt, string> = {
  pruflauf: "Prüflauf",
  initialisierung: "Initialisierung",
  staffeln: "Staffeln holen",
  anmeldeprobe: "Anmeldeprobe",
  fallprobe: "Fallprobe",
  karten: "Karten nachholen",
  einsaetze: "Einsatzübersicht",
};

/** Wie oft nachgesehen wird, solange etwas unterwegs ist. */
const TAKT_MS = 3000;

function alsZeit(wert: string): string {
  return new Date(wert).toLocaleString("de-DE", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Prüfläufe anfordern und zusehen — und der Streifen für das, was nach
 * DFBnet hinaus soll.
 *
 * **Hier läuft nichts.** Ein Auftrag ist ein Datensatz; gearbeitet wird im
 * DFBnet-Dienst. Solange der nicht läuft, bleibt ein Auftrag auf „Wartet“
 * stehen — und das steht auch so da, statt einen Fortschritt vorzutäuschen.
 */
export function PrueflaufTafel({
  staffeln,
  onFertig,
}: {
  staffeln: Staffel[];
  /** Ein Lauf ist zu Ende — was er eingespielt hat, steht woanders. */
  onFertig?: (() => void) | undefined;
}) {
  const [offen, setOffen] = useState<Auftrag | null>(null);
  const [verlauf, setVerlauf] = useState<AuftragZeile[] | null>(null);
  const [uebertragung, setUebertragung] = useState<UebertragungStand | null>(null);
  const [staffelId, setStaffelId] = useState("");
  const [fehler, setFehler] = useState("");

  // In einer Referenz, damit `laden` nicht bei jedem Rendern neu entsteht -
  // sonst startet der Takt unten immer wieder von vorn.
  const onFertigRef = useRef(onFertig);
  onFertigRef.current = onFertig;

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const [aktuell, alle, stand] = await Promise.all([
        ladeOffenenAuftrag(signal),
        ladeAuftraege(signal),
        ladeUebertragung(signal),
      ]);
      // Von "da" auf "weg": der Lauf ist zu Ende. Ohne diesen Ruf steht die
      // Spielprüfung noch auf dem Stand von vorhin, und der Staffelleiter
      // sieht seine frisch eingespielten Berichte erst nach einem Neuladen.
      setOffen((vorher) => {
        if (vorher !== null && aktuell === null) onFertigRef.current?.();
        return aktuell;
      });
      setVerlauf(alle);
      setUebertragung(stand);
    } catch (f) {
      if (signal?.aborted) return;
      setFehler(meldung(f));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  // Nur nachsehen, solange etwas unterwegs ist. Ein Takt, der auch auf einer
  // leeren Seite weiterläuft, hält den Pi wach und die Datenbank beschäftigt.
  useEffect(() => {
    if (offen === null) return;
    const uhr = setInterval(() => void laden(), TAKT_MS);
    return () => clearInterval(uhr);
  }, [offen, laden]);

  async function handeln(aktion: () => Promise<unknown>) {
    setFehler("");
    try {
      await aktion();
      await laden();
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  if (verlauf === null || uebertragung === null) {
    return (
      <Tafel titel="Prüflauf">
        <div role="status" aria-label="Prüfläufe werden geladen">
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Tafel>
    );
  }

  return (
    <Tafel titel="Prüflauf">
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      <Karte className={stil.stapel}>
        {offen === null ? (
          <>
            <p className={stil.vorgangHinweis}>
              Ein Prüflauf liest die Spielberichte in DFBnet und spielt seine Befunde hier
              ein. Gearbeitet wird im Prüfdienst — solange der nicht läuft, bleibt der
              Auftrag auf „Wartet“ stehen.
            </p>
            {staffeln.length > 1 && (
              <label className={stil.wahl}>
                <span className={stil.wahlName}>Staffel</span>
                <select
                  className={stil.auswahl}
                  value={staffelId}
                  onChange={(e) => setStaffelId(e.target.value)}
                >
                  <option value="">Alle aktiven Staffeln</option>
                  {staffeln.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {/* Eine Rangfolge. Vorher sahen alle drei gleich aus, obwohl
                der erste die taegliche Handlung ist und die beiden anderen
                zweimal im Jahr gebraucht werden. */}
            <div className={stil.knoepfe}>
              <Knopf
                auspraegung="primaer"
                onClick={() =>
                  void handeln(() => fordereAuftragAn("pruflauf", staffelId || undefined))
                }
              >
                Prüflauf anfordern
              </Knopf>
              <Knopf
                auspraegung="leise"
                onClick={() =>
                  void handeln(() =>
                    fordereAuftragAn("initialisierung", staffelId || undefined),
                  )
                }
              >
                Saisondaten holen
              </Knopf>
              {/* Ohne Staffelauswahl: die Liste gilt fuer das ganze Konto.
                  Sie ersetzt das Abschreiben von Hand -- und genau daran war
                  die Pruefung gescheitert, an einer Spielklasse, die DFBnet
                  nicht kennt. */}
              <Knopf
                auspraegung="leise"
                onClick={() => void handeln(() => fordereAuftragAn("staffeln"))}
              >
                Meine Staffeln aus DFBnet holen
              </Knopf>
            </div>
          </>
        ) : (
          <Laufend
            auftrag={offen}
            onAbbrechen={() => void handeln(() => brichAuftragAb(offen.id))}
          />
        )}
      </Karte>

      <Uebertragungsstreifen
        stand={uebertragung}
        onPause={(p) => void handeln(() => setzeUebertragungPause(p))}
        onWiederholen={() => void handeln(() => wiederholeUebertragung())}
        onSelbstGeprueft={(id) => handeln(() => bestaetigeSelbstGeprueft(id))}
      />

      <Abschnitt titel="Bisherige Läufe">
        {verlauf.length === 0 ? (
          <Leerzustand titel="Noch kein Lauf">
            Was hier steht, sind die vergangenen Prüfläufe mit ihrem Ergebnis.
          </Leerzustand>
        ) : (
          <ul className={stil.liste} aria-label="Bisherige Läufe">
            {verlauf.map((z) => (
              <li key={z.id}>
                <Karte className={stil.stapel}>
                  <div className={stil.zeile}>
                    <span className={stil.paarung}>{ART_WORT[z.art]}</span>
                    <Etikett ton={ZUSTAND_TON[z.zustand]}>
                      {ZUSTAND_WORT[z.zustand]}
                    </Etikett>
                    <span className={stil.datum}>{alsZeit(z.angelegt)}</span>
                  </div>
                  <p className={stil.vorgangHinweis}>{ergebnisSatz(z)}</p>
                  {/* Auch hier das Abbild. Vorher gab es die Vorschau nur,
                    solange ein Lauf arbeitete -- und genau das Bild, das man
                    sehen will, entsteht beim Scheitern: danach war es weg,
                    und uebrig blieb das Protokoll. */}
                  <Vorschau auftrag={z} />
                </Karte>
              </li>
            ))}
          </ul>
        )}
      </Abschnitt>
    </Tafel>
  );
}

function Laufend({
  auftrag,
  onAbbrechen,
}: {
  auftrag: Auftrag;
  onAbbrechen: () => void;
}) {
  return (
    <>
      <div className={stil.zeile}>
        <span className={stil.paarung}>{ART_WORT[auftrag.art]}</span>
        <Etikett ton={ZUSTAND_TON[auftrag.zustand]}>
          {ZUSTAND_WORT[auftrag.zustand]}
        </Etikett>
      </div>

      {/* Zahl und Balken: ein Balken allein ist auf einem Telefon bei
          schlechtem Licht nicht abzulesen. */}
      <div
        className={stil.balken}
        role="progressbar"
        aria-valuenow={auftrag.fortschritt}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Fortschritt"
      >
        <div
          className={stil.balkenFuellung}
          style={{ width: `${auftrag.fortschritt}%` }}
        />
      </div>
      <p className={stil.vorgangHinweis}>
        {auftrag.fortschritt} % ·{" "}
        {auftrag.schritt ||
          (auftrag.zustand === "angefordert" ? wartesatz(auftrag.vor_dir) : "Arbeitet")}
      </p>

      {auftrag.zustand === "angefordert" && auftrag.pruefdienst !== "bereit" && (
        <Hinweis ton="warnung" beschriftung="Prüfdienst">
          {pruefdienstSatz(auftrag.pruefdienst)} Der Auftrag bleibt stehen, und sobald der
          Prüfdienst läuft, macht er von selbst weiter.
        </Hinweis>
      )}

      {auftrag.protokoll.length > 0 && (
        <ul className={stil.protokoll} aria-label="Protokoll">
          {auftrag.protokoll.slice(-12).map((zeile, i) => (
            <li key={`${zeile.zeit}-${i}`}>
              <span className={stil.datum}>{zeile.zeit.slice(11, 19)}</span> {zeile.text}
            </li>
          ))}
        </ul>
      )}

      <Vorschau auftrag={auftrag} />

      <div className={stil.knoepfe}>
        <Knopf auspraegung="leise" onClick={onAbbrechen}>
          Abbrechen
        </Knopf>
      </div>
    </>
  );
}

/** Wie oft ein neues Abbild geholt wird, solange ein Lauf arbeitet. */
const VORSCHAU_TAKT_MS = 2000;

/**
 * Was der Prüfdienst gerade vor sich hat.
 *
 * Er fährt einen Browser in einem Container **ohne Bildschirm**: ein
 * sichtbares Chromium kann es dort nie geben (`Missing X server`), und auf
 * Windows soll der Dienst nicht laufen müssen, damit jemand zusehen kann.
 * Also fotografiert er die Seite.
 *
 * Kein gespiegeltes HTML: DFBnets CSS und Bilder liegen hinter derselben
 * Sitzung, relative Verweise zeigen ins Leere, und fremdes HTML in die eigene
 * Seite zu hängen ist ein XSS-Loch. Vor allem sind die Comboboxen
 * JS-getrieben — genau das, was man sehen will, stünde im DOM nicht drin. Im
 * Abbild schon, samt aufgeklappter Liste.
 *
 * Es erscheint **nur, wenn es etwas zu zeigen gibt**: der Schalter dafür
 * steht in den Einstellungen unter „Beim Prüfen zusehen".
 */
export function Vorschau({
  auftrag,
}: {
  // Nur Kennung und Zustand. Der ganze `Auftrag` waere zu viel verlangt: im
  // Verlauf stehen `AuftragZeile`n, die kein Protokoll mitbringen.
  auftrag: Pick<Auftrag, "id" | "zustand">;
}) {
  const [arten, setArten] = useState<string[]>([]);
  const [staende, setStaende] = useState<Record<string, string>>({});
  // Was gerade zu sehen ist. Ein neues Bild lädt daneben im Verborgenen und
  // ersetzt es erst, wenn es da ist - vorher flackerte das Fenster alle zwei
  // Sekunden leer (03.12.2026).
  const [gezeigt, setGezeigt] = useState("");
  const [gross, setGross] = useState(false);

  const laeuft = auftrag.zustand === "laeuft" || auftrag.zustand === "angefordert";

  useEffect(() => {
    const controller = new AbortController();
    let aktiv = true;

    const nachsehen = () => {
      ladeAnsichten(auftrag.id, controller.signal)
        .then((a) => {
          if (!aktiv) return;
          setArten(a.arten);
          setStaende(a.stand ?? {});
        })
        .catch(() => {
          // Eine Zugabe. Ohne sie bleibt der Fortschritt, und der ist die
          // Hauptsache.
        });
    };

    nachsehen();
    // Nur solange gearbeitet wird. Ein fertiger Lauf ändert sein Bild nicht
    // mehr, und ein Takt, der ewig weiterläuft, ist eine Anfrage alle zwei
    // Sekunden für nichts.
    const uhr = laeuft ? window.setInterval(nachsehen, VORSCHAU_TAKT_MS) : undefined;
    return () => {
      aktiv = false;
      controller.abort();
      if (uhr !== undefined) window.clearInterval(uhr);
    };
  }, [auftrag.id, laeuft]);

  // Das Fehlerbild gewinnt: es ist der Beweis, woran es lag, und veraltet
  // nicht.
  const art = arten.includes("fehler")
    ? "fehler"
    : arten.includes("aktuell")
      ? "aktuell"
      : "";
  // Neu geladen wird nur, wenn das Bild einen neuen Stand hat. Vorher hing
  // an jeder Adresse die Uhrzeit, und alle zwei Sekunden kam dasselbe Bild.
  const adresse = art ? ansichtAdresse(auftrag.id, art, staende[art] ?? "") : "";
  // Das Fehlerbild wird sofort gezeigt - es ersetzt kein laufendes Bild,
  // sondern ist der Beweis, woran es lag.
  const sichtbar = art === "fehler" || !gezeigt ? adresse : gezeigt;

  // Das allererste Bild steht sofort da - es gibt kein altes, das es halten müsste.
  useEffect(() => {
    if (!gezeigt && adresse) setGezeigt(adresse);
  }, [gezeigt, adresse]);

  if (!art) return null;

  const beschriftung =
    art === "fehler"
      ? "Die Seite im Augenblick des Scheiterns"
      : "Was der Prüfdienst gerade sieht";

  return (
    <figure className={gross ? stil.vorschauGross : stil.vorschau}>
      <figcaption className={stil.vorschauKopf}>
        <span>{beschriftung}</span>
        <Knopf groesse="sm" auspraegung="leise" onClick={() => setGross(!gross)}>
          {gross ? "Verkleinern" : "Vergrößern"}
        </Knopf>
      </figcaption>
      <img className={stil.vorschauBild} src={sichtbar} alt={beschriftung} />
      {adresse !== sichtbar && (
        <img
          src={adresse}
          alt=""
          aria-hidden="true"
          hidden
          onLoad={() => setGezeigt(adresse)}
        />
      )}
    </figure>
  );
}

function Uebertragungsstreifen({
  stand,
  onPause,
  onWiederholen,
  onSelbstGeprueft,
}: {
  stand: UebertragungStand;
  onPause: (pausiert: boolean) => void;
  onWiederholen: () => void;
  onSelbstGeprueft: (id: string) => Promise<void>;
}) {
  return (
    <Karte className={stil.stapel}>
      <h2 className={stil.formularTitel}>Übertragung nach DFBnet</h2>

      {stand.pausiert ? (
        <Hinweis ton="warnung">
          Die Übertragung ist angehalten. Es wird nichts in DFBnet eingetragen — auch
          nicht das, was hier schon vorgemerkt ist.
        </Hinweis>
      ) : stand.darf_schreiben === false ? (
        // Der zweite Schalter. Am 30.11.2026 stand hier "geht hinaus",
        // waehrend er aus war -- drei Freigaben warteten umsonst.
        <Hinweis ton="warnung">
          Der Prüfdienst darf in DFBnet nichts eintragen: In seiner Umgebung steht
          PRUEFDIENST_DARF_SCHREIBEN nicht auf 1. Was vorgemerkt ist, bleibt vorgemerkt.
        </Hinweis>
      ) : stand.darf_schreiben === true ? (
        <p className={stil.vorgangHinweis}>
          Der Prüfdienst darf eintragen. Was vorgemerkt ist, geht hinaus.
        </p>
      ) : (
        <p className={stil.vorgangHinweis}>
          Freigegeben. Was vorgemerkt ist, geht hinaus, sobald der Prüfdienst eintragen
          darf und sich gemeldet hat.
        </p>
      )}

      <ul className={stil.kennzahlen} aria-label="Übertragung">
        {/* Drei Nullen nebeneinander waren drei Blickfaenge ohne Inhalt.
            Was nichts zu tun gibt, tritt zurueck. */}
        <li className={stil.kennzahl}>
          <span className={stand.offen ? stil.zahl : stil.zahlLeer}>{stand.offen}</span>
          <span className={stil.zahlName}>vorgemerkt</span>
        </li>
        <li className={stil.kennzahl}>
          <span className={stand.fertig ? stil.zahl : stil.zahlLeer}>{stand.fertig}</span>
          <span className={stil.zahlName}>eingetragen</span>
        </li>
        <li className={stil.kennzahl}>
          <span className={stand.fehler ? stil.zahlWarnend : stil.zahlLeer}>
            {stand.fehler}
          </span>
          <span className={stil.zahlName}>gescheitert</span>
        </li>
        {stand.selbst > 0 && (
          <li className={stil.kennzahl}>
            <span className={stil.zahl}>{stand.selbst}</span>
            <span className={stil.zahlName}>selbst geprüft</span>
          </li>
        )}
      </ul>

      {stand.fehlerhafte.length > 0 && (
        <GescheiterteUebertragungen
          zeilen={stand.fehlerhafte}
          onSelbstGeprueft={onSelbstGeprueft}
        />
      )}

      <div className={stil.knoepfe}>
        <Knopf
          groesse="sm"
          auspraegung={stand.pausiert ? "primaer" : "leise"}
          onClick={() => onPause(!stand.pausiert)}
        >
          {stand.pausiert ? "Übertragung freigeben" : "Anhalten"}
        </Knopf>
        {stand.fehler > 0 && (
          <Knopf groesse="sm" auspraegung="sekundaer" onClick={onWiederholen}>
            Gescheiterte wiederholen
          </Knopf>
        )}
      </div>
    </Karte>
  );
}
