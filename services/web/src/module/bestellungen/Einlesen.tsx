import { useId, useState } from "react";

import { meldung } from "../../api/client";
import { Hinweis } from "../../ui";
import * as api from "./api";
import stil from "./Bestellungen.module.css";
import { Kopf } from "./Kopf";
import { Taste } from "./Taste";

function zaehle(anzahl: number, einzahl: string, mehrzahl: string): string | null {
  if (anzahl === 0) return null;
  return anzahl === 1 ? `1 ${einzahl}` : `${anzahl} ${mehrzahl}`;
}

/** Was mit einem Blatt geschieht (oder geschehen ist), in einem Satz. */
function inhalt(b: api.ImportBlatt): string {
  return [
    b.neu ? "neuer Verkäufer" : "gibt es schon",
    zaehle(b.produkte_neu.length, "neues Produkt", "neue Produkte"),
    zaehle(b.produkte_wieder, "Produkt kommt wieder dazu", "Produkte kommen wieder dazu"),
    zaehle(b.produkte_vorhanden, "Produkt ist schon da", "Produkte sind schon da"),
    b.kundennummer ? "mit Kundennummer" : null,
  ]
    .filter(Boolean)
    .join(", ");
}

/** Liest eine Excel-Liste ein: je Blatt ein Verkäufer, unter dem Namen, den
 *  das Blatt trägt. Erst zeigen, was passiert, dann tun. */
export function Einlesen({
  onZurueck,
  onFertig,
}: {
  onZurueck: () => void;
  onFertig: () => Promise<unknown>;
}) {
  const kennung = useId();
  const [datei, setDatei] = useState<File | null>(null);
  const [blaetter, setBlaetter] = useState<api.ImportBlatt[] | null>(null);
  const [ohne, setOhne] = useState<string[]>([]);
  const [fertig, setFertig] = useState(false);
  const [laeuft, setLaeuft] = useState(false);
  const [fehler, setFehler] = useState("");

  async function versuche(aktion: () => Promise<void>) {
    setFehler("");
    setLaeuft(true);
    try {
      await aktion();
    } catch (e) {
      setFehler(meldung(e));
    } finally {
      setLaeuft(false);
    }
  }

  function waehle(neu: File) {
    setDatei(neu);
    setBlaetter(null);
    setOhne([]);
    void versuche(async () => setBlaetter(await api.pruefeExcel(neu)));
  }

  const dabei = (blaetter ?? []).filter((b) => !ohne.includes(b.blatt));

  function uebernehmen() {
    if (!datei) return;
    void versuche(async () => {
      setBlaetter(
        await api.liesExcelEin(
          datei,
          dabei.map((b) => b.blatt),
        ),
      );
      setFertig(true);
      await onFertig();
    });
  }

  return (
    <div className={stil.seite}>
      <Kopf
        titel={fertig ? "Die Liste ist eingelesen" : "Excel-Liste einlesen"}
        unter={datei?.name}
        onZurueck={onZurueck}
      />

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {!blaetter && (
        <div className={stil.erstes}>
          <p>
            Jedes Blatt der Datei wird ein Verkäufer mit seinen Produkten. Was schon da
            ist, bleibt. Gelöscht wird nichts.
          </p>
          <div className={stil.dateiwahl}>
            <input
              id={kennung}
              type="file"
              className={stil.versteckt}
              accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              disabled={laeuft}
              onChange={(e) => {
                const gewaehlt = e.target.files?.[0];
                // Sonst löst dieselbe Datei beim zweiten Versuch nichts aus.
                e.target.value = "";
                if (gewaehlt) waehle(gewaehlt);
              }}
            />
            <label htmlFor={kennung} className={stil.taste} data-art="haupt">
              {laeuft ? "Wird gelesen …" : "Datei auswählen"}
            </label>
          </div>
        </div>
      )}

      {blaetter && (
        <>
          <ul className={stil.produkte}>
            {blaetter.map((b) => (
              <li key={b.blatt} className={stil.reihe}>
                <div className={stil.produkt}>
                  <strong>{b.verkaeufer}</strong>
                  <span className={stil.leise}>{inhalt(b)}</span>
                  {b.hinweise.map((h) => (
                    <span key={h} className={stil.warnung}>
                      {h}
                    </span>
                  ))}
                  {!fertig && b.produkte_neu.length > 0 && (
                    <details className={stil.vorschau}>
                      <summary>Produkte ansehen</summary>
                      <ul>
                        {b.produkte_neu.map((p) => (
                          <li key={`${p.name}/${p.packung}`}>
                            {[p.name, p.packung].filter(Boolean).join(", ")}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>
                {!fertig && (
                  <label className={stil.haken}>
                    <input
                      type="checkbox"
                      aria-label={`${b.verkaeufer} einlesen`}
                      checked={!ohne.includes(b.blatt)}
                      onChange={(e) =>
                        setOhne((alt) =>
                          e.target.checked
                            ? alt.filter((x) => x !== b.blatt)
                            : [...alt, b.blatt],
                        )
                      }
                    />
                  </label>
                )}
              </li>
            ))}
          </ul>

          <footer className={stil.fuss}>
            {fertig ? (
              <Taste art="haupt" onClick={onZurueck}>
                Zu den Verkäufern
              </Taste>
            ) : (
              <>
                <Taste onClick={() => setBlaetter(null)}>Andere Datei</Taste>
                <Taste
                  art="haupt"
                  disabled={laeuft || dabei.length === 0}
                  onClick={uebernehmen}
                >
                  {laeuft ? "Wird eingelesen …" : "Einlesen"}
                </Taste>
              </>
            )}
          </footer>
        </>
      )}
    </div>
  );
}
