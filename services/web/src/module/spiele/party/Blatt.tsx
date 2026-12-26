import { useEffect, useRef, useState, type PointerEvent } from "react";

import { blattpunkt, linie, type Punkt } from "./party";
import stil from "./Party.module.css";

const MAX_PUNKTE = 400;
const ABSTAND = 6;

/**
 * Das Zeichenblatt. Mit `onStrich` malt man darauf: Jeder Strich geht beim
 * Absetzen des Fingers an den Server und bleibt bis dahin hier stehen.
 */
export function Blatt({
  striche,
  onStrich,
  gross = false,
}: {
  striche: Punkt[][];
  onStrich?: ((punkte: Punkt[]) => void) | undefined;
  gross?: boolean;
}) {
  const [aktuell, setAktuell] = useState<Punkt[] | null>(null);
  const [wartend, setWartend] = useState<Punkt[][]>([]);
  const zuletzt = useRef(striche.length);

  useEffect(() => {
    // Was der Server bestätigt hat, steht jetzt in `striche` - oder das
    // Blatt wurde gewischt. In beiden Fällen ist nichts mehr unterwegs.
    if (striche.length !== zuletzt.current) setWartend([]);
    zuletzt.current = striche.length;
  }, [striche.length]);

  function punkt(e: PointerEvent<SVGSVGElement>): Punkt {
    return blattpunkt(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect());
  }

  function abschicken(punkte: Punkt[]) {
    const [erster] = punkte;
    if (!erster || !onStrich) return;
    // Ein Tipp ist ein Punkt - als Strich der Länge null.
    const fertig = punkte.length === 1 ? [erster, erster] : punkte;
    setWartend((w) => [...w, fertig]);
    onStrich(fertig);
  }

  const malen = onStrich
    ? {
        onPointerDown: (e: PointerEvent<SVGSVGElement>) => {
          e.currentTarget.setPointerCapture?.(e.pointerId);
          setAktuell([punkt(e)]);
        },
        onPointerMove: (e: PointerEvent<SVGSVGElement>) => {
          if (!aktuell) return;
          const neu = punkt(e);
          const vorher = aktuell[aktuell.length - 1];
          if (vorher && Math.hypot(neu[0] - vorher[0], neu[1] - vorher[1]) < ABSTAND)
            return;
          if (aktuell.length + 1 >= MAX_PUNKTE) {
            abschicken([...aktuell, neu]);
            setAktuell([neu]);
            return;
          }
          setAktuell([...aktuell, neu]);
        },
        onPointerUp: () => {
          if (aktuell) abschicken(aktuell);
          setAktuell(null);
        },
        onPointerCancel: () => setAktuell(null),
      }
    : {};

  const alle = [...striche, ...wartend, ...(aktuell ? [aktuell] : [])];
  return (
    <svg
      className={stil.blatt}
      data-gross={gross || undefined}
      data-malen={onStrich ? true : undefined}
      viewBox="0 0 1000 1000"
      role="img"
      aria-label={
        onStrich
          ? "Malfläche - mit dem Finger malen"
          : `Zeichnung: ${striche.length === 0 ? "noch leer" : `${striche.length} Striche`}`
      }
      {...malen}
    >
      {alle.map((s, i) => (
        <polyline key={i} points={linie(s)} />
      ))}
    </svg>
  );
}
