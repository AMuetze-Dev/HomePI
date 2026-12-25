import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "../../api/client";

import { useDarf } from "../../anmeldung/kontext";
import {
  Etikett,
  Feld,
  Hinweis,
  Knopf,
  Leerzustand,
  Platzhalter,
  Segmentwahl,
  Tafel,
  Textfeld,
  useBestaetigung,
} from "../../ui";
import * as api from "./api";
import {
  ARTNAME,
  GERAETNAME,
  type Art,
  type Rezept,
  type RezeptEingabe,
  type Schritt,
  type Status,
} from "./api";
import { dauer, euro, gramm, makros, meldung } from "./darstellung";
import { leseSchritt, leseZutat } from "./eingabe";
import { Etiketten } from "./Etiketten";
import { ADRESSE, ID } from "./gemeinsam";
import stil from "./VorkochenSeite.module.css";

type Filter = "bewaehrt" | "probieren" | "verworfen";

const FILTER: { wert: Filter; wort: string }[] = [
  { wert: "bewaehrt", wort: "Bewährt" },
  { wert: "probieren", wort: "Zum Probieren" },
  { wert: "verworfen", wort: "Verworfen" },
];

const ARTEN: { wert: Art; wort: string }[] = (Object.keys(ARTNAME) as Art[]).map((a) => ({
  wert: a,
  wort: ARTNAME[a],
}));

const STATUSWORT: Record<Status, string> = {
  neu: "Idee",
  probe: "Probe",
  bewaehrt: "Bewährt",
  verworfen: "Verworfen",
};

function passt(r: Rezept, filter: Filter): boolean {
  if (filter === "probieren") return r.status === "neu" || r.status === "probe";
  return r.status === filter;
}

export function Rezeptseite({ rezeptId }: { rezeptId?: string | undefined }) {
  if (rezeptId) return <Rezeptansicht key={rezeptId} id={rezeptId} />;
  return <Rezeptliste />;
}

function Rezeptliste() {
  const [rezepte, setRezepte] = useState<Rezept[] | null>(null);
  const [fehler, setFehler] = useState("");
  const [filter, setFilter] = useState<Filter>("bewaehrt");
  const [neu, setNeu] = useState(false);
  const darf = useDarf(ID, "nutzer");

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setRezepte(await api.ladeRezepte(signal));
    } catch (f) {
      if (!signal?.aborted) setFehler(meldung(f));
    }
  }, []);

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    return () => abbruch.abort();
  }, [laden]);

  const sichtbar = (rezepte ?? []).filter((r) => passt(r, filter));

  return (
    <Tafel
      titel="Rezepte"
      beiwort={
        rezepte
          ? `${rezepte.filter((r) => r.status === "bewaehrt").length} bewährt`
          : undefined
      }
      aktionen={
        darf && !neu ? (
          <Knopf auspraegung="primaer" onClick={() => setNeu(true)}>
            Rezept anlegen
          </Knopf>
        ) : undefined
      }
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {neu && (
        <Rezeptformular
          vorlage={null}
          fertig={() => {
            setNeu(false);
            void laden();
          }}
          abbrechen={() => setNeu(false)}
        />
      )}

      <Segmentwahl
        beschriftung="Welche Rezepte"
        optionen={FILTER}
        wert={filter}
        beiWahl={setFilter}
      />

      {rezepte === null ? (
        <div role="status" aria-label="Rezepte werden geladen">
          <Platzhalter hoehe="12rem" />
        </div>
      ) : sichtbar.length === 0 ? (
        <Leerzustand titel="Hier ist nichts">
          {filter === "bewaehrt"
            ? "Bewährt ist, was ihr kennt und wieder essen wollt. Legt eines an, oder probiert eine Idee aus und gebt ihr danach einen Daumen."
            : filter === "probieren"
              ? "Neue Ideen erscheinen hier und auf der Wochenseite."
              : "Was ihr nicht wieder essen wollt, landet hier - und kommt nicht mehr in die Woche."}
        </Leerzustand>
      ) : (
        <ul className={stil.zeilen}>
          {sichtbar.map((r) => (
            <li key={r.id} className={stil.zeile}>
              <Link className={stil.zeilenlink} to={`${ADRESSE}/rezepte/${r.id}`}>
                {r.name}
              </Link>
              <span className={stil.leise}>
                {ARTNAME[r.art]} · {r.kueche} · {dauer(r.dauer_min)}
              </span>
              {r.status !== "bewaehrt" && <Etikett>{STATUSWORT[r.status]}</Etikett>}
              {r.zutaten.some((z) => !z.zugeordnet) && (
                <Etikett ton="warnung">Nährwerte fehlen</Etikett>
              )}
            </li>
          ))}
        </ul>
      )}
    </Tafel>
  );
}

/** Ein Rezept unter seiner eigenen Adresse - dorthin führt der QR-Code der Dose. */
function Rezeptansicht({ id }: { id: string }) {
  const [bestaetige, bestaetigung] = useBestaetigung();
  const [rezept, setRezept] = useState<Rezept | null | "weg">(null);
  const [drucker, setDrucker] = useState(false);
  const [fehler, setFehler] = useState("");
  const [aendern, setAendern] = useState(false);
  const [anzahl, setAnzahl] = useState("");
  const darf = useDarf(ID, "nutzer");
  const navigate = useNavigate();
  const zurListe = () => void navigate(`${ADRESSE}/rezepte`);

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      try {
        setRezept(await api.ladeRezept(id, signal));
      } catch (f) {
        if (signal?.aborted) return;
        if (f instanceof ApiError && f.status === 404) setRezept("weg");
        else setFehler(meldung(f));
      }
    },
    [id],
  );

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    api.ladeEinstellungen().then(
      (e) => setDrucker(Boolean(e.drucker)),
      () => setDrucker(false),
    );
    return () => abbruch.abort();
  }, [laden]);

  async function tu(was: () => Promise<unknown>, danach?: () => void) {
    setFehler("");
    try {
      await was();
      if (danach) danach();
      else await laden();
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  const zurueck = (
    <Knopf auspraegung="leise" onClick={zurListe}>
      Alle Rezepte
    </Knopf>
  );

  if (rezept === null) {
    return (
      <Tafel titel="Rezept" aktionen={zurueck}>
        {fehler ? (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        ) : (
          <div role="status" aria-label="Rezept wird geladen">
            <Platzhalter hoehe="16rem" />
          </div>
        )}
      </Tafel>
    );
  }
  if (rezept === "weg") {
    return (
      <Tafel titel="Rezept" aktionen={zurueck}>
        <Leerzustand titel="Dieses Rezept gibt es nicht mehr">
          Es wurde gelöscht. Was auf der Dose steht, stimmt trotzdem noch - die Nährwerte
          stehen auch auf dem Etikett.
        </Leerzustand>
      </Tafel>
    );
  }

  const r = rezept;
  const vorschlag = r.art === "gericht" ? r.portionen : 1;
  const stueck = Math.min(96, Math.max(1, Math.round(Number(anzahl) || vorschlag)));

  return (
    <Tafel
      titel={r.name}
      beiwort={`${ARTNAME[r.art]} · ${r.kueche} · ${dauer(r.dauer_min)}`}
      aktionen={zurueck}
    >
      {bestaetigung}
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      {aendern ? (
        <Rezeptformular
          vorlage={r}
          fertig={() => {
            setAendern(false);
            void laden();
          }}
          abbrechen={() => setAendern(false)}
        />
      ) : (
        <>
          {r.status !== "bewaehrt" && (
            <p>
              <Etikett>{STATUSWORT[r.status]}</Etikett>
            </p>
          )}
          {r.beschreibung && <p>{r.beschreibung}</p>}
          <p className={stil.makrozeile}>
            {makros(r.naehrwerte)}{" "}
            <span className={stil.leise}>
              {r.art === "gericht" ? "je Portion" : "je 100 g gekocht"}
            </span>
          </p>
          <p className={stil.leise}>
            {r.kosten !== null && `${euro(r.kosten)} · `}
            {r.portionen} Portionen · Ertrag {Math.round(r.ertrag_faktor * 100)} %
            {r.gut + r.schlecht > 0 && ` · ${r.gut} × gut, ${r.schlecht} × nicht`}
          </p>
          {r.zutaten.some((z) => !z.zugeordnet) && (
            <Hinweis ton="warnung">
              Für manche Zutaten fehlen Nährwerte - die Zahlen sind deshalb zu niedrig.
              Unter „Zutaten“ lassen sie sich zuordnen.
            </Hinweis>
          )}
          <h3 className={stil.blocktitel}>Zutaten</h3>
          <ul className={stil.liste}>
            {r.zutaten.map((z) => (
              <li key={z.zutat_id}>
                {z.name} {gramm(z.gramm)}
              </li>
            ))}
          </ul>
          <h3 className={stil.blocktitel}>Schritte</h3>
          <ol className={stil.liste}>
            {r.schritte.map((s, i) => (
              <li key={i}>
                <span className={stil.leise}>
                  {GERAETNAME[s.geraet]}
                  {s.temperatur !== null && ` ${s.temperatur} °C`}
                  {s.passiv_min > 0 && `, ${s.passiv_min} min`}:
                </span>{" "}
                {s.text}
              </li>
            ))}
          </ol>

          <h3 className={stil.blocktitel}>Etiketten</h3>
          <div className={stil.anzahlfeld}>
            <Feld
              beschriftung="Wie viele"
              type="number"
              inputMode="numeric"
              min={1}
              max={96}
              placeholder={String(vorschlag)}
              value={anzahl}
              onChange={(e) => setAnzahl(e.target.value)}
            />
          </div>
          <Etiketten
            anzahl={stueck}
            drucker={drucker}
            darf={darf}
            drucken={() => api.druckeRezept(r.id, stueck)}
            pdf={api.rezeptEtiketten(r.id, stueck)}
          />

          {darf && (
            <div className={stil.handlung}>
              {r.status !== "bewaehrt" && (
                <Knopf
                  groesse="sm"
                  auspraegung="sekundaer"
                  onClick={() => void tu(() => api.setzeStatus(r.id, "bewaehrt"))}
                >
                  Kenne ich
                </Knopf>
              )}
              {r.status === "neu" && (
                <Knopf
                  groesse="sm"
                  auspraegung="sekundaer"
                  onClick={() => void tu(() => api.setzeStatus(r.id, "probe"))}
                >
                  Probieren
                </Knopf>
              )}
              {r.status !== "verworfen" && (
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  onClick={() => void tu(() => api.setzeStatus(r.id, "verworfen"))}
                >
                  Weg
                </Knopf>
              )}
              <Knopf groesse="sm" auspraegung="leise" onClick={() => setAendern(true)}>
                Ändern
              </Knopf>
              <Knopf
                groesse="sm"
                auspraegung="leise"
                onClick={() => {
                  void bestaetige({
                    titel: `„${r.name}“ löschen?`,
                    text: "Das lässt sich nicht rückgängig machen.",
                    ja: "Löschen",
                    gefaehrlich: true,
                  }).then((ja) => {
                    if (ja) void tu(() => api.loescheRezept(r.id), zurListe);
                  });
                }}
              >
                Löschen
              </Knopf>
            </div>
          )}
        </>
      )}
    </Tafel>
  );
}

// --- Formular ------------------------------------------------------------------------

function schrittZeile(s: Schritt): string {
  if (s.geraet === "hand" && s.aktiv_min === 5) return s.text;
  const grad = s.temperatur !== null ? ` ${s.temperatur} °C` : "";
  return `${GERAETNAME[s.geraet]}${grad} ${s.aktiv_min + s.passiv_min} min: ${s.text}`;
}

function Rezeptformular({
  vorlage,
  fertig,
  abbrechen,
}: {
  vorlage: Rezept | null;
  fertig: () => void;
  abbrechen: () => void;
}) {
  const [name, setName] = useState(vorlage?.name ?? "");
  const [art, setArt] = useState<Art>(vorlage?.art ?? "gericht");
  const [kueche, setKueche] = useState(vorlage?.kueche ?? "gemischt");
  const [portionen, setPortionen] = useState(String(vorlage?.portionen ?? 4));
  const [ertrag, setErtrag] = useState(
    String(Math.round((vorlage?.ertrag_faktor ?? 1) * 100)),
  );
  const [zutaten, setZutaten] = useState(
    vorlage?.zutaten.map((z) => `${z.name} ${Math.round(z.gramm)} g`).join("\n") ?? "",
  );
  const [schritte, setSchritte] = useState(
    vorlage?.schritte.map(schrittZeile).join("\n") ?? "",
  );
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);

  async function speichern(e: FormEvent) {
    e.preventDefault();
    setFehler("");
    const zeilen = zutaten.split("\n").filter((z) => z.trim());
    const gelesen = zeilen.map(leseZutat);
    const kaputt = zeilen.find((_, i) => gelesen[i] === null);
    if (kaputt) {
      setFehler(`Diese Zutat braucht eine Menge, zum Beispiel „Reis 600 g“: ${kaputt}`);
      return;
    }
    const daten: RezeptEingabe = {
      name: name.trim(),
      art,
      kueche: kueche.trim() || "gemischt",
      beschreibung: vorlage?.beschreibung ?? "",
      portionen: Number(portionen) || 1,
      ertrag_faktor: (Number(ertrag) || 100) / 100,
      zutaten: gelesen.filter((z) => z !== null),
      schritte: schritte
        .split("\n")
        .map(leseSchritt)
        .filter((s) => s !== null),
    };
    setSendet(true);
    try {
      if (vorlage) await api.aendereRezept(vorlage.id, daten);
      else await api.legeRezeptAn(daten);
      fertig();
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => void speichern(e)}
      aria-label="Rezept"
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      <Feld
        beschriftung="Name"
        value={name}
        required
        maxLength={120}
        onChange={(e) => setName(e.target.value)}
      />
      <Segmentwahl beschriftung="Art" optionen={ARTEN} wert={art} beiWahl={setArt} />
      <div className={stil.raster}>
        <Feld
          beschriftung="Portionen"
          type="number"
          min={1}
          max={20}
          value={portionen}
          onChange={(e) => setPortionen(e.target.value)}
        />
        <Feld
          beschriftung="Ertrag (%)"
          hinweis="Gekocht im Verhältnis zu roh: Reis 250, Hähnchen 75"
          type="number"
          min={20}
          max={400}
          value={ertrag}
          onChange={(e) => setErtrag(e.target.value)}
        />
        <Feld
          beschriftung="Küche"
          value={kueche}
          maxLength={40}
          onChange={(e) => setKueche(e.target.value)}
        />
      </div>
      <Textfeld
        beschriftung="Zutaten, roh - eine je Zeile"
        rows={6}
        required
        value={zutaten}
        placeholder={"Hähnchenbrust 1,5 kg\nBasmatireis 600 g"}
        onChange={(e) => setZutaten(e.target.value)}
      />
      <Textfeld
        beschriftung="Schritte - einer je Zeile, Gerät und Zeit vorn"
        rows={6}
        required
        value={schritte}
        placeholder={"Hähnchen würfeln und würzen.\nOfen 200 °C 25 min: Backen."}
        onChange={(e) => setSchritte(e.target.value)}
      />
      <div className={stil.handlung}>
        <Knopf auspraegung="primaer" type="submit" disabled={sendet}>
          {vorlage ? "Speichern" : "Anlegen"}
        </Knopf>
        <Knopf auspraegung="leise" type="button" onClick={abbrechen}>
          Abbrechen
        </Knopf>
      </div>
    </form>
  );
}
