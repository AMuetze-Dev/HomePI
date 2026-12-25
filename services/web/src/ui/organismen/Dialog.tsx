import { useEffect, useId, useRef, type ReactNode } from "react";

import stil from "./Dialog.module.css";
import { Knopf } from "../atome/Knopf";

interface Props {
  titel: string;
  offen: boolean;
  onSchliessen: () => void;
  /** Für Tabellen oder zwei Spalten; sonst 28 rem. */
  breit?: boolean;
  /** `alertdialog`, wenn der Dialog eine Antwort verlangt (Bestätigung). */
  rolle?: "dialog" | "alertdialog";
  /** Kennung eines Elements, das den Dialog beschreibt. */
  beschreibung?: string | undefined;
  /** Ohne eigenen Schließen-Knopf - wenn die Knöpfe im Inhalt das tun. */
  ohneSchliessen?: boolean;
  children: ReactNode;
}

/**
 * Ein Fenster über der Ansicht, auf dem nativen `<dialog>`.
 *
 * Fokusfalle, Escape und der unbedienbare Hintergrund kommen vom Browser;
 * die Hülle öffnet bei Escape nicht ihre Navigation, solange ein
 * `dialog[open]` steht. Beim Schließen kehrt der Fokus zu dem Element
 * zurück, von dem aus geöffnet wurde - jsdom und ältere Browser tun das
 * nicht von selbst.
 *
 * Bis hierher gab es zwei Dialoge (Quiz, Bestellungen) und daneben
 * fünfzehnmal `window.confirm`.
 */
export function Dialog({
  titel,
  offen,
  onSchliessen,
  breit = false,
  rolle = "dialog",
  beschreibung,
  ohneSchliessen = false,
  children,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const vorher = useRef<Element | null>(null);
  const titelId = useId();

  useEffect(() => {
    const element = ref.current;
    if (!offen || !element) return;
    vorher.current = document.activeElement;
    if (!element.open) {
      if (typeof element.showModal === "function") element.showModal();
      else element.setAttribute("open", "");
    }
    return () => {
      if (element.open && typeof element.close === "function") element.close();
      const ziel = vorher.current;
      if (ziel instanceof HTMLElement && ziel.isConnected) ziel.focus();
    };
  }, [offen]);

  if (!offen) return null;
  return (
    <dialog
      ref={ref}
      className={stil.dialog}
      data-breit={breit || undefined}
      role={rolle === "alertdialog" ? "alertdialog" : undefined}
      aria-modal="true"
      aria-labelledby={titelId}
      aria-describedby={beschreibung}
      onCancel={(e) => {
        e.preventDefault();
        onSchliessen();
      }}
      onClick={(e) => {
        // Ein Klick auf den abgedunkelten Rand schließt - außer wenn eine
        // Antwort verlangt ist.
        if (e.target === e.currentTarget && rolle === "dialog") onSchliessen();
      }}
    >
      <div className={stil.inhalt}>
        <div className={stil.kopf}>
          <h2 id={titelId} className={stil.titel}>
            {titel}
          </h2>
          {!ohneSchliessen && (
            <Knopf auspraegung="leise" groesse="sm" onClick={onSchliessen}>
              Schließen
            </Knopf>
          )}
        </div>
        {children}
      </div>
    </dialog>
  );
}
