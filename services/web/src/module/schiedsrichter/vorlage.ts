/**
 * Vom Spiel zur ersten Fassung der Quittung - und kleine Anzeigehilfen.
 *
 * Hier wird nichts gerechnet. Die Rechnung steht im Backend (`dienst.py`);
 * hier entsteht nur, was als Vorgabe in den Feldern steht.
 */
import type {
  Kopf,
  PersonEingabe,
  QuittungEingabe,
  Rolle,
  Spiel,
  Strecke,
  Verkehrsmittel,
  Vorgaben,
} from "./api";

export const ROLLENNAME: Record<Rolle, string> = {
  SR: "Schiedsrichter",
  SRA1: "Assistent 1",
  SRA2: "Assistent 2",
};

/** 2026-12-06 -> 06.12.2026 */
export function datumDeutsch(iso: string): string {
  const [jahr, monat, tag] = iso.split("-");
  return `${tag}.${monat}.${jahr}`;
}

const WOCHENTAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

export function wochentag(iso: string): string {
  return WOCHENTAG[new Date(`${iso}T12:00:00`).getDay()] ?? "";
}

/** "12.30" -> "12,30 €" */
export function euro(betrag: string): string {
  const zahl = Number(betrag);
  if (!Number.isFinite(zahl)) return "–";
  return `${zahl.toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
}

/** Eingabe mit Komma -> Text für das Backend ("12,5" -> "12.5"). Leer ist 0. */
export function zahl(eingabe: string): string {
  const sauber = eingabe.trim().replace(/\s/g, "").replace(",", ".");
  return sauber === "" ? "0" : sauber;
}

/** Für die Anzeige im Feld: "12.50" -> "12,50", "21" -> "21". */
export function feldwert(wert: string | null | undefined): string {
  if (wert === null || wert === undefined) return "";
  return wert.replace(".", ",");
}

export function wohnort(plz: string, ort: string): string {
  return [plz.trim(), ort.trim()].filter(Boolean).join(" ");
}

export function kopfAus(spiel: Spiel, vorgaben: Vorgaben): Kopf {
  return {
    datum: spiel.datum,
    spielort: spiel.spielstaette.name,
    heim: spiel.heim,
    gast: spiel.gast,
    ort_und_datum: vorgaben.ort_und_datum,
  };
}

function spesenFuer(rolle: Rolle, vorgaben: Vorgaben): string {
  if (!vorgaben.spesen) return "0";
  return rolle === "SR" ? vorgaben.spesen.sr : vorgaben.spesen.sra;
}

/** Die erste Fassung je Person: Name und Anschrift aus DFBnet, Verkehrsmittel
 *  nach Spielklasse, Spesen nach Tabelle. Strecken kommen später dazu. */
export function personenAus(spiel: Spiel, vorgaben: Vorgaben): PersonEingabe[] {
  const mittel: Verkehrsmittel = vorgaben.km_abrechnung ? "kfz" : "oepnv";
  return spiel.gespann.map((p) => ({
    rolle: p.rolle,
    name: p.name,
    strasse: p.strasse,
    wohnort: wohnort(p.plz, p.ort),
    verkehrsmittel: mittel,
    oepnv_betrag: "0",
    oepnv_text: "",
    km_selbst: "0",
    mitfahrt_bei: null,
    km_mit: "0",
    fahrtkosten_von_hand: null,
    spesen: spesenFuer(p.rolle, vorgaben),
  }));
}

/** Gerechnete Strecken eintragen - aber nur, wo noch nichts von Hand steht.
 *  Wer schneller tippt, als die Strecken kommen, verliert nichts. */
export function mitStrecken(
  personen: PersonEingabe[],
  strecken: Strecke[],
  geaendert: ReadonlySet<string>,
): PersonEingabe[] {
  return personen.map((p) => {
    const s = strecken.find((x) => x.rolle === p.rolle);
    if (!s) return p;
    const neu = { ...p };
    if (s.km !== null && !geaendert.has(`${p.rolle}.km_selbst`)) neu.km_selbst = s.km;
    if (s.km !== null && !geaendert.has(`${p.rolle}.km_mit`)) neu.km_mit = s.km;
    if (s.oepnv && !geaendert.has(`${p.rolle}.oepnv_betrag`)) {
      neu.oepnv_betrag = s.oepnv.betrag;
      neu.oepnv_text = s.oepnv.text;
    }
    return neu;
  });
}

/** Wer als Fahrer in Frage kommt: alle anderen, die selbst fahren. */
export function moeglicheFahrer(personen: PersonEingabe[], rolle: Rolle): Rolle[] {
  return personen
    .filter(
      (p) =>
        p.rolle !== rolle &&
        (p.verkehrsmittel === "kfz" ||
          (p.verkehrsmittel === "mitfahrer" && Number(p.km_selbst) > 0)),
    )
    .map((p) => p.rolle);
}

/** Jeder Mitfahrer braucht einen Fahrer, der auch fährt. Wer keinen (mehr)
 *  hat, bekommt den ersten, der in Frage kommt - so zeigt die Auswahl nie
 *  etwas anderes, als gerechnet wird. */
export function zuordnen(personen: PersonEingabe[]): PersonEingabe[] {
  return personen.map((p) => {
    if (p.verkehrsmittel !== "mitfahrer") return p;
    const fahrer = moeglicheFahrer(personen, p.rolle);
    if (p.mitfahrt_bei && fahrer.includes(p.mitfahrt_bei)) return p;
    return { ...p, mitfahrt_bei: fahrer[0] ?? null };
  });
}

/** Verkehrsmittel wechseln. Beim Wechsel zu "Mitfahrer" gleich den ersten
 *  Fahrer wählen und dessen Strecke übernehmen - das ist der häufige Fall. */
export function wechsle(
  personen: PersonEingabe[],
  rolle: Rolle,
  mittel: Verkehrsmittel,
  km: string | null = null,
): PersonEingabe[] {
  const neu = personen.map((p) => {
    if (p.rolle !== rolle) return p;
    if (mittel === "kfz") {
      const eigene = Number(p.km_selbst) > 0 ? p.km_selbst : (km ?? p.km_selbst);
      return { ...p, verkehrsmittel: mittel, mitfahrt_bei: null, km_selbst: eigene };
    }
    if (mittel === "oepnv") return { ...p, verkehrsmittel: mittel, mitfahrt_bei: null };
    const fahrer = moeglicheFahrer(personen, rolle)[0] ?? null;
    return { ...p, verkehrsmittel: mittel, mitfahrt_bei: fahrer, km_selbst: "0" };
  });
  return zuordnen(neu);
}

export function eingabe(
  kopf: Kopf,
  saetze: QuittungEingabe["saetze"],
  personen: PersonEingabe[],
): QuittungEingabe {
  return {
    kopf,
    saetze: {
      fahrer_km: zahl(saetze.fahrer_km),
      mitfahrer_km: zahl(saetze.mitfahrer_km),
    },
    personen: personen.map((p) => ({
      ...p,
      oepnv_betrag: zahl(p.oepnv_betrag),
      km_selbst: zahl(p.km_selbst),
      km_mit: zahl(p.km_mit),
      spesen: zahl(p.spesen),
      fahrtkosten_von_hand:
        p.fahrtkosten_von_hand === null ? null : zahl(p.fahrtkosten_von_hand),
    })),
  };
}

/** "vor 5 Minuten", "gestern 18:20" - wann die Liste zuletzt geholt wurde. */
export function wannGeholt(iso: string, jetzt: Date = new Date()): string {
  const damals = new Date(iso);
  const minuten = Math.round((jetzt.getTime() - damals.getTime()) / 60000);
  if (minuten < 1) return "gerade eben";
  if (minuten < 60) return `vor ${minuten} Min.`;
  const uhr = damals.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const tage = Math.floor(
    (new Date(jetzt.toDateString()).getTime() -
      new Date(damals.toDateString()).getTime()) /
      86400000,
  );
  if (tage === 0) return `heute ${uhr}`;
  if (tage === 1) return `gestern ${uhr}`;
  return `${damals.toLocaleDateString("de-DE")} ${uhr}`;
}
