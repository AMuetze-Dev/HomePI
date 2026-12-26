import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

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
  Tafel,
} from "../../ui";
import { useBasisAdresse } from "../gemeinsam/adresse";
import { useWachhalten } from "../gemeinsam/wachhalten";
import { legeTischAn } from "./api";
import { TafelAnsicht } from "./katalog";
import stil from "./Spiele.module.css";
import { spielTitel, useSpiele } from "./spielinfo";
import { Anleitung } from "./Anleitung";
import { abendSatz, paarDa } from "./plaetze";
import { ErgebnisBanner, Sitze } from "./Teile";
import { Laden } from "./TischSeite";
import { bilanzSatz, codeAusEingabe, namenVon, tischAdresse, useTisch } from "./useTisch";

/** Ohne Code: einen Tisch aufmachen oder einen vorhandenen zeigen. */
function TafelStart({ zeige }: { zeige: (code: string) => void }) {
  const [code, setCode] = useState("");
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  async function aufmachen() {
    setFehler("");
    setArbeitet(true);
    try {
      zeige((await legeTischAn(null)).code);
    } catch (f) {
      setFehler(meldung(f));
      setArbeitet(false);
    }
  }

  function zeigen(e: FormEvent) {
    e.preventDefault();
    zeige(codeAusEingabe(code));
  }

  return (
    <Tafel titel="Tafel für den Fernseher">
      <Leerzustand
        titel="Das Spielfeld für beide"
        aktion={
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            arbeitsText="Wird aufgemacht …"
            onClick={() => void aufmachen()}
          >
            Neuen Tisch aufmachen
          </Knopf>
        }
      >
        Mach hier einen Tisch auf - dann erscheint ein QR-Code, den ihr beide mit dem
        Handy scannt. Jeder sieht am Handy seine eigene Seite, hier steht, was beide sehen
        dürfen.
      </Leerzustand>
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      <Abschnitt titel="Schon einen Tisch?" id="tafel-code">
        <form className={stil.formular} aria-label="Tisch zeigen" onSubmit={zeigen}>
          <Feld
            beschriftung="Code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            autoComplete="off"
            maxLength={8}
            required
          />
          <Knopfzeile>
            <Knopf type="submit">Zeigen</Knopf>
          </Knopfzeile>
        </form>
      </Abschnitt>
    </Tafel>
  );
}

/**
 * Der Fernseher: Er sitzt nicht am Tisch und bekommt deshalb nur, was beide
 * wissen dürfen - der Server unterscheidet das am fehlenden Platz-Cookie.
 */
export function TafelSeite() {
  const [suche, setSuche] = useSearchParams();
  const code = suche.get("code");
  const { abruf, neuLaden, getrennt } = useTisch(code, { tafel: true });
  const spiele = useSpiele();
  const basis = useBasisAdresse();
  useWachhalten(Boolean(code));

  if (!code) return <TafelStart zeige={(c) => setSuche({ code: c })} />;
  if (abruf.phase === "laedt") return <Laden />;
  if (abruf.phase === "fehler") {
    return abruf.unbekannt ? (
      <Tafel titel="Tisch unbekannt">
        <Leerzustand
          titel="Diesen Tisch gibt es nicht (mehr)"
          aktion={<KnopfWeg to="/modul/spiele/tafel">Neuen Tisch aufmachen</KnopfWeg>}
        >
          Prüf den Code - oder mach einen neuen Tisch auf.
        </Leerzustand>
      </Tafel>
    ) : (
      <Ladefehler meldung={abruf.nachricht} onErneut={() => void neuLaden()} />
    );
  }

  const stand = abruf.stand;
  const namen = namenVon(stand);
  const paar = paarDa(stand);
  const bilanz = bilanzSatz(stand);
  const abend = abendSatz(stand);
  const laeuft = stand.partie !== null && stand.ergebnis === null;

  return (
    <div className={stil.tafel}>
      <Tafel
        titel={stand.partie ? spielTitel(spiele, stand.spiel) : "Spieltisch"}
        beiwort={bilanz ?? undefined}
        aktionen={
          stand.partie && (
            <Anleitung spiel={spiele?.find((s) => s.kennung === stand.spiel)} />
          )
        }
      >
        <Sitze stand={stand} />
        {abend && <p className={stil.leise}>{abend}</p>}
        {getrennt && (
          <Hinweis ton="warnung">
            Keine Verbindung - der Stand kommt gleich wieder.
          </Hinweis>
        )}
        {!paar && !laeuft && (
          <div className={stil.einladung}>
            <div>
              <p className={stil.status}>Mit dem Handy scannen und Platz nehmen</p>
              <p className={stil.leise}>
                oder unter Spiele → Mitspielen den Code eingeben:
              </p>
              <p className={stil.grosserCode}>{stand.code}</p>
            </div>
            <div className={stil.qr}>
              <QrKarte url={basis === null ? null : tischAdresse(basis, stand.code)} />
            </div>
          </div>
        )}
        <ErgebnisBanner stand={stand} />
        {stand.partie ? (
          <TafelAnsicht sicht={stand.partie} namen={namen} />
        ) : (
          paar && (
            <p className={stil.status}>
              {namen[0]} und {namen[1]} wählen ein Spiel …
            </p>
          )
        )}
      </Tafel>
    </div>
  );
}
