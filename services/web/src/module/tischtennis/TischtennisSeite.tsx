import { useCallback, useEffect, useState } from "react";

import { Anmeldeformular } from "../../anmeldung/Anmeldeformular";
import { useAnmeldung } from "../../anmeldung/kontext";
import {
  Hinweis,
  Karte,
  KnopfWeg,
  Leerzustand,
  Platzhalter,
  Tafel,
  Wahl,
} from "../../ui";
import type { ModulProps } from "../typen";
import {
  aendereTurnier,
  beginneSpiel,
  entferneTeilnehmer,
  ladeListen,
  ladeSpiele,
  ladeTabellen,
  ladeTeilnehmer,
  ladeTurnier,
  ladeTurniere,
  legeTeilnehmerAn,
  legeTurnierAn,
  loescheListe,
  loescheTurnier,
  loseAus,
  naechsteRunde,
  nimmErgebnisZurueck,
  setzeZurueck,
  speichereListe,
  trageErgebnisEin,
  uebernimmListe,
  verschiebeSpiel,
  wuerfleAus,
  beendeTurnier,
  type Einstellungen,
  type Liste,
  type Spiel,
  type Tabelle,
  type Teilnehmer,
  type Turnier,
} from "./api";
import { DashboardTafel } from "./DashboardTafel";
import { EinstellungenTafel } from "./EinstellungenTafel";
import { TurnierTafel } from "./TurnierTafel";
import stil from "./TischtennisSeite.module.css";
import { meldung } from "../../api/client";

interface Daten {
  turniere: Turnier[];
  turnier: Turnier | null;
  teilnehmer: Teilnehmer[];
  spiele: Spiel[];
  tabellen: Tabelle[];
}

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; daten: Daten }
  | { phase: "fehler"; nachricht: string };

const LEER: Daten = {
  turniere: [],
  turnier: null,
  teilnehmer: [],
  spiele: [],
  tabellen: [],
};

const ZUSTANDSWORT: Record<Turnier["zustand"], string> = {
  planung: "in Planung",
  laufend: "läuft",
  beendet: "beendet",
};

/**
 * Drei Bereiche, und einer davon ist der eigentliche Zweck.
 *
 * Dashboard für alle, Turnier für die Leitung, Einstellungen für einmal am
 * Anfang. Vorher waren es sechs — Teilnehmer, Auswürfeln und Spielplan sind
 * zusammengerückt, seit ein Ergebnis aus einem Namen besteht.
 *
 * Die Dashboard-Ansicht holt ihre Daten selbst und ist die einzige Fläche,
 * die ohne Anmeldung funktioniert. Alles Schreibende hängt an
 * `darf("tischtennis", …)` — und wird im Backend noch einmal geprüft.
 */
export function TischtennisSeite({ unterseite = "dashboard" }: ModulProps) {
  const { darf, zustand: anmeldung } = useAnmeldung();
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [gewaehlt, setGewaehlt] = useState<string>("");
  // Getrennt vom Ladezustand: ein Fehler beim Eintragen darf die Liste nicht
  // gegen eine Fehlerseite austauschen.
  const [aktionsfehler, setAktionsfehler] = useState("");
  // Neben dem Turnier und nicht darin: Eine Liste haengt an keinem Turnier,
  // und wer sie nicht lesen darf, bekommt eben keine - die Seite laeuft
  // trotzdem.
  const [listen, setListen] = useState<Liste[]>([]);

  const laden = useCallback(async (id: string, signal?: AbortSignal) => {
    try {
      const turniere = await ladeTurniere(signal);
      const kennung = id || turniere[0]?.id || "";
      if (kennung === "") {
        setZustand({ phase: "fertig", daten: { ...LEER, turniere } });
        return;
      }

      const [turnier, teilnehmer, spiele, tabellen, gespeichert] = await Promise.all([
        ladeTurnier(kennung, signal),
        ladeTeilnehmer(kennung, signal),
        ladeSpiele(kennung, signal),
        ladeTabellen(kennung, signal),
        ladeListen(signal).catch(() => [] as Liste[]),
      ]);
      setListen(gespeichert);
      setZustand({
        phase: "fertig",
        daten: { turniere, turnier, teilnehmer, spiele, tabellen },
      });
    } catch (fehler) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(fehler) });
    }
  }, []);

  // Die Dashboard-Ansicht holt ihre Daten selbst, in einem Abruf. Hier
  // nichts zu laden ist kein Feinschliff: ein Besucher ohne Konto würde
  // sonst auf vier Abfragen warten, die er auf dieser Fläche nicht sieht.
  const nurDashboard = unterseite === "dashboard";
  // Der Titel der Fläche ist das Wort des Bereichs, wie überall. Was das
  // Turnier gerade ist, steht daneben im Beiwort -- das kennt nur dieser
  // Bereich, und die Modulseite könnte es nicht setzen.
  const titel = unterseite === "einstellungen" ? "Einstellungen" : "Turnier";

  useEffect(() => {
    if (nurDashboard) return;
    const controller = new AbortController();
    void laden(gewaehlt, controller.signal);
    return () => controller.abort();
  }, [laden, gewaehlt, nurDashboard]);

  if (nurDashboard) {
    return <DashboardTafel turnierId={gewaehlt || undefined} />;
  }

  /** true, wenn die Aktion geklappt hat - der Aufrufer entscheidet damit,
   *  ob er sein Formular leeren darf. */
  async function mitFehlerbehandlung(aktion: () => Promise<unknown>): Promise<boolean> {
    setAktionsfehler("");
    try {
      await aktion();
      await laden(gewaehlt);
      return true;
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
      return false;
    }
  }

  if (zustand.phase === "laedt") {
    return (
      <Tafel titel={titel}>
        <div className={stil.laden} role="status" aria-label="Turnier wird geladen">
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Tafel>
    );
  }

  if (zustand.phase === "fehler") {
    return (
      <Tafel titel={titel}>
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  const { turniere, turnier, teilnehmer, spiele } = zustand.daten;
  const darfSchreiben = darf("tischtennis", "nutzer");
  const darfEinrichten = darf("tischtennis", "verwalter");

  if (!darfSchreiben) {
    return (
      <Tafel titel={titel}>
        <Hinweis>
          Diesen Bereich führt die Turnierleitung. Der aktuelle Stand steht unter
          „Dashboard“ – dafür braucht niemand ein Konto.
        </Hinweis>
        {anmeldung === "abgemeldet" && (
          <Anmeldeformular
            titel="Anmeldung nötig"
            beschreibung="Zum Eintragen von Ergebnissen brauchst du ein Recht für diese Anwendung."
          />
        )}
      </Tafel>
    );
  }

  /* Was neben dem Titel steht: welches Turnier, wie es steht, wie viel
     noch offen ist. Früher war das ein eigener Kopf über dem Inhalt --
     dieselbe Zeile, nur von Hand gebaut und in jedem Bereich anders weit
     vom Inhalt entfernt. */
  const beiwort = turnier !== null && (
    <>
      {turnier.name}
      <span className={stil.beiwortTrenner} aria-hidden="true">
        ·
      </span>
      {ZUSTANDSWORT[turnier.zustand]}
      <span className={stil.beiwortTrenner} aria-hidden="true">
        ·
      </span>
      {turnier.anzahl_teilnehmer} Teilnehmer
      <span className={stil.beiwortTrenner} aria-hidden="true">
        ·
      </span>
      {turnier.offene_spiele} offen
    </>
  );

  /* Nur wenn es etwas zu wählen gibt. Ein Auswahlfeld mit einem Eintrag
     ist ein Knopf, der nichts tut. */
  const turnierwahl = turniere.length > 1 && (
    <label className={stil.turnierwahl}>
      <span className="nur-vorlesen">Turnier</span>
      <Wahl value={turnier?.id ?? ""} onChange={(e) => setGewaehlt(e.target.value)}>
        {turniere.map((eintrag) => (
          <option key={eintrag.id} value={eintrag.id}>
            {eintrag.name}
          </option>
        ))}
      </Wahl>
    </label>
  );

  const fehlerband = aktionsfehler && (
    <Hinweis ton="fehler" dringend>
      {aktionsfehler}
    </Hinweis>
  );

  if (turnier === null) {
    // Angelegt wird an genau einem Ort: unter Einstellungen. Der Bereich
    // Turnier zeigte dasselbe Formular ein zweites Mal.
    return (
      <Tafel titel={titel} aktionen={turnierwahl || undefined}>
        {fehlerband}
        {darfEinrichten && unterseite === "einstellungen" ? (
          <EinstellungenTafel
            turnier={null}
            onAnlegen={(name, einstellungen) =>
              mitFehlerbehandlung(() => legeTurnierAn({ name, ...einstellungen }))
            }
            onAendern={() => Promise.resolve(false)}
            onBeenden={() => undefined}
            onLoeschen={() => undefined}
          />
        ) : (
          <Leerzustand
            titel="Noch kein Turnier"
            aktion={
              darfEinrichten && (
                <KnopfWeg to="/modul/tischtennis/einstellungen" auspraegung="primaer">
                  Turnier anlegen
                </KnopfWeg>
              )
            }
          >
            {darfEinrichten
              ? "Name, Modus und Tische legst du unter Einstellungen fest; danach trägst du hier die Teilnehmer ein."
              : "Ein Turnier legt an, wer diese Anwendung verwaltet."}
          </Leerzustand>
        )}
      </Tafel>
    );
  }

  if (unterseite === "einstellungen") {
    return (
      <Tafel
        titel={titel}
        beiwort={beiwort || undefined}
        aktionen={turnierwahl || undefined}
      >
        {fehlerband}
        {darfEinrichten ? (
          <EinstellungenTafel
            turnier={turnier}
            onAnlegen={(name, einstellungen: Einstellungen) =>
              mitFehlerbehandlung(() => legeTurnierAn({ name, ...einstellungen }))
            }
            onAendern={(einstellungen) =>
              mitFehlerbehandlung(() => aendereTurnier(turnier.id, einstellungen))
            }
            onBeenden={() => void mitFehlerbehandlung(() => beendeTurnier(turnier.id))}
            onLoeschen={() => {
              void mitFehlerbehandlung(() => loescheTurnier(turnier.id));
              setGewaehlt("");
            }}
          />
        ) : (
          <Karte>
            <p className={stil.nebensache}>
              Die Einstellungen ändert, wer diese Anwendung verwaltet.
            </p>
          </Karte>
        )}
      </Tafel>
    );
  }

  return (
    <Tafel
      titel={titel}
      beiwort={beiwort || undefined}
      aktionen={turnierwahl || undefined}
    >
      {fehlerband}
      <TurnierTafel
        turnier={turnier}
        teilnehmer={teilnehmer}
        spiele={spiele}
        listen={listen}
        darfEinrichten={darfEinrichten}
        onTeilnehmerAnlegen={(name) =>
          mitFehlerbehandlung(() => legeTeilnehmerAn(turnier.id, { name }))
        }
        onTeilnehmerEntfernen={(id) =>
          void mitFehlerbehandlung(() => entferneTeilnehmer(id))
        }
        onListeLaden={async (id) => {
          setAktionsfehler("");
          try {
            const ergebnis = await uebernimmListe(turnier.id, id);
            await laden(gewaehlt);
            return ergebnis;
          } catch (fehler) {
            setAktionsfehler(meldung(fehler));
            return null;
          }
        }}
        onListeSpeichern={(name, id) =>
          mitFehlerbehandlung(() =>
            speichereListe(
              name,
              teilnehmer.map((wer) => wer.name),
              id,
            ),
          )
        }
        onListeLoeschen={(id) => void mitFehlerbehandlung(() => loescheListe(id))}
        onLosen={async () => {
          setAktionsfehler("");
          try {
            return await loseAus(turnier.id);
          } catch (fehler) {
            setAktionsfehler(meldung(fehler));
            return null;
          }
        }}
        onUebernehmen={(saat) => mitFehlerbehandlung(() => wuerfleAus(turnier.id, saat))}
        onZuruecksetzen={() => void mitFehlerbehandlung(() => setzeZurueck(turnier.id))}
        onBeginnen={(id) => void mitFehlerbehandlung(() => beginneSpiel(id))}
        onSieger={(spielId, siegerId) =>
          void mitFehlerbehandlung(() => trageErgebnisEin(spielId, siegerId))
        }
        onZuruecknehmen={(id) => void mitFehlerbehandlung(() => nimmErgebnisZurueck(id))}
        onVerschieben={(id, richtung) =>
          void mitFehlerbehandlung(() => verschiebeSpiel(id, richtung))
        }
        onNaechsteRunde={() => void mitFehlerbehandlung(() => naechsteRunde(turnier.id))}
      />
    </Tafel>
  );
}
