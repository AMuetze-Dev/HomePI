import { useContext, useEffect, useRef, type ReactNode } from "react";

import stil from "./Bestellungen.module.css";
import { Taste } from "./Taste";
import { EinweisungKontext, wechselMelden } from "./tippen";

/**
 * Ein Fenster über der Ansicht, auf dem nativen `<dialog>`: Fokusfalle und
 * der gesperrte Hintergrund kommen vom Browser. Ein Tipp daneben schließt
 * NICHT - der passiert einer unsicheren Hand aus Versehen.
 */
export function Fenster({
  titel,
  schliessen,
  children,
}: {
  titel: string;
  schliessen: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const einweisung = useContext(EinweisungKontext);
  const fest = einweisung !== null;

  const zeigen = () => {
    const element = ref.current;
    if (!element || element.open) return;
    // jsdom kennt showModal nicht; dort genügt das Attribut.
    if (typeof element.showModal === "function") element.showModal();
    else element.setAttribute("open", "");
  };

  useEffect(() => {
    zeigen();
    wechselMelden();
    return wechselMelden;
  }, []);

  return (
    <dialog
      ref={ref}
      className={stil.fenster}
      aria-label={titel}
      onCancel={(e) => {
        e.preventDefault();
        if (!fest) schliessen();
      }}
      // Chrome schließt beim zweiten Escape auch gegen den Willen der Seite.
      onClose={() => (fest ? zeigen() : schliessen())}
    >
      <div className={stil.fensterinhalt}>
        {einweisung && <p className={stil.anweisung}>{einweisung.text}</p>}
        <h2 className={stil.fenstertitel}>{titel}</h2>
        {children}
      </div>
    </dialog>
  );
}

/** Eine Rückfrage mit zwei Antworten. */
export function Rueckfrage({
  titel,
  ja,
  onJa,
  onNein,
  children,
}: {
  titel: string;
  ja: string;
  onJa: () => void;
  onNein: () => void;
  children: ReactNode;
}) {
  return (
    <Fenster titel={titel} schliessen={onNein}>
      <p>{children}</p>
      <div className={stil.antworten}>
        <Taste taste="nein" onClick={onNein}>
          Nein, zurück
        </Taste>
        <Taste taste="ja" art="haupt" onClick={onJa}>
          {ja}
        </Taste>
      </div>
    </Fenster>
  );
}

export function ZuruecksetzenFrage({
  verkaeufer,
  onJa,
  onNein,
}: {
  verkaeufer: string;
  onJa: () => void;
  onNein: () => void;
}) {
  return (
    <Rueckfrage
      titel={`Alle Mengen bei ${verkaeufer} auf 0 setzen?`}
      ja="Ja, zurücksetzen"
      onJa={onJa}
      onNein={onNein}
    >
      Die Produkte bleiben in der Liste. Du kannst es danach rückgängig machen.
    </Rueckfrage>
  );
}
