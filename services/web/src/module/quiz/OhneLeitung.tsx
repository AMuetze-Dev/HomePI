import { useEffect, useState } from "react";

import { meldung } from "../../api/client";
import { Hinweis, Knopf, KnopfWeg, Spielknopf } from "../../ui";
import {
  bewerteAntwort,
  geheWeiter,
  ladeRundenstand,
  steuere,
  type Rundenstand,
  type Steuerung,
} from "./api";
import { spielerAdresse, tafelAdresse } from "./adresse";
import { Symbol } from "./Symbol";
import stil from "./Quiz.module.css";

/** „Ben“, „Ben und Cleo“, „Ben, Cleo und Dora“. */
function aufzaehlung(namen: string[]): string {
  if (namen.length < 2) return namen[0] ?? "";
  return `${namen.slice(0, -1).join(", ")} und ${namen[namen.length - 1]}`;
}

/**
 * Eine Runde ohne Moderator, aus Sicht eines Mitspielers: auf wen sie noch
 * wartet - und, nur auf dem Gerät, das sie gestartet hat, die Knöpfe zum
 * Starten, Auflösen und Weitergehen.
 */
export function OhneLeitung({
  stand,
  uebernehmen,
}: {
  stand: Rundenstand;
  uebernehmen: (stand: Rundenstand) => void;
}) {
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);
  const [nachfrage, setNachfrage] = useState(false);
  const nummer = stand.frage?.nummer ?? null;
  useEffect(() => {
    setNachfrage(false);
    setFehler("");
  }, [stand.phase, nummer]);

  if (!stand.ohne_leitung || stand.status === "beendet") return null;
  const leitung = stand.leitung ?? null;
  const fehlen = stand.wartet_auf ?? [];

  async function handeln(aktion: () => Promise<unknown>) {
    setFehler("");
    setSendet(true);
    try {
      await aktion();
      uebernehmen(await ladeRundenstand(stand.code));
    } catch (grund) {
      setFehler(meldung(grund));
    } finally {
      setSendet(false);
    }
  }

  let inhalt = null;
  if (stand.phase === "offen") {
    inhalt = (
      <>
        {stand.ich?.antwort?.eingeloggt && fehlen.length > 0 && (
          <p className={stil.nebensache} role="status">
            Es fehlen noch: {fehlen.join(", ")}
          </p>
        )}
        {leitung &&
          (nachfrage ? (
            <div
              className={stil.steuerzeile}
              role="group"
              aria-label="Auflösen bestätigen"
            >
              <Knopf
                disabled={sendet}
                onClick={() => void handeln(() => steuere(leitung, { art: "aufloesen" }))}
              >
                {fehlen.length > 0
                  ? `Ja, ohne ${aufzaehlung(fehlen)} auflösen`
                  : "Ja, auflösen"}
              </Knopf>
              <Knopf auspraegung="leise" onClick={() => setNachfrage(false)}>
                Weiter warten
              </Knopf>
            </div>
          ) : (
            <Knopf auspraegung="leise" onClick={() => setNachfrage(true)}>
              Jetzt auflösen
            </Knopf>
          ))}
      </>
    );
  } else if (stand.phase === "aufgeloest") {
    inhalt = leitung ? (
      <>
        <Strittige stand={stand} gesperrt={sendet} handeln={handeln} leitung={leitung} />
        <Spielknopf
          disabled={sendet}
          onClick={() => void handeln(() => geheWeiter(leitung, nummer))}
        >
          {stand.letzte_frage ? "Endstand zeigen" : "Nächste Frage"}
        </Spielknopf>
      </>
    ) : (
      <p className={stil.nebensache}>Gleich geht es weiter.</p>
    );
  } else if (leitung) {
    inhalt = (
      <Spielknopf
        disabled={sendet}
        onClick={() => void handeln(() => geheWeiter(leitung, nummer))}
      >
        Quiz starten
      </Spielknopf>
    );
  }

  return (
    <div className={stil.ohneLeitung}>
      {inhalt}
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
    </div>
  );
}

/** Falsch gewertete freie Antworten: Ein Tippfehler soll keine Punkte kosten. */
function Strittige({
  stand,
  leitung,
  gesperrt,
  handeln,
}: {
  stand: Rundenstand;
  leitung: string;
  gesperrt: boolean;
  handeln: (aktion: () => Promise<unknown>) => Promise<void>;
}) {
  const strittig = stand.strittig ?? [];
  if (strittig.length === 0) return null;
  return (
    <ul className={stil.strittig} aria-label="Nicht gewertet">
      {strittig.map((a) => (
        <li key={a.id}>
          <span className={stil.nebensache}>{a.name}</span>
          <span className={stil.strittigText}>{a.anzeige}</span>
          <Knopf
            groesse="sm"
            auspraegung="sekundaer"
            disabled={gesperrt}
            aria-label={`Gelten lassen - Antwort von ${a.name}`}
            onClick={() =>
              void handeln(() => bewerteAntwort(leitung, a.id, { richtig: true }))
            }
          >
            Gelten lassen
          </Knopf>
        </li>
      ))}
    </ul>
  );
}

/**
 * Die Leitungsseite einer Runde ohne Moderator. Sie zeigt weder Fragen noch
 * Lösungen - wer hier steht, spielt gleich selbst mit.
 */
export function OhneLeitungBuehne({
  s,
  umschalten,
  aufsHandy,
}: {
  s: Steuerung;
  umschalten: () => void;
  aufsHandy: () => void;
}) {
  const { runde } = s;
  return (
    <div className={stil.buehneLeer}>
      <p className={stil.kapitaelchen}>Mitspielen mit dem Code</p>
      <p className={stil.buehnenCode}>{runde.code}</p>
      <p className={stil.buehneHinweis}>
        Ohne Moderator, {s.ohne_leitung_fragen ?? 0} Fragen. Du spielst selbst mit und
        startest dort das Quiz. Haben alle abgegeben, erscheint die Lösung.
      </p>
      <KnopfWeg auspraegung="primaer" to={spielerAdresse(runde.code)}>
        Hier mitspielen
      </KnopfWeg>
      <div className={stil.steuerzeile}>
        <Knopf auspraegung="sekundaer" onClick={aufsHandy}>
          Lieber am Handy mitspielen
        </Knopf>
        <KnopfWeg
          auspraegung="sekundaer"
          to={tafelAdresse(runde.code)}
          target="_blank"
          rel="noopener"
        >
          <Symbol name="tafel" /> Anzeigetafel
        </KnopfWeg>
      </div>
      {runde.status === "lobby" && (
        <Knopf auspraegung="leise" onClick={umschalten}>
          Doch mit Moderator
        </Knopf>
      )}
    </div>
  );
}
