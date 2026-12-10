import { useEffect, useRef, useState } from "react";

import { meldung } from "../../api/client";
import { Hinweis, Platzhalter } from "../../ui";
import { ladeZettel } from "./api";
import stil from "./Bestellungen.module.css";

type PdfJs = typeof import("pdfjs-dist");
type Dokument = Awaited<ReturnType<PdfJs["getDocument"]>["promise"]>;

let geladen: Promise<PdfJs> | null = null;

function pdfjs(): Promise<PdfJs> {
  geladen ??= Promise.all([
    import("pdfjs-dist"),
    import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
  ]).then(([bibliothek, arbeiter]) => {
    bibliothek.GlobalWorkerOptions.workerSrc = arbeiter.default;
    return bibliothek;
  });
  return geladen;
}

/** Zeichnet das PDF in die Seite: Chrome auf Android zeigt eingebettete PDFs
 *  nicht an. */
export function PdfBlatt({ url }: { url: string }) {
  const [pdf, setPdf] = useState<Dokument | null>(null);
  const [fehler, setFehler] = useState("");

  useEffect(() => {
    const steuerung = new AbortController();
    let auftrag: ReturnType<PdfJs["getDocument"]> | null = null;
    setPdf(null);
    setFehler("");
    void (async () => {
      try {
        const [bibliothek, daten] = await Promise.all([
          pdfjs(),
          ladeZettel(url, steuerung.signal),
        ]);
        if (steuerung.signal.aborted) return;
        auftrag = bibliothek.getDocument({ data: new Uint8Array(daten) });
        const offen = await auftrag.promise;
        if (!steuerung.signal.aborted) setPdf(offen);
      } catch (e) {
        if (!steuerung.signal.aborted) setFehler(meldung(e));
      }
    })();
    return () => {
      steuerung.abort();
      void auftrag?.destroy();
    };
  }, [url]);

  if (fehler) {
    return (
      <Hinweis ton="fehler" dringend>
        {fehler}
      </Hinweis>
    );
  }
  if (!pdf) {
    return (
      <div role="status" aria-label="PDF wird geladen" className={stil.blatt}>
        <Platzhalter hoehe="100%" />
      </div>
    );
  }
  return (
    <>
      {Array.from({ length: pdf.numPages }, (_, i) => (
        <Seite key={i} pdf={pdf} nummer={i + 1} />
      ))}
    </>
  );
}

function Seite({ pdf, nummer }: { pdf: Dokument; nummer: number }) {
  const leinwand = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let auftrag: { cancel: () => void; promise: Promise<unknown> } | null = null;
    let abgebrochen = false;
    void (async () => {
      const blatt = await pdf.getPage(nummer);
      const c = leinwand.current;
      const kontext = c?.getContext("2d");
      if (abgebrochen || !c || !kontext) return;
      // Feste Auflösung, die CSS auf die Spalte bringt: scharf auf dem
      // Tablet, und beim Drehen muss nichts neu gezeichnet werden.
      const ansicht = blatt.getViewport({ scale: 2.5 });
      c.width = ansicht.width;
      c.height = ansicht.height;
      auftrag = blatt.render({ canvas: c, canvasContext: kontext, viewport: ansicht });
      await auftrag.promise.catch(() => undefined);
    })();
    return () => {
      abgebrochen = true;
      auftrag?.cancel();
    };
  }, [pdf, nummer]);

  return (
    <canvas
      ref={leinwand}
      className={stil.blatt}
      role="img"
      aria-label={`Bestellzettel, Seite ${nummer} von ${pdf.numPages}`}
    />
  );
}
