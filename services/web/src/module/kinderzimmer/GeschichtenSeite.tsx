import { useCallback, useEffect, useState } from "react";

import { Link } from "react-router-dom";

import { useDarf } from "../../anmeldung/kontext";
import { meldung } from "../../api/client";
import {
  Etikett,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Reihe,
  Tabelle,
  Tafel,
  Zelle,
} from "../../ui";
import { GeschichteAnsicht } from "./GeschichteAnsicht";
import {
  bestelleGeschichte,
  inArbeit,
  ladeGeschichten,
  speichereGeschichteneinstellungen,
  type GeschichteKurz,
  type Geschichtenuebersicht,
  type Geschichtenzustand,
} from "./geschichtenApi";
import { AlterUndStimmen, NeueGeschichte } from "./GeschichtenFormulare";
import stil from "./KinderzimmerSeite.module.css";
import { NACHFRAGE_MS, spieldauer } from "./texte";

const STAND: Record<Geschichtenzustand, string> = {
  wartet: "in der Warteschlange",
  schreiben: "wird geschrieben",
  pruefen: "wird gegengelesen",
  ueberarbeiten: "wird überarbeitet",
  vertonen: "wird vertont",
  entwurf: "wartet auf eure Freigabe",
  fertig: "zum Anhören bereit",
  gescheitert: "nicht geklappt",
};

const TON: Partial<Record<Geschichtenzustand, "gut" | "fehler" | "warnung">> = {
  fertig: "gut",
  gescheitert: "fehler",
  entwurf: "warnung",
};

function Standetikett({ geschichte }: { geschichte: GeschichteKurz }) {
  const { zustand, platz, vorleser } = geschichte;
  // Hat jemand sie vorgelesen, braucht es Googles Stimme nicht mehr.
  if (zustand === "entwurf" && vorleser.length > 0)
    return <Etikett ton="gut">{STAND.fertig}</Etikett>;
  return (
    <Etikett ton={TON[zustand] ?? "neutral"}>
      {platz === null
        ? STAND[zustand]
        : platz === 1
          ? "kommt als Nächste dran"
          : `Platz ${platz} in der Warteschlange`}
    </Etikett>
  );
}

type Formular = "keins" | "neu" | "einstellungen";

/**
 * Gute-Nacht-Geschichten: Stichwort hinein, Geschichte zum Lesen oder Hören
 * heraus. Mehrere auf einmal stellen sich an, der Server schreibt eine nach
 * der anderen.
 *
 * Lädt für sich und nicht mit den übrigen Bereichen: Solange eine Geschichte
 * entsteht, fragt diese Fläche alle paar Sekunden nach, und dafür sollen
 * nicht jedes Mal Figuren, Aufnahmen und Protokoll mitkommen.
 */
export function GeschichtenSeite({ darfAendern }: { darfAendern: boolean }) {
  const darfVerwalten = useDarf("verwaltung", "verwalter");
  const [daten, setDaten] = useState<Geschichtenuebersicht | null>(null);
  const [ladefehler, setLadefehler] = useState("");
  const [aktionsfehler, setAktionsfehler] = useState("");
  const [formular, setFormular] = useState<Formular>("keins");
  const [offen, setOffen] = useState<string | null>(null);

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setDaten(await ladeGeschichten(signal));
      setLadefehler("");
    } catch (fehler) {
      if (!signal?.aborted) setLadefehler(meldung(fehler));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  const arbeitet = daten?.geschichten.some(inArbeit) ?? false;
  useEffect(() => {
    if (!arbeitet) return;
    const takt = setInterval(() => void laden(), NACHFRAGE_MS);
    return () => clearInterval(takt);
  }, [arbeitet, laden]);

  /** true, wenn es geklappt hat - sonst bleibt das Formular mit Eingabe stehen. */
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

  if (daten === null) {
    return (
      <Tafel titel="Geschichten">
        {ladefehler ? (
          <Hinweis ton="fehler" dringend>
            {ladefehler}
          </Hinweis>
        ) : (
          <div
            className={stil.laden}
            role="status"
            aria-label="Geschichten werden geladen"
          >
            <Platzhalter breite="100%" hoehe="3rem" />
            <Platzhalter breite="100%" hoehe="12rem" />
          </div>
        )}
      </Tafel>
    );
  }

  const { stufe, geschichten, einstellungen, arten, eingerichtet } = daten;

  return (
    <Tafel
      titel="Geschichten"
      beiwort={stufe && `Alter: ${stufe.alter}`}
      aktionen={
        darfAendern &&
        stufe !== null &&
        formular === "keins" && (
          <>
            <Knopf auspraegung="leise" onClick={() => setFormular("einstellungen")}>
              Alter und Stimmen
            </Knopf>
            <Knopf auspraegung="primaer" onClick={() => setFormular("neu")}>
              Neue Geschichte
            </Knopf>
          </>
        )
      }
    >
      {ladefehler && (
        <Hinweis ton="warnung">
          Der Stand lässt sich gerade nicht abrufen: {ladefehler}
        </Hinweis>
      )}
      {aktionsfehler && (
        <Hinweis ton="fehler" dringend>
          {aktionsfehler}
        </Hinweis>
      )}
      {!eingerichtet && (
        <Hinweis ton="warnung">
          Noch kann keine Geschichte entstehen. Es fehlt der Schlüssel für Gemini.{" "}
          {darfVerwalten ? (
            <>
              Eintragen unter{" "}
              <Link to="/modul/verwaltung/dienste" className={stil.verweis}>
                Schlüssel &amp; Dienste
              </Link>
              .
            </>
          ) : (
            "Eintragen kann das, wer die Verwaltung bedient."
          )}
        </Hinweis>
      )}
      {eingerichtet && daten.hindernis && arbeitet && (
        <Hinweis ton="warnung">{daten.hindernis} Es geht von selbst weiter.</Hinweis>
      )}

      {darfAendern && stufe === null && (
        <p className={stil.nebensache}>
          Tragt zuerst das Geburtsdatum ein. Daraus ergibt sich, wie lang und wie einfach
          eine Geschichte wird, und sie wächst mit. Das Datum bleibt auf dem Pi. An Gemini
          geht nur das Alter.
        </p>
      )}
      {darfAendern && (formular === "einstellungen" || stufe === null) && (
        <AlterUndStimmen
          werte={einstellungen}
          angebot={daten.stimmenangebot}
          stimmeFehlt={!eingerichtet}
          onAbbrechen={stufe === null ? undefined : () => setFormular("keins")}
          onSpeichern={async (werte) => {
            if (await aktion(() => speichereGeschichteneinstellungen(werte)))
              setFormular("keins");
          }}
        />
      )}
      {formular === "neu" && stufe !== null && (
        <NeueGeschichte
          stufe={stufe}
          arten={arten}
          einstellungen={einstellungen}
          gesperrt={!eingerichtet}
          onSchliessen={() => setFormular("keins")}
          onEinreihen={(werte) => aktion(() => bestelleGeschichte(werte))}
        />
      )}

      {geschichten.length === 0 && stufe !== null && formular !== "neu" && (
        <Leerzustand titel="Noch keine Geschichte">
          Gebt ein Thema vor, etwa „Delfine“ oder „Prinzessin“. Gemini schreibt, ein
          zweites Gemini-Modell liest gegen, und ihr gebt frei. Erst danach wird vertont.
        </Leerzustand>
      )}

      {geschichten.length > 0 && (
        <Tabelle
          beschriftung="Geschichten"
          raster="1.8fr .8fr .8fr 1.4fr"
          spalten={["Geschichte", "Art", "Länge", "Stand"]}
        >
          {geschichten.map((g) => (
            <Reihe
              key={g.id}
              onKlick={() => setOffen(offen === g.id ? null : g.id)}
              offen={offen === g.id}
              betont={g.zustand === "entwurf" && g.vorleser.length === 0}
              ausklappung={
                offen === g.id && (
                  <GeschichteAnsicht
                    id={g.id}
                    stand={g.zustand}
                    einstellungen={einstellungen}
                    darfAendern={darfAendern}
                    onGeaendert={() => void laden()}
                  />
                )
              }
            >
              <Zelle>
                {g.titel ?? g.thema}
                {g.vorleser.length > 0 && (
                  <span className={stil.vorleser}>
                    vorgelesen von {g.vorleser.join(", ")}
                  </span>
                )}
              </Zelle>
              <Zelle leise>{arten.find((a) => a.id === g.art)?.titel ?? g.art}</Zelle>
              <Zelle leise>
                {g.dauer_ms === null
                  ? `etwa ${g.laenge_min} min`
                  : spieldauer(g.dauer_ms)}
              </Zelle>
              <Zelle>
                <Standetikett geschichte={g} />
              </Zelle>
            </Reihe>
          ))}
        </Tabelle>
      )}
    </Tafel>
  );
}
