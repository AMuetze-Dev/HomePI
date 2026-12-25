import { useCallback, useEffect, useState } from "react";

import {
  Etikett,
  Hinweis,
  Karte,
  Klappkopf,
  Platzhalter,
  Reihe,
  Segmentwahl,
  Tabelle,
  Zelle,
} from "../../ui";
import { type BefundZeile, type Schwere, ladeAlleBefunde } from "./api";
import { alsDatum } from "./datum";
import stil from "./StaffelpilotSeite.module.css";
import eigen from "./Statistik.module.css";
import { meldung } from "../../api/client";

const TON: Record<Schwere, "fehler" | "warnung" | "neutral"> = {
  kritisch: "fehler",
  warnung: "warnung",
  hinweis: "neutral",
};

const SCHWERE_WORT: Record<Schwere, string> = {
  kritisch: "kritisch",
  warnung: "Warnung",
  hinweis: "Hinweis",
};

const ENTSCHEIDUNG_WORT = {
  offen: "offen",
  kenntnis: "zur Kenntnis",
  verworfen: "verworfen",
} as const;

const AUSWAHL = [
  { wert: "alle", wort: "Alle" },
  { wert: "offen", wort: "Nur offene" },
] as const;

/**
 * Jeder Befund einzeln, über alle Spiele hinweg.
 *
 * Die Warteschlange beantwortet „was ist als Nächstes zu tun“. Das hier ist
 * die andere Frage: „was ist in dieser Saison alles aufgelaufen“ — beim
 * Jahresbericht, oder wenn ein Verein anruft und wissen will, wie oft.
 */
export function BefundeListe({ staffelId }: { staffelId?: string | undefined }) {
  const [zeilen, setZeilen] = useState<BefundZeile[] | null>(null);
  const [offen, setOffenAufgeklappt] = useState(false);
  const [nurOffen, setNurOffen] = useState(false);
  const [fehler, setFehler] = useState("");

  const laden = useCallback(
    async (gewaehlt: string | undefined, nur: boolean, signal?: AbortSignal) => {
      try {
        setZeilen(await ladeAlleBefunde({ staffelId: gewaehlt, nurOffen: nur }, signal));
      } catch (f) {
        if (signal?.aborted) return;
        setFehler(meldung(f));
      }
    },
    [],
  );

  useEffect(() => {
    if (!offen) return;
    const controller = new AbortController();
    void laden(staffelId, nurOffen, controller.signal);
    return () => controller.abort();
    // Erst laden, wenn jemand hinsieht: bei dreihundert Befunden ist das
    // eine Abfrage, die auf der Ergebnisseite niemand bestellt hat.
  }, [laden, staffelId, nurOffen, offen]);

  return (
    <Karte className={stil.stapel}>
      <Klappkopf buendig offen={offen} onClick={() => setOffenAufgeklappt(!offen)}>
        <span className={stil.paarung}>Jeder Befund einzeln</span>
      </Klappkopf>

      {offen && (
        <div className={stil.detail}>
          <div>
            <Segmentwahl
              beschriftung="Befunde einschränken"
              optionen={AUSWAHL}
              wert={nurOffen ? "offen" : "alle"}
              beiWahl={(wahl) => setNurOffen(wahl === "offen")}
            />
          </div>

          {fehler && (
            <Hinweis ton="fehler" dringend>
              {fehler}
            </Hinweis>
          )}

          {zeilen === null ? (
            <div role="status" aria-label="Befunde werden geladen">
              <Platzhalter breite="100%" hoehe="8rem" />
            </div>
          ) : zeilen.length === 0 ? (
            <p className={stil.vorgangHinweis}>
              {nurOffen
                ? "Zu jedem Befund liegt eine Entscheidung vor."
                : "Keine Befunde."}
            </p>
          ) : (
            <Tabelle
              beschriftung="Befunde"
              raster="minmax(0, 3fr) minmax(0, 3fr) 6rem minmax(7rem, 1fr)"
              spalten={["Befund", "Spiel", "Datum", "Stand"]}
              rechtsBuendig
            >
              {zeilen.map((z) => (
                <Reihe key={z.id} leise={z.entscheidung !== "offen"}>
                  <Zelle>
                    <span className={eigen.befund}>
                      <span className={eigen.befundTitel}>
                        {z.titel}
                        {z.schwere !== "hinweis" && (
                          <Etikett ton={TON[z.schwere]}>
                            {SCHWERE_WORT[z.schwere]}
                          </Etikett>
                        )}
                      </span>
                      {z.person && <span className={stil.befundWer}>{z.person}</span>}
                      {z.grund && <span className={stil.befundWer}>{z.grund}</span>}
                    </span>
                  </Zelle>
                  <Zelle leise>
                    {z.heim} – {z.gast}
                  </Zelle>
                  <Zelle leise>{alsDatum(z.datum)}</Zelle>
                  <Zelle rechts>
                    {z.vorgang_id !== null && <Etikett>Vorgang</Etikett>}
                    {z.entscheidung === "offen" ? (
                      <Etikett ton="warnung">offen</Etikett>
                    ) : (
                      <span>{ENTSCHEIDUNG_WORT[z.entscheidung]}</span>
                    )}
                  </Zelle>
                </Reihe>
              ))}
            </Tabelle>
          )}
        </div>
      )}
    </Karte>
  );
}
