import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { meldung } from "../../api/client";
import { Abschnitt, Feld, Hinweis, Knopf, Knopfzeile, KnopfWeg, Tafel } from "../../ui";
import { legeTischAn, setzeDich } from "./api";
import stil from "./Spiele.module.css";
import { useSpiele } from "./spielinfo";
import { codeAusEingabe } from "./useTisch";

/**
 * Der Anfang eines Abends: Einer macht einen Tisch auf, der andere setzt
 * sich mit dem Code dazu. Oder der Fernseher macht auf und zeigt den
 * QR-Code für beide - dafür gibt es die Tafel.
 */
export function Start() {
  const navigate = useNavigate();
  const spiele = useSpiele();
  const [neuName, setNeuName] = useState("");
  const [code, setCode] = useState("");
  const [beiName, setBeiName] = useState("");
  const [fehlerNeu, setFehlerNeu] = useState("");
  const [fehlerBei, setFehlerBei] = useState("");
  const [arbeitet, setArbeitet] = useState<"neu" | "bei" | null>(null);

  const zumTisch = (c: string) => void navigate(`/modul/spiele/tisch?code=${c}`);

  async function aufmachen(e: FormEvent) {
    e.preventDefault();
    setFehlerNeu("");
    setArbeitet("neu");
    try {
      zumTisch((await legeTischAn(neuName)).code);
    } catch (f) {
      setFehlerNeu(meldung(f));
      setArbeitet(null);
    }
  }

  async function platzNehmen(e: FormEvent) {
    e.preventDefault();
    setFehlerBei("");
    setArbeitet("bei");
    const sauber = codeAusEingabe(code);
    try {
      zumTisch((await setzeDich(sauber, beiName)).code);
    } catch (f) {
      setFehlerBei(meldung(f));
      setArbeitet(null);
    }
  }

  return (
    <Tafel titel="Spiele" beiwort="Zu zweit, jeder am eigenen Handy">
      <div className={stil.startraster}>
        <Abschnitt titel="Neuer Tisch" id="spiele-neu">
          <form
            className={stil.formular}
            aria-label="Neuer Tisch"
            onSubmit={(e) => void aufmachen(e)}
          >
            <Feld
              beschriftung="Dein Name"
              value={neuName}
              onChange={(e) => setNeuName(e.target.value)}
              autoComplete="given-name"
              maxLength={30}
              required
            />
            {fehlerNeu && (
              <Hinweis ton="fehler" dringend>
                {fehlerNeu}
              </Hinweis>
            )}
            <Knopfzeile>
              <Knopf
                type="submit"
                auspraegung="primaer"
                arbeitet={arbeitet === "neu"}
                arbeitsText="Wird aufgemacht …"
              >
                Tisch aufmachen
              </Knopf>
            </Knopfzeile>
          </form>
        </Abschnitt>

        <Abschnitt titel="Mitspielen" id="spiele-bei">
          <form
            className={stil.formular}
            aria-label="Mitspielen"
            onSubmit={(e) => void platzNehmen(e)}
          >
            <Feld
              beschriftung="Code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              autoCapitalize="characters"
              autoComplete="off"
              inputMode="text"
              maxLength={8}
              required
            />
            <Feld
              beschriftung="Dein Name"
              value={beiName}
              onChange={(e) => setBeiName(e.target.value)}
              autoComplete="given-name"
              maxLength={30}
              required
            />
            {fehlerBei && (
              <Hinweis ton="fehler" dringend>
                {fehlerBei}
              </Hinweis>
            )}
            <Knopfzeile>
              <Knopf
                type="submit"
                auspraegung="primaer"
                arbeitet={arbeitet === "bei"}
                arbeitsText="Einen Moment …"
              >
                Platz nehmen
              </Knopf>
            </Knopfzeile>
          </form>
        </Abschnitt>
      </div>

      <Abschnitt titel="Fernseher" id="spiele-tafel">
        <p className={stil.leise}>
          Öffne auf dem Fernseher die Tafel. Sie macht einen Tisch auf und zeigt einen
          QR-Code - beide scannen ihn mit dem Handy, und das Spielfeld steht für alle
          sichtbar auf dem großen Bild.
        </p>
        <Knopfzeile>
          <KnopfWeg to="/modul/spiele/tafel">Tafel öffnen</KnopfWeg>
        </Knopfzeile>
      </Abschnitt>

      {spiele && spiele.length > 0 && (
        <Abschnitt titel="Im Schrank" id="spiele-schrank">
          <ul className={stil.schrank}>
            {spiele.map((s) => (
              <li key={s.kennung}>
                <span className={stil.spieltitel}>{s.titel}</span>{" "}
                <span className={stil.leise}>{s.beschreibung}</span>
              </li>
            ))}
          </ul>
        </Abschnitt>
      )}
    </Tafel>
  );
}
