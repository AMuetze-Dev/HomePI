import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { ApiError, meldung } from "../../api/client";
import { Hinweis, Platzhalter } from "../../ui";
import * as api from "./api";
import { Archiv } from "./Archiv";
import { Bearbeiten, ProduktFenster } from "./Bearbeiten";
import stil from "./Bestellungen.module.css";
import { Einfuehrung } from "./Einfuehrung";
import { EingabeFenster } from "./EingabeFenster";
import { Einlesen } from "./Einlesen";
import { Rueckgaengig } from "./Kopf";
import { Liste } from "./Liste";
import { Mengenpuffer } from "./Mengenpuffer";
import { Start } from "./Start";
import { Taste } from "./Taste";
import { wechselMelden } from "./tippen";
import { datumText } from "./zahl";
import { Bestellzettel } from "./Zettel";
import { Zugang } from "./Zugang";

/** Wohin. Steht in der Adresse, damit das „Zurück" des Tablets eine Ansicht
 *  zurückgeht und nicht aus den Bestellungen heraus. */
interface Ort {
  verkaeufer?: string;
  ansicht?: "bearbeiten" | "zugang" | "archiv" | "einlesen" | "einfuehrung";
  bestellung?: string;
}

const alsSuche = (ort: Ort) => new URLSearchParams({ ...ort }).toString();

/** Was sich rückgängig machen lässt, und wo das dasteht. */
interface Rueckweg {
  ort: string;
  text: string;
  tun: () => Promise<unknown>;
}

function useOrt() {
  const { search, pathname, ...herkunft } = useLocation();
  const state = herkunft.state as { hierher?: boolean } | null;
  const navigate = useNavigate();
  const suche = new URLSearchParams(search);
  const hier = suche.toString();

  useEffect(() => {
    wechselMelden();
    document.documentElement.scrollTo?.({ top: 0, behavior: "instant" });
  }, [hier]);

  return {
    hier,
    lies: (feld: keyof Ort) => suche.get(feld),
    gehe: (ort: Ort, ersetzen = false) =>
      void navigate(
        { pathname, search: alsSuche(ort) },
        { replace: ersetzen, state: { hierher: !ersetzen } },
      ),
    /** Dorthin, wo man herkam - sonst zu `sonst`, etwa nach dem Neuladen. */
    zurueck: (sonst: Ort) => {
      if (state?.hierher) void navigate(-1);
      else void navigate({ pathname, search: alsSuche(sonst) }, { replace: true });
    },
  };
}

export function BestellungenSeite() {
  const { hier, lies, gehe, zurueck } = useOrt();
  const [daten, setDaten] = useState<api.Ueberblick | null>(null);
  const [fehler, setFehler] = useState("");
  const [rueckweg, setRueckweg] = useState<Rueckweg | null>(null);
  const [neu, setNeu] = useState<"verkaeufer" | "produkt" | null>(null);

  const beiFehler = useRef<(e: unknown) => void>(() => undefined);
  const [puffer] = useState(
    () =>
      new Mengenpuffer((id, menge) => api.setzeMenge(id, menge), {
        fehler: (e) => beiFehler.current(e),
        wiederGut: () => setFehler(""),
      }),
  );

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      // Erst speichern, dann holen - sonst springt eine Zahl zurück, die
      // gerade getippt wurde.
      await puffer.leeren().catch(() => undefined);
      if (puffer.wartet) return;
      try {
        const neueDaten = await api.ladeUeberblick(signal);
        if (!signal?.aborted && !puffer.wartet) setDaten(neueDaten);
      } catch (e) {
        if (!signal?.aborted) setFehler(meldung(e));
      }
    },
    [puffer],
  );

  beiFehler.current = (e) => {
    setFehler(meldung(e));
    // Abgelehnt: Was auf dem Schirm steht, stimmt nicht mehr.
    if (e instanceof ApiError && e.status < 500) void laden();
  };

  useEffect(() => {
    const steuerung = new AbortController();
    void laden(steuerung.signal);
    // Das Tablet wird zugeklappt: sofort speichern. Beim Aufklappen
    // nachsehen, ob sich inzwischen etwas geändert hat.
    const wechsel = () => {
      if (document.visibilityState === "hidden") puffer.nebenbei();
      else void laden(steuerung.signal);
    };
    document.addEventListener("visibilitychange", wechsel);
    return () => {
      document.removeEventListener("visibilitychange", wechsel);
      steuerung.abort();
      puffer.nebenbei();
    };
  }, [laden, puffer]);

  async function versuche(aktion: () => Promise<unknown>) {
    setFehler("");
    try {
      await aktion();
    } catch (e) {
      setFehler(meldung(e));
    }
  }

  /** Etwas tun, neu laden und anbieten, es rückgängig zu machen. */
  function mitRueckweg(
    ort: Ort,
    text: string,
    tun: () => Promise<() => Promise<unknown>>,
  ): Promise<void> {
    return versuche(async () => {
      await puffer.leeren();
      const umkehren = await tun();
      await laden();
      setRueckweg({ ort: alsSuche(ort), text, tun: umkehren });
      if (alsSuche(ort) !== hier) gehe(ort, true);
    });
  }

  function zaehle(produktId: string, menge: number) {
    setRueckweg(null);
    setDaten(
      (alt) =>
        alt && {
          ...alt,
          verkaeufer: alt.verkaeufer.map((v) => ({
            ...v,
            produkte: v.produkte.map((p) => (p.id === produktId ? { ...p, menge } : p)),
          })),
        },
    );
    puffer.merke(produktId, menge);
  }

  const zuruecksetzen = (verkaeuferId: string) =>
    void mitRueckweg(
      { verkaeufer: verkaeuferId },
      "Alle Mengen stehen auf 0.",
      async () => {
        const stand = await api.setzeZurueck(verkaeuferId);
        return () => api.stelleMengenHer(verkaeuferId, stand);
      },
    );

  if (!daten) {
    return fehler ? (
      <div className={stil.erstes}>
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
        <Taste onClick={() => void versuche(() => laden())}>Noch einmal versuchen</Taste>
      </div>
    ) : (
      <div role="status" aria-label="Wird geladen">
        <Platzhalter hoehe="24rem" />
      </div>
    );
  }

  const ansicht = lies("ansicht");
  const bestellungId = lies("bestellung");
  const v = daten.verkaeufer.find((x) => x.id === lies("verkaeufer"));

  if (!daten.eingefuehrt || ansicht === "einfuehrung") {
    const erstesMal = !daten.eingefuehrt;
    const raus = () => zurueck({});
    return (
      <Einfuehrung
        onAbbrechen={erstesMal ? undefined : raus}
        onFertig={() => {
          if (!erstesMal) return raus();
          setDaten({ ...daten, eingefuehrt: true });
          // Geht das schief, kommt sie beim nächsten Mal eben noch einmal.
          api.merkeEinfuehrung().catch(() => undefined);
        }}
      />
    );
  }

  const oben = (
    <>
      {fehler && (
        <div className={stil.meldung}>
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        </div>
      )}
      {rueckweg?.ort === hier && (
        <Rueckgaengig
          text={rueckweg.text}
          onTun={() =>
            void versuche(async () => {
              await rueckweg.tun();
              setRueckweg(null);
              await laden();
            })
          }
        />
      )}
    </>
  );

  function inhalt(ueberblick: api.Ueberblick) {
    if (bestellungId) {
      return (
        <Bestellzettel
          key={bestellungId}
          bestellungId={bestellungId}
          oben={oben}
          onZurueck={(id) => zurueck(id ? { verkaeufer: id } : {})}
          onZuruecksetzen={zuruecksetzen}
          onUebernehmen={(b) =>
            void mitRueckweg(
              { verkaeufer: b.verkaeufer_id },
              `Mengen vom ${datumText(b.datum)} übernommen.`,
              async () => {
                const stand = await api.uebernimmBestellung(b.id);
                return () => api.stelleMengenHer(b.verkaeufer_id, stand);
              },
            )
          }
        />
      );
    }
    if (ansicht === "einlesen") {
      return <Einlesen onZurueck={() => zurueck({})} onFertig={() => laden()} />;
    }
    if (!v) {
      return (
        <Start
          verkaeufer={ueberblick.verkaeufer}
          onOeffnen={(id) => gehe({ verkaeufer: id })}
          onNeu={() => setNeu("verkaeufer")}
          onEinlesen={() => gehe({ ansicht: "einlesen" })}
          onAnleitung={() => gehe({ ansicht: "einfuehrung" })}
          oben={
            <>
              {ueberblick.zugang_fehler && (
                <Hinweis ton="warnung">{ueberblick.zugang_fehler}</Hinweis>
              )}
              {oben}
            </>
          }
        />
      );
    }

    const liste = { verkaeufer: v.id };
    if (ansicht === "zugang") {
      return (
        <Zugang
          key={v.id}
          verkaeufer={v}
          onZurueck={() => zurueck(liste)}
          onGespeichert={() => laden()}
        />
      );
    }
    if (ansicht === "archiv") {
      return (
        <Archiv
          key={v.id}
          verkaeufer={v}
          onZurueck={() => zurueck(liste)}
          onOeffnen={(id) => gehe({ bestellung: id })}
        />
      );
    }
    if (ansicht === "bearbeiten") {
      return (
        <Bearbeiten
          verkaeufer={v}
          oben={oben}
          onFertig={() => zurueck(liste)}
          onNeu={() => setNeu("produkt")}
          onAendern={async (p, eingabe) => {
            await api.aendereProdukt(p.id, eingabe);
            await laden();
          }}
          onEntfernen={(p) =>
            void mitRueckweg(
              { ...liste, ansicht: "bearbeiten" },
              `${p.name} ist entfernt.`,
              async () => {
                await api.entferneProdukt(p.id);
                return () => api.holeProduktZurueck(p.id);
              },
            )
          }
          onUmbenennen={async (name) => {
            await api.benenneVerkaeuferUm(v.id, name);
            await laden();
          }}
          onVerkaeuferEntfernen={() =>
            void mitRueckweg({}, `${v.name} ist entfernt.`, async () => {
              await api.entferneVerkaeufer(v.id);
              return () => api.holeVerkaeuferZurueck(v.id);
            })
          }
        />
      );
    }
    return (
      <Liste
        key={v.id}
        verkaeufer={v}
        oben={oben}
        onMenge={zaehle}
        onZurueck={() => zurueck({})}
        onZugang={() => gehe({ ...liste, ansicht: "zugang" })}
        onNeu={() => setNeu("produkt")}
        onBearbeiten={() => gehe({ ...liste, ansicht: "bearbeiten" })}
        onArchiv={() => gehe({ ...liste, ansicht: "archiv" })}
        onZuruecksetzen={() => zuruecksetzen(v.id)}
        onPdf={() =>
          void versuche(async () => {
            // Auf dem Zettel muss stehen, was auf dem Schirm steht.
            await puffer.leeren();
            gehe({ bestellung: (await api.bestelle(v.id)).id });
          })
        }
      />
    );
  }

  return (
    <>
      {inhalt(daten)}
      {neu === "verkaeufer" && (
        <EingabeFenster
          titel="Neuer Verkäufer"
          angaben={[
            { id: "name", beschriftung: "Name", pflicht: true },
            {
              id: "kundennummer",
              beschriftung: "Kundennummer (wenn es eine gibt)",
              hoechstens: 300,
            },
          ]}
          onSpeichern={async (w) => {
            const angelegt = await api.legeVerkaeuferAn({
              name: w.name ?? "",
              kundennummer: w.kundennummer ?? "",
            });
            await laden();
            gehe({ verkaeufer: angelegt.id });
          }}
          schliessen={() => setNeu(null)}
        />
      )}
      {neu === "produkt" && v && (
        <ProduktFenster
          verkaeufer={v}
          onSpeichern={async (eingabe) => {
            await api.legeProduktAn(v.id, eingabe);
            await laden();
          }}
          schliessen={() => setNeu(null)}
        />
      )}
    </>
  );
}
