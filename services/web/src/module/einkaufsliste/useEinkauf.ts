import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

import { AnmeldungKontext } from "../../anmeldung/kontext";
import * as api from "./api";
import {
  fach,
  idbAblage,
  istVerbindungsfehler,
  mitWarteschlange,
  sende,
  type Ablage,
  type Aktion,
  type Fach,
} from "./offline";

/** Ohne Netz versucht die Seite es alle 30 s wieder - und sofort, wenn der
 *  Browser meldet, dass er wieder online ist. */
export const WIEDERHOLEN_MS = 30_000;

let ablage: Ablage | null = null;

/** Nur für Tests: ein Speicher statt IndexedDB. */
export function nimmAblage(neu: Ablage | null): void {
  ablage = neu;
}

function aktuelleAblage(): Ablage {
  ablage ??= idbAblage();
  return ablage;
}

export type Zustand =
  | { phase: "laedt" }
  | { phase: "fehler"; nachricht: string }
  | {
      phase: "bereit";
      stand: api.Stand;
      /** Der Stand kommt aus dem Browser, nicht frisch vom Server. */
      offline: boolean;
      /** Wann der angezeigte Stand vom Server kam. */
      geholt_am: string;
      wartend: number;
    };

function meldung(fehler: unknown): string {
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}

function sendeAktion(aktion: Aktion): Promise<unknown> {
  if (aktion.art === "abhaken") {
    return api.hakeAb(aktion.id, {
      erledigt: aktion.erledigt,
      geaendert_am: aktion.geaendert_am,
    });
  }
  return api.melde({
    begriff: aktion.begriff,
    produkt: aktion.produkt,
    kette: aktion.kette,
  });
}

function nummer(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Stand der Seite samt Offline-Ablage und Warteschlange.
 *
 * Erst der abgelegte Stand (sofort da, auch ohne Netz), dann der frische vom
 * Server. Wartet etwas in der Schlange, wird es vor dem Laden gesendet -
 * sonst zeigte der frische Stand das eben Abgehakte wieder als offen.
 */
export function useEinkauf(tag: string) {
  const anmeldung = useContext(AnmeldungKontext);
  const benutzer = anmeldung?.benutzer?.id ?? "anonym";
  // Erst laden, wenn feststeht, wer angemeldet ist - sonst landete der erste
  // Stand im Fach "anonym" und der zweite Abruf kaeme gleich hinterher.
  const bereit = anmeldung === null || anmeldung.zustand !== "laedt";
  const meinFach: Fach = useMemo(() => fach(aktuelleAblage(), benutzer), [benutzer]);

  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const sendetGerade = useRef(false);
  // Ob die letzte Anfrage ans Netz scheiterte. Der abgelegte Stand, der beim
  // Laden sofort erscheint, ist kein Zeichen dafuer - die Antwort kommt nur
  // noch.
  const zuletztOffline = useRef(false);

  const zeige = useCallback(
    async (stand: api.Stand, offline: boolean, geholt_am: string) => {
      const schlange = await meinFach.warteschlange();
      setZustand({
        phase: "bereit",
        stand: mitWarteschlange(stand, schlange),
        offline,
        geholt_am,
        wartend: schlange.length,
      });
    },
    [meinFach],
  );

  /** Sendet die Schlange. false, wenn dabei die Verbindung fehlte. */
  const leeren = useCallback(async (): Promise<boolean> => {
    if (sendetGerade.current) return true;
    sendetGerade.current = true;
    try {
      const schlange = await meinFach.warteschlange();
      if (schlange.length === 0) return true;
      const ergebnis = await sende(schlange, sendeAktion);
      await meinFach.entferne([...ergebnis.gesendet, ...ergebnis.verworfen]);
      return !ergebnis.offline;
    } finally {
      sendetGerade.current = false;
    }
  }, [meinFach]);

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      const abgelegt = await meinFach.ladeStand();
      if (signal?.aborted) return;
      // Der abgelegte Stand gilt nur für seinen Tag - für einen anderen
      // Einkaufstag wäre die Empfehlung falsch.
      if (abgelegt && abgelegt.stand.tag === tag) {
        await zeige(abgelegt.stand, zuletztOffline.current, abgelegt.geholt_am);
      }
      const online = await leeren();
      try {
        if (!online) throw new TypeError("offline");
        const stand = await api.ladeStand(tag, signal);
        const jetzt = new Date();
        await meinFach.merkeStand(stand, jetzt);
        zuletztOffline.current = false;
        if (signal?.aborted) return;
        await zeige(stand, false, jetzt.toISOString());
      } catch (fehler) {
        if (signal?.aborted) return;
        zuletztOffline.current = istVerbindungsfehler(fehler);
        if (istVerbindungsfehler(fehler) && abgelegt) {
          await zeige(abgelegt.stand, true, abgelegt.geholt_am);
          return;
        }
        setZustand({
          phase: "fehler",
          nachricht: istVerbindungsfehler(fehler)
            ? "Keine Verbindung - und auf diesem Gerät ist noch kein Stand abgelegt."
            : meldung(fehler),
        });
      }
    },
    [meinFach, tag, leeren, zeige],
  );

  useEffect(() => {
    if (!bereit) return;
    const steuerung = new AbortController();
    void laden(steuerung.signal);
    return () => steuerung.abort();
  }, [laden, bereit]);

  // Wieder online, oder alle 30 s, solange etwas wartet oder offline ist.
  const offlineOderWartend =
    zustand.phase === "bereit" && (zustand.offline || zustand.wartend > 0);
  useEffect(() => {
    const wieder = () => void laden();
    window.addEventListener("online", wieder);
    const takt = offlineOderWartend
      ? window.setInterval(wieder, WIEDERHOLEN_MS)
      : undefined;
    return () => {
      window.removeEventListener("online", wieder);
      if (takt !== undefined) window.clearInterval(takt);
    };
  }, [laden, offlineOderWartend]);

  /** Für Abhaken und Melden: erst in die Schlange, dann senden. */
  const einreihen = useCallback(
    async (aktion: Aktion) => {
      await meinFach.reiheEin(aktion);
      const abgelegt = await meinFach.ladeStand();
      if (zustand.phase === "bereit") {
        // Sofort zeigen - ob gesendet wird, entscheidet die Verbindung.
        await zeige(abgelegt?.stand ?? zustand.stand, zustand.offline, zustand.geholt_am);
      }
      await laden();
    },
    [meinFach, zustand, zeige, laden],
  );

  const abhaken = useCallback(
    (eintrag: api.Eintrag, erledigt: boolean) =>
      einreihen({
        nr: nummer(),
        art: "abhaken",
        id: eintrag.id,
        erledigt,
        geaendert_am: new Date().toISOString(),
      }),
    [einreihen],
  );

  const melden = useCallback(
    (treffer: api.Treffer) =>
      einreihen({
        nr: nummer(),
        art: "melden",
        begriff: treffer.begriff,
        produkt: treffer.angebot.titel,
        kette: treffer.angebot.kette,
      }),
    [einreihen],
  );

  return { zustand, laden, abhaken, melden };
}
