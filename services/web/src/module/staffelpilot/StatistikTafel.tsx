import { useEffect, useState } from "react";

import {
  Beschriftet,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Segmentwahl,
  Tafel,
  Wahl,
} from "../../ui";
import { meldung } from "../../api/client";
import {
  type Auswertung,
  type MannschaftKarten,
  type Saison,
  type Staffel,
  fordereAuftragAn,
  ladeErgebnisse,
  ladeKartenstatistik,
  ladeRegeln,
  ladeSaison,
} from "./api";
import { BefundeStatistik } from "./BefundeStatistik";
import { KartenStatistik } from "./KartenStatistik";
import { SpieleStatistik } from "./SpieleStatistik";
import { anzeigename } from "./regelsatz";
import seite from "./StaffelpilotSeite.module.css";
import stil from "./Statistik.module.css";

const ANSICHTEN = [
  { wert: "karten", wort: "Karten" },
  { wert: "spiele", wort: "Spiele" },
  { wert: "befunde", wort: "Befunde" },
] as const;

type Ansicht = (typeof ANSICHTEN)[number]["wert"];

interface Werte {
  saison: Saison;
  mannschaften: MannschaftKarten[];
  auswertung: Auswertung;
}

/**
 * Was in dieser Saison aufgelaufen ist — gezählt, nicht aufgelistet.
 *
 * Die Spielprüfung beantwortet „was ist als Nächstes zu tun“. Das hier ist
 * die Frage am Saisonende und die, die ein Verein am Telefon stellt.
 *
 * Drei Ansichten statt einer langen Seite: Karten, Spiele und Befunde sind
 * drei Fragen, und untereinander lag die dritte sechs Bildschirme tief. Die
 * Karten stehen vorn, nach ihnen wird am häufigsten gefragt.
 */
export function StatistikTafel({ staffeln }: { staffeln: Staffel[] }) {
  const [werte, setWerte] = useState<Werte | null>(null);
  const [ansicht, setAnsicht] = useState<Ansicht>("karten");
  const [staffelId, setStaffelId] = useState("");
  const [fehler, setFehler] = useState("");
  const [regelnamen, setRegelnamen] = useState<Record<string, string>>({});

  // Beim Wechsel der Staffel bleiben die alten Zahlen stehen, bis die neuen
  // da sind - sonst springt die Seite bei jeder Wahl zusammen.
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const wahl = staffelId || undefined;
    setFehler("");
    Promise.all([
      ladeSaison(wahl, signal),
      ladeKartenstatistik(wahl, signal),
      ladeErgebnisse(wahl, signal),
    ])
      .then(([saison, mannschaften, auswertung]) =>
        setWerte({ saison, mannschaften, auswertung }),
      )
      .catch((f: unknown) => {
        if (!signal.aborted) setFehler(meldung(f));
      });
    return () => controller.abort();
  }, [staffelId]);

  useEffect(() => {
    const controller = new AbortController();
    ladeRegeln(controller.signal)
      .then((regeln) =>
        setRegelnamen(
          Object.fromEntries(regeln.map((r) => [r.schluessel, anzeigename(r.name)])),
        ),
      )
      .catch(() => {
        // Stumm: ohne die Namen stehen die Schlüssel da, und gezählt ist trotzdem.
      });
    return () => controller.abort();
  }, []);

  const leer =
    werte !== null && werte.saison.spiele === 0 && werte.auswertung.befunde === 0;

  return (
    <Tafel
      titel="Statistik"
      aktionen={
        <div className={stil.filter}>
          {staffeln.length > 1 && (
            <Beschriftet text="Staffel" verborgen className={stil.staffelwahl}>
              <Wahl
                groesse="sm"
                className={seite.auswahl}
                value={staffelId}
                onChange={(e) => setStaffelId(e.target.value)}
              >
                <option value="">Alle Staffeln</option>
                {staffeln.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Wahl>
            </Beschriftet>
          )}
          <Segmentwahl
            beschriftung="Was gezählt wird"
            optionen={ANSICHTEN}
            wert={ansicht}
            beiWahl={setAnsicht}
          />
        </div>
      }
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {werte === null ? (
        !fehler && (
          <div role="status" aria-label="Statistik wird geladen" className={seite.laden}>
            <Platzhalter breite="100%" hoehe="5rem" />
            <Platzhalter breite="100%" hoehe="24rem" />
          </div>
        )
      ) : leer ? (
        <Leerzustand titel="Noch nichts ausgewertet">
          Sobald ein Prüflauf Spielberichte gelesen hat, stehen hier die Zahlen.
        </Leerzustand>
      ) : ansicht === "karten" ? (
        <KartenStatistik saison={werte.saison} mannschaften={werte.mannschaften} />
      ) : ansicht === "spiele" ? (
        <SpieleStatistik saison={werte.saison} />
      ) : (
        <BefundeStatistik
          werte={werte.auswertung}
          regelnamen={regelnamen}
          staffelId={staffelId}
        />
      )}

      {werte !== null && ansicht === "karten" && <Nachholen staffelId={staffelId} />}
    </Tafel>
  );
}

/** Für den, der mitten in der Saison umsteigt oder einen Ausfall hatte. */
function Nachholen({ staffelId }: { staffelId: string }) {
  const [stand, setStand] = useState<"" | "laeuft" | "angefordert">("");
  const [fehler, setFehler] = useState("");

  async function nachholen() {
    setStand("laeuft");
    setFehler("");
    try {
      await fordereAuftragAn("karten", staffelId || undefined);
      setStand("angefordert");
    } catch (f) {
      setStand("");
      setFehler(meldung(f));
    }
  }

  return (
    <div className={seite.laden}>
      <div className={seite.zeile}>
        <Knopf
          groesse="sm"
          auspraegung="sekundaer"
          onClick={() => void nachholen()}
          disabled={stand !== ""}
        >
          Karten der Saison nachholen
        </Knopf>
        <span className={seite.vorgangHinweis}>
          Falls Spiele fehlen. Befunde und Haken bleiben.
        </span>
      </div>
      {stand === "angefordert" && (
        <Hinweis ton="neutral">
          Angefordert. Steht unter „Prüflauf“; danach stehen die Karten hier.
        </Hinweis>
      )}
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
    </div>
  );
}
