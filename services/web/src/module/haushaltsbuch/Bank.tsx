import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Dateiwahl,
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Platzhalter,
  useBestaetigung,
} from "../../ui";
import type { Ton } from "../../ui";
import {
  entferneBankApp,
  ladeBanken,
  ladeBankstand,
  loeseFreigabeEin,
  rufeBankenAb,
  setzeBankApp,
  trenneBank,
  verbindeBank,
  type Bank,
  type Bankstand,
  type Bankzugang,
  type Freigabe,
  type Kontoabruf,
} from "./api";
import stil from "./Buchungen.module.css";
import { Verwaltend } from "./nurLesen";
import { useNurLesen } from "./nurLesenKontext";
import { Auswahl } from "./PostenTafel";

type Tun = (was: () => Promise<unknown>) => Promise<boolean>;

/** Dorthin schickt die Bank zurück - so muss es in der Enable-Banking-App stehen. */
const RUECKKEHRPFAD = "/modul/haushaltsbuch/buchungen";

/**
 * Schon eingelöste Codes. Auf Modulebene statt im Zustand: Reacts StrictMode
 * hängt die Fläche in der Entwicklung zweimal ein, und ein Code darf trotzdem
 * nur einmal zur Bank - ein zweites Mal wäre er ohnehin verbraucht.
 */
const eingeloest = new Set<string>();

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; stand: Bankstand }
  | { phase: "fehler"; nachricht: string };

interface Props {
  tun: Tun;
  /** window.location.origin - als Prop, damit Tests eine feste Adresse haben. */
  herkunft?: string;
  /** Zur Bank. Im Browser ein Seitenwechsel, in Tests eine Attrappe. */
  weiterleiten?: (adresse: string) => void;
  /** Nach dem Einlösen einer Freigabe: Buchungen neu laden. */
  onGeaendert?: () => void;
}

/**
 * Die Bank direkt anbinden statt Auszüge hochzuladen.
 *
 * Gelesen wird über Enable Banking (PSD2, nur Kontoinformation). Jede Person
 * legt dort ihre eigene kostenlose App an und gibt ihre eigenen Konten frei;
 * die Bestätigung passiert ohnehin in ihrer Bank-App. Danach holt der Pi
 * jede Nacht, was neu ist.
 */
export function Bankverbindung({
  tun,
  herkunft = window.location.origin,
  weiterleiten = (adresse) => window.location.assign(adresse),
  onGeaendert,
}: Props) {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [rueckkehr, setRueckkehr] = useState<{
    ton: "gut" | "fehler";
    text: string;
  } | null>(null);
  const [parameter, setParameter] = useSearchParams();

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setZustand({ phase: "fertig", stand: await ladeBankstand(signal) });
    } catch (grund) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(grund) });
    }
  }, []);

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    return () => abbruch.abort();
  }, [laden]);

  // Zurück von der Bank: ?code=…&state=… oder ?error=…
  const code = parameter.get("code");
  const zustandswert = parameter.get("state");
  const bankfehler = parameter.get("error");
  const bankfehlerText = parameter.get("error_description");
  useEffect(() => {
    if (!code && !bankfehler) return;
    // Sofort aus der Adresse nehmen: Ein Neuladen soll nicht noch einmal einlösen.
    setParameter({}, { replace: true });
    if (bankfehler) {
      setRueckkehr({
        ton: "fehler",
        text: `Die Bank hat die Freigabe nicht erteilt: ${bankfehlerText || bankfehler}`,
      });
      return;
    }
    if (!code || !zustandswert || eingeloest.has(code)) return;
    eingeloest.add(code);
    void (async () => {
      try {
        const ergebnis = await loeseFreigabeEin({ code, zustand: zustandswert });
        const neu = ergebnis.abruf.reduce((summe, a) => summe + a.neu, 0);
        const fehler = ergebnis.abruf.find((a) => a.fehler)?.fehler;
        setRueckkehr({
          ton: fehler ? "fehler" : "gut",
          text:
            `${ergebnis.bank} ist verbunden: ${ergebnis.konten.join(", ") || "keine Konten"}. ` +
            `${neu} neue Buchungen.` +
            (fehler ? ` ${fehler}` : ""),
        });
        onGeaendert?.();
      } catch (grund) {
        setRueckkehr({ ton: "fehler", text: meldung(grund) });
      }
      await laden();
    })();
    // Nur einmal je Rückkehr - die Parameter sind danach leer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code, bankfehler]);

  const mitNeuLaden: Tun = useCallback(
    async (was) => {
      const geklappt = await tun(was);
      if (geklappt) await laden();
      return geklappt;
    },
    [tun, laden],
  );

  return (
    <Abschnitt titel="Bank" beiwort="direkt verbunden, nur lesend">
      {rueckkehr && (
        <Hinweis ton={rueckkehr.ton} dringend={rueckkehr.ton === "fehler"}>
          {rueckkehr.text}
        </Hinweis>
      )}
      {zustand.phase === "laedt" && (
        <div role="status" aria-label="Bankverbindungen werden geladen">
          <Platzhalter breite="100%" hoehe="6rem" />
        </div>
      )}
      {zustand.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      )}
      {zustand.phase === "fertig" && (
        <Inhalt
          stand={zustand.stand}
          tun={mitNeuLaden}
          herkunft={herkunft}
          weiterleiten={weiterleiten}
          onAbgerufen={onGeaendert}
        />
      )}
    </Abschnitt>
  );
}

function Inhalt({
  stand,
  tun,
  herkunft,
  weiterleiten,
  onAbgerufen,
}: {
  stand: Bankstand;
  tun: Tun;
  herkunft: string;
  weiterleiten: (adresse: string) => void;
  onAbgerufen: (() => void) | undefined;
}) {
  const nurLesen = useNurLesen();
  const [bestaetige, bestaetigung] = useBestaetigung();
  const abrufbar = stand.zugaenge.some(
    (z) => z.freigabe === "aktiv" || z.freigabe === "laeuft_ab",
  );

  async function erneuern(bank: string) {
    await tun(async () => {
      const { adresse } = await verbindeBank({ bank, land: "DE", herkunft });
      weiterleiten(adresse);
    });
  }

  return (
    <Karte>
      {bestaetigung}
      <div className={stil.bank}>
        {stand.zugaenge.length === 0 ? (
          <p className={stil.leise}>
            Noch keine Bank verbunden.
            {nurLesen ? "" : " Ohne Verbindung gehen Auszüge weiter per Datei, unten."}
          </p>
        ) : (
          <ul className={stil.raster} aria-label="Bankverbindungen">
            {stand.zugaenge.map((z) => (
              <Zugangszeile
                key={z.id}
                zugang={z}
                tun={tun}
                onErneuern={() => void erneuern(z.bank)}
              />
            ))}
          </ul>
        )}

        <Verwaltend>
          {abrufbar && <Abrufen tun={tun} onAbgerufen={onAbgerufen} />}
          {stand.app ? (
            <>
              <Hinzufuegen tun={tun} herkunft={herkunft} weiterleiten={weiterleiten} />
              <p className={stil.leise}>
                Deine Enable-Banking-App:{" "}
                <span className={stil.mono}>{stand.app.app_id}</span>
                {" · "}
                <Knopf
                  auspraegung="leise"
                  groesse="sm"
                  onClick={() =>
                    void bestaetige({
                      titel: "App entfernen?",
                      text: "Deine Verbindungen werden dann nicht mehr abgerufen, bis du sie neu hinterlegst.",
                      ja: "App entfernen",
                      gefaehrlich: true,
                    }).then((ja) => ja && tun(() => entferneBankApp()))
                  }
                >
                  entfernen
                </Knopf>
              </p>
            </>
          ) : (
            <Einrichten stand={stand} tun={tun} herkunft={herkunft} />
          )}
        </Verwaltend>
      </div>
    </Karte>
  );
}

const FREIGABE: Record<Freigabe, Ton> = {
  aktiv: "gut",
  laeuft_ab: "warnung",
  abgelaufen: "fehler",
  wartet: "neutral",
};

function freigabeWort(z: Bankzugang): string {
  if (z.freigabe === "abgelaufen") return "abgelaufen";
  if (z.freigabe === "wartet") return "wartet auf die Bank";
  const tage = z.tage ?? 0;
  const dauer = tage === 1 ? "1 Tag" : `${tage} Tagen`;
  return z.freigabe === "laeuft_ab" ? `läuft in ${dauer} ab` : `gilt noch ${tage} Tage`;
}

function zeitpunkt(iso: string): string {
  return new Date(iso).toLocaleString("de-DE", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function Zugangszeile({
  zugang: z,
  tun,
  onErneuern,
}: {
  zugang: Bankzugang;
  tun: Tun;
  onErneuern: () => void;
}) {
  const erneuerbar = z.freigabe === "laeuft_ab" || z.freigabe === "abgelaufen";
  const [bestaetige, bestaetigung] = useBestaetigung();
  return (
    <li className={`${stil.kontozeile} ${stil.bankzeile}`} aria-label={z.bank}>
      {bestaetigung}
      <div className={stil.kontokopf}>
        <span className={stil.name}>{z.bank}</span>
        <span className={stil.leise}>
          {z.konten.join(", ") || "keine Konten"} · freigegeben von {z.inhaber}
        </span>
        <span className={stil.leise}>
          {z.letzter_abruf
            ? `zuletzt abgerufen ${zeitpunkt(z.letzter_abruf)}`
            : "noch nie abgerufen"}
        </span>
        {z.letzter_fehler && <span className={stil.fehlertext}>{z.letzter_fehler}</span>}
      </div>
      <div className={stil.kontoaktionen}>
        <Etikett ton={FREIGABE[z.freigabe]}>{freigabeWort(z)}</Etikett>
        <Verwaltend>
          {erneuerbar &&
            (z.eigen ? (
              <Knopf groesse="sm" auspraegung="primaer" onClick={onErneuern}>
                Erneuern
              </Knopf>
            ) : (
              <span className={stil.leise}>nur {z.inhaber} kann erneuern</span>
            ))}
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() =>
              void bestaetige({
                titel: `${z.bank} trennen?`,
                text: "Die Buchungen bleiben, es kommen nur keine neuen mehr dazu.",
                ja: "Trennen",
              }).then((ja) => ja && tun(() => trenneBank(z.id)))
            }
          >
            Trennen
          </Knopf>
        </Verwaltend>
      </div>
    </li>
  );
}

function Abrufen({
  tun,
  onAbgerufen,
}: {
  tun: Tun;
  onAbgerufen: (() => void) | undefined;
}) {
  const [laeuft, setLaeuft] = useState(false);
  const [bericht, setBericht] = useState<Kontoabruf[] | null>(null);

  async function abrufen() {
    setLaeuft(true);
    setBericht(null);
    let ergebnis: Kontoabruf[] | null = null;
    await tun(async () => {
      ergebnis = await rufeBankenAb();
    });
    setBericht(ergebnis);
    setLaeuft(false);
    onAbgerufen?.();
  }

  const neu = bericht?.reduce((s, a) => s + a.neu, 0) ?? 0;
  const offen = bericht?.reduce((s, a) => s + a.offen, 0) ?? 0;
  return (
    <div className={stil.bankabruf}>
      <Knopf
        arbeitet={laeuft}
        arbeitsText="Ruft ab …"
        auspraegung="leise"
        onClick={() => void abrufen()}
        disabled={laeuft}
      >
        Jetzt abrufen
      </Knopf>
      <span className={stil.leise}>Sonst jede Nacht um halb sechs von selbst.</span>
      {bericht && (
        <div className={stil.bankbericht} role="status">
          <span>
            {neu === 0
              ? "Nichts Neues."
              : `${neu} neue Buchungen, ${offen} ohne Kategorie.`}
          </span>
          {bericht
            .filter((a) => a.fehler)
            .map((a, i) => (
              <span key={i} className={stil.fehlertext}>
                {a.bank}: {a.fehler}
              </span>
            ))}
        </div>
      )}
    </div>
  );
}

function Hinzufuegen({
  tun,
  herkunft,
  weiterleiten,
}: {
  tun: Tun;
  herkunft: string;
  weiterleiten: (adresse: string) => void;
}) {
  const [banken, setBanken] = useState<Bank[] | null>(null);
  const [wahl, setWahl] = useState("");
  const [laeuft, setLaeuft] = useState(false);

  async function oeffnen() {
    setLaeuft(true);
    await tun(async () => {
      const liste = await ladeBanken();
      setBanken(liste);
      setWahl(liste[0]?.name ?? "");
    });
    setLaeuft(false);
  }

  async function weiter() {
    const bank = banken?.find((b) => b.name === wahl);
    if (!bank) return;
    setLaeuft(true);
    const geklappt = await tun(async () => {
      const { adresse } = await verbindeBank({
        bank: bank.name,
        land: bank.land,
        herkunft,
        hoechstdauer: bank.hoechstdauer,
      });
      weiterleiten(adresse);
    });
    if (!geklappt) setLaeuft(false);
  }

  if (banken === null) {
    return (
      <div>
        <Knopf auspraegung="primaer" onClick={() => void oeffnen()} disabled={laeuft}>
          Bank hinzufügen
        </Knopf>
      </div>
    );
  }
  return (
    <div className={stil.einlesezeile}>
      <Auswahl
        beschriftung="Bank"
        value={wahl}
        onChange={setWahl}
        optionen={banken.map(
          (b) => [b.name, b.beta ? `${b.name} (Beta)` : b.name] as const,
        )}
      />
      <Knopf
        auspraegung="primaer"
        onClick={() => void weiter()}
        disabled={!wahl || laeuft}
      >
        Weiter zur Bank
      </Knopf>
      <Knopf auspraegung="leise" onClick={() => setBanken(null)}>
        Abbrechen
      </Knopf>
    </div>
  );
}

function alsText(datei: File): Promise<string> {
  return new Promise((fertig, fehler) => {
    const leser = new FileReader();
    leser.onload = () => fertig(typeof leser.result === "string" ? leser.result : "");
    leser.onerror = () => fehler(new Error("Die Datei ließ sich nicht lesen."));
    leser.readAsText(datei);
  });
}

function Einrichten({
  stand,
  tun,
  herkunft,
}: {
  stand: Bankstand;
  tun: Tun;
  herkunft: string;
}) {
  const [appId, setAppId] = useState("");
  const [schluessel, setSchluessel] = useState("");
  const [laeuft, setLaeuft] = useState(false);

  async function datei(gewaehlt: File | undefined) {
    if (!gewaehlt) return;
    setSchluessel(await alsText(gewaehlt));
    // Enable Banking benennt die Datei nach der App-ID.
    const name = gewaehlt.name.replace(/\.pem$/i, "");
    if (!appId && /^[0-9a-f-]{36}$/i.test(name)) setAppId(name);
  }

  async function hinterlegen() {
    setLaeuft(true);
    await tun(() => setzeBankApp({ app_id: appId.trim(), schluessel }));
    setLaeuft(false);
  }

  return (
    <div className={stil.einrichten}>
      <p className={stil.satz}>
        Einmal je Person, etwa fünf Minuten. Enable Banking liest nur - eine Zahlung ist
        über diesen Weg technisch nicht möglich.
      </p>
      <ol className={stil.schritte}>
        <li>
          Auf <span className={stil.mono}>enablebanking.com</span> mit deiner
          E-Mail-Adresse anmelden und unter „Applications“ eine App anlegen: Umgebung
          „Production“, Schlüssel im Browser erzeugen lassen. Die .pem-Datei wird
          heruntergeladen.
        </li>
        <li>
          Als erlaubte Rückkehradresse eintragen:{" "}
          <span className={stil.mono}>{herkunft + RUECKKEHRPFAD}</span>
        </li>
        <li>
          Die App mit „Activate by linking accounts“ freischalten und dabei die eigenen
          Konten verknüpfen - so bleibt sie für private Nutzung kostenlos.
        </li>
        <li>Hier App-ID und .pem-Datei hinterlegen, dann „Bank hinzufügen“.</li>
      </ol>
      {stand.hindernis ? (
        <Hinweis ton="fehler">{stand.hindernis}</Hinweis>
      ) : (
        <div className={stil.einlesezeile}>
          <Dateiwahl
            beschriftung="Schlüsseldatei (.pem)"
            accept=".pem,application/x-pem-file,text/plain"
            onDateien={(dateien) => void datei(dateien[0])}
          />
          <Feld
            beschriftung="App-ID"
            value={appId}
            onChange={(e) => setAppId(e.target.value)}
            placeholder="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
            autoComplete="off"
            spellCheck={false}
          />
          <Knopf
            auspraegung="primaer"
            onClick={() => void hinterlegen()}
            disabled={!appId.trim() || !schluessel || laeuft}
          >
            App hinterlegen
          </Knopf>
        </div>
      )}
    </div>
  );
}

/**
 * Für den Überblick: Erinnerung, bevor eine Freigabe abläuft - und danach.
 * Lädt selbst und schweigt bei jedem Fehler; der Überblick soll an der
 * Bankverbindung nicht hängen.
 */
export function Freigabehinweis() {
  const [zugaenge, setZugaenge] = useState<Bankzugang[]>([]);

  useEffect(() => {
    const abbruch = new AbortController();
    ladeBankstand(abbruch.signal)
      .then((stand) => setZugaenge(stand.zugaenge))
      .catch(() => setZugaenge([]));
    return () => abbruch.abort();
  }, []);

  const faellig = zugaenge.filter(
    (z) => z.freigabe === "laeuft_ab" || z.freigabe === "abgelaufen",
  );
  if (faellig.length === 0) return null;
  return (
    <>
      {faellig.map((z) => (
        <Hinweis key={z.id} ton={z.freigabe === "abgelaufen" ? "fehler" : "warnung"}>
          {z.freigabe === "abgelaufen"
            ? `Die Freigabe für ${z.bank} ist abgelaufen - es kommen keine neuen Buchungen.`
            : `Die Freigabe für ${z.bank} ${freigabeWort(z)}.`}{" "}
          {z.eigen
            ? "Unter Buchungen → Bank erneuern; die Bestätigung kommt in deiner Bank-App."
            : `${z.inhaber} kann sie unter Buchungen → Bank erneuern.`}
        </Hinweis>
      ))}
    </>
  );
}
