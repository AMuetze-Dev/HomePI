import { useCallback, useEffect, useRef, useState, type PointerEvent } from "react";
import { useNavigate } from "react-router-dom";

import { useDarf } from "../../anmeldung/kontext";
import { Etikett, Feld, Hinweis, Knopf, Leerzustand, Platzhalter, Tafel } from "../../ui";
import * as api from "./api";
import { ARTNAME, GERAETNAME, type Ablauf, type Kochschritt, type Plan } from "./api";
import { dauer, gramm, meldung, restzeit } from "./darstellung";
import { Etiketten } from "./Etiketten";
import stil from "./Kochanzeige.module.css";
import { ADRESSE, ID, useStand } from "./gemeinsam";

/** Ab so viel Weg zählt ein Wischen. */
const WISCHWEG = 60;

interface Timer {
  id: string;
  wort: string;
  ende: number;
}

function timerSpeicher(plan: string): string {
  return `vorkochen:timer:${plan}`;
}

function ladeTimer(plan: string): Timer[] {
  try {
    const roh = localStorage.getItem(timerSpeicher(plan));
    return roh ? (JSON.parse(roh) as Timer[]) : [];
  } catch {
    return [];
  }
}

/** Der Bildschirm bleibt an, solange gekocht wird - mit Mehl an den Fingern
 * entsperrt niemand das Telefon. */
function useWachBleiben() {
  useEffect(() => {
    let sperre: WakeLockSentinel | undefined;
    let aus = false;
    async function halte() {
      if (!("wakeLock" in navigator) || document.visibilityState !== "visible") return;
      try {
        sperre = await navigator.wakeLock.request("screen");
        if (aus) void sperre.release();
      } catch {
        // Akkusparmodus oder nicht erlaubt - dann eben nicht.
      }
    }
    void halte();
    const sichtbar = () => void halte();
    document.addEventListener("visibilitychange", sichtbar);
    return () => {
      aus = true;
      document.removeEventListener("visibilitychange", sichtbar);
      void sperre?.release();
    };
  }, []);
}

export function Kochanzeige() {
  const { zustand } = useStand();

  if (zustand.phase === "laedt") {
    return (
      <Tafel titel="Kochen">
        <div role="status" aria-label="Kochanzeige wird geladen">
          <Platzhalter hoehe="20rem" />
        </div>
      </Tafel>
    );
  }
  if (zustand.phase === "fehler") {
    return (
      <Tafel titel="Kochen">
        <Hinweis ton="fehler" dringend>
          {zustand.nachricht}
        </Hinweis>
      </Tafel>
    );
  }
  const { plan, woche } = zustand.stand;
  const kochbar = plan?.status === "einkauf" ? plan : woche;
  if (!kochbar) {
    return (
      <Tafel titel="Kochen">
        <Leerzustand titel="Noch nichts eingekauft">
          Erst die Woche auf die Einkaufsliste setzen. Danach steht hier Schritt für
          Schritt, was zu tun ist - für alle Rezepte zusammen, in der Reihenfolge, die am
          wenigsten Zeit kostet.
        </Leerzustand>
      </Tafel>
    );
  }
  return <Ablaufanzeige plan={kochbar} drucker={zustand.stand.drucker} />;
}

function Ablaufanzeige({ plan, drucker }: { plan: Plan; drucker: boolean }) {
  const [ablauf, setAblauf] = useState<Ablauf | null>(null);
  const [fehler, setFehler] = useState("");
  const [index, setIndex] = useState(0);
  const darf = useDarf(ID, "nutzer");

  useWachBleiben();

  useEffect(() => {
    const abbruch = new AbortController();
    api
      .ladeAblauf(plan.id, abbruch.signal)
      .then((a) => {
        setAblauf(a);
        setIndex(Math.min(a.schritt, a.schritte.length));
      })
      .catch((f: unknown) => {
        if (!abbruch.signal.aborted) setFehler(meldung(f));
      });
    return () => abbruch.abort();
  }, [plan.id]);

  // Die Stelle merken - für das zweite Telefon und für nach dem Neuladen.
  useEffect(() => {
    if (!ablauf || !darf) return;
    const warte = window.setTimeout(
      () => void api.merkeSchritt(plan.id, index).catch(() => {}),
      600,
    );
    return () => window.clearTimeout(warte);
  }, [index, ablauf, darf, plan.id]);

  if (fehler) {
    return (
      <Tafel titel="Kochen">
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      </Tafel>
    );
  }
  if (!ablauf) {
    return (
      <Tafel titel="Kochen">
        <div role="status" aria-label="Kochanzeige wird geladen">
          <Platzhalter hoehe="20rem" />
        </div>
      </Tafel>
    );
  }
  return (
    <Karten
      plan={plan}
      ablauf={ablauf}
      setAblauf={setAblauf}
      index={index}
      setIndex={setIndex}
      darf={darf}
      drucker={drucker}
    />
  );
}

interface KartenProps {
  plan: Plan;
  ablauf: Ablauf;
  setAblauf: (a: Ablauf) => void;
  index: number;
  setIndex: (i: number) => void;
  darf: boolean;
  drucker: boolean;
}

function Karten({
  plan,
  ablauf,
  setAblauf,
  index,
  setIndex,
  darf,
  drucker,
}: KartenProps) {
  const anzahl = ablauf.schritte.length + 1; // die letzte Karte ist "Packen"
  const [timer, setTimer] = useState<Timer[]>(() => ladeTimer(plan.id));
  const [jetzt, setJetzt] = useState(() => Date.now());
  const [zug, setZug] = useState(0);
  const start = useRef<{ x: number; y: number } | null>(null);
  const [uebersicht, setUebersicht] = useState(false);

  const gehe = useCallback(
    (ziel: number) => setIndex(Math.max(0, Math.min(anzahl - 1, ziel))),
    [anzahl, setIndex],
  );

  useEffect(() => {
    localStorage.setItem(timerSpeicher(plan.id), JSON.stringify(timer));
  }, [timer, plan.id]);

  useEffect(() => {
    if (timer.length === 0) return;
    const takt = window.setInterval(() => setJetzt(Date.now()), 1000);
    return () => window.clearInterval(takt);
  }, [timer.length]);

  // Ein abgelaufener Timer meldet sich einmal.
  const gemeldet = useRef(new Set<string>());
  useEffect(() => {
    for (const t of timer) {
      if (t.ende <= jetzt && !gemeldet.current.has(t.id)) {
        gemeldet.current.add(t.id);
        navigator.vibrate?.([300, 150, 300]);
      }
    }
  }, [timer, jetzt]);

  useEffect(() => {
    function taste(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement) return;
      if (e.key === "ArrowRight") gehe(index + 1);
      if (e.key === "ArrowLeft") gehe(index - 1);
    }
    window.addEventListener("keydown", taste);
    return () => window.removeEventListener("keydown", taste);
  }, [gehe, index]);

  function runter(e: PointerEvent<HTMLDivElement>) {
    if ((e.target as HTMLElement).closest("button, input, a")) return;
    start.current = { x: e.clientX, y: e.clientY };
  }
  function bewege(e: PointerEvent<HTMLDivElement>) {
    if (!start.current) return;
    const dx = e.clientX - start.current.x;
    // Senkrechtes Scrollen bleibt Scrollen.
    if (Math.abs(e.clientY - start.current.y) > Math.abs(dx)) return;
    setZug(dx);
  }
  function hoch() {
    if (!start.current) return;
    start.current = null;
    if (zug < -WISCHWEG) gehe(index + 1);
    else if (zug > WISCHWEG) gehe(index - 1);
    setZug(0);
  }

  function starteTimer(s: Kochschritt) {
    if (!s.timer_min) return;
    const id = `${s.nummer}-${Date.now()}`;
    setTimer([
      ...timer,
      {
        id,
        wort: `${s.rezept}: ${GERAETNAME[s.geraet]}`,
        ende: Date.now() + s.timer_min * 60_000,
      },
    ]);
  }

  const schritt = ablauf.schritte[index];
  const restMin = schritt ? ablauf.dauer_min - schritt.start : 0;

  return (
    <div className={stil.anzeige}>
      <div className={stil.kopf}>
        <p className={stil.fortschritt} aria-live="polite">
          {schritt ? `Schritt ${index + 1} von ${anzahl - 1}` : "Packen"}
          {schritt && <span className={stil.leise}> · noch etwa {dauer(restMin)}</span>}
        </p>
        <Knopf
          groesse="sm"
          auspraegung="leise"
          onClick={() => setUebersicht(!uebersicht)}
        >
          {uebersicht ? "Zur Karte" : "Alle Schritte"}
        </Knopf>
      </div>
      <div
        className={stil.balken}
        role="progressbar"
        aria-label="Fortschritt"
        aria-valuemin={1}
        aria-valuemax={anzahl}
        aria-valuenow={index + 1}
      >
        <span style={{ inlineSize: `${((index + 1) / anzahl) * 100}%` }} />
      </div>

      {timer.length > 0 && (
        <ul className={stil.timer} aria-label="Laufende Timer">
          {timer.map((t) => {
            const fertig = t.ende <= jetzt;
            return (
              <li key={t.id} className={fertig ? stil.timerFertig : stil.timerLaeuft}>
                <span>{t.wort}</span>
                <strong role={fertig ? "alert" : undefined}>
                  {fertig ? "fertig" : restzeit(t.ende - jetzt)}
                </strong>
                <button
                  type="button"
                  className={stil.timerWeg}
                  aria-label={`Timer ${t.wort} beenden`}
                  onClick={() => setTimer(timer.filter((x) => x.id !== t.id))}
                >
                  ×
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {uebersicht ? (
        <ol className={stil.uebersicht}>
          {ablauf.schritte.map((s, i) => (
            <li key={s.nummer}>
              <button
                type="button"
                className={i === index ? stil.aktuell : undefined}
                aria-current={i === index ? "step" : undefined}
                onClick={() => {
                  gehe(i);
                  setUebersicht(false);
                }}
              >
                <span className={stil.uhr}>{s.uhr}</span>
                <span>
                  <strong>{s.rezept}</strong> {s.text}
                </span>
              </button>
            </li>
          ))}
          <li>
            <button
              type="button"
              onClick={() => (gehe(anzahl - 1), setUebersicht(false))}
            >
              <span className={stil.uhr}>{ablauf.schritte.at(-1)?.uhr ?? "0:00"}</span>
              <span>
                <strong>Packen</strong>
              </span>
            </button>
          </li>
        </ol>
      ) : (
        <div
          className={stil.buehne}
          onPointerDown={runter}
          onPointerMove={bewege}
          onPointerUp={hoch}
          onPointerCancel={hoch}
        >
          <article
            key={index}
            className={stil.karte}
            style={
              zug
                ? { transform: `translateX(${zug}px) rotate(${zug / 40}deg)` }
                : undefined
            }
            aria-roledescription="Karte"
          >
            {schritt ? (
              <Schrittkarte schritt={schritt} starteTimer={() => starteTimer(schritt)} />
            ) : (
              <Packkarte
                plan={plan}
                ablauf={ablauf}
                setAblauf={setAblauf}
                darf={darf}
                drucker={drucker}
              />
            )}
          </article>
        </div>
      )}

      <div className={stil.fuss}>
        <Knopf
          auspraegung="sekundaer"
          onClick={() => gehe(index - 1)}
          disabled={index === 0}
        >
          Zurück
        </Knopf>
        <Knopf
          auspraegung="primaer"
          onClick={() => gehe(index + 1)}
          disabled={index >= anzahl - 1}
        >
          Weiter
        </Knopf>
      </div>
      <p className={stil.tipp}>Wischen: nach links weiter, nach rechts zurück.</p>
    </div>
  );
}

function Schrittkarte({
  schritt,
  starteTimer,
}: {
  schritt: Kochschritt;
  starteTimer: () => void;
}) {
  return (
    <>
      <p className={stil.rezept}>{schritt.rezept}</p>
      <p className={stil.geraet}>
        <Etikett>{GERAETNAME[schritt.geraet]}</Etikett>
        {schritt.temperatur !== null && <Etikett mono>{schritt.temperatur} °C</Etikett>}
        <span className={stil.leise}>ab {schritt.uhr}</span>
      </p>
      {schritt.zutaten.length > 0 && (
        <ul className={stil.zutaten} aria-label="Abwiegen">
          {schritt.zutaten.map((z) => (
            <li key={z}>{z}</li>
          ))}
        </ul>
      )}
      <p className={stil.text}>{schritt.text}</p>
      <p className={stil.leise}>
        {schritt.aktiv_min > 0 && `${schritt.aktiv_min} min Arbeit`}
        {schritt.aktiv_min > 0 && schritt.passiv_min > 0 && " · "}
        {schritt.passiv_min > 0 && `${schritt.passiv_min} min von allein`}
      </p>
      {schritt.timer_min !== null && (
        <Knopf auspraegung="sekundaer" onClick={starteTimer}>
          Timer {schritt.timer_min} min
        </Knopf>
      )}
    </>
  );
}

function Packkarte({
  plan,
  ablauf,
  setAblauf,
  darf,
  drucker,
}: {
  plan: Plan;
  ablauf: Ablauf;
  setAblauf: (a: Ablauf) => void;
  darf: boolean;
  drucker: boolean;
}) {
  const navigate = useNavigate();
  const [fehler, setFehler] = useState("");
  const [eingaben, setEingaben] = useState<Record<string, string>>({});

  async function wiege(rezept: string) {
    setFehler("");
    const roh = eingaben[rezept]?.replace(",", ".").trim() ?? "";
    const wert = roh === "" ? null : Number(roh);
    if (wert !== null && (!Number.isFinite(wert) || wert <= 0)) {
      setFehler("Bitte das Gewicht in Gramm eintragen, zum Beispiel 2350.");
      return;
    }
    try {
      setAblauf(await api.wiege(plan.id, rezept, wert));
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  async function fertig() {
    setFehler("");
    try {
      await api.setzePlanStatus(plan.id, "gekocht");
      void navigate(ADRESSE);
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  return (
    <>
      <p className={stil.rezept}>Packen</p>
      <p className={stil.leise}>
        Wer den Topf wiegt, bekommt genaue Portionen - und beim nächsten Mal stimmen die
        Mengen besser. Ohne Waage gilt die Schätzung.
      </p>
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      <ul className={stil.packen}>
        {ablauf.packen.map((t) => (
          <li key={t.rezept_id}>
            <p>
              <strong>{t.name}</strong>{" "}
              <span className={stil.leise}>
                · {ARTNAME[t.art]} ·{" "}
                {t.gewogen_g
                  ? `gewogen ${gramm(t.gewogen_g)}`
                  : `etwa ${gramm(t.geplant_g)}`}
              </span>
            </p>
            <p className={stil.portionen}>
              {t.portionen.length} ×{" "}
              {[...new Set(t.portionen)].map((g) => gramm(g)).join(" / ")}
            </p>
            {darf && plan.status !== "entwurf" && (
              <form
                className={stil.wiegen}
                onSubmit={(e) => {
                  e.preventDefault();
                  void wiege(t.rezept_id);
                }}
              >
                <Feld
                  beschriftung={`Gekocht gewogen (g): ${t.name}`}
                  inputMode="decimal"
                  value={
                    eingaben[t.rezept_id] ?? (t.gewogen_g ? String(t.gewogen_g) : "")
                  }
                  onChange={(e) =>
                    setEingaben({ ...eingaben, [t.rezept_id]: e.target.value })
                  }
                />
                <Knopf groesse="sm" auspraegung="sekundaer" type="submit">
                  Übernehmen
                </Knopf>
              </form>
            )}
          </li>
        ))}
      </ul>
      <p className={stil.rezept}>Etiketten für die Dosen</p>
      <Etiketten
        anzahl={
          plan.boxen.length + plan.gerichte.reduce((summe, g) => summe + g.portionen, 0)
        }
        drucker={drucker}
        darf={darf}
        drucken={() => api.druckeWoche(plan.id)}
        pdf={api.wochenEtiketten(plan.id)}
      />
      {darf && plan.status === "einkauf" && (
        <Knopf auspraegung="sekundaer" onClick={() => void fertig()}>
          Fertig gekocht
        </Knopf>
      )}
    </>
  );
}
