import { useCallback, useEffect, useState } from "react";

import {
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  KnopfVerweis,
  Leerzustand,
  Mehrzeiler,
  Platzhalter,
  Reihe,
  Segmentwahl,
  Tabelle,
  Tafel,
  Zelle,
} from "../../ui";
import {
  type Mailentwurf,
  type Vorgang,
  type VorgangZeile,
  type VorgangZustand,
  aendereVorgang,
  ladeMailentwurf,
  ladeVorgaenge,
  ladeVorgang,
  mahnungAdresse,
  merkeFallAn,
  probeFallanlage,
  setzeVorgangZustand,
  verwerfeVorgang,
} from "./api";
import stil from "./StaffelpilotSeite.module.css";
import { meldung } from "../../api/client";

const ZUSTAND_WORT: Record<VorgangZustand, string> = {
  entwurf: "Entwurf",
  versandt: "Versandt",
  erledigt: "Erledigt",
};

const ZUSTAND_TON: Record<VorgangZustand, "warnung" | "neutral" | "gut"> = {
  entwurf: "warnung",
  versandt: "neutral",
  erledigt: "gut",
};

const ART_WORT = { mahnung: "Mahnung", sportgericht: "Sportgericht" } as const;

/** Was von hier aus möglich ist. Dieselbe Tabelle wie im Backend — dort wird
 *  geprüft, hier wird nur nichts angeboten, was ohnehin abgelehnt würde. */
const NAECHSTE: Record<VorgangZustand, VorgangZustand[]> = {
  entwurf: ["versandt"],
  versandt: ["erledigt", "entwurf"],
  erledigt: ["versandt"],
};

/**
 * Mahnungen und Anträge ans Sportgericht.
 *
 * **Hier geht nichts hinaus.** Der Text steht zum Kopieren da; abgeschickt
 * wird er im Mailprogramm, von einem Menschen. „Versandt“ hält fest, was
 * draußen passiert ist — es löst nichts aus.
 */
/** "Alle" plus die drei Zustaende - dieselbe Reihenfolge wie im Backend. */
const ZUSTAENDE = [
  { wert: "alle", wort: "Alle" },
  { wert: "entwurf", wort: "Entwurf" },
  { wert: "versandt", wort: "Versandt" },
  { wert: "erledigt", wort: "Erledigt" },
] as const;

export function VorgaengeTafel() {
  const [zeilen, setZeilen] = useState<VorgangZeile[] | null>(null);
  const [filter, setFilter] = useState<VorgangZustand | "">("");
  const [offen, setOffen] = useState<Vorgang | null>(null);
  const [fehler, setFehler] = useState("");
  const [ladefehler, setLadefehler] = useState("");

  const laden = useCallback(
    async (zustand: VorgangZustand | "", signal?: AbortSignal) => {
      try {
        setZeilen(await ladeVorgaenge(zustand || undefined, signal));
      } catch (f) {
        if (signal?.aborted) return;
        setLadefehler(meldung(f));
      }
    },
    [],
  );

  useEffect(() => {
    const controller = new AbortController();
    void laden(filter, controller.signal);
    return () => controller.abort();
  }, [laden, filter]);

  async function oeffnen(zeile: VorgangZeile) {
    if (offen?.id === zeile.id) {
      setOffen(null);
      return;
    }
    setFehler("");
    try {
      setOffen(await ladeVorgang(zeile.id));
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  async function handeln(aktion: () => Promise<Vorgang | void>) {
    setFehler("");
    try {
      const danach = await aktion();
      setOffen(danach ?? null);
      await laden(filter);
      return true;
    } catch (f) {
      setFehler(meldung(f));
      return false;
    }
  }

  if (ladefehler && zeilen === null) {
    return (
      <Tafel titel="Vorgänge">
        <Hinweis ton="fehler" dringend>
          {ladefehler}
        </Hinweis>
      </Tafel>
    );
  }

  if (zeilen === null) {
    return (
      <Tafel titel="Vorgänge">
        <div role="status" aria-label="Vorgänge werden geladen">
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Tafel>
    );
  }

  return (
    <Tafel
      titel="Vorgänge"
      beiwort={
        zeilen.length === 0
          ? undefined
          : `${zeilen.length} ${zeilen.length === 1 ? "Vorgang" : "Vorgänge"}`
      }
      aktionen={
        <Segmentwahl
          beschriftung="Nach Zustand filtern"
          optionen={ZUSTAENDE}
          wert={filter === "" ? "alle" : filter}
          beiWahl={(wahl) => {
            setOffen(null);
            setFilter(wahl === "alle" ? "" : wahl);
          }}
        />
      }
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {zeilen.length === 0 ? (
        <Leerzustand titel="Keine Vorgänge">
          Ein Vorgang entsteht aus einem Befund: bei den Spielberichten auf „Mahnung
          entwerfen" oder „Antrag entwerfen“. Nur Befunde, für die der Prüflauf einen Weg
          gemeldet hat, bekommen einen.
        </Leerzustand>
      ) : (
        <Tabelle
          beschriftung="Vorgänge"
          raster="2fr 0.8fr 0.9fr 0.8fr"
          spalten={["Betreff", "Weg", "Aktenzeichen", "Zustand"]}
          rechtsBuendig
        >
          {zeilen.map((zeile) => (
            <VorgangReihe
              key={zeile.id}
              zeile={zeile}
              offen={offen?.id === zeile.id ? offen : null}
              onOeffnen={() => void oeffnen(zeile)}
              onSpeichern={(daten) => handeln(() => aendereVorgang(zeile.id, daten))}
              onZustand={(z) => handeln(() => setzeVorgangZustand(zeile.id, z))}
              onVerwerfen={() => handeln(() => verwerfeVorgang(zeile.id))}
            />
          ))}
        </Tabelle>
      )}
    </Tafel>
  );
}

function VorgangReihe({
  zeile,
  offen,
  onOeffnen,
  onSpeichern,
  onZustand,
  onVerwerfen,
}: {
  zeile: VorgangZeile;
  offen: Vorgang | null;
  onOeffnen: () => void;
  onSpeichern: (daten: {
    empfaenger: string;
    text: string;
    dfbnet_aktenzeichen?: string;
    anlagen?: string;
    hinweis?: string;
  }) => Promise<boolean>;
  onZustand: (zustand: VorgangZustand) => Promise<boolean>;
  onVerwerfen: () => Promise<boolean>;
}) {
  return (
    <Reihe
      betont={zeile.zustand === "entwurf"}
      leise={zeile.zustand === "erledigt"}
      onKlick={onOeffnen}
      offen={offen !== null}
      ausklappung={
        offen !== null ? (
          <div className={stil.detail}>
            <VorgangInhalt {...{ offen, onSpeichern, onZustand, onVerwerfen }} />
          </div>
        ) : null
      }
    >
      <Zelle>{zeile.betreff}</Zelle>
      <Zelle leise>{ART_WORT[zeile.art]}</Zelle>
      {/* Nur das des Sportgerichts. Eine Mahnung hat keines, und eine selbst
          gezählte Nummer hielte jeder für die echte. */}
      <Zelle leise>
        {zeile.dfbnet_aktenzeichen || (zeile.art === "sportgericht" ? "noch keines" : "")}
      </Zelle>
      <Zelle rechts>
        <Etikett ton={ZUSTAND_TON[zeile.zustand]}>{ZUSTAND_WORT[zeile.zustand]}</Etikett>
      </Zelle>
    </Reihe>
  );
}

function VorgangInhalt({
  offen,
  onSpeichern,
  onZustand,
  onVerwerfen,
}: {
  offen: Vorgang;
  onSpeichern: (daten: { empfaenger: string; text: string }) => Promise<boolean>;
  onZustand: (zustand: VorgangZustand) => Promise<boolean>;
  onVerwerfen: () => Promise<boolean>;
}) {
  // Eigener Zustand, aus dem geladenen Vorgang vorbelegt. Beim Zuklappen
  // verschwindet die Komponente, und damit auch ein halb getippter Text -
  // das ist gewollt: gespeichert wird über den Knopf, nicht nebenbei.
  const [empfaenger, setEmpfaenger] = useState(offen.empfaenger);
  const [text, setText] = useState(offen.text);
  const [kopiert, setKopiert] = useState(false);
  const [entwurf, setEntwurf] = useState<Mailentwurf | null>(null);
  const [fallLaeuft, setFallLaeuft] = useState(false);
  const [fallVorgemerkt, setFallVorgemerkt] = useState(false);
  const [fallFehler, setFallFehler] = useState("");
  const [probeLaeuft, setProbeLaeuft] = useState(false);
  const [probeAngefordert, setProbeAngefordert] = useState(false);
  // Die Angaben, aus denen die Mail an den Sportrichter entsteht. Eigener
  // Zustand wie Empfänger und Text: gespeichert wird über den Knopf.
  const [aktenzeichen, setAktenzeichen] = useState(offen.dfbnet_aktenzeichen);
  const [anlagen, setAnlagen] = useState(offen.anlagen);
  const [hinweis, setHinweis] = useState(offen.hinweis);

  useEffect(() => {
    const controller = new AbortController();
    ladeMailentwurf(offen.id, controller.signal)
      .then(setEntwurf)
      .catch(() => {
        // Der Entwurf ist eine Zugabe: Betreff und Lücken des Formulars. Ohne
        // ihn bleiben Text und Empfänger, und die sind die Hauptsache.
      });
    return () => controller.abort();
  }, [offen.id]);

  async function kopieren() {
    try {
      await navigator.clipboard.writeText(text);
      setKopiert(true);
    } catch {
      /* Ohne Zwischenablage bleibt der Text markierbar - mehr geht nicht. */
    }
  }

  /**
   * Das Mailprogramm mit Betreff und Text öffnen.
   *
   * `mailto:` und kein eigener Versand: dieses Programm verschickt nichts,
   * und es hat auch keinen Weg dorthin. Der Empfänger steht drin, wenn einer
   * eingetragen ist — sonst wählt ihn der Staffelleiter im Mailfenster.
   *
   * Lange Texte kürzt mancher Mailclient. Deshalb steht „Text kopieren“
   * daneben und nicht darunter.
   */
  function mailOeffnen() {
    const betreff = entwurf?.betreff ?? offen.betreff;
    const ziel =
      `mailto:${encodeURIComponent(empfaenger)}` +
      `?subject=${encodeURIComponent(betreff)}` +
      `&body=${encodeURIComponent(text)}`;
    window.location.href = ziel;
  }

  /**
   * Einen Sportgerichtsfall in DFBnet vormerken.
   *
   * **Das eröffnet ein Verfahren gegen eine benannte Person.** Deshalb ein
   * eigener Knopf und nicht beim Abhaken nebenbei, anders als die
   * Prüferfreigabe.
   *
   * Vorgemerkt, nicht getan: angelegt wird es vom Prüfdienst, und der arbeitet
   * nur, wenn die Übertragung nicht pausiert ist. Fehlt dem Fall eine
   * Pflichtangabe, sagt die Antwort welche — meist das Sportgericht, das an
   * der Staffel steht.
   */
  async function fallVormerken() {
    setFallLaeuft(true);
    setFallFehler("");
    try {
      await merkeFallAn(offen.id);
      setFallVorgemerkt(true);
    } catch (f) {
      setFallFehler(f instanceof Error ? f.message : "Unbekannter Fehler");
    } finally {
      setFallLaeuft(false);
    }
  }

  /**
   * Die Anlage proben, ohne etwas anzulegen.
   *
   * **Ein Aktenzeichen ist dauerhaft.** Wer wissen will, ob die Anlage
   * durchläuft, legt sonst ein Verfahren gegen eine benannte Person an — und
   * löscht es nicht wieder. Die Probe geht denselben Weg bis vor das
   * Speichern und sagt, ob alles gepasst hat.
   */
  async function fallProben() {
    setProbeLaeuft(true);
    setFallFehler("");
    try {
      await probeFallanlage(offen.id);
      setProbeAngefordert(true);
    } catch (f) {
      setFallFehler(f instanceof Error ? f.message : "Unbekannter Fehler");
    } finally {
      setProbeLaeuft(false);
    }
  }

  async function mailKopieren(was: string) {
    try {
      await navigator.clipboard.writeText(was);
      setKopiert(true);
    } catch {
      /* Ohne Zwischenablage bleibt der Text markierbar - mehr geht nicht. */
    }
  }

  return (
    <div className={stil.befunde}>
      <p className={stil.vorgangHinweis}>
        Dieses Programm verschickt nichts. Formular herunterladen, E-Mail öffnen,
        Empfänger wählen, anhängen, senden — und danach hier auf „Versandt“ stellen.
      </p>

      <Feld
        beschriftung="Empfänger"
        value={empfaenger}
        onChange={(e) => {
          setEmpfaenger(e.target.value);
          setKopiert(false);
        }}
      />

      <label className={stil.textfeldEtikett}>
        <span>Text</span>
        <Mehrzeiler
          className={stil.textfeld}
          rows={16}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setKopiert(false);
          }}
        />
      </label>

      {offen.art === "sportgericht" && (
        <>
          <Feld
            beschriftung="Aktenzeichen aus DFBnet"
            value={aktenzeichen}
            placeholder="00042-26/27-SPG_DD"
            hinweis={
              aktenzeichen
                ? "Aus ihm entsteht die Mail an den Sportrichter."
                : "Trägt der Prüfdienst nach dem Anlegen ein. Stand es nicht auf der Seite: in DFBnet nachsehen und hier eintragen."
            }
            onChange={(e) => setAktenzeichen(e.target.value)}
          />
          <Feld
            beschriftung="Anlagen"
            value={anlagen}
            placeholder="Sonderbericht des Schiedsrichters"
            hinweis="Steht als eigene Zeile in der Mail. Leer lässt sie weg."
            onChange={(e) => setAnlagen(e.target.value)}
          />
          <Feld
            beschriftung="Hinweis"
            value={hinweis}
            placeholder="Ich habe bisher keine Stellungnahmen angefordert."
            hinweis="Der Satz am Ende der Mail. Leer erlaubt."
            onChange={(e) => setHinweis(e.target.value)}
          />
        </>
      )}

      {/* Zwei Schreiben, zwei Kästen. Oben steht der Antrag an das
          Sportgericht -- der ist längst hinaus. Hier steht die Mail an den
          Sportrichter, die sich auf das Aktenzeichen beruft. Eines das andere
          überschreiben zu lassen, hieße eines davon zu verlieren. */}
      {offen.art === "sportgericht" && offen.dfbnet_aktenzeichen && entwurf !== null && (
        <div className={stil.mailkasten}>
          <span className={stil.textfeldEtikett}>Mail an den Sportrichter</span>
          <p className={stil.vorgangHinweis}>{entwurf.betreff}</p>
          <pre className={stil.mailtext}>{entwurf.text}</pre>
          <div className={stil.knoepfe}>
            <Knopf
              groesse="sm"
              auspraegung="sekundaer"
              onClick={() => void mailKopieren(entwurf.text)}
            >
              {kopiert ? "Kopiert" : "Mailtext kopieren"}
            </Knopf>
          </div>
        </div>
      )}

      {probeAngefordert && (
        <Hinweis ton="neutral">
          Die Probe ist angefordert. Der Prüfdienst geht denselben Weg bis vor das
          Speichern — angelegt wird nichts. Was dabei herauskam, steht unter „Prüflauf“.
        </Hinweis>
      )}

      {entwurf !== null && entwurf.fehlende_felder.length > 0 && (
        <Hinweis ton="warnung">
          Im Formular fehlen: {entwurf.fehlende_felder.join(", ")}. Bitte vor dem Absenden
          von Hand eintragen — erfunden wird hier nichts.
        </Hinweis>
      )}

      {fallFehler && (
        <Hinweis ton="fehler" dringend>
          {fallFehler}
        </Hinweis>
      )}

      {fallVorgemerkt && (
        <Hinweis ton="neutral">
          Der Fall ist vorgemerkt. Angelegt wird er vom Prüfdienst — solange die
          Übertragung pausiert, passiert nichts.
        </Hinweis>
      )}

      <div className={stil.knoepfe}>
        <Knopf
          groesse="sm"
          onClick={() =>
            void onSpeichern({
              empfaenger,
              text,
              ...(offen.art === "sportgericht"
                ? { dfbnet_aktenzeichen: aktenzeichen, anlagen, hinweis }
                : {}),
            })
          }
        >
          Speichern
        </Knopf>
        <Knopf groesse="sm" auspraegung="sekundaer" onClick={() => void kopieren()}>
          {kopiert ? "Kopiert" : "Text kopieren"}
        </Knopf>
        <Knopf groesse="sm" auspraegung="sekundaer" onClick={mailOeffnen}>
          E-Mail öffnen
        </Knopf>
        {offen.art === "mahnung" && (
          <KnopfVerweis
            groesse="sm"
            href={mahnungAdresse(offen.id)}
            target="_blank"
            rel="noreferrer"
          >
            Mahnung (PDF)
          </KnopfVerweis>
        )}
        {offen.art === "sportgericht" && (
          <>
            {/* Zuerst proben, dann anlegen: die Probe kostet nichts und
                beantwortet genau die Frage, die man vorher hat. */}
            <Knopf
              groesse="sm"
              auspraegung="sekundaer"
              onClick={() => void fallProben()}
              disabled={probeLaeuft}
            >
              {probeAngefordert ? "Probe läuft" : "Anlage proben"}
            </Knopf>
            <Knopf
              groesse="sm"
              auspraegung="sekundaer"
              onClick={() => void fallVormerken()}
              disabled={fallLaeuft}
            >
              {fallVorgemerkt ? "Vorgemerkt" : "Fall in DFBnet vormerken"}
            </Knopf>
          </>
        )}
        {NAECHSTE[offen.zustand].map((z) => (
          <Knopf
            key={z}
            groesse="sm"
            auspraegung="sekundaer"
            onClick={() => void onZustand(z)}
          >
            {z === "entwurf"
              ? "Zurück in den Entwurf"
              : `Auf „${ZUSTAND_WORT[z]}“ setzen`}
          </Knopf>
        ))}
        <Knopf groesse="sm" auspraegung="leise" onClick={() => void onVerwerfen()}>
          Verwerfen
        </Knopf>
      </div>

      {offen.versandt_am !== null && (
        <p className={stil.vorgangHinweis}>
          Versandt am {new Date(offen.versandt_am).toLocaleDateString("de-DE")}.
        </p>
      )}
    </div>
  );
}
