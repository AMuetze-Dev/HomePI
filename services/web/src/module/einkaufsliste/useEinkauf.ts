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
import { keinVorhaben, mitVorhaben, type Vorhaben } from "./vorhaben";

/** Ohne Netz versucht die Seite es alle 30 s wieder - und sofort, wenn der
 *  Browser meldet, dass er wieder online ist. */
export const WIEDERHOLEN_MS = 30_000;

/** Solange die Seite zu sehen ist, holt sie einmal in der Minute den Stand:
 *  Angesagtes und was andere ändern erscheint ohne Zutun. */
export const AUFFRISCHEN_MS = 60_000;

/** Wer mehrmals "+" tippt, will eine Zahl schicken, nicht fünf. */
export const ANZAHL_WARTEN_MS = 400;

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
  // Was schon zu sehen ist, aber noch nicht vom Server bestaetigt - siehe
  // vorhaben.ts. Die Basis ist der letzte Stand ohne diese Vorhaben.
  const vorhaben = useRef<Vorhaben>(keinVorhaben());
  const basis = useRef<Extract<Zustand, { phase: "bereit" }> | null>(null);
  const ladung = useRef(0);
  const [aktionsfehler, setAktionsfehler] = useState("");

  const zeichne = useCallback(() => {
    const b = basis.current;
    if (b) setZustand({ ...b, stand: mitVorhaben(b.stand, vorhaben.current) });
  }, []);

  const zeige = useCallback(
    async (stand: api.Stand, offline: boolean, geholt_am: string) => {
      const schlange = await meinFach.warteschlange();
      basis.current = {
        phase: "bereit",
        stand: mitWarteschlange(stand, schlange),
        offline,
        geholt_am,
        wartend: schlange.length,
      };
      zeichne();
    },
    [meinFach, zeichne],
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
    async (signal?: AbortSignal, nebenbei = false) => {
      // Nur die zuletzt begonnene Ladung zeigt ihr Ergebnis - eine aeltere,
      // die spaeter ankommt, haette einen ueberholten Stand.
      const nr = ++ladung.current;
      const veraltet = () => signal?.aborted === true || nr !== ladung.current;
      const abgelegt = await meinFach.ladeStand();
      if (veraltet()) return;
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
        if (veraltet()) return;
        await zeige(stand, false, jetzt.toISOString());
      } catch (fehler) {
        if (veraltet()) return;
        zuletztOffline.current = istVerbindungsfehler(fehler);
        if (istVerbindungsfehler(fehler) && abgelegt) {
          await zeige(abgelegt.stand, true, abgelegt.geholt_am);
          return;
        }
        // Beim Auffrischen hat niemand etwas getan: dann bleibt lieber der
        // Stand von vor einer Minute stehen - samt halb getippter Eingabe.
        if (nebenbei && basis.current?.stand.tag === tag) return;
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

  // Wieder online, zurück auf der Seite, und im Takt: jede Minute, solange sie
  // zu sehen ist - alle 30 s, solange etwas wartet oder offline ist.
  const offlineOderWartend =
    zustand.phase === "bereit" && (zustand.offline || zustand.wartend > 0);
  useEffect(() => {
    const wieder = () => void laden(undefined, true);
    const wennSichtbar = () => {
      if (document.visibilityState === "visible") wieder();
    };
    window.addEventListener("online", wieder);
    document.addEventListener("visibilitychange", wennSichtbar);
    const takt = offlineOderWartend
      ? window.setInterval(wieder, WIEDERHOLEN_MS)
      : window.setInterval(wennSichtbar, AUFFRISCHEN_MS);
    return () => {
      window.removeEventListener("online", wieder);
      document.removeEventListener("visibilitychange", wennSichtbar);
      window.clearInterval(takt);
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

  // --- Sofort zeigen, dann senden ------------------------------------------
  //
  // Anzahl, Entfernen und Eintragen erscheinen, bevor der Server antwortet.
  // Danach wird neu geladen; lehnt er ab, faellt das Vorhaben weg und der
  // alte Stand steht wieder da - samt Meldung.

  const sofort = useCallback(
    async (vorher: () => void, senden: () => Promise<unknown>, nachher: () => void) => {
      setAktionsfehler("");
      vorher();
      zeichne();
      let geklappt = true;
      try {
        await senden();
      } catch (fehler) {
        geklappt = false;
        setAktionsfehler(
          istVerbindungsfehler(fehler)
            ? "Keine Verbindung. Abhaken und Melden gehen offline - das hier braucht Netz."
            : meldung(fehler),
        );
      }
      await laden();
      nachher();
      zeichne();
      return geklappt;
    },
    [laden, zeichne],
  );

  const zeitgeber = useRef(new Map<string, number>());

  const aendereAnzahl = useCallback(
    (eintrag: api.Eintrag, anzahl: number) => {
      const v = vorhaben.current;
      v.anzahl = { ...v.anzahl, [eintrag.id]: anzahl };
      setAktionsfehler("");
      zeichne();
      window.clearTimeout(zeitgeber.current.get(eintrag.id));
      zeitgeber.current.set(
        eintrag.id,
        window.setTimeout(() => {
          zeitgeber.current.delete(eintrag.id);
          const wert = vorhaben.current.anzahl[eintrag.id];
          if (wert === undefined) return;
          void sofort(
            () => {},
            () => api.aendereAnzahl(eintrag.id, wert),
            () => {
              // Wurde inzwischen weitergezaehlt, gilt das Neuere.
              const jetzt = vorhaben.current;
              if (jetzt.anzahl[eintrag.id] === wert) {
                const { [eintrag.id]: _, ...rest } = jetzt.anzahl;
                jetzt.anzahl = rest;
              }
            },
          );
        }, ANZAHL_WARTEN_MS),
      );
    },
    [sofort, zeichne],
  );

  // Wer die Seite verlaesst, bevor die Pause um ist, verliert nichts.
  useEffect(() => {
    const offen = zeitgeber.current;
    // Der Ref selbst, nicht sein Inhalt: beim Verlassen zaehlt der neueste Wert.
    const stets = vorhaben;
    return () => {
      for (const [id, zeit] of offen) {
        window.clearTimeout(zeit);
        const wert = stets.current.anzahl[id];
        if (wert !== undefined) void api.aendereAnzahl(id, wert).catch(() => {});
      }
      offen.clear();
    };
  }, []);

  const entferne = useCallback(
    (eintrag: api.Eintrag) =>
      sofort(
        () => {
          vorhaben.current.entfernt = [...vorhaben.current.entfernt, eintrag.id];
        },
        () => api.entferneEintrag(eintrag.id),
        () => {
          vorhaben.current.entfernt = vorhaben.current.entfernt.filter(
            (i) => i !== eintrag.id,
          );
        },
      ),
    [sofort],
  );

  const entferneErledigte = useCallback(
    () =>
      sofort(
        () => {
          vorhaben.current.erledigteWeg = true;
        },
        api.entferneErledigte,
        () => {
          vorhaben.current.erledigteWeg = false;
        },
      ),
    [sofort],
  );

  /** true, wenn der Server den Eintrag angenommen hat. */
  const eintragen = useCallback(
    (text: string, anzahl: number) => {
      const vorlaeufig: api.Eintrag = {
        id: `neu-${nummer()}`,
        text,
        anzahl,
        erledigt: false,
      };
      let angelegt: api.Eintrag | null = null;
      const ohne = (id: string) => {
        vorhaben.current.neu = vorhaben.current.neu.filter((e) => e.id !== id);
      };
      return sofort(
        () => {
          vorhaben.current.neu = [...vorhaben.current.neu, vorlaeufig];
        },
        async () => {
          angelegt = await api.legeEintragAn(text, anzahl);
          // Gleich gegen den echten tauschen - sonst stuende er kurz doppelt
          // da, sobald der frische Stand ihn mitbringt.
          ohne(vorlaeufig.id);
          vorhaben.current.neu = [...vorhaben.current.neu, angelegt];
        },
        () => {
          ohne(vorlaeufig.id);
          if (angelegt) ohne(angelegt.id);
        },
      );
    },
    [sofort],
  );

  return {
    zustand,
    laden,
    abhaken,
    melden,
    aendereAnzahl,
    entferne,
    entferneErledigte,
    eintragen,
    aktionsfehler,
  };
}
