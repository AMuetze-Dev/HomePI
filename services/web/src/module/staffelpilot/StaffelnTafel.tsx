import { useState } from "react";

import {
  Aufklappung,
  Auswahl,
  Druckflaeche,
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Knopfzeile,
  Leerzustand,
  Tafel,
  useAufklappung,
} from "../../ui";
import { type Altersklasse, type NeueStaffel, type Staffel } from "./api";
import { MannschaftenListe } from "./MannschaftenTafel";
import stil from "./StaffelpilotSeite.module.css";

const ALTERSKLASSEN = [
  ["maenner", "Männer"],
  ["frauen", "Frauen"],
  ["ue32", "Ü32"],
  ["ue35", "Ü35"],
  ["ue40", "Ü40"],
  ["ue50", "Ü50"],
] as const;

function klassenWort(wert: string): string {
  return ALTERSKLASSEN.find(([id]) => id === wert)?.[1] ?? wert;
}

/**
 * Staffeln anlegen, ändern, stilllegen — und ihre Mannschaften.
 *
 * Beides auf einer Fläche, weil es dieselbe Arbeit ist: eine Staffel wird
 * einmal im Jahr eingerichtet, und dazu gehört, wer darin spielt.
 */
export function StaffelnTafel({
  staffeln,
  onAnlegen,
  onAendern,
  onLoeschen,
}: {
  staffeln: Staffel[];
  onAnlegen: (daten: NeueStaffel) => Promise<boolean>;
  onAendern: (id: string, daten: Partial<Omit<Staffel, "id">>) => Promise<boolean>;
  onLoeschen: (id: string) => Promise<boolean>;
}) {
  // Einmal im Jahr gebraucht - also auf Knopfdruck, und dann oben, wo der
  // Knopf ist, nicht unter einer langen Liste.
  const anlegen = useAufklappung();
  return (
    <Tafel
      titel="Staffeln"
      aktionen={
        <Knopf auspraegung="primaer" {...anlegen.knopf}>
          Staffel anlegen
        </Knopf>
      }
    >
      <p className={stil.vorgangHinweis}>
        Deine Staffeln. Andere Konten sehen sie nicht, auch wenn sie in DFBnet dieselbe
        führen.
      </p>

      <Aufklappung {...anlegen.bereich} titel="Staffel anlegen">
        <StaffelAnlegen onAnlegen={onAnlegen} onFertig={anlegen.schliessen} />
      </Aufklappung>

      {staffeln.length === 0 ? (
        <Leerzustand titel="Noch keine Staffel angelegt">
          Eine Staffel ist der Ort, an dem Spielberichte ankommen. Leg die erste an — Name
          und Spielklasse genau so, wie sie in DFBnet heißen, sonst findet der Prüfdienst
          sie dort nicht wieder.
        </Leerzustand>
      ) : (
        <ul className={stil.liste} aria-label="Staffeln">
          {staffeln.map((s) => (
            <li key={s.id}>
              <StaffelKarte
                staffel={s}
                onAendern={(daten) => onAendern(s.id, daten)}
                onLoeschen={() => onLoeschen(s.id)}
              />
            </li>
          ))}
        </ul>
      )}
    </Tafel>
  );
}

/**
 * Eine Zahl aus dem Eingabefeld — 0 für alles, was keine ist.
 *
 * 0 heißt im Artefakt *nicht bekannt*, und genau das ist ein leeres Feld
 * auch. Aus „zwanzig“ eine 20 zu raten wäre schlimmer als nichts zu wissen.
 */
function zahl(text: string): number {
  const wert = Number.parseInt(text, 10);
  return Number.isFinite(wert) && wert >= 0 && wert <= 99 ? wert : 0;
}

function StaffelKarte({
  staffel,
  onAendern,
  onLoeschen,
}: {
  staffel: Staffel;
  onAendern: (daten: Partial<Omit<Staffel, "id">>) => Promise<boolean>;
  onLoeschen: () => Promise<boolean>;
}) {
  const [offen, setOffen] = useState(false);
  const [name, setName] = useState(staffel.name);
  const [spielklasse, setSpielklasse] = useState(staffel.spielklasse);
  const [saison, setSaison] = useState(staffel.saison);
  const [spieltage, setSpieltage] = useState(String(staffel.spieltage || ""));
  const [sportgericht, setSportgericht] = useState(staffel.sportgericht);
  const [fragtNach, setFragtNach] = useState(false);

  return (
    <Karte className={stil.stapel}>
      <Druckflaeche
        className={stil.kopf}
        onClick={() => setOffen(!offen)}
        aria-expanded={offen}
      >
        <span className={stil.paarung}>{staffel.name}</span>
        <span className={stil.zeile}>
          <span className={stil.datum}>{staffel.spielklasse}</span>
          <Etikett>{klassenWort(staffel.altersklasse)}</Etikett>
          {staffel.saison && <Etikett mono>{staffel.saison}</Etikett>}
          <Etikett ton={staffel.aktiv ? "gut" : "neutral"}>
            {staffel.aktiv ? "aktiv" : "stillgelegt"}
          </Etikett>
        </span>
      </Druckflaeche>

      {offen && (
        <div className={stil.detail}>
          <form
            className={stil.formular}
            onSubmit={(e) => {
              e.preventDefault();
              void onAendern({
                name,
                spielklasse,
                saison,
                spieltage: zahl(spieltage),
                sportgericht,
              });
            }}
          >
            <Feld
              beschriftung="Name"
              hinweis="Genau wie in DFBnet — darüber findet der Prüfdienst sie wieder."
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <Feld
              beschriftung="Spielklasse"
              value={spielklasse}
              onChange={(e) => setSpielklasse(e.target.value)}
            />
            <Feld
              beschriftung="Saison"
              value={saison}
              onChange={(e) => setSaison(e.target.value)}
            />
            <Feld
              beschriftung="Spieltage"
              hinweis="Wie viele die Saison hat. Leer heißt: nicht bekannt — dann bleibt die U23-Ausnahme an den letzten vier Spieltagen stehen."
              inputMode="numeric"
              value={spieltage}
              onChange={(e) => setSpieltage(e.target.value)}
            />
            <Feld
              beschriftung="Sportgericht"
              hinweis="Wortgleich mit der Auswahl in DFBnet. Leer heißt: aus dieser Staffel lässt sich kein Fall anlegen."
              value={sportgericht}
              onChange={(e) => setSportgericht(e.target.value)}
            />
            <div className={stil.knoepfe}>
              <Knopf type="submit" groesse="sm">
                Speichern
              </Knopf>
              <Knopf
                groesse="sm"
                auspraegung="sekundaer"
                onClick={() => void onAendern({ aktiv: !staffel.aktiv })}
              >
                {staffel.aktiv ? "Stilllegen" : "Wieder aktiv setzen"}
              </Knopf>
            </div>
          </form>

          {/* Löschen fragt nach. Es nimmt jeden Spielbericht dieser Staffel
              mit, und das ist die Arbeit einer Saison. */}
          {fragtNach ? (
            <Hinweis ton="fehler" dringend>
              <span className={stil.entschieden}>
                <span>
                  Löscht auch alle Spielberichte und Befunde dieser Staffel. Das lässt
                  sich nicht rückgängig machen.
                </span>
                <span className={stil.knoepfe}>
                  <Knopf groesse="sm" onClick={() => void onLoeschen()}>
                    Endgültig löschen
                  </Knopf>
                  <Knopf
                    groesse="sm"
                    auspraegung="leise"
                    onClick={() => setFragtNach(false)}
                  >
                    Abbrechen
                  </Knopf>
                </span>
              </span>
            </Hinweis>
          ) : (
            <div className={stil.knoepfe}>
              <Knopf groesse="sm" auspraegung="leise" onClick={() => setFragtNach(true)}>
                Staffel löschen
              </Knopf>
            </div>
          )}

          <h3 className={stil.formularTitel}>Mannschaften</h3>
          <MannschaftenListe staffelId={staffel.id} />
        </div>
      )}
    </Karte>
  );
}

function StaffelAnlegen({
  onAnlegen,
  onFertig,
}: {
  onAnlegen: (daten: NeueStaffel) => Promise<boolean>;
  /** Angelegt oder abgebrochen - die Aufklappung geht zu. */
  onFertig: () => void;
}) {
  const [name, setName] = useState("");
  const [spielklasse, setSpielklasse] = useState("");
  const [saison, setSaison] = useState("");
  const [spieltage, setSpieltage] = useState("");
  const [altersklasse, setAltersklasse] = useState<Altersklasse>("maenner");

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => {
        e.preventDefault();
        void onAnlegen({
          name,
          spielklasse,
          saison,
          spieltage: zahl(spieltage),
          altersklasse,
        }).then((geklappt) => {
          // Ein fehlgeschlagenes Formular behält seine Eingabe.
          if (!geklappt) return;
          setName("");
          setSpielklasse("");
          setSaison("");
          setSpieltage("");
          onFertig();
        });
      }}
    >
      <Feld
        beschriftung="Name"
        hinweis="Genau wie in DFBnet."
        required
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <Feld
        beschriftung="Spielklasse"
        required
        value={spielklasse}
        onChange={(e) => setSpielklasse(e.target.value)}
      />
      <Feld
        beschriftung="Saison"
        hinweis="Zum Beispiel 26/27. DFBnet sucht danach."
        value={saison}
        onChange={(e) => setSaison(e.target.value)}
      />
      <Feld
        beschriftung="Spieltage"
        hinweis="Wie viele die Saison hat. Leer heißt: nicht bekannt."
        inputMode="numeric"
        value={spieltage}
        onChange={(e) => setSpieltage(e.target.value)}
      />
      <Auswahl
        beschriftung="Altersklasse"
        value={altersklasse}
        onChange={(e) => setAltersklasse(e.target.value as Altersklasse)}
      >
        {ALTERSKLASSEN.map(([id, wort]) => (
          <option key={id} value={id}>
            {wort}
          </option>
        ))}
      </Auswahl>

      <Knopfzeile>
        <Knopf type="submit" auspraegung="primaer">
          Anlegen
        </Knopf>
        <Knopf auspraegung="leise" onClick={onFertig}>
          Abbrechen
        </Knopf>
      </Knopfzeile>
    </form>
  );
}
