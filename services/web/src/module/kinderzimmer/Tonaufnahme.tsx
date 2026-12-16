import { useEffect, useRef, useState } from "react";

import { Hinweis, Knopf } from "../../ui";
import * as audio from "./audio";
import stil from "./KinderzimmerSeite.module.css";
import { dauer, spieldauer } from "./texte";

type Aufnehmer =
  | { zustand: "bereit" }
  | { zustand: "nimmt-auf"; rekorder: MediaRecorder }
  | { zustand: "rechnet" };

/** Geht der Bildschirm aus, endet auf dem iPhone die Aufnahme. */
async function haltWach(): Promise<() => void> {
  try {
    const sperre = await navigator.wakeLock.request("screen");
    return () => void sperre.release().catch(() => {});
  } catch {
    // Älterer Browser oder Stromsparmodus. Aufnehmen geht trotzdem.
    return () => {};
  }
}

/**
 * Aufnehmen oder eine Datei wählen, aufbereiten, probehören.
 *
 * Für die kurzen Klänge des Geräts und für ganze Geschichten dieselbe Fläche;
 * was sie unterscheidet, steht in `format`.
 */
export function Tonaufnahme({
  format,
  onTon,
  onStart,
}: {
  format: audio.Tonformat;
  /** null, solange nichts Brauchbares da ist. */
  onTon: (wav: Blob | null) => void;
  onStart?: () => void;
}) {
  const [aufnehmer, setAufnehmer] = useState<Aufnehmer>({ zustand: "bereit" });
  const [wav, setWav] = useState<{ url: string; sekunden: number } | null>(null);
  const [problem, setProblem] = useState("");
  const [vergangen, setVergangen] = useState(0);
  const laufend = useRef<{ rekorder: MediaRecorder; verworfen: boolean } | null>(null);
  const lang = format.hoechstdauerS >= 120;
  const nimmtAuf = aufnehmer.zustand === "nimmt-auf";

  const kannAufnehmen =
    typeof navigator !== "undefined" &&
    // Ohne HTTPS gibt es mediaDevices gar nicht.
    navigator.mediaDevices !== undefined &&
    typeof MediaRecorder !== "undefined";

  // Die Vorschau hält einen Verweis auf den Speicher des Browsers. Ohne
  // Aufräumen bleibt jede verworfene Aufnahme bis zum Neuladen liegen.
  useEffect(
    () => () => {
      if (wav) URL.revokeObjectURL(wav.url);
    },
    [wav],
  );

  // Wer die Fläche mittendrin zuklappt, will nicht weiter aufgenommen werden.
  useEffect(
    () => () => {
      if (laufend.current === null) return;
      laufend.current.verworfen = true;
      laufend.current.rekorder.stop();
    },
    [],
  );

  useEffect(() => {
    if (!nimmtAuf) return;
    const beginn = Date.now();
    setVergangen(0);
    const takt = setInterval(() => setVergangen(Date.now() - beginn), 1000);
    return () => clearInterval(takt);
  }, [nimmtAuf]);

  async function verarbeite(roh: Blob) {
    setAufnehmer({ zustand: "rechnet" });
    setProblem("");
    try {
      const fertig = await audio.bereiteAuf(roh, format);
      setWav({
        url: URL.createObjectURL(fertig),
        sekunden: (fertig.size - 44) / 2 / format.rate,
      });
      onTon(fertig);
    } catch (fehler) {
      setProblem(fehler instanceof Error ? fehler.message : String(fehler));
    } finally {
      setAufnehmer({ zustand: "bereit" });
    }
  }

  async function starte() {
    setProblem("");
    try {
      const strom = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rekorder = new MediaRecorder(strom);
      const diese = { rekorder, verworfen: false };
      const stuecke: Blob[] = [];
      const schlafen = haltWach();
      rekorder.ondataavailable = (e) => stuecke.push(e.data);
      rekorder.onstop = () => {
        laufend.current = null;
        strom.getTracks().forEach((spur) => spur.stop());
        void schlafen.then((lass) => lass());
        if (!diese.verworfen)
          void verarbeite(new Blob(stuecke, { type: rekorder.mimeType }));
      };
      rekorder.start();
      laufend.current = diese;
      setAufnehmer({ zustand: "nimmt-auf", rekorder });
      onStart?.();
    } catch {
      setProblem(
        "Das Mikrofon ist nicht freigegeben. Der Browser fragt danach - oder es ist in seinen Einstellungen für diese Seite gesperrt.",
      );
    }
  }

  return (
    <>
      {/* Beim Vorlesen rollt man durch den Text; der Knopf zum Beenden bleibt
          dabei am unteren Rand stehen. */}
      <div className={`${stil.aufnahme} ${lang && nimmtAuf ? stil.leseleiste : ""}`}>
        {kannAufnehmen ? (
          aufnehmer.zustand === "nimmt-auf" ? (
            <Knopf auspraegung="primaer" onClick={() => aufnehmer.rekorder.stop()}>
              Aufnahme beenden
            </Knopf>
          ) : (
            <Knopf
              onClick={() => void starte()}
              disabled={aufnehmer.zustand === "rechnet"}
            >
              {wav ? "Neu aufnehmen" : "Aufnahme starten"}
            </Knopf>
          )
        ) : (
          <p className={stil.nebensache}>
            Aufnehmen geht hier nicht – der Browser erlaubt das Mikrofon nur über HTTPS.
            Eine Datei geht trotzdem.
          </p>
        )}
        {nimmtAuf && (
          <span className={stil.nebensache}>
            <span role="status">Nimmt auf …</span>
            {lang && ` ${spieldauer(vergangen)}`}
          </span>
        )}
        {aufnehmer.zustand === "rechnet" && (
          <span role="status" className={stil.nebensache}>
            Wird aufbereitet …
          </span>
        )}
      </div>

      {!nimmtAuf && (
        <label className={stil.dateiwahl}>
          Oder eine Tondatei wählen
          <input
            type="file"
            accept="audio/*"
            onChange={(e) => {
              const datei = e.target.files?.[0];
              if (datei) void verarbeite(datei);
            }}
          />
        </label>
      )}

      {problem && (
        <Hinweis ton="fehler" dringend>
          {problem}
        </Hinweis>
      )}

      {wav && !nimmtAuf && (
        <div className={stil.aufnahme}>
          <audio controls src={wav.url} aria-label="Vorschau anhören" />
          <span className={stil.nebensache}>
            {lang ? spieldauer(wav.sekunden * 1000) : dauer(wav.sekunden * 1000)}, Stille
            abgeschnitten, Lautstärke angeglichen
          </span>
        </div>
      )}
    </>
  );
}
