import { useLocation } from "react-router-dom";

import { Inhaltsbreite, KnopfWeg, Leerzustand, Seitenkopf } from "../ui";

/**
 * Eine Adresse, die es nicht gibt.
 *
 * Bis hierher stand dann stillschweigend die Startseite da. Wer einem alten
 * Link folgte, hielt sie für das Ziel und suchte darauf nach etwas, das nie
 * kommen würde.
 */
export function NichtGefunden() {
  const { pathname } = useLocation();
  return (
    <Inhaltsbreite breite="normal">
      <Seitenkopf titel="Seite nicht gefunden" />
      <Leerzustand
        titel="Unter dieser Adresse gibt es nichts"
        aktion={
          <KnopfWeg to="/" auspraegung="primaer">
            Zur Startseite
          </KnopfWeg>
        }
      >
        <code>{pathname}</code> ist keine Seite dieser Oberfläche - vielleicht ein alter
        Link oder ein Tippfehler. Alle Anwendungen stehen auf der Startseite.
      </Leerzustand>
    </Inhaltsbreite>
  );
}
