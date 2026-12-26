import { Karte } from "../karten/Karte";
import { Farbkarte } from "../farbkarten/Farbkarte";
import { figurZeichen } from "../schach/figuren";
import stil from "./Bilder.module.css";

/*
 * Bausteine der Bildanleitung. Alles hier zeigt nur - nichts lässt sich
 * antippen, und jedes Bild trägt eine Beschreibung zum Vorlesen.
 */

/** Welche Zeichen in den Zeilen eines Bretts Figuren sind. */
type Figuren = "schach" | "steine";

/** Wie die Felder aussehen. */
type Art = "felder" | "schach" | "schnitt" | "mulden";

const SCHACH = "KQRBNPkqrbnp";

interface Zelle {
  text?: string;
  figur?: "weiss" | "schwarz" | "a" | "b";
  krone?: boolean;
  block?: boolean;
  verdeckt?: boolean;
  punkt?: boolean;
  leer?: boolean;
}

/**
 * Ein Zeichen der Zeilen:
 * - `.` freies Feld, ` ` gar kein Feld (Lücke), `+` Punkt (Mühle)
 * - `#` belegt (Schiff, gesperrt), `?` verdeckt
 * - bei `schach`: KQRBNP weiß, kqrbnp schwarz
 * - bei `steine`: w weiß, s schwarz, a und b die Spielerfarben,
 *   W S A B dasselbe mit Krone
 * - alles andere steht als Text im Feld
 */
function lies(zeichen: string, figuren: Figuren): Zelle {
  if (zeichen === ".") return {};
  if (zeichen === " ") return { leer: true };
  if (zeichen === "+") return { punkt: true };
  if (zeichen === "#") return { block: true };
  if (zeichen === "?") return { verdeckt: true };
  if (figuren === "schach" && zeichen.length === 1 && SCHACH.includes(zeichen)) {
    const weiss = zeichen === zeichen.toUpperCase();
    return {
      figur: weiss ? "weiss" : "schwarz",
      text: figurZeichen(`w${zeichen.toUpperCase()}`),
    };
  }
  if (figuren === "steine") {
    const stein = { w: "weiss", s: "schwarz", a: "a", b: "b" } as const;
    const klein = zeichen.toLowerCase() as keyof typeof stein;
    if (zeichen.length === 1 && klein in stein) {
      return { figur: stein[klein], krone: zeichen !== klein };
    }
  }
  return { text: zeichen };
}

const MARKE: Record<string, string> = {
  o: "ziel",
  x: "schlag",
  "*": "hervor",
  "~": "weg",
};

function zellen(zeile: string | string[]): string[] {
  return typeof zeile === "string" ? [...zeile] : zeile;
}

/**
 * Ein Brett als Bild. `zeilen` von oben nach unten, je Zeichen ein Feld;
 * `marken` darüber gelegt in derselben Form: `o` ein erlaubtes Ziel, `x`
 * wird geschlagen, `*` hervorgehoben, `~` ein Weg.
 */
export function Brett({
  beschreibung,
  zeilen,
  marken,
  figuren = "steine",
  art = "felder",
  versatz = false,
  dunkelZuerst = false,
}: {
  beschreibung: string;
  zeilen: (string | string[])[];
  marken?: string[];
  figuren?: Figuren;
  art?: Art;
  /** Jede Zeile ein halbes Feld weiter rechts - für Sechseck-Bretter. */
  versatz?: boolean;
  /** Beim Schachbrett: Ist das Feld oben links dunkel? (Bei Ausschnitten.) */
  dunkelZuerst?: boolean;
}) {
  const raster = zeilen.map(zellen);
  const breite = raster[0]?.length ?? 0;
  if (raster.some((z) => z.length !== breite)) {
    throw new Error(`Brett „${beschreibung}“: Die Zeilen müssen gleich lang sein.`);
  }
  if (
    marken &&
    (marken.length !== raster.length || marken.some((m) => m.length !== breite))
  ) {
    throw new Error(`Brett „${beschreibung}“: Marken und Zeilen passen nicht zusammen.`);
  }
  return (
    <span
      className={stil.brett}
      data-art={art}
      data-versatz={versatz || undefined}
      role="img"
      aria-label={beschreibung}
      style={{ "--spalten": breite } as React.CSSProperties}
    >
      {raster.map((zeile, y) => (
        <span
          key={y}
          className={stil.zeile}
          style={versatz ? ({ "--versatz": y } as React.CSSProperties) : undefined}
        >
          {zeile.map((zeichen, x) => {
            const z = lies(zeichen, figuren);
            const marke = MARKE[marken?.[y]?.[x] ?? ""];
            return (
              <span
                key={x}
                className={stil.feld}
                aria-hidden="true"
                data-leer={z.leer || undefined}
                data-hell={
                  art === "schach" && (x + y + (dunkelZuerst ? 1 : 0)) % 2 === 0
                    ? true
                    : undefined
                }
                data-figur={z.figur}
                data-krone={z.krone || undefined}
                data-block={z.block || undefined}
                data-verdeckt={z.verdeckt || undefined}
                data-punkt={z.punkt || undefined}
                data-ziel={marke === "ziel" || undefined}
                data-schlag={marke === "schlag" || undefined}
                data-hervor={marke === "hervor" || undefined}
                data-weg={marke === "weg" || undefined}
              >
                {z.figur && figuren === "steine" ? (
                  <span className={stil.stein}>{z.krone ? "♛\uFE0E" : ""}</span>
                ) : (
                  z.text
                )}
              </span>
            );
          })}
        </span>
      ))}
    </span>
  );
}

/** Spielkarten nebeneinander - `null` ist eine verdeckte. */
export function Karten({ karten }: { karten: (string | null)[] }) {
  return (
    <span className={stil.reihe}>
      {karten.map((k, i) => (
        <Karte key={i} karte={k} groesse="sm" />
      ))}
    </span>
  );
}

/** Farbkarten nebeneinander - `null` ist eine verdeckte. */
export function Farbkarten({ karten }: { karten: (string | null)[] }) {
  return (
    <span className={stil.reihe}>
      {karten.map((k, i) => (
        <Farbkarte key={i} karte={k} groesse="sm" />
      ))}
    </span>
  );
}

const AUGEN = ["", "⚀", "⚁", "⚂", "⚃", "⚄", "⚅"];

/** Würfel; die gehaltenen sind markiert. */
export function Wuerfel({
  augen,
  gehalten = [],
}: {
  augen: number[];
  gehalten?: number[];
}) {
  const name = augen
    .map((a, i) => (gehalten.includes(i) ? `${a} (gehalten)` : String(a)))
    .join(", ");
  return (
    <span className={stil.reihe} role="img" aria-label={`Würfel: ${name}`}>
      {augen.map((a, i) => (
        <span
          key={i}
          className={stil.wuerfel}
          data-gehalten={gehalten.includes(i) || undefined}
          aria-hidden="true"
        >
          {`${AUGEN[a] ?? "?"}\uFE0E`}
        </span>
      ))}
    </span>
  );
}

const WERTUNG: Record<string, string> = { g: "grün", y: "gelb", ".": "grau" };

/** Ein geratenes Wort mit Wertung je Buchstabe: g grün, y gelb, . grau. */
export function Buchstaben({ wort, wertung }: { wort: string; wertung: string }) {
  const name = [...wort]
    .map((b, i) => `${b} ${WERTUNG[wertung[i] ?? "."] ?? "grau"}`)
    .join(", ");
  return (
    <span className={stil.reihe} role="img" aria-label={name}>
      {[...wort].map((b, i) => (
        <span
          key={i}
          className={stil.buchstabe}
          data-wertung={wertung[i] ?? "."}
          aria-hidden="true"
        >
          {b}
        </span>
      ))}
    </span>
  );
}

const STIFTFARBE: Record<string, string> = {
  rot: "Rot",
  gelb: "Gelb",
  gruen: "Grün",
  blau: "Blau",
  lila: "Lila",
  orange: "Orange",
};

/** Eine Reihe Farbstifte (Codeknacker) und, wenn es eine gibt, die Antwort. */
export function Stifte({
  farben,
  schwarz,
  weiss,
}: {
  farben: (string | null)[];
  schwarz?: number;
  weiss?: number;
}) {
  const reihe = farben.map((f) => (f ? STIFTFARBE[f] : "verdeckt")).join(", ");
  const antwort =
    schwarz === undefined ? "" : ` - Antwort: ${schwarz} schwarz, ${weiss ?? 0} weiß`;
  return (
    <span className={stil.reihe} role="img" aria-label={`${reihe}${antwort}`}>
      {farben.map((f, i) => (
        <span
          key={i}
          className={stil.stift}
          data-farbe={f ?? "verdeckt"}
          aria-hidden="true"
        >
          {f ? "" : "?"}
        </span>
      ))}
      {schwarz !== undefined && (
        <span className={stil.antwort} aria-hidden="true">
          {Array.from({ length: schwarz }, (_, i) => (
            <span key={`s${i}`} data-pin="schwarz" />
          ))}
          {Array.from({ length: weiss ?? 0 }, (_, i) => (
            <span key={`w${i}`} data-pin="weiss" />
          ))}
        </span>
      )}
    </span>
  );
}

/** Eine kleine Rechnung oder Gegenüberstellung: links was, rechts wie viel. */
export function Tafel({
  beschreibung,
  zeilen,
}: {
  beschreibung: string;
  zeilen: [string, string, ("gut" | "schlecht")?][];
}) {
  return (
    <span className={stil.tafel} role="img" aria-label={beschreibung}>
      {zeilen.map(([links, rechts, ton], i) => (
        <span key={i} className={stil.tafelzeile} data-ton={ton} aria-hidden="true">
          <span>{links}</span>
          <span>{rechts}</span>
        </span>
      ))}
    </span>
  );
}

/** Ein Bild aus mehreren Teilen, mit Beschriftung darunter. */
export function Nebeneinander({
  teile,
}: {
  teile: { bild: React.ReactNode; unter?: string }[];
}) {
  return (
    <span className={stil.nebeneinander}>
      {teile.map((t, i) => (
        <span key={i} className={stil.teil}>
          {t.bild}
          {t.unter && <span className={stil.unter}>{t.unter}</span>}
        </span>
      ))}
    </span>
  );
}

/** Ein Punkt der Mühle: Ring 0 außen bis 2 innen, Stelle 0-7 im Uhrzeigersinn ab oben links. */
function muehlePunkt(schluessel: string): [number, number] {
  const [r, p] = schluessel.split(".").map(Number) as [number, number];
  const a = r;
  const b = 6 - r;
  const lage: [number, number][] = [
    [a, a],
    [3, a],
    [b, a],
    [b, 3],
    [b, b],
    [3, b],
    [a, b],
    [a, 3],
  ];
  return lage[p] ?? [3, 3];
}

const MUEHLE_PUNKTE = [0, 1, 2].flatMap((r) =>
  [0, 1, 2, 3, 4, 5, 6, 7].map((p) => `${r}.${p}`),
);

/**
 * Das Mühlebrett. Punkte heißen „Ring.Stelle“: Ring 0 außen bis 2 innen,
 * Stelle 0-7 im Uhrzeigersinn ab der Ecke oben links.
 */
export function Muehle({
  beschreibung,
  steine = {},
  ziele = [],
  schlaege = [],
  hervor = [],
}: {
  beschreibung: string;
  steine?: Record<string, "a" | "b">;
  ziele?: string[];
  schlaege?: string[];
  hervor?: string[];
}) {
  return (
    <svg
      className={stil.muehle}
      viewBox="-0.6 -0.6 7.2 7.2"
      role="img"
      aria-label={beschreibung}
    >
      {[0, 1, 2].map((r) => (
        <rect
          key={r}
          x={r}
          y={r}
          width={6 - 2 * r}
          height={6 - 2 * r}
          className={stil.linie}
        />
      ))}
      <path d="M3 0V2M3 4V6M0 3H2M4 3H6" className={stil.linie} />
      {MUEHLE_PUNKTE.map((k) => {
        const [x, y] = muehlePunkt(k);
        const stein = steine[k];
        return (
          <g key={k}>
            {hervor.includes(k) && <circle cx={x} cy={y} r={0.45} className={stil.hof} />}
            {stein ? (
              <circle
                cx={x}
                cy={y}
                r={0.32}
                className={stil.svgstein}
                data-figur={stein}
              />
            ) : (
              <circle cx={x} cy={y} r={0.1} className={stil.punkt} />
            )}
            {ziele.includes(k) && (
              <circle cx={x} cy={y} r={0.16} className={stil.svgziel} />
            )}
            {schlaege.includes(k) && (
              <circle cx={x} cy={y} r={0.42} className={stil.svgschlag} />
            )}
          </g>
        );
      })}
    </svg>
  );
}

/**
 * Käsekästchen: `breite` mal `hoehe` Kästchen. Ein Strich heißt „h x,y“
 * (waagrecht von Punkt x,y nach rechts) oder „v x,y“ (senkrecht nach unten).
 */
export function Kaestchen({
  beschreibung,
  breite,
  hoehe,
  striche,
  neu = [],
  kaesten = {},
}: {
  beschreibung: string;
  breite: number;
  hoehe: number;
  striche: string[];
  neu?: string[];
  kaesten?: Record<string, "a" | "b">;
}) {
  const strich = (s: string, hell: boolean) => {
    const [art, ort] = s.split(" ") as [string, string];
    const [x, y] = ort.split(",").map(Number) as [number, number];
    const [x2, y2] = art === "h" ? [x + 1, y] : [x, y + 1];
    return (
      <line
        key={`${s}${hell}`}
        x1={x}
        y1={y}
        x2={x2}
        y2={y2}
        className={hell ? stil.strichNeu : stil.strich}
      />
    );
  };
  return (
    <svg
      className={stil.kaestchen}
      viewBox={`-0.3 -0.3 ${breite + 0.6} ${hoehe + 0.6}`}
      role="img"
      aria-label={beschreibung}
    >
      {Object.entries(kaesten).map(([ort, wer]) => {
        const [x, y] = ort.split(",").map(Number) as [number, number];
        return (
          <rect
            key={ort}
            x={x + 0.08}
            y={y + 0.08}
            width={0.84}
            height={0.84}
            className={stil.kasten}
            data-figur={wer}
          />
        );
      })}
      {striche.map((s) => strich(s, false))}
      {neu.map((s) => strich(s, true))}
      {Array.from({ length: (breite + 1) * (hoehe + 1) }, (_, i) => (
        <circle
          key={i}
          cx={i % (breite + 1)}
          cy={Math.floor(i / (breite + 1))}
          r={0.08}
          className={stil.punkt}
        />
      ))}
    </svg>
  );
}
