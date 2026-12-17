import { useState } from "react";

import {
  Feld,
  Karte,
  Knopf,
  Leerzustand,
  Reihe,
  Segmentwahl,
  Tabelle,
  Zelle,
} from "../../ui";
import {
  aufnahmeAdresse,
  type Aufnahme,
  type AufnahmeArt,
  type Figur,
  type Knopf as GeraeteKnopf,
} from "./api";
import * as audio from "./audio";
import { Auswahl, Rueckfrage } from "./bausteine";
import stil from "./KinderzimmerSeite.module.css";
import { laenge, verwendungen } from "./texte";
import { Tonaufnahme } from "./Tonaufnahme";

interface Props {
  aufnahmen: readonly Aufnahme[];
  figuren: readonly Figur[];
  knoepfe: readonly GeraeteKnopf[];
  darfAendern: boolean;
  formularOffen: boolean;
  onFormular: (offen: boolean) => void;
  onHochladen: (titel: string, art: AufnahmeArt, wav: Blob) => Promise<boolean>;
  onAendern: (id: string, titel: string, art: AufnahmeArt) => Promise<boolean>;
  onEntfernen: (aufnahme: Aufnahme) => void;
}

const ARTEN: readonly [AufnahmeArt, string][] = [
  ["stimme", "Stimme"],
  ["klang", "Klang"],
  ["lied", "Lied"],
];

/** Zwischen Stimme und Klang wechselt man frei; ein Lied liegt als MP3 auf
 *  dem Pi und bleibt eines - das Backend lehnt den Wechsel ab. */
const KURZ = ARTEN.filter(([art]) => art !== "lied");

/**
 * Eure Stimmen, Klänge und Lieder.
 *
 * Aufgenommen wird direkt hier im Browser, am Handy wie am Rechner. Eine
 * fertige Datei geht genauso - etwa ein Tiergeräusch. Beides wird vor dem
 * Hochladen auf das Format des Geräts gebracht (siehe `audio.ts`).
 */
export function AufnahmenTafel({
  aufnahmen,
  figuren,
  knoepfe,
  darfAendern,
  formularOffen,
  onFormular,
  onHochladen,
  onAendern,
  onEntfernen,
}: Props) {
  const [offen, setOffen] = useState<string | null>(null);

  return (
    <>
      {formularOffen && (
        <NeueAufnahme onAbbrechen={() => onFormular(false)} onHochladen={onHochladen} />
      )}

      {aufnahmen.length === 0 ? (
        <Leerzustand titel="Noch keine Aufnahme">
          Nehmt zuerst eure Stimmen auf, etwa „Hallo, meine Kleine!“, und einen kurzen,
          freundlichen Klang für den Knopf. Am besten in einem ruhigen Raum, eine
          Handbreit vom Mikrofon entfernt.
        </Leerzustand>
      ) : (
        <Tabelle
          beschriftung="Aufnahmen"
          raster="1.6fr .8fr .6fr 1.4fr"
          spalten={["Aufnahme", "Art", "Dauer", "Benutzt von"]}
        >
          {aufnahmen.map((aufnahme) => {
            const wo = verwendungen(aufnahme, figuren, knoepfe);
            return (
              <Reihe
                key={aufnahme.id}
                onKlick={() => setOffen(offen === aufnahme.id ? null : aufnahme.id)}
                offen={offen === aufnahme.id}
                ausklappung={
                  offen === aufnahme.id && (
                    <Ausklappung
                      aufnahme={aufnahme}
                      darfAendern={darfAendern}
                      benutzt={wo.length > 0}
                      onAendern={onAendern}
                      onEntfernen={onEntfernen}
                    />
                  )
                }
              >
                <Zelle>{aufnahme.titel}</Zelle>
                <Zelle leise>{ARTEN.find(([a]) => a === aufnahme.art)?.[1]}</Zelle>
                <Zelle leise>{laenge(aufnahme)}</Zelle>
                <Zelle leise>{wo.length > 0 ? wo.join(", ") : "noch nichts"}</Zelle>
              </Reihe>
            );
          })}
        </Tabelle>
      )}
    </>
  );
}

function Ausklappung({
  aufnahme,
  darfAendern,
  benutzt,
  onAendern,
  onEntfernen,
}: {
  aufnahme: Aufnahme;
  darfAendern: boolean;
  benutzt: boolean;
  onAendern: (id: string, titel: string, art: AufnahmeArt) => Promise<boolean>;
  onEntfernen: (aufnahme: Aufnahme) => void;
}) {
  const [titel, setTitel] = useState(aufnahme.titel);
  const [art, setArt] = useState<AufnahmeArt>(aufnahme.art);
  const [frage, setFrage] = useState(false);
  const geaendert = titel.trim() !== aufnahme.titel || art !== aufnahme.art;

  return (
    <div className={stil.ausklappung}>
      <audio
        controls
        preload="none"
        src={aufnahmeAdresse(aufnahme.id)}
        aria-label={`${aufnahme.titel} anhören`}
      />
      {darfAendern && (
        <form
          className={`${stil.zweispaltig} ${stil.umbenennen}`}
          onSubmit={(e) => {
            e.preventDefault();
            void onAendern(aufnahme.id, titel.trim(), art);
          }}
        >
          <Feld
            beschriftung="Titel"
            value={titel}
            onChange={(e) => setTitel(e.target.value)}
            autoComplete="off"
          />
          {aufnahme.art !== "lied" && (
            <Auswahl beschriftung="Art" wert={art} optionen={KURZ} beiWahl={setArt} />
          )}
          <div className={stil.handlungen}>
            <Knopf
              type="submit"
              groesse="sm"
              disabled={!geaendert || titel.trim() === ""}
              grund={
                titel.trim() === ""
                  ? "Der Titel fehlt"
                  : !geaendert
                    ? "Noch nichts geändert"
                    : undefined
              }
            >
              Speichern
            </Knopf>
            {/* Eine benutzte Aufnahme lehnt das Backend ohnehin ab. Der Knopf
                sagt das vorher, und zwar sichtbar: Ein `title` ist am Telefon
                gar nicht da. */}
            <Knopf
              groesse="sm"
              auspraegung="leise"
              disabled={benutzt}
              onClick={() => setFrage(true)}
            >
              „{aufnahme.titel}“ löschen{benutzt ? "" : " …"}
            </Knopf>
          </div>
        </form>
      )}
      {darfAendern && benutzt && (
        <p className={stil.nebensache}>
          Wird noch benutzt – wählt erst bei der Figur oder dem Knopf eine andere
          Aufnahme.
        </p>
      )}
      {darfAendern && frage && (
        <Rueckfrage
          frage={`„${aufnahme.titel}“ löschen? Die Tonaufnahme ist danach weg – aufgenommene Stimmen lassen sich nicht wiederherstellen.`}
          bestaetigung="Ja, löschen"
          onJa={() => {
            setFrage(false);
            onEntfernen(aufnahme);
          }}
          onNein={() => setFrage(false)}
        />
      )}
    </div>
  );
}

function NeueAufnahme({
  onAbbrechen,
  onHochladen,
}: {
  onAbbrechen: () => void;
  onHochladen: (titel: string, art: AufnahmeArt, wav: Blob) => Promise<boolean>;
}) {
  const [titel, setTitel] = useState("");
  const [art, setArt] = useState<AufnahmeArt>("stimme");
  const [wav, setWav] = useState<Blob | null>(null);
  const [laeuft, setLaeuft] = useState(false);

  async function speichere(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (!wav || laeuft) return;
    setLaeuft(true);
    const geklappt = await onHochladen(titel.trim(), art, wav);
    setLaeuft(false);
    if (geklappt) onAbbrechen();
  }

  return (
    <Karte>
      <form onSubmit={(e) => void speichere(e)} className={stil.formular}>
        <div className={stil.zweispaltig}>
          <Feld
            beschriftung="Titel"
            value={titel}
            onChange={(e) => setTitel(e.target.value)}
            placeholder="Oma sagt Hallo"
            autoComplete="off"
          />
          <Segmentwahl
            beschriftung="Art der Aufnahme"
            optionen={ARTEN.map(([wert, wort]) => ({ wert, wort }))}
            wert={art}
            beiWahl={setArt}
          />
        </div>

        {art === "lied" && (
          <p className={stil.nebensache}>
            Ein Lied darf bis zu 10 Minuten lang sein, etwa das Zähneputzlied. Es spielt,
            wenn ihr ein Ritual damit auflegt – in jedem Spiel, bis es zu Ende ist.
          </p>
        )}
        {/* Das Format hängt an der Art: Wechselt sie, fängt die Aufnahme neu
            an, statt eine kurze Klangdatei als Lied hochzuladen. */}
        <Tonaufnahme
          key={art === "lied" ? "lied" : "kurz"}
          format={art === "lied" ? audio.LIED : audio.GERAET}
          onTon={setWav}
        />

        <div className={stil.formularfuss}>
          <Knopf auspraegung="leise" onClick={onAbbrechen}>
            Abbrechen
          </Knopf>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={!wav || titel.trim() === "" || laeuft}
            grund={
              !wav
                ? "Erst eine Aufnahme wählen"
                : titel.trim() === ""
                  ? "Erst einen Titel eintragen"
                  : undefined
            }
          >
            {laeuft ? "Wird hochgeladen …" : "Aufnahme speichern"}
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}
