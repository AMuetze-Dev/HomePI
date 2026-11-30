import { useEffect, useState } from "react";

import {
  Etikett,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Reihe,
  Tabelle,
  Zelle,
} from "../../ui";
import { type MannschaftKarten, fordereAuftragAn, ladeKartenstatistik } from "./api";
import stil from "./StaffelpilotSeite.module.css";
import { meldung } from "../../api/client";

/**
 * Die erfassten Karten, je Mannschaft und aufklappbar bis zum Spieler.
 *
 * Gewünscht am 30.11.2026. In DFBnet stehen sie auch, aber hier werden sie
 * ohnehin nachgehalten: der Verwarnungszähler nach § 58 rechnet damit. Die
 * Frage dazu stellt ein Verein am Telefon — „wie viele Gelbe hat er schon?“
 */
export function KartenStatistik({ staffelId }: { staffelId: string }) {
  const [zeilen, setZeilen] = useState<MannschaftKarten[] | null>(null);
  const [fehler, setFehler] = useState("");
  const [offen, setOffen] = useState<string | null>(null);
  const [nachholen, setNachholen] = useState<"" | "laeuft" | "angefordert">("");
  const [nachholFehler, setNachholFehler] = useState("");

  async function kartenNachholen() {
    setNachholen("laeuft");
    setNachholFehler("");
    try {
      await fordereAuftragAn("karten", staffelId || undefined);
      setNachholen("angefordert");
    } catch (f) {
      setNachholen("");
      setNachholFehler(meldung(f));
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    setZeilen(null);
    setFehler("");
    ladeKartenstatistik(staffelId || undefined, controller.signal)
      .then(setZeilen)
      .catch((f: unknown) => {
        if (!controller.signal.aborted) setFehler(meldung(f));
      });
    return () => controller.abort();
  }, [staffelId]);

  return (
    <Karte className={stil.stapel}>
      <h2 className={stil.formularTitel}>Karten</h2>
      <p className={stil.vorgangHinweis}>
        Aus den Spielberichten, die ein Prüflauf gelesen hat. Fehlen Spiele — weil du
        mitten in der Saison eingestiegen bist oder der Prüfdienst einen Tag nicht lief —,
        holt der Knopf die Karten der ganzen Saison nach, auch aus freigegebenen
        Berichten. Befunde und Haken bleiben, wie sie sind.
      </p>
      <div className={stil.knoepfe}>
        <Knopf
          groesse="sm"
          auspraegung="sekundaer"
          onClick={() => void kartenNachholen()}
          disabled={nachholen !== ""}
        >
          Karten der Saison nachholen
        </Knopf>
      </div>
      {nachholen === "angefordert" && (
        <Hinweis ton="neutral">
          Angefordert. Steht unter „Prüflauf“; danach stehen die Karten hier.
        </Hinweis>
      )}
      {nachholFehler && (
        <Hinweis ton="fehler" dringend>
          {nachholFehler}
        </Hinweis>
      )}

      {fehler ? (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      ) : zeilen === null ? (
        <div role="status" aria-label="Karten werden geladen">
          <Platzhalter breite="100%" hoehe="6rem" />
        </div>
      ) : zeilen.length === 0 ? (
        <Leerzustand titel="Noch keine Karten erfasst">
          Jeder Prüflauf trägt die Karten der gelesenen Spielberichte ein. Danach steht
          hier, wer wie viele hat.
        </Leerzustand>
      ) : (
        <Tabelle
          beschriftung="Karten je Mannschaft"
          raster="2fr 0.6fr 0.6fr 0.6fr"
          spalten={["Mannschaft", "Gelb", "Gelb-Rot", "Rot"]}
          rechtsBuendig
        >
          {zeilen.map((z) => (
            <Reihe
              key={z.mannschaft}
              onKlick={() => setOffen(offen === z.mannschaft ? null : z.mannschaft)}
              offen={offen === z.mannschaft}
              ausklappung={<Spielerliste zeile={z} />}
            >
              <Zelle>{z.mannschaft}</Zelle>
              <Zelle rechts>{z.gelb}</Zelle>
              <Zelle rechts>{z.gelbrot}</Zelle>
              <Zelle rechts>{z.rot}</Zelle>
            </Reihe>
          ))}
        </Tabelle>
      )}
    </Karte>
  );
}

function Spielerliste({ zeile }: { zeile: MannschaftKarten }) {
  return (
    <div className={stil.befunde}>
      <Tabelle
        beschriftung={`Karten in ${zeile.mannschaft}`}
        raster="2fr 0.6fr 0.6fr 0.6fr"
        rechtsBuendig
      >
        {zeile.spieler.map((s) => (
          <Reihe key={s.pass_nr || s.person}>
            <Zelle>
              {s.person}
              {s.vorwarnung && (
                <>
                  {" "}
                  <Etikett ton="warnung">nächste Gelbe sperrt</Etikett>
                </>
              )}
            </Zelle>
            <Zelle rechts>{s.gelb}</Zelle>
            <Zelle rechts>{s.gelbrot}</Zelle>
            <Zelle rechts>{s.rot}</Zelle>
          </Reihe>
        ))}
      </Tabelle>
    </div>
  );
}
