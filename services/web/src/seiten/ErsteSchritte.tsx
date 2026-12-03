import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAnmeldung } from "../anmeldung/kontext";
import { ladeKonten } from "../module/verwaltung/api";
import { Knopf } from "../ui";
import stil from "./ErsteSchritte.module.css";

const SCHLUESSEL = "homepi.erste-schritte";

function ausgeblendet(): boolean {
  try {
    return localStorage.getItem(SCHLUESSEL) === "aus";
  } catch {
    return false;
  }
}

/**
 * Was der Betreiber nach der Einrichtung als Nächstes tut.
 *
 * Es gibt keinen globalen Administrator: wer die Verwaltung bedient, sieht
 * StaffelPilot oder das Haushaltsbuch erst, wenn er sich dort Rechte gibt.
 * Das ist Absicht (docs/11-anmeldung.md) - aber niemand errät es. Im
 * Rundgang am 03.12.2026 sah der frische Betreiber drei Anwendungen und
 * suchte den Rest.
 *
 * Zwei Schritte, die sich selbst abhaken, und die Karte verschwindet, wenn
 * beide getan sind. Wer sie vorher nicht mehr sehen will, blendet sie aus -
 * gemerkt im Browser, denn sie ist ein Hinweis, keine Einstellung.
 */
export function ErsteSchritte() {
  const { benutzer, darf } = useAnmeldung();
  const verwaltet = darf("verwaltung", "verwalter");
  const [weg, setWeg] = useState(ausgeblendet);
  const [kontenzahl, setKontenzahl] = useState<number | null>(null);

  useEffect(() => {
    if (!verwaltet || weg) return;
    const abbruch = new AbortController();
    ladeKonten(abbruch.signal)
      .then((konten) => setKontenzahl(konten.length))
      // Ohne die Zahl bleibt der Schritt offen - ein Hinweis, der einmal zu
      // oft dasteht, schadet weniger als eine Fehlermeldung auf der Startseite.
      .catch(() => setKontenzahl(0));
    return () => abbruch.abort();
  }, [verwaltet, weg]);

  if (!verwaltet || weg || benutzer === null || kontenzahl === null) return null;

  const rechteVergeben = Object.keys(benutzer.rechte).some((a) => a !== "verwaltung");
  const kontenAngelegt = kontenzahl > 1;
  if (rechteVergeben && kontenAngelegt) return null;

  function ausblenden() {
    try {
      localStorage.setItem(SCHLUESSEL, "aus");
    } catch {
      // Ohne Speicher kommt sie beim nächsten Laden wieder. Das ist in Ordnung.
    }
    setWeg(true);
  }

  return (
    <section className={stil.karte} aria-labelledby="erste-schritte">
      <div className={stil.kopf}>
        <h2 id="erste-schritte" className={stil.titel}>
          Erste Schritte
        </h2>
        <Knopf groesse="sm" auspraegung="leise" onClick={ausblenden}>
          Ausblenden
        </Knopf>
      </div>
      <ol className={stil.schritte}>
        <Schritt erledigt={rechteVergeben}>
          <strong>Gib dir Rechte für die Anwendungen, die du selbst benutzt.</strong> Die
          Verwaltung allein zeigt dir keine - auch nicht als Betreiber.
        </Schritt>
        <Schritt erledigt={kontenAngelegt}>
          <strong>Lege Konten für deine Familie an.</strong> Ein Name genügt, das
          Startpasswort erzeugt der Dienst.
        </Schritt>
      </ol>
    </section>
  );
}

function Schritt({
  erledigt,
  children,
}: {
  erledigt: boolean;
  children: React.ReactNode;
}) {
  return (
    <li className={erledigt ? stil.erledigt : stil.offen}>
      <span className={stil.zeichen} aria-hidden="true">
        {erledigt ? "✓" : ""}
      </span>
      <span className={stil.text}>
        {children}
        {erledigt ? (
          <span className={stil.stand}> - erledigt</span>
        ) : (
          <>
            {" "}
            <Link to="/modul/verwaltung" className={stil.verweis}>
              Zur Verwaltung →
            </Link>
          </>
        )}
      </span>
    </li>
  );
}
