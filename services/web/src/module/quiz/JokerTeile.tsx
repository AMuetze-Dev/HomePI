import { useState } from "react";

import { meldung } from "../../api/client";
import { Etikett, Hinweis, Knopf } from "../../ui";
import {
  setzeJoker,
  type JokerEintrag,
  type JokerMeins,
  type JokerSicht,
  type OeffentlicheFrage,
  type Rundenstand,
} from "./api";
import { Dialog } from "./Dialog";
import { jokerName, useJokerKatalog } from "./jokerkatalog";
import stil from "./Quiz.module.css";

const WETTE_MAX = 5;

/** Wer welchen Joker bei der aktuellen Frage gezogen hat - klein, für Tafel und Leitung. */
export function JokerEinsaetze({ einsaetze }: { einsaetze: JokerSicht[] }) {
  const { nach } = useJokerKatalog();
  if (einsaetze.length === 0) return null;
  return (
    <ul className={stil.jokerchips} aria-label="Joker bei dieser Frage">
      {einsaetze.map((e, i) => (
        <li key={i} data-geblockt={e.geblockt || undefined}>
          {e.name} · {jokerName(nach, e.joker)}
          {e.ziel && ` → ${e.ziel}`}
          {e.geblockt && " · abgewehrt"}
        </li>
      ))}
    </ul>
  );
}

/** Die Joker der Runde wählen - für die Leitung, nach Gruppen. */
export function JokerWahl({
  aktiv,
  uebernehmen,
}: {
  aktiv: string[];
  uebernehmen: (joker: string[]) => void;
}) {
  const { liste } = useJokerKatalog();
  const [gewaehlt, setGewaehlt] = useState(() => new Set(aktiv));
  const gruppen = [...new Set(liste.map((j) => j.gruppe))];

  function umschalten(kennung: string) {
    setGewaehlt((vorher) => {
      const neu = new Set(vorher);
      if (neu.has(kennung)) neu.delete(kennung);
      else neu.add(kennung);
      return neu;
    });
  }

  return (
    <div className={stil.formular}>
      <p className={stil.nebensache}>
        Jeder gewählte Joker steht jedem Spieler einmal zur Verfügung - mit Teams jedem
        Team einmal. Ändern geht jederzeit.
      </p>
      <div className={stil.steuerzeile}>
        <Knopf
          auspraegung="leise"
          groesse="sm"
          onClick={() => setGewaehlt(new Set(liste.map((j) => j.kennung)))}
        >
          Alle
        </Knopf>
        <Knopf auspraegung="leise" groesse="sm" onClick={() => setGewaehlt(new Set())}>
          Keine
        </Knopf>
      </div>
      <div className={stil.jokergruppen}>
        {gruppen.map((gruppe) => (
          <fieldset key={gruppe} className={stil.jokergruppe}>
            <legend>{gruppe}</legend>
            {liste
              .filter((j) => j.gruppe === gruppe)
              .map((j) => (
                <label key={j.kennung} className={stil.jokerwahl}>
                  <input
                    type="checkbox"
                    checked={gewaehlt.has(j.kennung)}
                    onChange={() => umschalten(j.kennung)}
                  />
                  <span>
                    <strong>{j.name}</strong>
                    <span className={stil.nebensache}> - {j.beschreibung}</span>
                  </span>
                </label>
              ))}
          </fieldset>
        ))}
      </div>
      <div className={stil.steuerzeile}>
        <Knopf
          onClick={() =>
            uebernehmen(liste.map((j) => j.kennung).filter((k) => gewaehlt.has(k)))
          }
        >
          Übernehmen
        </Knopf>
        <span className={stil.nebensache}>{gewaehlt.size} gewählt</span>
      </div>
    </div>
  );
}

/** Der Joker-Knopf am Handy - und der Dialog, in dem man einen einsetzt. */
export function JokerKnopf({
  stand,
  uebernehmen,
}: {
  stand: Rundenstand;
  uebernehmen: (stand: Rundenstand) => void;
}) {
  const [offen, setOffen] = useState(false);
  const meins = stand.ich?.joker;
  if (!meins || stand.joker.length === 0 || meins.verfuegbar.length === 0) return null;
  return (
    <>
      <button type="button" className={stil.jokerknopf} onClick={() => setOffen(true)}>
        <span aria-hidden="true">★</span> Joker ({meins.verfuegbar.length})
      </button>
      {offen && (
        <JokerDialog
          stand={stand}
          meins={meins}
          schliessen={() => setOffen(false)}
          uebernehmen={uebernehmen}
        />
      )}
    </>
  );
}

function JokerDialog({
  stand,
  meins,
  schliessen,
  uebernehmen,
}: {
  stand: Rundenstand;
  meins: JokerMeins;
  schliessen: () => void;
  uebernehmen: (stand: Rundenstand) => void;
}) {
  const { nach } = useJokerKatalog();
  const [gewaehlt, setGewaehlt] = useState<JokerEintrag | null>(null);
  const [ziel, setZiel] = useState("");
  const [einsatz, setEinsatz] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);
  const andere = stand.rangliste.map((p) => p.name).filter((n) => n !== stand.ich?.name);

  const bereit =
    gewaehlt !== null &&
    (!gewaehlt.ziel || ziel !== "") &&
    (!gewaehlt.einsatz || einsatz !== "");

  async function einsetzen() {
    if (!gewaehlt) return;
    setFehler("");
    setSendet(true);
    try {
      const neu = await setzeJoker(stand.code, {
        joker: gewaehlt.kennung,
        ...(gewaehlt.ziel ? { ziel } : {}),
        ...(gewaehlt.einsatz ? { einsatz: Number(einsatz) } : {}),
      });
      uebernehmen(neu);
      schliessen();
    } catch (grund) {
      setFehler(meldung(grund));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Dialog titel="Joker" offen schliessen={schliessen}>
      <div className={stil.formular}>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <ul className={stil.jokerliste}>
          {meins.verfuegbar.map((kennung) => {
            const eintrag = nach.get(kennung);
            const passt = meins.passend.includes(kennung);
            return (
              <li key={kennung}>
                <button
                  type="button"
                  className={stil.jokereintrag}
                  disabled={!passt || !eintrag}
                  aria-pressed={gewaehlt?.kennung === kennung}
                  onClick={() => {
                    setGewaehlt(eintrag ?? null);
                    setZiel("");
                    setEinsatz("");
                  }}
                >
                  <strong>{eintrag?.name ?? kennung}</strong>
                  <span className={stil.nebensache}>
                    {passt ? eintrag?.beschreibung : "passt gerade nicht"}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        {gewaehlt?.ziel && (
          <label className={stil.auswahl}>
            <span>
              {gewaehlt.kennung === "telefon" ? "Wen fragst du?" : "Gegen wen?"}
            </span>
            <select value={ziel} onChange={(e) => setZiel(e.target.value)}>
              <option value="">Bitte wählen</option>
              {andere.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        )}
        {gewaehlt?.einsatz && (
          <label className={stil.auswahl}>
            <span>Einsatz</span>
            <select value={einsatz} onChange={(e) => setEinsatz(e.target.value)}>
              <option value="">Punkte wählen</option>
              {Array.from({ length: WETTE_MAX }, (_, i) => i + 1).map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className={stil.steuerzeile}>
          <Knopf disabled={!bereit || sendet} onClick={() => void einsetzen()}>
            Einsetzen
          </Knopf>
          <Knopf auspraegung="leise" onClick={schliessen}>
            Abbrechen
          </Knopf>
        </div>
      </div>
    </Dialog>
  );
}

/** Was die eigenen Joker bei dieser Frage verraten - nur auf dem eigenen Handy. */
export function JokerHinweise({
  frage,
  meins,
}: {
  frage: OeffentlicheFrage;
  meins: JokerMeins;
}) {
  const h = meins.hilfe;
  const zeilen: string[] = [];
  if (h.buchstabe && h.laenge)
    zeilen.push(`Beginnt mit „${h.buchstabe}“, ${h.laenge} Zeichen.`);
  if (h.richtung) zeilen.push(`Die Zahl ist ${h.richtung}.`);
  if (h.fest) zeilen.push(`„${h.fest.text}“ gehört an Platz 1.`);
  if (h.paar) {
    const links = frage.links[Number(h.paar.links)];
    const rechts = frage.rechts.find((r) => r.kennung === h.paar?.rechts)?.text;
    if (links && rechts) zeilen.push(`„${links}“ gehört zu „${rechts}“.`);
  }
  if (h.spion.length > 0) {
    const optionen = frage.optionen.length > 0 ? frage.optionen : frage.bildoptionen;
    zeilen.push(
      `Bisher gewählt: ${h.spion.map((n, i) => `${optionen[i] || `Bild ${i + 1}`} ${n}`).join(" · ")}`,
    );
  }
  if (h.bereich) zeilen.push("Der Regler ist eingegrenzt - die Lösung liegt darin.");
  if (h.freilos)
    zeilen.push(
      "Freilos - du setzt bei dieser Frage aus und bekommst die halben Punkte.",
    );
  if (h.abschreiben)
    zeilen.push("Du schreibst bei der Spitze ab - deine eigene Eingabe zählt nicht.");
  if (meins.nachspielzeit_bis)
    zeilen.push("Nachspielzeit: du kannst noch kurz antworten.");
  if (zeilen.length === 0 && !meins.schild) return null;
  return (
    <div className={stil.jokerhinweise} role="status">
      {meins.schild && <Etikett ton="gut">Schild aktiv</Etikett>}
      {zeilen.map((zeile) => (
        <p key={zeile}>{zeile}</p>
      ))}
    </div>
  );
}
