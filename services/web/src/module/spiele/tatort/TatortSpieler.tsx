import { useState } from "react";

import { Druckflaeche, Kaestchen, Knopf, Knopfzeile } from "../../../ui";
import type { TatortSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Figur, Grundriss, Raeume } from "./Grundriss";
import { Hinweise, Regeln } from "./Hinweise";
import { versucheSatz } from "./tatort";
import eigen from "./Tatort.module.css";

/** Was ein Tipp auf den Grundriss tut: eine Person stellen oder ein Kreuz. */
type Werkzeug = number | "kreuz";

/**
 * Tatort am Handy: Person wählen, dann ihr Feld - oder Kreuze setzen, wo
 * niemand gewesen sein kann. Wer sich sicher ist, klagt an.
 */
export function TatortSpieler({ sicht, ziehe }: SpielerProps<TatortSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [werkzeug, setWerkzeug] = useState<Werkzeug>(0);
  const [verdacht, setVerdacht] = useState<number | null>(null);
  const [notieren, setNotieren] = useState(false);
  const vorbei = sicht.loesung !== null;
  const verdaechtige = sicht.personen.flatMap((_, p) => (p === sicht.opfer ? [] : [p]));

  function tippe(feld: number) {
    if (werkzeug === "kreuz") {
      void sende({ art: "kreuz", feld });
      return;
    }
    if (notieren) {
      void sende({ art: "notiz", feld, person: werkzeug });
      return;
    }
    const schon = sicht.platz[werkzeug] === feld;
    void sende({ art: "setzen", person: werkzeug, feld: schon ? null : feld });
  }

  return (
    <div className={stil.spiel}>
      <p className={stil.auftrag} aria-live="polite">
        {vorbei
          ? `${sicht.personen[sicht.taeter ?? 0] ?? ""} war es - hier standen alle wirklich.`
          : werkzeug === "kreuz"
            ? "Feld antippen: Kreuz setzen oder wegnehmen."
            : notieren
              ? `Notiz: ${sicht.personen[werkzeug] ?? ""} könnte hier gewesen sein - Feld antippen.`
              : `Wo war ${sicht.personen[werkzeug] ?? ""}? Feld antippen.`}
      </p>
      {!vorbei && (
        <div className={eigen.werkzeuge} role="group" aria-label="Was ein Tipp setzt">
          {sicht.personen.map((name, p) => (
            <Druckflaeche
              key={name}
              className={eigen.werkzeug}
              aria-pressed={werkzeug === p}
              onClick={() => setWerkzeug(p)}
            >
              <Figur sicht={sicht} person={p} klein />
              {name}
            </Druckflaeche>
          ))}
          <Druckflaeche
            className={eigen.werkzeug}
            aria-pressed={werkzeug === "kreuz"}
            onClick={() => setWerkzeug("kreuz")}
          >
            <span className={eigen.kreuz} aria-hidden="true">
              ×
            </span>
            Kreuz
          </Druckflaeche>
        </div>
      )}
      {!vorbei && (
        <Kaestchen
          checked={notieren && werkzeug !== "kreuz"}
          disabled={werkzeug === "kreuz"}
          onChange={(e) => setNotieren(e.target.checked)}
        >
          Nur notieren - kleine Buchstaben statt der Figur
        </Kaestchen>
      )}
      <Grundriss sicht={sicht} onTipp={tippe} gesperrt={arbeitet || vorbei} />
      <Raeume sicht={sicht} />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Regeln sicht={sicht} />
      <Hinweise
        sicht={sicht}
        gesperrt={arbeitet || vorbei}
        onHaken={(hinweis) => void sende({ art: "abhaken", hinweis })}
      />
      {!vorbei && (
        <section className={eigen.anklage} aria-label="Anklagen">
          <p className={stil.auftrag}>Wer war es? {versucheSatz(sicht)}</p>
          <div className={eigen.werkzeuge} role="group" aria-label="Verdächtige">
            {verdaechtige.map((p) => {
              const nicht = sicht.angeklagt.includes(p);
              return (
                <Druckflaeche
                  key={p}
                  className={eigen.werkzeug}
                  aria-pressed={verdacht === p}
                  disabled={nicht || arbeitet}
                  data-nicht={nicht || undefined}
                  onClick={() => setVerdacht(p)}
                >
                  {sicht.personen[p]}
                </Druckflaeche>
              );
            })}
          </div>
          <Knopfzeile>
            <Knopf
              disabled={verdacht === null || arbeitet}
              onClick={() => {
                if (verdacht === null) return;
                void sende({ art: "anklagen", person: verdacht }).then(() =>
                  setVerdacht(null),
                );
              }}
            >
              {verdacht === null
                ? "Anklagen"
                : `${sicht.personen[verdacht] ?? ""} anklagen`}
            </Knopf>
          </Knopfzeile>
        </section>
      )}
    </div>
  );
}
