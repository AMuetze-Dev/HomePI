import type { ReactNode } from "react";

import stil from "./Zeichen.module.css";

/*
 * Ein Satz Zeichen, alle auf demselben Raster gezeichnet: 24 × 24, Strich
 * 1,75, runde Enden. Gemischte Sätze (ein Zeichen aus dieser Bibliothek,
 * eines aus jener, ein Emoji dazwischen) sind das Erste, woran man billige
 * Oberflächen erkennt - deshalb stehen alle hier, an einem Ort, und ein
 * neues wird im selben Strich dazugezeichnet.
 *
 * Ein Punkt ist ein Strich der Länge null („h.01"): Mit runden Enden wird
 * er zu einem Kreis in Strichstärke, genau so dick wie die Linien daneben.
 */
const SATZ = {
  // ── Bedienung ──────────────────────────────────────────────────────────
  weiter: <path d="m9 6 6 6-6 6" />,
  zurueck: <path d="m15 6-6 6 6 6" />,
  runter: <path d="m6 9 6 6 6-6" />,
  schliessen: <path d="M18 6 6 18M6 6l12 12" />,
  haken: <path d="M20 6 9 17l-5-5" />,
  plus: <path d="M12 5v14M5 12h14" />,
  suche: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </>
  ),
  raster: (
    <>
      <rect x="4" y="4" width="6.5" height="6.5" rx="1.75" />
      <rect x="13.5" y="4" width="6.5" height="6.5" rx="1.75" />
      <rect x="4" y="13.5" width="6.5" height="6.5" rx="1.75" />
      <rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.75" />
    </>
  ),
  regler: (
    <>
      <path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1" />
      <circle cx="15" cy="6" r="2" />
      <circle cx="9" cy="12" r="2" />
      <circle cx="17" cy="18" r="2" />
    </>
  ),
  person: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4.5 20.5c.9-3.6 3.9-6 7.5-6s6.6 2.4 7.5 6" />
    </>
  ),
  abmelden: <path d="M14 4h3a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3h-3M10 16l-4-4 4-4M6 12h10" />,
  sonne: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4" />
    </>
  ),
  mond: <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z" />,
  qr: (
    <>
      <rect x="4" y="4" width="6" height="6" rx="1.5" />
      <rect x="14" y="4" width="6" height="6" rx="1.5" />
      <rect x="4" y="14" width="6" height="6" rx="1.5" />
      <path d="M14 14h2.5v2.5M20 14v.01M14 20h.01M17 20h3v-3" />
    </>
  ),
  muell: (
    <path d="M4 7h16M9.5 7V5a1.5 1.5 0 0 1 1.5-1.5h2A1.5 1.5 0 0 1 14.5 5v2M6 7l1 12a2 2 0 0 0 2 1.8h6a2 2 0 0 0 2-1.8L18 7M10 11v6M14 11v6" />
  ),
  stift: <path d="M4 20h4L19.5 8.5a2.8 2.8 0 0 0-4-4L4 16v4ZM13.5 6.5l4 4" />,
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 8h.01" />
    </>
  ),
  warnung: (
    <path d="M10.3 4.2 2.9 17a2 2 0 0 0 1.7 3h14.8a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0ZM12 9.5v4M12 16.5h.01" />
  ),
  fehler: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m15 9-6 6M9 9l6 6" />
    </>
  ),
  erfolg: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m8 12.5 2.7 2.7L16 9.8" />
    </>
  ),
  erneuern: (
    <path d="M20 11a8 8 0 0 0-14.3-4.6L4 8.5M4 4v4.5h4.5M4 13a8 8 0 0 0 14.3 4.6L20 15.5M20 20v-4.5h-4.5" />
  ),
  haus: (
    <path d="M4 10.5 12 4l8 6.5V19a1.5 1.5 0 0 1-1.5 1.5H15v-5.5H9v5.5H5.5A1.5 1.5 0 0 1 4 19v-8.5Z" />
  ),

  // ── Artefakte ──────────────────────────────────────────────────────────
  paket: (
    <path d="M12 3.2 20 7.5v9L12 20.8 4 16.5v-9L12 3.2ZM4 7.5l8 4.3 8-4.3M12 11.8v9M8 5.4l8 4.3" />
  ),
  korb: (
    <>
      <path d="M2.5 4h2.2l2.5 10.6a1.6 1.6 0 0 0 1.6 1.2h8.6a1.6 1.6 0 0 0 1.5-1.1L21 7.5H5.6" />
      <circle cx="9.5" cy="19.5" r="1.5" />
      <circle cx="17" cy="19.5" r="1.5" />
    </>
  ),
  geldboerse: (
    <>
      <path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H17v2.5M4 7.5V17a2.5 2.5 0 0 0 2.5 2.5h12A1.5 1.5 0 0 0 20 18V9a1.5 1.5 0 0 0-1.5-1.5H4Z" />
      <path d="M16.5 13.5h.01" />
    </>
  ),
  doktorhut: (
    <path d="M12 4.5 2 9.5l10 5 10-5-10-5ZM6 11.5V16c0 1.7 2.7 3.5 6 3.5s6-1.8 6-3.5v-4.5M22 9.5v5" />
  ),
  baer: (
    <>
      <circle cx="12" cy="13.5" r="6.6" />
      <path d="M6.36 10.08A2.7 2.7 0 1 1 9.4 7.43M14.6 7.43a2.7 2.7 0 1 1 3.04 2.65" />
      <path d="M9.6 12.6h.01M14.4 12.6h.01M10.4 16c.9.7 2.3.7 3.2 0" />
    </>
  ),
  gluehbirne: (
    <path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.8 10.6c.6.6 1 1.3 1 2.1v.3h5.6v-.3c0-.8.4-1.5 1-2.1A6 6 0 0 0 12 3Z" />
  ),
  pfeife: (
    <>
      <path d="M10 9.5h10.5v3.8h-5.7A5 5 0 1 1 10 9.5Z" />
      <path d="M10 14.5h.01M10 6V3.5M6.5 7 5 5.5M13.5 7 15 5.5" />
    </>
  ),
  schild: (
    <path d="M12 3 19 6v5.5c0 4.3-2.9 8-7 9.5-4.1-1.5-7-5.2-7-9.5V6l7-3ZM9 12l2.2 2.2L15.5 10" />
  ),
  kalender: (
    <>
      <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" />
      <path d="M3.5 10h17M8 3v4M16 3v4M8 14h.01M12 14h.01M16 14h.01M8 17h.01M12 17h.01" />
    </>
  ),
  schlaeger: (
    <>
      <circle cx="13.5" cy="9.5" r="6.5" />
      <path d="m9 14.2-4.8 4.8a1.4 1.4 0 0 0 2 2L11 16.2" />
      <circle cx="19.5" cy="19.5" r="1.5" />
    </>
  ),
  schluessel: (
    <>
      <circle cx="8" cy="15.5" r="4" />
      <path d="m10.8 12.7 8.7-8.7M16.5 7l2.5 2.5M14 9.5l2 2" />
    </>
  ),
  topf: (
    <path d="M4 11h16v4.5a4.5 4.5 0 0 1-4.5 4.5h-7A4.5 4.5 0 0 1 4 15.5V11ZM2 11h20M9 3.5c-.8 1 .8 2 0 3M12.5 3.5c-.8 1 .8 2 0 3M16 3.5c-.8 1 .8 2 0 3" />
  ),
  figur: (
    <>
      <circle cx="12" cy="6.5" r="2.5" />
      <path d="M9.5 11h5M10.3 11 9.2 16.5h5.6L13.7 11M6.5 20h11l-1-3.5h-9Z" />
    </>
  ),
  karten: (
    <>
      <rect x="9.5" y="3.5" width="10.5" height="15" rx="2" />
      <path d="M9.5 6.6 5.2 7.8a2 2 0 0 0-1.4 2.4l2.5 9.3a2 2 0 0 0 2.5 1.4l4.4-1.2M14.75 9.5v4.5" />
    </>
  ),
  kachel: (
    <>
      <rect x="4" y="4" width="16" height="16" rx="4" />
      <path d="M9 12h6M12 9v6" />
    </>
  ),
} satisfies Record<string, ReactNode>;

export type ZeichenName = keyof typeof SATZ;

interface Props {
  name: ZeichenName;
  className?: string | undefined;
  /** Strichstärke. Kleine Zeichen vertragen 2, große wirken mit 1,5 edler. */
  strich?: number;
}

/**
 * Ein Zeichen aus dem gemeinsamen Satz.
 *
 * Immer Schmuck: `aria-hidden`. Was es bedeutet, steht als Wort daneben
 * oder als `aria-label` auf dem Knopf, der es trägt - ein Zeichen allein
 * liest ein Screenreader nicht vor, und ein Mensch rät.
 */
export function Zeichen({ name, className, strich = 1.75 }: Props) {
  return (
    <svg
      className={[stil.zeichen, className].filter(Boolean).join(" ")}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strich}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {SATZ[name]}
    </svg>
  );
}
