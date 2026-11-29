import { useCallback, useEffect, useRef, useState } from "react";

import { restSekunden } from "./abruf";
import type { Rundenstand } from "./api";

/**
 * Die Klänge der Anzeigetafel - erzeugt, nicht geladen: ein paar Sinustöne
 * über Web Audio, leise, kurz. Kein Archiv voller Dateien, keine Lizenzfrage.
 *
 * Standardmäßig aus. Ein Beamer im Wohnzimmer ist kein Spielautomat; wer Ton
 * will, schaltet ihn an der Tafel ein, und das Gerät merkt es sich.
 */
export type Klang = "frage" | "tick" | "aufloesung" | "ende";

export const TON_SCHLUESSEL = "homepi-quiz-ton";
/** Die letzten Sekunden, die ticken. */
export const TICK_AB = 5;

const LAUTSTAERKE = 0.08;

type Ton = {
  frequenz: number;
  ab: number;
  dauer: number;
  form?: OscillatorType;
  laut?: number;
};

const FOLGEN: Record<Klang, Ton[]> = {
  // Zwei aufsteigende Töne: Es gibt etwas zu tun.
  frage: [
    { frequenz: 659.25, ab: 0, dauer: 0.18 },
    { frequenz: 880, ab: 0.14, dauer: 0.3 },
  ],
  // Ein kurzer, trockener Schlag - laut genug für den Raum, leise genug für Gespräche.
  tick: [{ frequenz: 1046.5, ab: 0, dauer: 0.05, form: "triangle", laut: 0.6 }],
  // Ein tiefer Gong mit Oberton.
  aufloesung: [
    { frequenz: 220, ab: 0, dauer: 1.4 },
    { frequenz: 440, ab: 0, dauer: 0.9, laut: 0.4 },
    { frequenz: 660, ab: 0, dauer: 0.6, laut: 0.2 },
  ],
  // Ein Dreiklang nach oben: Feierabend.
  ende: [
    { frequenz: 523.25, ab: 0, dauer: 0.35 },
    { frequenz: 659.25, ab: 0.15, dauer: 0.35 },
    { frequenz: 783.99, ab: 0.3, dauer: 0.35 },
    { frequenz: 1046.5, ab: 0.45, dauer: 0.8 },
  ],
};

type AudioKonstruktor = new () => AudioContext;

function audioKonstruktor(): AudioKonstruktor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    AudioContext?: AudioKonstruktor;
    webkitAudioContext?: AudioKonstruktor;
  };
  return w.AudioContext ?? w.webkitAudioContext ?? null;
}

let kontext: AudioContext | null = null;

/** Ton gibt es nur, wo der Browser ihn kann. */
export function tonMoeglich(): boolean {
  return audioKonstruktor() !== null;
}

/**
 * Den Audiokontext wecken. Browser lassen das nur nach einer Geste zu -
 * also beim Einschalten selbst und beim ersten Tipp nach dem Neuladen.
 */
export function tonWecken(): void {
  const Konstruktor = audioKonstruktor();
  if (!Konstruktor) return;
  try {
    kontext ??= new Konstruktor();
    if (kontext.state === "suspended") void kontext.resume();
  } catch {
    kontext = null;
  }
}

export function spiele(klang: Klang): void {
  if (!kontext || kontext.state !== "running") return;
  const jetzt = kontext.currentTime;
  for (const ton of FOLGEN[klang]) {
    const oszillator = kontext.createOscillator();
    const huelle = kontext.createGain();
    oszillator.type = ton.form ?? "sine";
    oszillator.frequency.value = ton.frequenz;
    const beginn = jetzt + ton.ab;
    const spitze = LAUTSTAERKE * (ton.laut ?? 1);
    huelle.gain.setValueAtTime(0.0001, beginn);
    huelle.gain.exponentialRampToValueAtTime(spitze, beginn + 0.01);
    huelle.gain.exponentialRampToValueAtTime(0.0001, beginn + ton.dauer);
    oszillator.connect(huelle).connect(kontext.destination);
    oszillator.start(beginn);
    oszillator.stop(beginn + ton.dauer + 0.05);
  }
}

function gemerkt(): boolean {
  try {
    return window.localStorage.getItem(TON_SCHLUESSEL) === "an";
  } catch {
    return false;
  }
}

function merken(an: boolean): void {
  try {
    window.localStorage.setItem(TON_SCHLUESSEL, an ? "an" : "aus");
  } catch {
    /* privates Fenster: dann eben nur für diese Sitzung */
  }
}

/** Der Ton-Schalter der Tafel - gemerkt je Gerät. */
export function useTonSchalter(): { an: boolean; umschalten: () => void } {
  const [an, setAn] = useState(() => tonMoeglich() && gemerkt());

  // Nach dem Neuladen ist der Ton gemerkt, aber der Browser stumm, bis
  // jemand die Seite berührt.
  useEffect(() => {
    if (!an) return;
    const wecken = () => tonWecken();
    window.addEventListener("pointerdown", wecken, { once: true });
    window.addEventListener("keydown", wecken, { once: true });
    return () => {
      window.removeEventListener("pointerdown", wecken);
      window.removeEventListener("keydown", wecken);
    };
  }, [an]);

  const umschalten = useCallback(() => {
    setAn((vorher) => {
      const neu = !vorher;
      merken(neu);
      if (neu) tonWecken();
      return neu;
    });
  }, []);

  return { an, umschalten };
}

/**
 * Was die Tafel hört: neue Frage, die letzten Sekunden, Auflösung, Ende.
 * Der Stand beim Öffnen klingt nicht - nur, was sich danach ändert.
 */
export function useTafelKlang(
  stand: Rundenstand | null,
  versatz: number,
  an: boolean,
  abspielen: (klang: Klang) => void = spiele,
): void {
  const vorher = useRef<{ phase: string; status: string; frage: number | null } | null>(
    null,
  );
  const abspielenAktuell = useRef(abspielen);
  abspielenAktuell.current = abspielen;

  const phase = stand?.phase ?? null;
  const status = stand?.status ?? null;
  const nummer = stand?.frage?.nummer ?? null;

  useEffect(() => {
    if (phase === null || status === null) return;
    const alt = vorher.current;
    vorher.current = { phase, status, frage: nummer };
    if (!alt || !an) return;
    if (status === "beendet" && alt.status !== "beendet")
      abspielenAktuell.current("ende");
    else if (phase === "aufgeloest" && alt.phase !== "aufgeloest")
      abspielenAktuell.current("aufloesung");
    else if (phase === "offen" && (alt.phase !== "offen" || alt.frage !== nummer))
      abspielenAktuell.current("frage");
  }, [phase, status, nummer, an]);

  const frist = stand?.phase === "offen" ? stand.frist : null;
  useEffect(() => {
    if (!an || !frist) return;
    let zuletzt = restSekunden(frist, versatz);
    const uhr = window.setInterval(() => {
      const rest = restSekunden(frist, versatz);
      if (rest !== zuletzt && rest > 0 && rest <= TICK_AB)
        abspielenAktuell.current("tick");
      zuletzt = rest;
    }, 200);
    return () => window.clearInterval(uhr);
  }, [an, frist, versatz]);
}
