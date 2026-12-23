import { useState } from "react";

import {
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Reihe,
  Tabelle,
  Zelle,
} from "../../ui";
import { geraeteAdresse, type Geraet, type GeraetMitToken } from "./api";
import { GeraeteStand, Kopierknopf, Rueckfrage } from "./bausteine";
import stil from "./KinderzimmerSeite.module.css";
import { zeit } from "./texte";

interface Props {
  geraete: readonly Geraet[];
  darfVerwalten: boolean;
  formularOffen: boolean;
  /** Steht nur direkt nach dem Anlegen oder Neuausstellen da. */
  neuesToken: GeraetMitToken | null;
  onFormular: (offen: boolean) => void;
  onAnlegen: (name: string) => Promise<boolean>;
  onNeuesToken: (geraet: Geraet) => void;
  onEntfernen: (geraet: Geraet) => void;
  onTokenGelesen: () => void;
}

/** Welche Rückfrage in der offenen Zeile steht. */
type Frage = "token" | "entfernen";

/**
 * Die Geräte, die sich hier melden dürfen.
 *
 * Ein Gerät meldet sich mit einem Token an, nicht mit einem Konto. Das Token
 * steht genau einmal da - in der Datenbank liegt nur seine Prüfsumme. Wer
 * es verliert, stellt ein neues aus.
 *
 * Beide Handlungen hier fragen vorher nach, und das ist nicht Vorsicht aus
 * Prinzip: Das Token wird in die Firmware einkompiliert. Ein neues auszu-
 * stellen macht das Gerät stumm, bis jemand es neu aufspielt - ein Klick
 * mit Werkstattbesuch.
 */
export function GeraeteTafel({
  geraete,
  darfVerwalten,
  formularOffen,
  neuesToken,
  onFormular,
  onAnlegen,
  onNeuesToken,
  onEntfernen,
  onTokenGelesen,
}: Props) {
  const [offen, setOffen] = useState<string | null>(null);
  const [frage, setFrage] = useState<Frage | null>(null);
  const [name, setName] = useState("");
  const [laeuft, setLaeuft] = useState(false);

  async function anlegen(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (laeuft || name.trim() === "") return;
    setLaeuft(true);
    const geklappt = await onAnlegen(name.trim());
    setLaeuft(false);
    if (geklappt) setName("");
  }

  /** Ein Wechsel der Zeile nimmt die Rückfrage mit - sie gehört zu ihr. */
  function klappe(id: string) {
    setFrage(null);
    setOffen(offen === id ? null : id);
  }

  return (
    <>
      {neuesToken && (
        <Karte>
          <div className={stil.token}>
            <Hinweis ton="warnung">
              Das Token für „{neuesToken.name}“ steht nur jetzt hier – danach nie wieder.
            </Hinweis>
            <div className={stil.kopierzeile}>
              <Feld
                beschriftung="Token"
                value={neuesToken.token}
                readOnly
                className={stil.mono}
              />
              <Kopierknopf was="Token" wert={neuesToken.token} />
            </div>
            <div className={stil.kopierzeile}>
              <Feld
                beschriftung="Adresse für das Gerät"
                value={geraeteAdresse()}
                readOnly
              />
              <Kopierknopf was="Adresse" wert={geraeteAdresse()} />
            </div>
            <p className={stil.nebensache}>
              Beides gehört in <span className={stil.mono}>secrets.h</span> der Firmware
              (Vorlage: <span className={stil.mono}>secrets.beispiel.h</span>). Danach die
              Firmware einmal neu aufspielen – erst dann meldet sich das Gerät. Im
              Heimnetz nimmt es besser die Adresse im LAN als die aus dem Internet.
            </p>
            <div className={stil.formularfuss}>
              <Knopf onClick={onTokenGelesen}>Eingetragen, Karte schließen</Knopf>
            </div>
          </div>
        </Karte>
      )}

      {formularOffen && (
        <Karte>
          <form onSubmit={(e) => void anlegen(e)} className={stil.formular}>
            <Feld
              beschriftung="Name des Geräts"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Spielkiste"
              autoComplete="off"
            />
            <div className={stil.formularfuss}>
              <Knopf auspraegung="leise" onClick={() => onFormular(false)}>
                Abbrechen
              </Knopf>
              <Knopf
                arbeitet={laeuft}
                arbeitsText="Wird angelegt …"
                type="submit"
                auspraegung="primaer"
                disabled={laeuft || name.trim() === ""}
                grund={name.trim() === "" ? "Erst einen Namen eintragen" : undefined}
              >
                Gerät anlegen
              </Knopf>
            </div>
          </form>
        </Karte>
      )}

      {geraete.length === 0 ? (
        <Leerzustand titel="Noch kein Gerät">
          {darfVerwalten
            ? "Legt das Gerät hier an. Ihr bekommt ein Token, das in die Firmware gehört - damit darf es Figuren und Aufnahmen holen und sein Protokoll schicken."
            : "Ein Gerät legt an, wer diese Anwendung verwaltet."}
        </Leerzustand>
      ) : (
        <Tabelle
          beschriftung="Geräte"
          raster="1.2fr 1fr 1.4fr .8fr"
          spalten={["Gerät", "Zuletzt gemeldet", "Stand", "Firmware"]}
        >
          {geraete.map((geraet) => (
            <Reihe
              key={geraet.id}
              onKlick={() => klappe(geraet.id)}
              offen={offen === geraet.id}
              ausklappung={
                darfVerwalten ? (
                  <div className={stil.ausklappung}>
                    {frage === null && (
                      <div className={stil.handlungen}>
                        <Knopf groesse="sm" onClick={() => setFrage("token")}>
                          Neues Token …
                        </Knopf>
                        <Knopf
                          groesse="sm"
                          auspraegung="leise"
                          onClick={() => setFrage("entfernen")}
                        >
                          „{geraet.name}“ entfernen …
                        </Knopf>
                      </div>
                    )}
                    {frage === "token" && (
                      <Rueckfrage
                        frage={`Das bisherige Token gilt danach nicht mehr. „${geraet.name}“ meldet sich erst wieder, wenn das neue in secrets.h steht und die Firmware neu aufgespielt ist.`}
                        bestaetigung="Ja, neues Token ausstellen"
                        abbruch="Abbrechen"
                        onJa={() => {
                          setFrage(null);
                          onNeuesToken(geraet);
                        }}
                        onNein={() => setFrage(null)}
                      />
                    )}
                    {frage === "entfernen" && (
                      <Rueckfrage
                        frage={`„${geraet.name}“ darf sich danach nicht mehr melden. Das Protokoll bleibt, die Figuren und Aufnahmen auch.`}
                        bestaetigung="Ja, entfernen"
                        onJa={() => {
                          setFrage(null);
                          onEntfernen(geraet);
                        }}
                        onNein={() => setFrage(null)}
                      />
                    )}
                  </div>
                ) : (
                  <p className={stil.nebensache}>
                    Geräte verwaltet, wer hier „verwalter“ ist.
                  </p>
                )
              }
            >
              <Zelle>{geraet.name}</Zelle>
              <Zelle leise>
                {geraet.zuletzt_gesehen ? zeit(geraet.zuletzt_gesehen) : "noch nie"}
              </Zelle>
              <Zelle>
                <GeraeteStand geraet={geraet} />
              </Zelle>
              <Zelle leise>{geraet.firmware ?? "–"}</Zelle>
            </Reihe>
          ))}
        </Tabelle>
      )}
    </>
  );
}
