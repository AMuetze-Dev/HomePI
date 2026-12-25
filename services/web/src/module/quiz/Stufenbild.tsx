import { useEffect, useState } from "react";

/**
 * Erst die kleine Fassung, dann die scharfe - für den Beamer.
 *
 * Die kleine steht sofort da (meist aus dem Vorrat), die große lädt
 * dahinter und ersetzt sie, sobald sie vollständig ist. Nie ein halb
 * geladenes Bild, nie ein leerer Rahmen.
 *
 * `klein` ist `null`, solange noch entschlüsselt wird - dann steht kurz
 * nichts da statt eines überflüssigen Abrufs.
 */
export function Stufenbild({
  klein,
  gross,
  alt,
  className,
}: {
  klein: string | null;
  gross: string;
  alt: string;
  className?: string | undefined;
}) {
  const [scharf, setScharf] = useState<string | null>(null);

  useEffect(() => {
    const vorlader = new Image();
    vorlader.onload = () => setScharf(gross);
    vorlader.src = gross;
  }, [gross]);

  // Meldet sich die scharfe Fassung der vorigen Frage verspätet, passt sie
  // nicht zu `gross` und bleibt unsichtbar.
  const src = scharf === gross ? gross : klein;
  if (src === null) return null;
  return <img src={src} alt={alt} className={className} />;
}
