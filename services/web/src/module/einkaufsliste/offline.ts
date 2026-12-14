/**
 * Die Liste im Laden - auch ohne Netz.
 *
 * Beim Einkaufen bricht die Verbindung gern ab. Deshalb hebt die Seite den
 * zuletzt geladenen Stand (Liste, Angebote, Empfehlung) im Browser auf, und
 * zwar in IndexedDB statt in Cookies: Cookies gehen mit jeder Anfrage mit und
 * fassen nur ein paar Kilobyte - die Empfehlung allein ist größer.
 *
 * Offline geht, was man im Laden tut: ansehen, abhaken, als falsch melden.
 * Das landet in einer Warteschlange und wird gesendet, sobald wieder Netz da
 * ist - mit der Uhrzeit, zu der es gemacht wurde. Je Feld gewinnt die
 * jüngste Änderung, ein entfernter Eintrag gewinnt immer (das entscheidet
 * das Backend). Eintragen und Ändern brauchen eine Verbindung.
 *
 * Kein Service Worker: Der Tab muss offen bleiben. Abgelegt wird je
 * Benutzer, und gesendet wird nur unter demselben Benutzer - wer sich
 * abmeldet, behält seinen Stand bis zur nächsten Anmeldung.
 */
import { ApiError } from "../../api/client";
import type { Stand } from "./api";

export type Aktion =
  | {
      nr: string;
      art: "abhaken";
      id: string;
      erledigt: boolean;
      geaendert_am: string;
    }
  | {
      nr: string;
      art: "melden";
      begriff: string;
      produkt: string;
      kette: string;
    };

/** Ein Schlüssel-Wert-Speicher - im Browser IndexedDB, im Test eine Map. */
export interface Ablage {
  lies<T>(schluessel: string): Promise<T | undefined>;
  schreibe(schluessel: string, wert: unknown): Promise<void>;
}

export function speicherAblage(): Ablage {
  const werte = new Map<string, unknown>();
  return {
    lies: <T>(schluessel: string) =>
      Promise.resolve(werte.get(schluessel) as T | undefined),
    schreibe: (schluessel, wert) => {
      // Wie IndexedDB eine Kopie - sonst änderte der Aufrufer den Speicher mit.
      werte.set(schluessel, structuredClone(wert));
      return Promise.resolve();
    },
  };
}

/* v8 ignore start - IndexedDB gibt es in jsdom nicht; die Logik darüber
   prüfen die Tests mit speicherAblage(). */
function anfrageAlsPromise<T>(anfrage: IDBRequest<T>): Promise<T> {
  return new Promise((erfuellt, abgelehnt) => {
    anfrage.onsuccess = () => erfuellt(anfrage.result);
    anfrage.onerror = () => abgelehnt(anfrage.error ?? new Error("IndexedDB-Fehler"));
  });
}

export function idbAblage(name = "homepi-einkaufsliste"): Ablage {
  if (typeof indexedDB === "undefined") return speicherAblage();
  const TABELLE = "ablage";
  let offen: Promise<IDBDatabase> | null = null;
  function datenbank(): Promise<IDBDatabase> {
    offen ??= new Promise((erfuellt, abgelehnt) => {
      const anfrage = indexedDB.open(name, 1);
      anfrage.onupgradeneeded = () => anfrage.result.createObjectStore(TABELLE);
      anfrage.onsuccess = () => erfuellt(anfrage.result);
      anfrage.onerror = () =>
        abgelehnt(anfrage.error ?? new Error("IndexedDB nicht verfügbar"));
    });
    return offen;
  }
  return {
    async lies<T>(schluessel: string) {
      const db = await datenbank();
      const tabelle = db.transaction(TABELLE, "readonly").objectStore(TABELLE);
      return (await anfrageAlsPromise(tabelle.get(schluessel))) as T | undefined;
    },
    async schreibe(schluessel, wert) {
      const db = await datenbank();
      const tabelle = db.transaction(TABELLE, "readwrite").objectStore(TABELLE);
      await anfrageAlsPromise(tabelle.put(wert, schluessel));
    },
  };
}
/* v8 ignore stop */

export interface Gespeichert {
  stand: Stand;
  /** Wann dieser Stand vom Server kam. */
  geholt_am: string;
}

/** Was ein Benutzer abgelegt hat. Ein anderer Benutzer sieht es nicht. */
export function fach(ablage: Ablage, benutzer: string) {
  const standSchluessel = `${benutzer}:stand`;
  const schlangeSchluessel = `${benutzer}:warteschlange`;

  async function warteschlange(): Promise<Aktion[]> {
    return (await ablage.lies<Aktion[]>(schlangeSchluessel)) ?? [];
  }

  return {
    ladeStand: () => ablage.lies<Gespeichert>(standSchluessel),
    merkeStand: (stand: Stand, jetzt: Date) =>
      ablage.schreibe(standSchluessel, { stand, geholt_am: jetzt.toISOString() }),
    warteschlange,
    /** Reiht ein. Zweimal derselbe Eintrag abgehakt: nur das Letzte zählt. */
    async reiheEin(aktion: Aktion): Promise<Aktion[]> {
      const alt = await warteschlange();
      const neu = [
        ...alt.filter(
          (a) =>
            !(aktion.art === "abhaken" && a.art === "abhaken" && a.id === aktion.id) &&
            !(
              aktion.art === "melden" &&
              a.art === "melden" &&
              a.begriff === aktion.begriff &&
              a.produkt === aktion.produkt
            ),
        ),
        aktion,
      ];
      await ablage.schreibe(schlangeSchluessel, neu);
      return neu;
    },
    async entferne(nummern: readonly string[]): Promise<Aktion[]> {
      const rest = (await warteschlange()).filter((a) => !nummern.includes(a.nr));
      await ablage.schreibe(schlangeSchluessel, rest);
      return rest;
    },
  };
}

export type Fach = ReturnType<typeof fach>;

function gleich(a: string, b: string): boolean {
  return a.trim().toLowerCase() === b.trim().toLowerCase();
}

/**
 * Der Stand, wie er nach den wartenden Aktionen aussieht.
 *
 * Die Empfehlung selbst rechnet nur der Server: Offline Abgehaktes steht
 * durchgestrichen in der Liste, zählt in der Empfehlung aber erst nach dem
 * nächsten Laden nicht mehr mit.
 */
export function mitWarteschlange(stand: Stand, aktionen: readonly Aktion[]): Stand {
  if (aktionen.length === 0) return stand;
  const erledigt = new Map<string, boolean>();
  const gemeldet: { begriff: string; produkt: string }[] = [];
  for (const aktion of aktionen) {
    if (aktion.art === "abhaken") erledigt.set(aktion.id, aktion.erledigt);
    else gemeldet.push(aktion);
  }
  let neueMeldungen = 0;
  const istGemeldet = (begriff: string, produkt: string) =>
    gemeldet.some((m) => gleich(m.begriff, begriff) && gleich(m.produkt, produkt));
  const wertung = (w: Stand["empfehlung"]["rangliste"][number]) => ({
    ...w,
    treffer: w.treffer.map((t) => {
      if (t.gemeldet || !istGemeldet(t.begriff, t.angebot.titel)) return t;
      return { ...t, gemeldet: true };
    }),
  });
  for (const m of gemeldet) {
    const schonDa = [
      ...stand.empfehlung.rangliste,
      ...stand.empfehlung.ohne_rangliste,
    ].some((w) =>
      w.treffer.some(
        (t) =>
          t.gemeldet &&
          gleich(t.begriff, m.begriff) &&
          gleich(t.angebot.titel, m.produkt),
      ),
    );
    if (!schonDa) neueMeldungen += 1;
  }
  return {
    ...stand,
    eintraege: stand.eintraege.map((e) =>
      erledigt.has(e.id) ? { ...e, erledigt: erledigt.get(e.id) ?? e.erledigt } : e,
    ),
    empfehlung: {
      ...stand.empfehlung,
      rangliste: stand.empfehlung.rangliste.map(wertung),
      ohne_rangliste: stand.empfehlung.ohne_rangliste.map(wertung),
    },
    offene_meldungen: stand.offene_meldungen + neueMeldungen,
  };
}

/**
 * Kam die Anfrage gar nicht an? Dann ist man offline - und die Aktion
 * bleibt in der Schlange.
 *
 * `fetch` wirft ohne Netz einen TypeError. 502 bis 504 kommen vom Proxy
 * davor, wenn der Pi gerade nicht erreichbar ist: auch das ist "kein Netz"
 * und kein Urteil über die Aktion.
 */
export function istVerbindungsfehler(fehler: unknown): boolean {
  if (fehler instanceof ApiError) return fehler.status >= 502 && fehler.status <= 504;
  return fehler instanceof TypeError;
}

export interface Sendeergebnis {
  gesendet: string[];
  /** Vom Server abgelehnt - etwa ein Eintrag, den jemand entfernt hat. */
  verworfen: string[];
  /** Abgebrochen, weil keine Verbindung da ist. */
  offline: boolean;
}

/** Sendet der Reihe nach, bis die Verbindung fehlt. */
export async function sende(
  aktionen: readonly Aktion[],
  senden: (aktion: Aktion) => Promise<unknown>,
): Promise<Sendeergebnis> {
  const ergebnis: Sendeergebnis = { gesendet: [], verworfen: [], offline: false };
  for (const aktion of aktionen) {
    try {
      await senden(aktion);
      ergebnis.gesendet.push(aktion.nr);
    } catch (fehler) {
      if (istVerbindungsfehler(fehler)) {
        ergebnis.offline = true;
        break;
      }
      // Ein Eintrag, der inzwischen entfernt wurde (404): Entfernen gewinnt.
      // Andere Ablehnungen wiederholt man ebenso wenig - sie kämen wieder.
      ergebnis.verworfen.push(aktion.nr);
    }
  }
  return ergebnis;
}
