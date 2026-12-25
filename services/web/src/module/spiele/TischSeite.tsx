import { useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import { QrKarte } from "../../seiten/QrKarte";
import {
  Abschnitt,
  Feld,
  Hinweis,
  Knopf,
  Knopfzeile,
  KnopfWeg,
  Ladefehler,
  Leerzustand,
  Platzhalter,
  Spielknopf,
  Tafel,
  useBestaetigung,
} from "../../ui";
import { useBasisAdresse } from "../gemeinsam/adresse";
import { useWachhalten } from "../gemeinsam/wachhalten";
import {
  gibAuf,
  setzeDich,
  verlasseTisch,
  waehleSpiel,
  ziehe,
  type Tischstand,
} from "./api";
import { SpielerAnsicht } from "./katalog";
import stil from "./Spiele.module.css";
import { spielTitel, useSpiele } from "./spielinfo";
import { Anleitung } from "./Anleitung";
import { Spielesammlung } from "./Spielesammlung";
import { ErgebnisBanner, Sitze } from "./Teile";
import { bilanzSatz, namenVon, tischAdresse, useTisch } from "./useTisch";

export function Laden() {
  return (
    <div role="status" aria-label="Wird geladen" className={stil.laden}>
      <Platzhalter breite="40%" hoehe="2rem" />
      <Platzhalter hoehe="16rem" />
    </div>
  );
}

/** Ohne Platz: hinsetzen, oder einen verwaisten Platz übernehmen. */
function PlatzNehmen({
  stand,
  uebernehmen,
}: {
  stand: Tischstand;
  uebernehmen: (s: Tischstand) => void;
}) {
  const [name, setName] = useState("");
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);
  const voll = stand.sitze.every((s) => s.name !== null);

  async function los(sitz: number | null) {
    setFehler("");
    setArbeitet(true);
    try {
      uebernehmen(await setzeDich(stand.code, name, sitz));
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  return (
    <Tafel titel="Platz nehmen" beiwort={`Tisch ${stand.code}`}>
      {voll ? (
        <>
          <Leerzustand titel="Der Tisch ist voll">
            An diesem Tisch sitzen schon zwei. Ist ein Handy leer oder neu geladen, kannst
            du seinen Platz übernehmen, sobald es zwei Minuten weg war.
          </Leerzustand>
          <Knopfzeile>
            {stand.sitze.map((s) => (
              <Knopf
                key={s.nummer}
                disabled={arbeitet}
                onClick={() => void los(s.nummer)}
              >
                Als {s.name} weiterspielen
              </Knopf>
            ))}
          </Knopfzeile>
        </>
      ) : (
        <form
          className={stil.formular}
          aria-label="Platz nehmen"
          onSubmit={(e) => {
            e.preventDefault();
            void los(null);
          }}
        >
          <Feld
            beschriftung="Dein Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={30}
            required
          />
          <Knopfzeile>
            <Knopf
              type="submit"
              auspraegung="primaer"
              arbeitet={arbeitet}
              arbeitsText="Einen Moment …"
            >
              Platz nehmen
            </Knopf>
          </Knopfzeile>
        </form>
      )}
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
    </Tafel>
  );
}

/**
 * Das Handy eines Spielers: der eigene Platz, das laufende Spiel aus
 * eigener Sicht, dazwischen die Auswahl des nächsten.
 */
export function TischSeite() {
  const [suche] = useSearchParams();
  const code = suche.get("code");
  const { abruf, uebernehmen, neuLaden, getrennt } = useTisch(code);
  const spiele = useSpiele();
  const basis = useBasisAdresse();
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);
  const [bestaetige, dialog] = useBestaetigung();
  const laeuft =
    abruf.phase === "fertig" && abruf.stand.partie !== null && !abruf.stand.ergebnis;
  useWachhalten(laeuft);

  if (!code) return <Navigate to="/modul/spiele/start" replace />;
  if (abruf.phase === "laedt") return <Laden />;
  if (abruf.phase === "fehler") {
    return abruf.unbekannt ? (
      <Tafel titel="Tisch unbekannt">
        <Leerzustand
          titel="Diesen Tisch gibt es nicht (mehr)"
          aktion={<KnopfWeg to="/modul/spiele/start">Neuen Tisch aufmachen</KnopfWeg>}
        >
          Tische ohne Bewegung werden nach drei Tagen abgeräumt. Die Bilanz bleibt.
        </Leerzustand>
      </Tafel>
    ) : (
      <Ladefehler meldung={abruf.nachricht} onErneut={() => void neuLaden()} />
    );
  }

  const stand = abruf.stand;
  if (stand.mein_sitz === null)
    return <PlatzNehmen stand={stand} uebernehmen={uebernehmen} />;

  async function los(arbeit: () => Promise<Tischstand>) {
    setFehler("");
    setArbeitet(true);
    try {
      uebernehmen(await arbeit());
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  async function aufgeben() {
    const ja = await bestaetige(
      stand.gemeinsam
        ? {
            titel: "Lösung aufdecken?",
            text: "Die Runde endet, und ihr seht beide die Lösung.",
            ja: "Aufdecken",
            nein: "Weiterknobeln",
          }
        : {
            titel: "Partie aufgeben?",
            text: "Der andere gewinnt diese Partie.",
            ja: "Aufgeben",
            nein: "Weiterspielen",
            gefaehrlich: true,
          },
    );
    if (ja) await los(() => gibAuf(stand.code));
  }

  async function verlassen() {
    const ja = await bestaetige({
      titel: "Tisch verlassen?",
      text: laeuft
        ? "Die laufende Partie gilt dann als aufgegeben."
        : "Dein Platz wird frei.",
      ja: "Verlassen",
      gefaehrlich: laeuft,
    });
    if (ja) await los(() => verlasseTisch(stand.code));
  }

  const namen = namenVon(stand);
  const beideDa = stand.sitze.every((s) => s.name !== null);
  const titel = stand.partie ? spielTitel(spiele, stand.spiel) : "Spieltisch";

  return (
    <Tafel
      titel={titel}
      beiwort={bilanzSatz(stand) ?? `Tisch ${stand.code}`}
      aktionen={
        stand.partie && (
          <Anleitung spiel={spiele?.find((s) => s.kennung === stand.spiel)} />
        )
      }
    >
      <Sitze stand={stand} />
      {getrennt && (
        <Hinweis ton="warnung">
          Keine Verbindung - der Stand kommt, sobald das Netz wieder da ist.
        </Hinweis>
      )}

      {!beideDa && (
        <Abschnitt titel="Mitspieler einladen" id="spiele-einladen">
          <p className={stil.status}>Warte auf deinen Mitspieler …</p>
          <p className={stil.leise}>
            Code <strong className={stil.code}>{stand.code}</strong> - oder QR-Code
            scannen.
          </p>
          <div className={stil.qr}>
            <QrKarte url={basis === null ? null : tischAdresse(basis, stand.code)} />
          </div>
        </Abschnitt>
      )}

      <ErgebnisBanner stand={stand} />

      {stand.partie && (
        <SpielerAnsicht
          sicht={stand.partie}
          sitz={stand.mein_sitz}
          namen={namen}
          ziehe={async (zug) => uebernehmen(await ziehe(stand.code, zug))}
        />
      )}

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {laeuft && (
        <Knopfzeile>
          <Knopf auspraegung="leise" groesse="sm" onClick={() => void aufgeben()}>
            {stand.gemeinsam ? "Lösung aufdecken" : "Aufgeben"}
          </Knopf>
        </Knopfzeile>
      )}

      {beideDa && !laeuft && (
        <Abschnitt
          titel={stand.partie ? "Nächste Partie" : "Was spielen wir?"}
          id="spiele-wahl"
        >
          {stand.partie && stand.spiel && (
            <Knopfzeile>
              <Spielknopf
                groesse="md"
                disabled={arbeitet}
                onClick={() => void los(() => waehleSpiel(stand.code, stand.spiel ?? ""))}
              >
                Revanche
              </Spielknopf>
            </Knopfzeile>
          )}
          {spiele && (
            <Spielesammlung
              spiele={spiele}
              gesperrt={arbeitet}
              onWahl={(k) => void los(() => waehleSpiel(stand.code, k))}
            />
          )}
        </Abschnitt>
      )}

      <Abschnitt titel="Fernseher" id="spiele-fernseher">
        <p className={stil.leise}>
          Auf dem Fernseher Spiele → Tafel öffnen und den Code{" "}
          <strong>{stand.code}</strong> eingeben - dort steht das ganze Spielfeld für
          beide.
        </p>
        <Knopfzeile>
          <KnopfWeg to={`/modul/spiele/tafel?code=${stand.code}`} groesse="sm">
            Tafel hier öffnen
          </KnopfWeg>
          <Knopf auspraegung="leise" groesse="sm" onClick={() => void verlassen()}>
            Tisch verlassen
          </Knopf>
        </Knopfzeile>
      </Abschnitt>
      {dialog}
    </Tafel>
  );
}
