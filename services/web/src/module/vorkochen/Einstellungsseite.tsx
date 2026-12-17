import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { useDarf } from "../../anmeldung/kontext";
import {
  Abschnitt,
  Feld,
  Hinweis,
  Knopf,
  Platzhalter,
  Schalter,
  Segmentwahl,
  Tafel,
} from "../../ui";
import * as api from "./api";
import {
  GERAETNAME,
  type Drucker,
  type Einstellungen,
  type Geraet,
  type Person,
} from "./api";
import { euro, meldung, WOCHENTAGE } from "./darstellung";
import { ADRESSE, ID } from "./gemeinsam";
import stil from "./VorkochenSeite.module.css";

const ESSWEISEN: { wert: Person["art"]; wort: string }[] = [
  { wert: "baukasten", wort: "Boxen nach Makros" },
  { wert: "gerichte", wort: "Fertige Gerichte" },
];

const TAGE = WOCHENTAGE.map((wort, i) => ({ wert: String(i), wort: wort.slice(0, 2) }));

/** Eine Zahl aus einem Eingabefeld, leer = null. */
function zahl(text: string): number | null {
  const t = text.replace(",", ".").trim();
  return t === "" ? null : Number(t);
}

export function Einstellungsseite() {
  const [werte, setWerte] = useState<Einstellungen | null>(null);
  const [fehler, setFehler] = useState("");
  const [gespeichert, setGespeichert] = useState(false);
  const [sendet, setSendet] = useState(false);
  const darf = useDarf(ID, "nutzer");
  const navigate = useNavigate();

  useEffect(() => {
    api.ladeEinstellungen().then(setWerte, (f: unknown) => setFehler(meldung(f)));
  }, []);

  if (!werte) {
    return (
      <Tafel titel="Einstellungen">
        {fehler ? (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        ) : (
          <div role="status" aria-label="Einstellungen werden geladen">
            <Platzhalter hoehe="16rem" />
          </div>
        )}
      </Tafel>
    );
  }

  const aendere = (teil: Partial<Einstellungen>) => {
    setGespeichert(false);
    setWerte({ ...werte, ...teil });
  };
  const aenderePerson = (i: number, teil: Partial<Person>) =>
    aendere({
      personen: werte.personen.map((p, j) => (j === i ? { ...p, ...teil } : p)),
    });

  async function speichern(e: FormEvent) {
    e.preventDefault();
    if (!werte) return;
    setFehler("");
    setSendet(true);
    try {
      setWerte(await api.speichereEinstellungen(werte));
      setGespeichert(true);
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Tafel titel="Einstellungen">
      <form className={stil.formular} onSubmit={(e) => void speichern(e)}>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}

        <Abschnitt
          titel="Wer isst mit"
          beiwort="Namen bleiben hier und gehen nicht an Gemini"
        >
          {werte.personen.map((p, i) => (
            <fieldset key={i} className={stil.person}>
              <legend className={stil.leise}>Person {i + 1}</legend>
              <Feld
                beschriftung="Name"
                value={p.name}
                required
                maxLength={40}
                onChange={(e) => aenderePerson(i, { name: e.target.value })}
              />
              <Segmentwahl
                beschriftung={`Wie ${p.name || "diese Person"} isst`}
                optionen={ESSWEISEN}
                wert={p.art}
                beiWahl={(art) => aenderePerson(i, { art })}
              />
              <div className={stil.raster}>
                <Feld
                  beschriftung={
                    p.art === "baukasten" ? "Boxen je Woche" : "Portionen je Woche"
                  }
                  type="number"
                  min={1}
                  max={21}
                  value={p.portionen}
                  onChange={(e) =>
                    aenderePerson(i, { portionen: Number(e.target.value) })
                  }
                />
                {p.art === "baukasten" && (
                  <>
                    <Feld
                      beschriftung="kcal je Box"
                      hinweis="4000 kcal am Tag, 2 Boxen: etwa 1300"
                      type="number"
                      min={200}
                      max={3000}
                      value={p.kcal ?? ""}
                      onChange={(e) => aenderePerson(i, { kcal: zahl(e.target.value) })}
                    />
                    <Feld
                      beschriftung="Eiweiß je Box (g)"
                      type="number"
                      min={0}
                      max={300}
                      value={p.eiweiss ?? ""}
                      onChange={(e) =>
                        aenderePerson(i, { eiweiss: zahl(e.target.value) })
                      }
                    />
                  </>
                )}
              </div>
              {werte.personen.length > 1 && (
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  type="button"
                  onClick={() =>
                    aendere({ personen: werte.personen.filter((_, j) => j !== i) })
                  }
                >
                  Entfernen
                </Knopf>
              )}
            </fieldset>
          ))}
          {werte.personen.length < 6 && (
            <Knopf
              groesse="sm"
              auspraegung="leise"
              type="button"
              onClick={() =>
                aendere({
                  personen: [
                    ...werte.personen,
                    {
                      name: "",
                      art: "gerichte",
                      portionen: 5,
                      kcal: null,
                      eiweiss: null,
                    },
                  ],
                })
              }
            >
              Person hinzufügen
            </Knopf>
          )}
        </Abschnitt>

        <Abschnitt titel="Kochtag und Küche">
          <Segmentwahl
            beschriftung="Kochtag"
            optionen={TAGE}
            wert={String(werte.kochtag)}
            beiWahl={(t) => aendere({ kochtag: Number(t) })}
          />
          <div className={stil.raster}>
            <Feld
              beschriftung="Herdplatten"
              type="number"
              min={1}
              max={8}
              value={werte.herdplatten}
              onChange={(e) => aendere({ herdplatten: Number(e.target.value) })}
            />
            <Feld
              beschriftung="Bleche im Ofen"
              type="number"
              min={1}
              max={4}
              value={werte.bleche}
              onChange={(e) => aendere({ bleche: Number(e.target.value) })}
            />
            <Feld
              beschriftung="Wer kocht gleichzeitig"
              type="number"
              min={1}
              max={3}
              value={werte.koeche}
              onChange={(e) => aendere({ koeche: Number(e.target.value) })}
            />
            <Feld
              beschriftung="Höchstens (min)"
              hinweis="Länger geplante Wochen werden markiert"
              type="number"
              min={30}
              max={480}
              value={werte.zeit_max_min}
              onChange={(e) => aendere({ zeit_max_min: Number(e.target.value) })}
            />
          </div>
          <fieldset className={stil.geraete}>
            <legend>Geräte</legend>
            {(Object.keys(GERAETNAME) as Geraet[])
              .filter((g) => g !== "hand")
              .map((g) => (
                <label key={g} className={stil.wahl}>
                  <input
                    type="checkbox"
                    checked={werte.geraete.includes(g)}
                    onChange={(e) =>
                      aendere({
                        geraete: e.target.checked
                          ? [...werte.geraete, g]
                          : werte.geraete.filter((x) => x !== g),
                      })
                    }
                  />
                  {GERAETNAME[g]}
                </label>
              ))}
          </fieldset>
        </Abschnitt>

        <Abschnitt titel="Budget und Ideen">
          <Feld
            beschriftung="Lebensmittel je Monat (€)"
            hinweis={`Das sind etwa ${euro((werte.budget_monat * 12) / 52)} die Woche`}
            type="number"
            min={0}
            max={10000}
            value={werte.budget_monat}
            onChange={(e) => aendere({ budget_monat: Number(e.target.value) })}
          />
          <Schalter
            beschriftung="Fehlen Ideen zum Probieren, bei Gemini selbst nachfragen"
            an={werte.ideen_selbst}
            beiWechsel={(an) => aendere({ ideen_selbst: an })}
          />
          <p className={stil.fussnote}>
            Gemini nutzt den Gratis-Schlüssel aus der Verwaltung („Schlüssel &amp;
            Dienste“) - ein eigener für das Vorkochen oder der der Gute-Nacht-Geschichten.
            Gefragt werden nur Ziele und Zutaten, keine Namen. Nährwerte:
            Bundeslebensmittelschlüssel (BLS) 4.0, Max Rubner-Institut; Markenprodukte:
            Open Food Facts.
          </p>
        </Abschnitt>

        <Abschnitt titel="Drucker">
          <Feld
            beschriftung="Adresse des Druckers"
            hinweis="IP-Adresse oder Name im Heimnetz, zum Beispiel 192.168.178.40. Leer lassen, wenn die Etiketten nur als PDF kommen sollen."
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            value={werte.drucker}
            onChange={(e) => aendere({ drucker: e.target.value })}
          />
          {darf && werte.drucker.trim() !== "" && (
            <Druckerprobe adresse={werte.drucker.trim()} />
          )}
          <p className={stil.fussnote}>
            Der Pi schickt die Etiketten per IPP direkt an den Drucker - das können fast
            alle Netzwerkdrucker, die AirPrint oder Mopria kennen. Gedruckt wird auf
            normales A4, 24 Etiketten je Blatt.
          </p>
        </Abschnitt>

        {darf && (
          <div className={stil.handlung}>
            <Knopf auspraegung="primaer" type="submit" disabled={sendet}>
              Speichern
            </Knopf>
            {gespeichert && (
              <Knopf
                auspraegung="leise"
                type="button"
                onClick={() => void navigate(ADRESSE)}
              >
                Zur Woche
              </Knopf>
            )}
            {gespeichert && (
              <span className={stil.leise} role="status">
                Gespeichert
              </span>
            )}
          </div>
        )}
      </form>
    </Tafel>
  );
}

/** Fragt den Drucker, wer er ist und ob er PDF kann - ohne etwas zu drucken. */
function Druckerprobe({ adresse }: { adresse: string }) {
  const [ergebnis, setErgebnis] = useState<
    | { art: "ruht" }
    | { art: "fragt" }
    | { art: "ok"; drucker: Drucker }
    | { art: "fehler"; text: string }
  >({ art: "ruht" });

  async function frage() {
    setErgebnis({ art: "fragt" });
    try {
      setErgebnis({ art: "ok", drucker: await api.pruefeDrucker(adresse) });
    } catch (f) {
      setErgebnis({ art: "fehler", text: meldung(f) });
    }
  }

  return (
    <div className={stil.stapel}>
      <div className={stil.handlung}>
        <Knopf
          groesse="sm"
          auspraegung="sekundaer"
          type="button"
          disabled={ergebnis.art === "fragt"}
          onClick={() => void frage()}
        >
          {ergebnis.art === "fragt" ? "Frage den Drucker …" : "Drucker prüfen"}
        </Knopf>
      </div>
      {ergebnis.art === "ok" &&
        (ergebnis.drucker.format ? (
          <Hinweis ton="gut">
            {ergebnis.drucker.modell} antwortet und druckt die Etiketten als{" "}
            {ergebnis.drucker.format === "application/pdf"
              ? "PDF."
              : "Rasterbild. Kein PDF nötig: Die Seite rechnet der Pi selbst."}
          </Hinweis>
        ) : (
          <Hinweis ton="warnung">
            {ergebnis.drucker.modell} antwortet, nimmt aber weder PDF noch PWG-Raster an.
            Das PDF lässt sich laden und vom Telefon oder Rechner drucken.
          </Hinweis>
        ))}
      {ergebnis.art === "fehler" && <Hinweis ton="fehler">{ergebnis.text}</Hinweis>}
    </div>
  );
}
