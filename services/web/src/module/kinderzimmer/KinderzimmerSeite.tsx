import { useCallback, useEffect, useState } from "react";

import { meldung } from "../../api/client";
import { useAnmeldung } from "../../anmeldung/kontext";
import { Abschnitt, Hinweis, Knopf, Platzhalter, Tafel } from "../../ui";
import type { ModulProps } from "../typen";
import {
  aendereAufnahme,
  aendereFigur,
  aendereSymbol,
  entferneAufnahme,
  entferneFigur,
  entferneGeraet,
  entferneSymbol,
  entferneTagebuch,
  ladeAbend,
  ladeAbendangebot,
  ladeAufnahmeHoch,
  ladeAufnahmen,
  ladeEinstellungen,
  ladeFiguren,
  ladeGeraete,
  ladeSymbole,
  ladeProtokoll,
  ladeTagebuch,
  ladeUebersicht,
  ladeUnbekannte,
  legeFigurAn,
  legeGeraetAn,
  legeSymbolAn,
  mischeKnoepfe,
  schreibeTagebuch,
  speichereEinstellungen,
  stelleTokenAus,
  vergissAbend,
  waehleAbend,
  type Abend,
  type AbendAngebot,
  type Aufnahme,
  type Einstellungen,
  type Ereignis,
  type Figur,
  type FigurEingabe,
  type Geraet,
  type GeraetMitToken,
  type Symbol,
  type SymbolEingabe,
  type Tagebucheintrag,
  type Uebersicht,
  type UnbekannteFigur,
} from "./api";
import { AufnahmenTafel } from "./AufnahmenTafel";
import { EinstellungenTafel } from "./EinstellungenTafel";
import { FigurenTafel } from "./FigurenTafel";
import { GeraeteTafel } from "./GeraeteTafel";
import { GeschichtenSeite } from "./GeschichtenSeite";
import { HeuteTafel } from "./HeuteTafel";
import stil from "./KinderzimmerSeite.module.css";
import { SpieleTafel } from "./SpieleTafel";
import { SymboleTafel } from "./SymboleTafel";
import { TagebuchTafel } from "./TagebuchTafel";
import { anzahl, istEingerichtet, LEERE_FIGUR, LEERES_SYMBOL } from "./texte";

interface Daten {
  uebersicht: Uebersicht;
  einstellungen: Einstellungen;
  figuren: Figur[];
  symbole: Symbol[];
  unbekannte: UnbekannteFigur[];
  aufnahmen: Aufnahme[];
  geraete: Geraet[];
  protokoll: Ereignis[];
  tagebuch: Tagebucheintrag[];
  abend: Abend | null;
  abendangebot: AbendAngebot[];
}

type Teil = keyof Daten;

/** Was jeder Bereich zeigt - und damit, was er holt. */
const UEBERSICHT: readonly Teil[] = [
  "einstellungen",
  "figuren",
  "aufnahmen",
  "geraete",
  "unbekannte",
  "protokoll",
  "abend",
  "abendangebot",
];

const BEDARF: Record<string, readonly Teil[]> = {
  uebersicht: UEBERSICHT,
  spiele: ["uebersicht"],
  figuren: ["figuren", "unbekannte", "aufnahmen", "symbole", "einstellungen"],
  aufnahmen: ["aufnahmen", "figuren", "einstellungen"],
  tagebuch: ["tagebuch", "protokoll"],
  einstellungen: ["uebersicht", "einstellungen", "aufnahmen", "symbole", "geraete"],
};

const LADER: { [T in Teil]: (signal?: AbortSignal) => Promise<Daten[T]> } = {
  uebersicht: (signal) => ladeUebersicht(signal),
  einstellungen: (signal) => ladeEinstellungen(signal),
  figuren: (signal) => ladeFiguren(signal),
  symbole: (signal) => ladeSymbole(signal),
  unbekannte: (signal) => ladeUnbekannte(signal),
  aufnahmen: (signal) => ladeAufnahmen(signal),
  geraete: (signal) => ladeGeraete(signal),
  protokoll: (signal) => ladeProtokoll(signal),
  tagebuch: (signal) => ladeTagebuch(signal),
  abend: (signal) => ladeAbend(signal),
  abendangebot: (signal) => ladeAbendangebot(signal),
};

async function ladeTeile(teile: readonly Teil[], signal?: AbortSignal) {
  const werte = await Promise.all(teile.map((teil) => LADER[teil](signal)));
  return Object.fromEntries(teile.map((teil, i) => [teil, werte[i]])) as Partial<Daten>;
}

/** Die Wörter stehen ein zweites Mal im Register - die Fläche braucht ihren
 *  Titel schon, solange sie lädt. */
const TITEL: Record<string, string> = {
  uebersicht: "Heute",
  spiele: "Spiele",
  figuren: "Figuren",
  aufnahmen: "Klänge",
  tagebuch: "Tagebuch",
  einstellungen: "Einstellungen",
};

/** Alte Adressen: Plättchen stehen bei den Figuren, Geräte in den Einstellungen. */
const UMZUG: Record<string, string> = {
  symbole: "figuren",
  geraete: "einstellungen",
};

/**
 * Die Redaktion für das Spielgerät im Kinderzimmer.
 *
 * Das Gerät spielt allein; hier wird gepflegt, was es beim nächsten
 * Abgleich holt, und gelesen, was es gemeldet hat.
 *
 * Jeder Bereich holt, was er zeigt (BEDARF), und holt es bei jedem Wechsel
 * frisch - eine Aufnahme, die hier entsteht, steht beim nächsten Blick auf
 * die Figuren zur Wahl. Was schon einmal da war, bleibt bis dahin stehen:
 * ein Wechsel zeigt Bekanntes sofort statt eines Skeletts. Bis hierher
 * holte jeder Bereich alle elf Abrufe, und das Tagebuch wartete auf die
 * Figuren.
 */
export function KinderzimmerSeite({ unterseite: adresse = "uebersicht" }: ModulProps) {
  const unterseite = UMZUG[adresse] ?? adresse;
  const { darf } = useAnmeldung();
  const [vorrat, setVorrat] = useState<Partial<Daten>>({});
  const [ladefehler, setLadefehler] = useState("");
  // Getrennt vom Ladezustand: ein Fehler bei einer Aktion darf die Liste
  // nicht gegen eine Fehlerseite austauschen.
  const [aktionsfehler, setAktionsfehler] = useState("");

  const [figurFormular, setFigurFormular] = useState<FigurEingabe | null>(null);
  const [figurBearbeitet, setFigurBearbeitet] = useState<Figur | null>(null);
  const [symbolFormular, setSymbolFormular] = useState<SymbolEingabe | null>(null);
  const [symbolBearbeitet, setSymbolBearbeitet] = useState<Symbol | null>(null);
  const [aufnahmeOffen, setAufnahmeOffen] = useState(false);
  const [geraetOffen, setGeraetOffen] = useState(false);
  const [neuesToken, setNeuesToken] = useState<GeraetMitToken | null>(null);
  const [notizOffen, setNotizOffen] = useState(false);
  // Der Entwurf der Einstellungen liegt hier und nicht in der Fläche: Die
  // wird bei jedem Bereichswechsel abgehängt, und mit ihr waren drei Regler,
  // acht Schalter und vier Farben still verloren. Siehe EinstellungenTafel.
  const [einstellungsentwurf, setEinstellungsentwurf] = useState<Einstellungen | null>(
    null,
  );

  const bedarf = BEDARF[unterseite] ?? UEBERSICHT;

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const neu = await ladeTeile(bedarf, signal);
        setVorrat((alt) => ({ ...alt, ...neu }));
        setLadefehler("");
      } catch (fehler) {
        if (signal?.aborted) return;
        setLadefehler(meldung(fehler));
      }
    },
    [bedarf],
  );

  useEffect(() => {
    if (unterseite === "geschichten") return;
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden, unterseite]);

  // Ein Bereichswechsel schließt offene Formulare und die alte Meldung -
  // aber NICHT den Entwurf der Einstellungen. Der ist der Grund, warum er
  // hier oben liegt.
  useEffect(() => {
    setAktionsfehler("");
    setFigurFormular(null);
    setSymbolFormular(null);
    setAufnahmeOffen(false);
    setGeraetOffen(false);
    setNotizOffen(false);
  }, [unterseite]);

  /** true, wenn es geklappt hat - der Aufrufer entscheidet damit, ob er
   *  sein Formular schließen darf. */
  async function aktion(was: () => Promise<unknown>): Promise<boolean> {
    setAktionsfehler("");
    try {
      await was();
      await laden();
      return true;
    } catch (fehler) {
      setAktionsfehler(meldung(fehler));
      return false;
    }
  }

  const titel = TITEL[unterseite] ?? "Kinderzimmer";
  const darfAendern = darf("kinderzimmer", "nutzer");
  const darfVerwalten = darf("kinderzimmer", "verwalter");

  // Vor dem Ladezustand: Die Geschichten laden für sich und brauchen von den
  // übrigen Bereichen nichts.
  if (unterseite === "geschichten") return <GeschichtenSeite darfAendern={darfAendern} />;

  const vollstaendig = bedarf.every((teil) => teil in vorrat);

  if (!vollstaendig && ladefehler) {
    return (
      <Tafel titel={titel}>
        <Hinweis ton="fehler" dringend>
          {ladefehler}
        </Hinweis>
      </Tafel>
    );
  }

  if (!vollstaendig) {
    return (
      <Tafel titel={titel}>
        <div className={stil.laden} role="status" aria-label="Kinderzimmer wird geladen">
          <Platzhalter breite="100%" hoehe="3rem" />
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Tafel>
    );
  }

  // Vollständig für diesen Bereich: Er greift nur auf die Teile aus BEDARF
  // zu, und die sind da.
  const daten = vorrat as Daten;
  const fehlerband = (aktionsfehler || ladefehler) && (
    <Hinweis ton="fehler" dringend>
      {aktionsfehler || ladefehler}
    </Hinweis>
  );

  if (unterseite === "figuren") {
    return (
      <Tafel
        titel={titel}
        beiwort={`${daten.figuren.length} angelegt`}
        aktionen={
          darfAendern &&
          figurFormular === null && (
            <Knopf
              auspraegung="primaer"
              onClick={() => {
                setFigurBearbeitet(null);
                setFigurFormular(LEERE_FIGUR);
              }}
            >
              Figur anlegen
            </Knopf>
          )
        }
      >
        {fehlerband}
        <FigurenTafel
          figuren={daten.figuren}
          unbekannte={daten.unbekannte}
          aufnahmen={daten.aufnahmen}
          darfAendern={darfAendern}
          formular={figurFormular}
          bearbeitet={figurBearbeitet}
          onFormular={(werte, figur = null) => {
            setAktionsfehler("");
            setFigurBearbeitet(figur);
            setFigurFormular(werte);
          }}
          onSpeichern={async (werte, id) => {
            const geklappt = await aktion(() =>
              id === null ? legeFigurAn(werte) : aendereFigur(id, werte),
            );
            if (geklappt) setFigurFormular(null);
            return geklappt;
          }}
          onEntfernen={(figur) => void aktion(() => entferneFigur(figur.id))}
        />
        {/* Dieselbe Frage wie bei den Figuren - welches Bild macht welches
            Geräusch? -, nur für die Knöpfe statt für den Leser. */}
        <Abschnitt
          id="kz-plaettchen"
          titel="Plättchen für die Knöpfe"
          beiwort={`${daten.symbole.length} angelegt`}
          regel
        >
          <div className={stil.formular}>
            {darfAendern && symbolFormular === null && (
              <Knopf
                groesse="sm"
                className={stil.vorn}
                onClick={() => {
                  setSymbolBearbeitet(null);
                  setSymbolFormular(LEERES_SYMBOL);
                }}
              >
                Plättchen anlegen
              </Knopf>
            )}
            <SymboleTafel
              symbole={daten.symbole}
              aufnahmen={daten.aufnahmen}
              knoepfe={daten.einstellungen.knoepfe}
              darfAendern={darfAendern}
              formular={symbolFormular}
              bearbeitet={symbolBearbeitet}
              onFormular={(werte, symbol = null) => {
                setAktionsfehler("");
                setSymbolBearbeitet(symbol);
                setSymbolFormular(werte);
              }}
              onSpeichern={async (werte, id) => {
                const geklappt = await aktion(() =>
                  id === null ? legeSymbolAn(werte) : aendereSymbol(id, werte),
                );
                if (geklappt) setSymbolFormular(null);
                return geklappt;
              }}
              onEntfernen={(symbol) => void aktion(() => entferneSymbol(symbol.id))}
            />
          </div>
        </Abschnitt>
      </Tafel>
    );
  }

  if (unterseite === "aufnahmen") {
    return (
      <Tafel
        titel={titel}
        beiwort={`${daten.aufnahmen.length} gespeichert`}
        aktionen={
          darfAendern &&
          !aufnahmeOffen && (
            <Knopf auspraegung="primaer" onClick={() => setAufnahmeOffen(true)}>
              Neue Aufnahme
            </Knopf>
          )
        }
      >
        {fehlerband}
        <AufnahmenTafel
          aufnahmen={daten.aufnahmen}
          figuren={daten.figuren}
          knoepfe={daten.einstellungen.knoepfe}
          darfAendern={darfAendern}
          formularOffen={aufnahmeOffen}
          onFormular={setAufnahmeOffen}
          onHochladen={(titelText, art, wav) =>
            aktion(() => ladeAufnahmeHoch(titelText, art, wav))
          }
          onAendern={(id, titelText, art) =>
            aktion(() => aendereAufnahme(id, { titel: titelText, art }))
          }
          onEntfernen={(aufnahme) => void aktion(() => entferneAufnahme(aufnahme.id))}
        />
      </Tafel>
    );
  }

  if (unterseite === "einstellungen") {
    return (
      <Tafel titel={titel} beiwort={`Stand ${daten.uebersicht.stand}`}>
        {fehlerband}
        <EinstellungenTafel
          gespeichert={daten.einstellungen}
          werte={einstellungsentwurf ?? daten.einstellungen}
          spiele={daten.uebersicht.spiele}
          aufnahmen={daten.aufnahmen}
          symbole={daten.symbole}
          darfAendern={darfAendern}
          beiAenderung={setEinstellungsentwurf}
          beiVerwerfen={() => setEinstellungsentwurf(null)}
          onSpeichern={async (werte) => {
            const geklappt = await aktion(() => speichereEinstellungen(werte));
            // Erst wenn es beim Gerät angekommen ist, ist der Entwurf keiner
            // mehr - sonst stünde der Riegel weiter da.
            if (geklappt) setEinstellungsentwurf(null);
            return geklappt;
          }}
          onMischen={() => aktion(() => mischeKnoepfe())}
        />
        <Abschnitt
          id="kz-geraete"
          titel="Geräte"
          beiwort={anzahl(daten.geraete.length, "Gerät", "Geräte")}
          regel
        >
          <div className={stil.formular}>
            {darfVerwalten && !geraetOffen && (
              <Knopf
                groesse="sm"
                className={stil.vorn}
                onClick={() => setGeraetOffen(true)}
              >
                Gerät anlegen
              </Knopf>
            )}
            <GeraeteTafel
              geraete={daten.geraete}
              darfVerwalten={darfVerwalten}
              formularOffen={geraetOffen}
              neuesToken={neuesToken}
              onFormular={setGeraetOffen}
              onAnlegen={async (name) => {
                const geklappt = await aktion(async () =>
                  setNeuesToken(await legeGeraetAn(name)),
                );
                if (geklappt) setGeraetOffen(false);
                return geklappt;
              }}
              onNeuesToken={(geraet) =>
                void aktion(async () => setNeuesToken(await stelleTokenAus(geraet.id)))
              }
              onEntfernen={(geraet) => void aktion(() => entferneGeraet(geraet.id))}
              onTokenGelesen={() => setNeuesToken(null)}
            />
          </div>
        </Abschnitt>
      </Tafel>
    );
  }

  if (unterseite === "tagebuch") {
    return (
      <Tafel
        titel={titel}
        aktionen={
          darfAendern &&
          !notizOffen && (
            <Knopf auspraegung="primaer" onClick={() => setNotizOffen(true)}>
              Notiz schreiben
            </Knopf>
          )
        }
      >
        {fehlerband}
        <TagebuchTafel
          eintraege={daten.tagebuch}
          protokoll={daten.protokoll}
          darfAendern={darfAendern}
          formularOffen={notizOffen}
          onFormular={setNotizOffen}
          onSchreiben={(werte) => aktion(() => schreibeTagebuch(werte))}
          onEntfernen={(eintrag) => void aktion(() => entferneTagebuch(eintrag.id))}
        />
      </Tafel>
    );
  }

  if (unterseite === "spiele") {
    const { spiele, phasen } = daten.uebersicht;
    const bereit = spiele.filter((s) => s.bereit).length;
    return (
      <Tafel
        titel={TITEL.spiele ?? "Spiele"}
        beiwort={
          <>
            {bereit} von {spiele.length} am Gerät
            <span className={stil.beiwortTrenner} aria-hidden="true">
              ·
            </span>
            die übrigen sind geplant
          </>
        }
      >
        {fehlerband}
        <SpieleTafel phasen={phasen} spiele={spiele} />
      </Tafel>
    );
  }

  return (
    <Tafel
      titel={TITEL.uebersicht ?? "Heute"}
      beiwort={
        istEingerichtet(daten)
          ? `${anzahl(daten.geraete.length, "Gerät", "Geräte")} angemeldet`
          : "noch nicht eingerichtet"
      }
    >
      {fehlerband}
      <HeuteTafel
        // Nach dem Speichern steht eine neue Wahl fest; die Auswahlliste
        // fängt dann bei ihr an statt bei der alten.
        key={daten.abend ? `${daten.abend.geschichte}|${daten.abend.lesung ?? ""}` : "-"}
        einstellungen={daten.einstellungen}
        figuren={daten.figuren}
        aufnahmen={daten.aufnahmen}
        geraete={daten.geraete}
        unbekannte={daten.unbekannte}
        protokoll={daten.protokoll}
        abend={daten.abend}
        angebot={daten.abendangebot}
        darfAendern={darfAendern}
        onWaehlen={(wahl) => aktion(() => waehleAbend(wahl))}
        onVergessen={() => aktion(() => vergissAbend())}
        onRitualeEin={() =>
          aktion(() =>
            speichereEinstellungen({
              ...daten.einstellungen,
              spiele_aktiv: [...daten.einstellungen.spiele_aktiv, "rituale"],
            }),
          )
        }
        onFigurAnlegen={(werte) => aktion(() => legeFigurAn(werte))}
      />
    </Tafel>
  );
}
