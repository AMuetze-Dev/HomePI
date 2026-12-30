import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { meldung } from "../../api/client";
import { Abschnitt, Feld, Hinweis, Knopf, Knopfzeile, KnopfWeg, Tafel } from "../../ui";
import { legeTischAn, setzeDich } from "./api";
import stil from "./Spiele.module.css";
import { Spielesammlung } from "./Spielesammlung";
import { useSpiele } from "./spielinfo";
import { NAMENSLAENGE, useSpielername } from "./useSpielername";
import { codeAusEingabe } from "./useTisch";

/**
 * Der Anfang eines Abends: Einer macht einen Tisch auf, der andere setzt
 * sich mit dem Code dazu. Oder der Fernseher macht auf und zeigt den
 * QR-Code für beide - dafür gibt es die Tafel.
 */
export function Start() {
  const navigate = useNavigate();
  const spiele = useSpiele();
  const [neuName, setNeuName] = useSpielername();
  const [code, setCode] = useState("");
  const [beiName, setBeiName] = useSpielername();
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
      <div className={stil.startseite}>
        <div className={stil.startlinks}>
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
                  maxLength={NAMENSLAENGE}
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
                  maxLength={NAMENSLAENGE}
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
              Auf dem Fernseher die Tafel öffnen - beide scannen den QR-Code, das
              Spielfeld steht auf dem großen Bild.
            </p>
            <Knopfzeile>
              <KnopfWeg to="/modul/spiele/tafel">Tafel öffnen</KnopfWeg>
            </Knopfzeile>
          </Abschnitt>

          <Abschnitt titel="Spiele des Tages" id="spiele-heute">
            <p className={stil.leise}>
              Jeder spielt dasselbe Rätsel, wann er will - die Rangliste zeigt, wer heute
              vorn liegt.
            </p>
            <Knopfzeile>
              <KnopfWeg to="/modul/spiele/heute">Rangliste des Tages</KnopfWeg>
            </Knopfzeile>
          </Abschnitt>
        </div>

        {spiele && spiele.length > 0 && (
          <Abschnitt titel="Die Spiele" id="spiele-sammlung">
            <Spielesammlung spiele={spiele} />
          </Abschnitt>
        )}
      </div>
    </Tafel>
  );
}
