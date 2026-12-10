import { useEffect, useMemo, useState } from "react";

import * as api from "./api";
import stil from "./Bestellungen.module.css";
import { ZuruecksetzenFrage } from "./Fenster";
import { Rueckgaengig } from "./Kopf";
import { Liste } from "./Liste";
import { Start } from "./Start";
import { Taste } from "./Taste";
import { EinweisungKontext, wechselMelden } from "./tippen";
import { ZettelAnsicht } from "./Zettel";

/** Nichts davon wird gespeichert. Dieselben Waren stehen auf dem
 *  Beispielzettel, den das Backend liefert. */
const BEISPIEL: api.Verkaeufer = {
  id: "b1",
  name: "Beispiel-Verkäufer",
  kundennummer: "12345",
  telefon: "",
  produkte: [
    { id: "aepfel", name: "Äpfel", packung: "Kiste", menge: 0 },
    { id: "kartoffeln", name: "Kartoffeln", packung: "Kilo", menge: 0 },
    { id: "petersilie", name: "Petersilie", packung: "Bund", menge: 0 },
  ],
};

const NOCH_EINER: api.Verkaeufer = {
  id: "b2",
  name: "Noch ein Verkäufer",
  kundennummer: "",
  telefon: "",
  produkte: [],
};

interface Schritt {
  /** `taste` des Knopfes, der jetzt dran ist. */
  ziel: string;
  text: string;
}

const ANFANG: Schritt = { ziel: "los", text: "" };
const ENDE: Schritt = { ziel: "schluss", text: "" };

const SCHRITTE: Schritt[] = [
  ANFANG,
  {
    ziel: "verkaeufer:b1",
    text: "Hier stehen deine Verkäufer. Tippe auf „Beispiel-Verkäufer“.",
  },
  { ziel: "plus:aepfel", text: "Du brauchst Äpfel. Tippe bei Äpfel auf +." },
  { ziel: "plus:aepfel", text: "Noch eine Kiste: Tippe noch einmal auf +." },
  { ziel: "minus:aepfel", text: "Das war eine zu viel. Tippe auf −." },
  {
    ziel: "zahl:kartoffeln",
    text: "Jetzt 10 Kilo Kartoffeln. Tippe bei Kartoffeln auf die Zahl in der Mitte.",
  },
  { ziel: "ziffer:1", text: "Tippe auf die 1." },
  { ziel: "ziffer:0", text: "Tippe auf die 0. Dann steht oben 10." },
  { ziel: "fertig", text: "Tippe auf „Fertig“." },
  { ziel: "pdf", text: "Alles ausgewählt. Tippe unten auf „Bestellung als PDF“." },
  {
    ziel: "leeren",
    text: "Das ist dein Bestellzettel, damit bestellst du am Telefon. Danach tippst du unten auf „Bestellt, zurücksetzen“.",
  },
  { ziel: "ja", text: "Tippe auf „Ja, zurücksetzen“." },
  {
    ziel: "rueckgaengig",
    text: "Alle Mengen stehen wieder auf 0. Vertippt? Tippe auf „Rückgängig“.",
  },
  ENDE,
];

const nichts = () => undefined;

/** Die Seite erklärt sich selbst: zum Durchklicken, an den echten Ansichten,
 *  mit Beispieldaten. */
export function Einfuehrung({
  onFertig,
  onAbbrechen,
}: {
  onFertig: () => void;
  /** Fehlt beim ersten Mal - da wird sie zu Ende geklickt. */
  onAbbrechen?: (() => void) | undefined;
}) {
  const [nummer, setNummer] = useState(0);
  const [daneben, setDaneben] = useState(false);
  const [ansicht, setAnsicht] = useState<"start" | "liste" | "zettel">("start");
  const [beispiel, setBeispiel] = useState(BEISPIEL);
  const [vorher, setVorher] = useState<api.Verkaeufer | null>(null);
  const [frage, setFrage] = useState(false);

  const schritt = SCHRITTE[nummer] ?? ENDE;
  const text = daneben ? `Tippe auf das umrandete Feld. ${schritt.text}` : schritt.text;

  useEffect(() => {
    wechselMelden();
    document.documentElement.scrollTo?.({ top: 0, behavior: "instant" });
  }, [ansicht]);

  const einweisung = useMemo(
    () => ({
      ziel: schritt.ziel,
      text,
      getroffen: () => {
        setDaneben(false);
        setNummer((n) => n + 1);
      },
      daneben: () => setDaneben(true),
    }),
    [schritt.ziel, text],
  );

  const setzeMengen = (menge: (p: api.Produkt) => number) =>
    setBeispiel((alt) => ({
      ...alt,
      produkte: alt.produkte.map((p) => ({ ...p, menge: menge(p) })),
    }));

  function inhalt() {
    if (schritt === ANFANG) {
      return (
        <div className={stil.erstes}>
          <h1 className={stil.titel}>Willkommen bei deinen Bestellungen</h1>
          <p>
            Wir gehen einmal zusammen durch, wie es funktioniert. Das dauert zwei Minuten.
            Es ist nur ein Beispiel: Du kannst nichts falsch machen.
          </p>
          <Taste taste="los" art="haupt">
            Los geht’s
          </Taste>
        </div>
      );
    }
    if (schritt === ENDE) {
      return (
        <div className={stil.erstes}>
          <h1 className={stil.titel}>Geschafft!</h1>
          <p>Mehr brauchst du zum Bestellen nicht. Außerdem gibt es:</p>
          <ul className={stil.aufzaehlung}>
            <li>
              <strong>+ Produkt</strong> nimmt etwas Neues in die Liste auf.
            </li>
            <li>
              <strong>Zugangsdaten</strong> zeigt Kundennummer und Passwort.
            </li>
            <li>
              <strong>Letzte Bestellungen</strong> zeigt, was du früher bestellt hast.
            </li>
            <li>
              <strong>Anleitung</strong> zeigt dir das hier noch einmal.
            </li>
          </ul>
          <Taste taste="schluss" art="haupt" onClick={onFertig}>
            Fertig
          </Taste>
        </div>
      );
    }
    if (ansicht === "start") {
      return (
        <Start
          verkaeufer={[beispiel, NOCH_EINER]}
          onOeffnen={() => setAnsicht("liste")}
          onNeu={nichts}
          onEinlesen={nichts}
          onAnleitung={nichts}
        />
      );
    }
    if (ansicht === "liste") {
      return (
        <Liste
          verkaeufer={beispiel}
          onMenge={(id, menge) => setzeMengen((p) => (p.id === id ? menge : p.menge))}
          onZurueck={nichts}
          onZugang={nichts}
          onNeu={nichts}
          onBearbeiten={nichts}
          onArchiv={nichts}
          onZuruecksetzen={nichts}
          onPdf={() => setAnsicht("zettel")}
          oben={
            vorher && (
              <Rueckgaengig
                text="Alle Mengen stehen auf 0."
                onTun={() => {
                  setBeispiel(vorher);
                  setVorher(null);
                }}
              />
            )
          }
        />
      );
    }
    return (
      <>
        <ZettelAnsicht url={api.BEISPIELZETTEL} unter={beispiel.name} onZurueck={nichts}>
          <Taste>Noch etwas ändern</Taste>
          <Taste taste="leeren" art="haupt" onClick={() => setFrage(true)}>
            Bestellt, zurücksetzen
          </Taste>
        </ZettelAnsicht>
        {frage && (
          <ZuruecksetzenFrage
            verkaeufer={beispiel.name}
            onNein={nichts}
            onJa={() => {
              setFrage(false);
              setVorher(beispiel);
              setzeMengen(() => 0);
              setAnsicht("liste");
            }}
          />
        )}
      </>
    );
  }

  return (
    <EinweisungKontext.Provider value={einweisung}>
      <section aria-label="Einführung" className={stil.einfuehrung}>
        {(text || onAbbrechen) && (
          <div className={stil.banner}>
            <p role="status">
              {text && (
                <span className={stil.schrittzahl}>
                  Schritt {nummer} von {SCHRITTE.length - 2}
                </span>
              )}
              {text}
            </p>
            {onAbbrechen && (
              <Taste immer onClick={onAbbrechen}>
                Beenden
              </Taste>
            )}
          </div>
        )}
        {inhalt()}
      </section>
    </EinweisungKontext.Provider>
  );
}
