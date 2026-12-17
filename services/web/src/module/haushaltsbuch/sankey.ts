import type { Flussbild, Knoten } from "./api";
import { alsZahl } from "./geld";

/**
 * Aus einem gerichteten Graphen werden Bänder.
 *
 * Die Fachlichkeit steckt nicht hier: *welcher* Knoten in welcher Spalte und
 * an welcher Stelle darin steht, hat das Backend entschieden
 * (dienst.flussbild). Dieses Modul macht daraus Pixel — und sonst nichts.
 * Deshalb ist es eine reine Funktion und lässt sich ohne DOM prüfen.
 *
 * Es verlässt sich auf die Form, die das Backend zusagt: links laufen alle
 * Einnahmen in EINE Summe, und rechts davon hat jeder Knoten genau eine
 * Quelle. Rechts der Summe steht also ein Baum, und ein Baum lässt sich
 * immer ohne Kreuzung zeichnen: Jeder Ast bekommt seinen eigenen Streifen.
 *
 * Keine Bibliothek: d3-sankey wären 40 kB für eine Rechnung, die in hundert
 * Zeilen passt, solange die Ebenen schon feststehen. Auf einem Pi, der sein
 * Frontend selbst ausliefert, ist das ein Argument.
 */

/** Abstand zwischen einem Balken und seiner Beschriftung. */
const TEXT_ABSTAND = 6;
/** Damit ein Betrag von 2 € nicht zu einer unsichtbaren Linie wird. */
const MINDESTHOEHE = 2;
/** Luft zwischen zwei Nachbarn derselben Spalte. */
const LUECKE = 3;
/** Mehr Luft zwischen zwei Ästen: So liest man, welche Posten zusammengehören. */
const ASTLUECKE = 14;
/** So viel nimmt der Betrag neben einem Namen ein, wenn beide in einer Zeile stehen. */
const BETRAG_BREITE = 70;
/** Darunter bekommt ein Kategoriename eine eigene Zeile über seinem Betrag. */
const ZEILE_BREITE = 180;
/** Ab hier passen Name und Betrag nebeneinander. */
const ENG_UNTER = 640;

/** Wie breit ein Text gezeichnet wird, in Pixeln. */
export type Textmass = (text: string) => number;
/** Ohne Browser gibt es nichts zu messen: ein Zeichen bei 11 px, eher zu breit. */
const geschaetzt: Textmass = (text) => text.length * 6.2;

interface Mass {
  /** Name und Betrag stehen untereinander statt nebeneinander. */
  eng: boolean;
  balken: number;
  /** Was eine Beschriftung an Höhe braucht, egal wie klein ihr Balken ist. */
  zeile: number;
  /** Wie hoch die Summe gezeichnet wird. Daraus folgt der Maßstab aller Spalten. */
  summe: number;
  /** Platz über der Summe für ihre Beschriftung. */
  kopf: number;
  /** Linke Kante je Spalte. */
  x: [number, number, number, number];
}

/**
 * Wo die Spalten stehen.
 *
 * Breit haben die Einnahmen ihren Namen links neben sich. Schmal gibt es
 * dafür keinen Rand: Dort stehen alle Namen rechts vom Balken, und die
 * Spalten rücken so zusammen, dass Kategorien und Posten den Platz bekommen.
 */
function massFuer(breite: number): Mass {
  if (breite < ENG_UNTER) {
    return {
      eng: true,
      balken: 8,
      zeile: 28,
      summe: 280,
      kopf: 34,
      x: [0, breite * 0.27, breite * 0.39, breite * 0.69],
    };
  }

  const balken = 12;
  const links = Math.min(190, Math.max(170, breite * 0.2));
  const rechts = Math.min(250, breite * 0.26);
  const schritt = (breite - links - rechts - balken) / 3;
  return {
    eng: false,
    balken,
    zeile: 16,
    summe: Math.min(520, Math.max(320, breite * 0.33)),
    kopf: 34,
    x: [links, links + schritt, links + 2 * schritt, links + 3 * schritt],
  };
}

export interface Platz {
  id: string;
  knoten: Knoten;
  x: number;
  y: number;
  hoehe: number;
  wert: number;
  text: Beschriftung;
}

export interface Beschriftung {
  /** Der Name, gekürzt auf das, was hier Platz hat. */
  name: string;
  x: number;
  y: number;
  anker: "start" | "middle" | "end";
  /** Betrag unter dem Namen statt daneben. */
  zweizeilig: boolean;
}

export interface Band {
  id: string;
  pfad: string;
  wert: number;
  von: Knoten;
  nach: Knoten;
  /** Wo das Band seinen Knoten verlässt und den nächsten trifft. */
  vonY: number;
  vonDicke: number;
  nachY: number;
  nachDicke: number;
}

export interface Aufbau {
  plaetze: Platz[];
  baender: Band[];
  breite: number;
  hoehe: number;
  balken: number;
}

interface Lage {
  y: number;
  hoehe: number;
}

export function baueFlussbild(
  bild: Flussbild,
  breite: number,
  textbreite: Textmass = geschaetzt,
): Aufbau {
  const summe = bild.knoten.find((k) => k.ebene === 1);
  if (!summe) return { plaetze: [], baender: [], breite: 0, hoehe: 0, balken: 0 };

  const mass = massFuer(breite);
  const nachId = new Map(bild.knoten.map((k) => [k.id, k]));
  const fluesse = bild.fluesse.filter((f) => nachId.has(f.von) && nachId.has(f.nach));

  // Ein gemeinsamer Maßstab für alle Spalten: unterschiedliche wären bequemer
  // zu stapeln, würden aber aus gleich hohen Bändern verschiedene Beträge
  // machen - und damit genau die Aussage zerstören, für die man ein Sankey
  // überhaupt zeichnet.
  const massstab = mass.summe / (alsZahl(summe.betrag) || 1);
  const hoeheVon = (k: Knoten) => Math.max(MINDESTHOEHE, alsZahl(k.betrag) * massstab);

  const lage = new Map<string, Lage>();
  stelleBaum(summe, bild, fluesse, nachId, hoeheVon, mass, lage);
  // Schmal ist das Bild viele Bildschirme hoch. Mittig stünden Einnahmen und
  // Summe dann weit unten, und wer es öffnet, sähe zuerst nur Posten.
  if (mass.eng) lage.set(summe.id, { y: 0, hoehe: hoeheVon(summe) });
  stelleEinnahmen(summe, bild, hoeheVon, mass, lage);

  // Die Summe ist mittig ausgerichtet; was darüber hinausragt, schiebt das
  // ganze Bild nach unten statt aus ihm heraus.
  const kopf = kopfkante(bild, summe, lage) - mass.kopf;
  const versatz = -Math.min(kopf, ...[...lage.values()].map((l) => l.y));
  for (const eine of lage.values()) eine.y += versatz;

  const plaetze = bild.knoten.flatMap((knoten): Platz[] => {
    const eine = lage.get(knoten.id);
    if (!eine) return [];
    const x = mass.x[knoten.ebene as 0 | 1 | 2 | 3];
    return [
      {
        id: knoten.id,
        knoten,
        x,
        ...eine,
        wert: alsZahl(knoten.betrag),
        text: beschrifte(knoten, x, eine, mass, breite, kopf + versatz, textbreite),
      },
    ];
  });

  const hoehe = Math.max(
    ...plaetze.map((p) =>
      Math.max(
        p.y + p.hoehe,
        p.y + p.hoehe / 2 + (p.knoten.ebene === 1 ? 0 : mass.zeile / 2),
      ),
    ),
  );
  return {
    plaetze,
    baender: baueBaender(fluesse, plaetze, mass),
    breite,
    hoehe,
    balken: mass.balken,
  };
}

/**
 * Die Summe und alles rechts von ihr.
 *
 * Von den Blättern her: Jeder Posten bekommt seinen Streifen - mindestens so
 * hoch wie eine Beschriftung -, und jeder Knoten davor stellt sich auf die
 * Mitte seiner Nachfolger. So laufen die Bänder fast waagerecht, und der
 * Streifen eines Astes überschneidet nie den eines anderen.
 */
function stelleBaum(
  summe: Knoten,
  bild: Flussbild,
  fluesse: Flussbild["fluesse"],
  nachId: Map<string, Knoten>,
  hoeheVon: (k: Knoten) => number,
  mass: Mass,
  lage: Map<string, Lage>,
): void {
  // In der Reihenfolge der Knotenliste, nicht in der der Flüsse: Erstere
  // sagt das Backend zu.
  const rang = new Map(bild.knoten.map((k, i) => [k.id, i]));
  const nachfolger = (knoten: Knoten) =>
    fluesse
      .filter((f) => f.von === knoten.id)
      .sort((a, b) => (rang.get(a.nach) ?? 0) - (rang.get(b.nach) ?? 0))
      .flatMap((f) => nachId.get(f.nach) ?? []);

  let zeiger = 0;
  const stelle = (knoten: Knoten): Lage => {
    const hoehe = hoeheVon(knoten);
    const folgende = nachfolger(knoten).map((k) => {
      const kind = stelle(k);
      // Zwischen Ästen mehr Luft als zwischen den Posten eines Astes.
      if (k.ebene === 2) zeiger += ASTLUECKE - LUECKE;
      return kind;
    });

    const erster = folgende[0];
    const letzter = folgende[folgende.length - 1];
    let eine: Lage;
    if (erster && letzter) {
      eine = { y: (erster.y + letzter.y + letzter.hoehe) / 2 - hoehe / 2, hoehe };
    } else {
      const streifen = Math.max(hoehe, mass.zeile);
      eine = { y: zeiger + (streifen - hoehe) / 2, hoehe };
      zeiger += streifen + LUECKE;
    }
    lage.set(knoten.id, eine);
    return eine;
  };
  stelle(summe);
}

/** Die Einnahmen, als Stapel vor ihrer Summe - mittig, schmal oben bündig. */
function stelleEinnahmen(
  summe: Knoten,
  bild: Flussbild,
  hoeheVon: (k: Knoten) => number,
  mass: Mass,
  lage: Map<string, Lage>,
): void {
  const quellen = bild.knoten.filter((k) => k.ebene === 0);
  const streifen = quellen.map((k) => Math.max(hoeheVon(k), mass.zeile));
  const gesamt = streifen.reduce((a, b) => a + b, 0) + (quellen.length - 1) * LUECKE;
  const ziel = lage.get(summe.id) ?? { y: 0, hoehe: 0 };

  let y = mass.eng ? ziel.y : ziel.y + ziel.hoehe / 2 - gesamt / 2;
  quellen.forEach((knoten, i) => {
    const hoehe = hoeheVon(knoten);
    const platz = streifen[i] ?? hoehe;
    lage.set(knoten.id, { y: y + (platz - hoehe) / 2, hoehe });
    y += platz + LUECKE;
  });
}

/** Die Oberkante von Summe und Einnahmen - darüber steht, was die Summe ist. */
function kopfkante(bild: Flussbild, summe: Knoten, lage: Map<string, Lage>): number {
  return Math.min(
    ...bild.knoten
      .filter((k) => k.ebene === 0 || k.id === summe.id)
      .map((k) => lage.get(k.id)?.y ?? Infinity),
  );
}

function beschrifte(
  knoten: Knoten,
  x: number,
  lage: Lage,
  mass: Mass,
  breite: number,
  kopf: number,
  textbreite: Textmass,
): Beschriftung {
  if (knoten.ebene === 1) {
    return {
      name: knoten.beschriftung,
      x: x + mass.balken / 2,
      y: kopf + 12,
      anker: "middle",
      zweizeilig: true,
    };
  }

  const y = lage.y + lage.hoehe / 2;
  if (knoten.ebene === 0 && !mass.eng) {
    return {
      name: kuerze(knoten.beschriftung, x - TEXT_ABSTAND - BETRAG_BREITE, textbreite),
      x: x - TEXT_ABSTAND,
      y,
      anker: "end",
      zweizeilig: false,
    };
  }

  const links = x + mass.balken + (mass.eng ? TEXT_ABSTAND / 2 : TEXT_ABSTAND);
  const rechts = mass.x[knoten.ebene + 1] ?? breite;
  // Am Tablet reicht die Höhe für eine Zeile, aber zwischen Kategorie und
  // Posten nicht die Breite für Name und Betrag nebeneinander.
  const zweizeilig = mass.eng || (knoten.ebene === 2 && rechts - links < ZEILE_BREITE);
  return {
    name: kuerze(
      knoten.beschriftung,
      rechts - links - (zweizeilig ? 0 : BETRAG_BREITE),
      textbreite,
    ),
    x: links,
    y,
    anker: "start",
    zweizeilig,
  };
}

/**
 * Lieber ein gekürzter Name als einer, der über den nächsten Balken läuft.
 *
 * Eine Klammer am Ende bleibt stehen: Das Backend hängt dort an, wem ein
 * doppelter Name gehört, und "Gehaltsz…" zweimal untereinander sagt nichts.
 */
function kuerze(name: string, platz: number, textbreite: Textmass): string {
  if (textbreite(name) <= platz) return name;

  const ende = / \([^()]+\)$/.exec(name)?.[0] ?? "";
  let anfang = name.slice(0, name.length - ende.length);
  const gekuerzt = () => `${anfang.trimEnd()}…${ende}`;
  while (anfang.length > 3 && textbreite(gekuerzt()) > platz)
    anfang = anfang.slice(0, -1);
  return gekuerzt();
}

function baueBaender(
  fluesse: Flussbild["fluesse"],
  plaetze: Platz[],
  mass: Mass,
): Band[] {
  const nachId = new Map(plaetze.map((p) => [p.id, p]));
  // Je Knoten wandert ein Zeiger von oben nach unten durch seine Kante -
  // einmal für das, was hineinfließt, einmal für das, was herausgeht.
  const abgang = new Map<string, number>();
  const zugang = new Map<string, number>();

  return fluesse
    .flatMap((fluss) => {
      const von = nachId.get(fluss.von);
      const nach = nachId.get(fluss.nach);
      return von && nach ? [{ wert: alsZahl(fluss.betrag), von, nach }] : [];
    })
    .sort(
      (a, b) =>
        a.von.knoten.ebene - b.von.knoten.ebene ||
        a.von.y - b.von.y ||
        a.nach.y - b.nach.y,
    )
    .map(({ wert, von, nach }) => {
      // Anteilig an der Kante, ohne Mindestdicke: Sonst wären zwölf Bänder
      // von je 1 € zusammen dicker als die Kategorie, aus der sie kommen.
      const vonDicke = (wert / (von.wert || wert || 1)) * von.hoehe;
      const nachDicke = (wert / (nach.wert || wert || 1)) * nach.hoehe;
      const vonY = von.y + (abgang.get(von.id) ?? 0);
      const nachY = nach.y + (zugang.get(nach.id) ?? 0);
      abgang.set(von.id, (abgang.get(von.id) ?? 0) + vonDicke);
      zugang.set(nach.id, (zugang.get(nach.id) ?? 0) + nachDicke);

      return {
        id: `${von.id}->${nach.id}`,
        pfad: bandpfad(
          von.x + mass.balken,
          vonY,
          vonY + vonDicke,
          nach.x,
          nachY,
          nachY + nachDicke,
        ),
        wert,
        von: von.knoten,
        nach: nach.knoten,
        vonY,
        vonDicke,
        nachY,
        nachDicke,
      };
    });
}

function bandpfad(
  x0: number,
  oben0: number,
  unten0: number,
  x1: number,
  oben1: number,
  unten1: number,
): string {
  // Die Kontrollpunkte liegen auf halber Strecke: so verlässt das Band seinen
  // Knoten waagerecht und trifft den nächsten ebenso - der Knick, an dem das
  // Auge hängen bleibt, entsteht gar nicht erst.
  const mitte = (x0 + x1) / 2;
  return [
    `M${x0},${oben0}`,
    `C${mitte},${oben0} ${mitte},${oben1} ${x1},${oben1}`,
    `L${x1},${unten1}`,
    `C${mitte},${unten1} ${mitte},${unten0} ${x0},${unten0}`,
    "Z",
  ].join(" ");
}
