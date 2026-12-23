import { useState } from "react";

import {
  Abschnitt,
  Aufklappung,
  Etikett,
  Feld,
  Knopf,
  Leerzustand,
  useAufklappung,
} from "../../ui";
import {
  aendereKategorie,
  aendereKonto,
  aenderePerson,
  entferneKategorie,
  entferneKonto,
  entfernePerson,
  legeGrundgeruestAn,
  legeKategorieAn,
  legeKontoAn,
  legePersonAn,
  type Kategorie,
  type Konto,
  type Kontoart,
  type Person,
} from "./api";
import type { Daten } from "./daten";
import stil from "./HaushaltsbuchSeite.module.css";
import { Verwaltend } from "./nurLesen";
import { useNurLesen } from "./nurLesenKontext";
import { Auswahl } from "./PostenTafel";

interface Props {
  daten: Daten;
  aktion: (was: () => Promise<unknown>) => Promise<boolean>;
}

const KONTOARTEN: readonly [Kontoart, string][] = [
  ["verteiler", "Verteiler — hier kommt das Geld an"],
  ["verbrauch", "Verbrauch — hieraus wird der Alltag bezahlt"],
  ["sparen", "Sparen — was liegen bleibt"],
  ["ruecklage", "Rücklage — für die seltenen Abbuchungen"],
];

const KONTOART_WORT: Record<Kontoart, string> = {
  verteiler: "Verteiler",
  verbrauch: "Verbrauch",
  sparen: "Sparen",
  ruecklage: "Rücklage",
};

export function StammdatenTafel({ daten, aktion }: Props) {
  return (
    <>
      <Personen daten={daten} aktion={aktion} />
      <Konten daten={daten} aktion={aktion} />
      <Kategorien daten={daten} aktion={aktion} />
    </>
  );
}

/**
 * Ein Knopfpaar, das an jeder dieser drei Listen gleich aussieht.
 *
 * Ändern steht vor Entfernen, und zwar überall: wer einen Tippfehler sucht,
 * soll ihn nicht neben der Schaltfläche finden, die den Eintrag wegwirft.
 */
function Zeilenknoepfe({
  was,
  onBearbeiten,
  onEntfernen,
}: {
  was: string;
  onBearbeiten: () => void;
  onEntfernen: () => void;
}) {
  if (useNurLesen()) return null;
  return (
    <>
      <Knopf groesse="sm" onClick={onBearbeiten} aria-label={`${was} ändern`}>
        Ändern
      </Knopf>
      <Knopf
        groesse="sm"
        auspraegung="leise"
        onClick={onEntfernen}
        aria-label={`${was} entfernen`}
      >
        Entfernen
      </Knopf>
    </>
  );
}

function Personen({ daten, aktion }: Props) {
  const [bearbeitet, setBearbeitet] = useState<Person | null>(null);
  const [name, setName] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  // Das Formular steht nicht dauernd offen: Anlegen ist selten, die Liste
  // ist das, was man hier ansieht.
  const auf = useAufklappung();
  // Der Puffer, der vor dem Anlegen liegen bleibt. Deutsch angezeigt - sonst
  // steht beim Aendern ein Punkt da, wo jemand ein Komma getippt hat.
  const [sockel, setSockel] = useState("");

  function beginne(person: Person) {
    setBearbeitet(person);
    setName(person.name);
    setSockel(person.sockel.replace(".", ","));
    auf.oeffnen();
  }

  function abbrechen() {
    setBearbeitet(null);
    setName("");
    setSockel("");
    auf.schliessen();
  }

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (name.trim() === "" || laeuft) return;

    const puffer = sockel.trim().replace(/\s/g, "").replace(",", ".");
    setLaeuft(true);
    const geklappt = await aktion(() =>
      bearbeitet
        ? aenderePerson(bearbeitet.id, {
            name: name.trim(),
            sockel: puffer === "" ? "0" : puffer,
          })
        : legePersonAn({ name: name.trim() }),
    );
    setLaeuft(false);
    if (geklappt) abbrechen();
  }

  return (
    <Abschnitt titel="Personen" id="personen" regel>
      {daten.personen.length === 0 ? (
        <Leerzustand titel="Noch niemand eingetragen">
          Wer teilt sich diesen Haushalt? Die Namen hier sind keine Anmeldungen am HomePI
          — sie sagen nur, zwischen wem eine gemeinsame Rechnung aufgeteilt wird.
        </Leerzustand>
      ) : (
        <ul className={stil.zeilenliste} aria-label="Personen">
          {daten.personen.map((person) => (
            <li key={person.id} className={stil.zeile}>
              <span>{person.name}</span>
              <div className={stil.aktionen}>
                <Zeilenknoepfe
                  was={person.name}
                  onBearbeiten={() => beginne(person)}
                  onEntfernen={() => void aktion(() => entfernePerson(person.id))}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      <Verwaltend>
        <div>
          <Knopf {...auf.knopf}>Neue Person</Knopf>
        </div>
        <Aufklappung
          {...auf.bereich}
          titel={bearbeitet ? `„${bearbeitet.name}" ändern` : "Neue Person"}
        >
          <form onSubmit={(e) => void absenden(e)} className={stil.formular}>
            <Feld
              beschriftung="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Aaron"
              autoComplete="off"
            />
            {bearbeitet && (
              <Feld
                beschriftung="Puffer, der liegen bleibt"
                hinweis="Nur für Posten, die sich am Überschuss orientieren: So viel bleibt vorher auf dem Konto."
                value={sockel}
                onChange={(e) => setSockel(e.target.value)}
                inputMode="decimal"
                placeholder="0,00"
              />
            )}
            <div className={stil.formularfuss}>
              <Knopf type="button" auspraegung="leise" onClick={abbrechen}>
                Abbrechen
              </Knopf>
              <Knopf
                type="submit"
                auspraegung="primaer"
                disabled={name.trim() === "" || laeuft}
                grund={name.trim() === "" ? "Erst einen Namen eintragen" : undefined}
              >
                {laeuft
                  ? "Wird gespeichert …"
                  : bearbeitet
                    ? `„${bearbeitet.name}" umbenennen`
                    : "Person anlegen"}
              </Knopf>
            </div>
          </form>
        </Aufklappung>
      </Verwaltend>
    </Abschnitt>
  );
}

function Konten({ daten, aktion }: Props) {
  const [bearbeitet, setBearbeitet] = useState<Konto | null>(null);
  const [name, setName] = useState("");
  const [art, setArt] = useState<Kontoart>("verteiler");
  const [inhaber, setInhaber] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  // Das Formular steht nicht dauernd offen: Anlegen ist selten, die Liste
  // ist das, was man hier ansieht.
  const auf = useAufklappung();

  const inhaberName = new Map(daten.personen.map((p) => [p.id, p.name]));

  function beginne(konto: Konto) {
    setBearbeitet(konto);
    setName(konto.name);
    setArt(konto.art);
    setInhaber(konto.inhaber_id ?? "");
    auf.oeffnen();
  }

  function abbrechen() {
    setBearbeitet(null);
    setName("");
    setArt("verteiler");
    setInhaber("");
    auf.schliessen();
  }

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (name.trim() === "" || laeuft) return;

    setLaeuft(true);
    const geklappt = await aktion(() =>
      bearbeitet
        ? aendereKonto(bearbeitet.id, {
            name: name.trim(),
            art,
            // Ein leeres inhaber_id hiesse beim Ändern "nicht angefasst" -
            // deshalb sagt das eigene Feld, dass es gemeinsam werden soll.
            ...(inhaber === ""
              ? { gemeinschaftlich: true }
              : { inhaber_id: inhaber, gemeinschaftlich: false }),
          })
        : legeKontoAn({
            name: name.trim(),
            art,
            inhaber_id: inhaber === "" ? null : inhaber,
          }),
    );
    setLaeuft(false);
    if (geklappt) abbrechen();
  }

  return (
    <Abschnitt titel="Konten" id="konten" regel>
      {daten.konten.length === 0 ? (
        <Leerzustand titel="Noch kein Konto">
          Ein Konto ohne Inhaber ist ein gemeinsames — darauf liegen die Posten, die
          aufgeteilt werden.
        </Leerzustand>
      ) : (
        <ul className={stil.zeilenliste} aria-label="Konten">
          {daten.konten.map((konto) => (
            <li key={konto.id} className={stil.zeile}>
              <span>
                {konto.name}
                <span className={stil.unterzeile}>
                  {KONTOART_WORT[konto.art]} ·{" "}
                  {konto.inhaber_id === null
                    ? "gemeinsam"
                    : (inhaberName.get(konto.inhaber_id) ?? "unbekannt")}
                </span>
              </span>
              <div className={stil.aktionen}>
                {konto.inhaber_id === null && <Etikett ton="neutral">gemeinsam</Etikett>}
                <Zeilenknoepfe
                  was={konto.name}
                  onBearbeiten={() => beginne(konto)}
                  onEntfernen={() => void aktion(() => entferneKonto(konto.id))}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      <Verwaltend>
        <div>
          <Knopf {...auf.knopf}>Neues Konto</Knopf>
        </div>
        <Aufklappung
          {...auf.bereich}
          titel={bearbeitet ? `„${bearbeitet.name}" ändern` : "Neues Konto"}
        >
          <form onSubmit={(e) => void absenden(e)} className={stil.formular}>
            <Feld
              beschriftung="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Gemeinschaftskonto"
              autoComplete="off"
            />
            <Auswahl
              beschriftung="Art"
              value={art}
              onChange={(wert) => setArt(wert as Kontoart)}
              optionen={KONTOARTEN}
            />
            <Auswahl
              beschriftung="Inhaber"
              value={inhaber}
              onChange={setInhaber}
              optionen={[
                ["", "gemeinsam"],
                ...daten.personen.map((p): [string, string] => [p.id, p.name]),
              ]}
            />
            <div className={stil.formularfuss}>
              <Knopf type="button" auspraegung="leise" onClick={abbrechen}>
                Abbrechen
              </Knopf>
              <Knopf
                type="submit"
                auspraegung="primaer"
                disabled={name.trim() === "" || laeuft}
                grund={name.trim() === "" ? "Erst einen Namen eintragen" : undefined}
              >
                {laeuft
                  ? "Wird gespeichert …"
                  : bearbeitet
                    ? `„${bearbeitet.name}" ändern`
                    : "Konto anlegen"}
              </Knopf>
            </div>
          </form>
        </Aufklappung>
      </Verwaltend>
    </Abschnitt>
  );
}

function Kategorien({ daten, aktion }: Props) {
  const [bearbeitet, setBearbeitet] = useState<Kategorie | null>(null);
  const [name, setName] = useState("");
  const [spart, setSpart] = useState(false);
  const [laeuft, setLaeuft] = useState(false);
  // Das Formular steht nicht dauernd offen: Anlegen ist selten, die Liste
  // ist das, was man hier ansieht.
  const auf = useAufklappung();

  function beginne(kategorie: Kategorie) {
    setBearbeitet(kategorie);
    setName(kategorie.name);
    setSpart(kategorie.zaehlt_als_sparen);
    auf.oeffnen();
  }

  function abbrechen() {
    setBearbeitet(null);
    setName("");
    setSpart(false);
    auf.schliessen();
  }

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (name.trim() === "" || laeuft) return;

    setLaeuft(true);
    const geklappt = await aktion(() =>
      bearbeitet
        ? aendereKategorie(bearbeitet.id, { name: name.trim(), zaehlt_als_sparen: spart })
        : legeKategorieAn({ name: name.trim(), zaehlt_als_sparen: spart }),
    );
    setLaeuft(false);
    if (geklappt) abbrechen();
  }

  return (
    <Abschnitt titel="Kategorien" id="kategorien" regel>
      {daten.kategorien.length === 0 ? (
        <Leerzustand
          titel="Noch keine Kategorie"
          aktion={
            <Verwaltend>
              <Knopf
                auspraegung="primaer"
                onClick={() => void aktion(() => legeGrundgeruestAn())}
              >
                Die üblichen anlegen
              </Knopf>
            </Verwaltend>
          }
        >
          Kategorien fassen Posten zusammen — und sagen, was Verbrauch ist und was Sparen.
          Davon hängt die Sparquote ab.
        </Leerzustand>
      ) : (
        <ul className={stil.zeilenliste} aria-label="Kategorien">
          {daten.kategorien.map((kategorie) => (
            <li key={kategorie.id} className={stil.zeile}>
              <span>{kategorie.name}</span>
              <div className={stil.aktionen}>
                {kategorie.zaehlt_als_sparen && (
                  <Etikett ton="gut">zählt als Sparen</Etikett>
                )}
                <Zeilenknoepfe
                  was={kategorie.name}
                  onBearbeiten={() => beginne(kategorie)}
                  onEntfernen={() => void aktion(() => entferneKategorie(kategorie.id))}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      <Verwaltend>
        <div>
          <Knopf {...auf.knopf}>Neue Kategorie</Knopf>
        </div>
        <Aufklappung
          {...auf.bereich}
          titel={bearbeitet ? `„${bearbeitet.name}" ändern` : "Neue Kategorie"}
        >
          <form onSubmit={(e) => void absenden(e)} className={stil.formular}>
            <Feld
              beschriftung="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Mobilität"
              autoComplete="off"
            />
            <label className={stil.schalter}>
              <input
                type="checkbox"
                checked={spart}
                onChange={(e) => setSpart(e.target.checked)}
              />
              <span>
                Zählt als Sparen
                <span className={stil.unterzeile}>
                  Was hierhin geht, ist kein Verbrauch — es erhöht die Sparquote statt die
                  festen Kosten.
                </span>
              </span>
            </label>
            <div className={stil.formularfuss}>
              <Knopf type="button" auspraegung="leise" onClick={abbrechen}>
                Abbrechen
              </Knopf>
              <Knopf
                type="submit"
                auspraegung="primaer"
                disabled={name.trim() === "" || laeuft}
                grund={name.trim() === "" ? "Erst einen Namen eintragen" : undefined}
              >
                {laeuft
                  ? "Wird gespeichert …"
                  : bearbeitet
                    ? `„${bearbeitet.name}" ändern`
                    : "Kategorie anlegen"}
              </Knopf>
            </div>
          </form>
        </Aufklappung>
      </Verwaltend>
    </Abschnitt>
  );
}
