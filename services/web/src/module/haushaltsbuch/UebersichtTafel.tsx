import { Abschnitt, Etikett, Hinweis, Karte, Leerzustand } from "../../ui";
import type { PersonBilanz, PostenZeile, Uebersicht, Umbuchung } from "./api";
import { alsEuro, alsProzent, alsZahl, monatswort, rhythmus } from "./geld";
import type { Daten } from "./daten";
import stil from "./HaushaltsbuchSeite.module.css";
import { WeiterZu } from "./nurLesen";
import { useNurLesen } from "./nurLesenKontext";

interface Props {
  daten: Daten;
}

/* Den Monat wählt die Hülle in der Titelzeile - sie hält den Zeitraum. */
export function UebersichtTafel({ daten }: Props) {
  const nurLesen = useNurLesen();
  const { uebersicht } = daten;

  if (daten.posten.length === 0) {
    const eingerichtet = daten.personen.length > 0 && daten.konten.length > 0;
    return (
      <Leerzustand titel="Noch kein Posten erfasst">
        {nurLesen ? (
          <>
            Hier ist noch nichts eingetragen. Das übernimmt, wer das Haushaltsbuch
            verwaltet - sobald Posten da sind, steht hier, wer wie viel einzahlt.
          </>
        ) : eingerichtet ? (
          <>
            Personen und Konten stehen. Trag jetzt ein, was jeden Monat kommt und geht -
            diese Seite rechnet daraus aus, wer wie viel einzahlt.
            <p className={stil.leerknopf}>
              <WeiterZu bereich="posten">Ersten Posten eintragen →</WeiterZu>
            </p>
          </>
        ) : (
          <>
            Zuerst kommen die Personen und Konten, dort mit einem Griff auch die üblichen
            Kategorien. Danach trägst du ein, was jeden Monat kommt und geht - und diese
            Seite rechnet aus, wer wie viel einzahlt.
            <p className={stil.leerknopf}>
              <WeiterZu bereich="stammdaten">Konten & Personen einrichten →</WeiterZu>
            </p>
          </>
        )}
      </Leerzustand>
    );
  }

  return (
    <>
      {uebersicht.gemeinschaft.ohne_aufteilung.length > 0 && (
        <Hinweis ton="warnung">
          Diese gemeinsamen Posten hat niemand übernommen und sie fehlen deshalb in jeder
          Einzahlung: {uebersicht.gemeinschaft.ohne_aufteilung.join(", ")}. Trage unter
          Posten eine Aufteilung ein.
        </Hinweis>
      )}

      <div className={stil.bilanzen}>
        {uebersicht.personen.map((person) => (
          <Bilanzkarte key={person.person_id} person={person} />
        ))}
        <Gemeinschaftskarte uebersicht={uebersicht} />
      </div>

      <Umbuchungen uebersicht={uebersicht} />

      <Zeilenblock
        titel={`Im ${monatswort(uebersicht.monat)} bucht die Bank ab`}
        leer="In diesem Monat bucht nichts ab."
        zeilen={seltenesZuerst(uebersicht.faellig)}
        spalte="Betrag"
        wert={(z) => z.betrag}
        fuss={`zusammen ${alsEuro(String(summe(uebersicht.faellig, (z) => z.betrag)))}`}
      />

      <Zeilenblock
        titel="Rücklagen"
        leer="Alles kommt monatlich — es muss nichts zurückgelegt werden."
        zeilen={uebersicht.ruecklagen}
        spalte="zurückgelegt"
        wert={(z) => z.ruecklagenstand}
        fuss={`zusammen ${alsEuro(uebersicht.ruecklagen_summe)}`}
      />
    </>
  );
}

/**
 * Das Seltene nach oben.
 *
 * Was jeden Monat gleich abgeht, weiss man auswendig; die Frage an diese
 * Liste ist, was DIESEN Monat anders ist. Innerhalb beider Gruppen bleibt
 * die Reihenfolge, die der Dienst liefert - nach Kategorie und Name.
 */
function seltenesZuerst(zeilen: PostenZeile[]): PostenZeile[] {
  return [
    ...zeilen.filter((zeile) => zeile.intervall_monate > 1),
    ...zeilen.filter((zeile) => zeile.intervall_monate <= 1),
  ];
}

function summe(zeilen: PostenZeile[], wert: (zeile: PostenZeile) => string): number {
  return zeilen.reduce((bisher, zeile) => bisher + alsZahl(wert(zeile)), 0);
}

function Bilanzkarte({ person }: { person: PersonBilanz }) {
  const einkommen = alsZahl(person.einnahmen) + alsZahl(person.gutschrift_gemeinschaft);
  const knapp = alsZahl(person.rest) < 0;

  return (
    <Karte className={stil.bilanz}>
      <div className={stil.bilanzkopf}>
        <h3 className={stil.bilanzname}>{person.name}</h3>
        <Etikett ton={knapp ? "fehler" : "neutral"}>
          {knapp ? "Unterdeckung" : `${alsProzent(person.sparquote)} gespart`}
        </Etikett>
      </div>

      <Balken person={person} einkommen={einkommen} />

      <dl className={stil.zahlen}>
        <Zahl name="Einkommen" wert={alsEuro(String(einkommen))} />
        <Zahl name="Feste Kosten" wert={alsEuro(person.feste_kosten)} />
        <Zahl
          name="davon in die Gemeinschaft"
          wert={alsEuro(person.einzahlung_gemeinschaft)}
          leise
        />
        <Zahl name="Sparen und Anlage" wert={alsEuro(person.sparen)} />
        {alsZahl(person.anlage) > 0 && (
          <Zahl name="Angelegt" wert={alsEuro(person.anlage)} leise />
        )}
        <Zahl name="Frei verfügbar" wert={alsEuro(person.variabel)} />
        <Zahl
          name="Bleibt übrig"
          wert={alsEuro(person.rest)}
          ton={knapp ? "fehler" : "gut"}
        />
        {/* Steht der Rest auf dem Puffer, ist das keine Zufallszahl,
            sondern die Vorgabe - sonst sucht man den Grund. */}
        {alsZahl(person.anlage) > 0 && (
          <Zahl name="davon Puffer" wert={alsEuro(person.sockel)} leise />
        )}
        <Zahl
          name="Sparen wäre möglich bis"
          wert={`${alsEuro(person.moeglich)} (${alsProzent(person.moegliche_sparquote)})`}
          leise
        />
      </dl>

      {person.nach_kategorie.length > 0 && (
        <ul
          className={stil.kategorien}
          aria-label={`Ausgaben von ${person.name} nach Kategorie`}
        >
          {person.nach_kategorie.map((eintrag) => (
            <li key={eintrag.kategorie} className={stil.kategorie}>
              <span>{eintrag.kategorie}</span>
              <span className={stil.kategoriebetrag}>{alsEuro(eintrag.betrag)}</span>
            </li>
          ))}
        </ul>
      )}
    </Karte>
  );
}

/**
 * Ein Band statt dreier Zahlen.
 *
 * Wer monatlich auf seine Fixkosten schaut, will nicht rechnen, sondern
 * sehen, wie viel vom Balken noch ihm gehört.
 */
function Balken({ person, einkommen }: { person: PersonBilanz; einkommen: number }) {
  const teile = [
    { name: "Feste Kosten", wert: alsZahl(person.feste_kosten), klasse: stil.teilFest },
    { name: "Sparen", wert: alsZahl(person.sparen), klasse: stil.teilSparen },
    { name: "Frei verfügbar", wert: alsZahl(person.variabel), klasse: stil.teilVariabel },
    { name: "Übrig", wert: Math.max(0, alsZahl(person.rest)), klasse: stil.teilRest },
  ].filter((teil) => teil.wert > 0);

  const gesamt = teile.reduce((summe, teil) => summe + teil.wert, 0) || 1;
  const beschreibung = teile
    .map((teil) => `${teil.name} ${alsEuro(String(teil.wert))}`)
    .join(", ");

  if (einkommen <= 0) return null;

  return (
    <div
      className={stil.balken}
      role="img"
      aria-label={`${person.name}: ${beschreibung}`}
    >
      {teile.map((teil) => (
        <span
          key={teil.name}
          className={`${stil.teil} ${teil.klasse}`}
          style={{ flexGrow: teil.wert / gesamt }}
        />
      ))}
    </div>
  );
}

function Zahl({
  name,
  wert,
  leise = false,
  ton,
}: {
  name: string;
  wert: string;
  leise?: boolean;
  ton?: "gut" | "fehler";
}) {
  return (
    <div className={`${stil.zahl} ${leise ? stil.zahlLeise : ""}`}>
      <dt>{name}</dt>
      <dd className={ton ? stil[ton] : ""}>{wert}</dd>
    </div>
  );
}

function Gemeinschaftskarte({ uebersicht }: { uebersicht: Uebersicht }) {
  const { gemeinschaft } = uebersicht;

  return (
    <Karte className={stil.bilanz}>
      <div className={stil.bilanzkopf}>
        <h3 className={stil.bilanzname}>Gemeinsam</h3>
        <Etikett ton="neutral">{alsEuro(gemeinschaft.bedarf)} im Monat</Etikett>
      </div>

      <dl className={stil.zahlen}>
        <Zahl name="Gemeinsame Ausgaben" wert={alsEuro(gemeinschaft.ausgaben)} />
        <Zahl name="Gemeinsame Einnahmen" wert={alsEuro(gemeinschaft.einnahmen)} />
        <Zahl name="Muss eingezahlt werden" wert={alsEuro(gemeinschaft.bedarf)} />
      </dl>

      <ul className={stil.kategorien} aria-label="Einzahlungen in die Gemeinschaft">
        {uebersicht.personen.map((person) => (
          <li key={person.person_id} className={stil.kategorie}>
            <span>{person.name} zahlt ein</span>
            <span className={stil.kategoriebetrag}>
              {alsEuro(person.einzahlung_gemeinschaft)}
            </span>
          </li>
        ))}
      </ul>
    </Karte>
  );
}

/**
 * Was jeden Monat von Konto zu Konto muss.
 *
 * Stand früher nur als Band im Geldfluss - und war dort zwischen zwei
 * Personen, die sich alles teilen, nicht mehr abzulesen. Hier ist es eine
 * Liste zum Abarbeiten: ein Dauerauftrag je Zeile.
 */
function Umbuchungen({ uebersicht }: { uebersicht: Uebersicht }) {
  // Gemeinsame Posten ohne Aufteilung fehlen hier - davor warnt der
  // Hinweis ganz oben auf dieser Seite schon namentlich.
  const { umbuchungen, gemeinschaft } = uebersicht;
  const jePerson = new Map<string, Umbuchung[]>();
  for (const umbuchung of umbuchungen) {
    jePerson.set(umbuchung.person_id, [
      ...(jePerson.get(umbuchung.person_id) ?? []),
      umbuchung,
    ]);
  }

  return (
    <Abschnitt titel="Umbuchungen im Monat" id="block-umbuchungen" regel>
      {umbuchungen.length === 0 ? (
        <Karte>
          <p className={stil.leer}>
            {gemeinschaft.ohne_aufteilung.length > 0
              ? "Umbuchen lässt sich erst, wenn die gemeinsamen Posten oben jemand übernommen hat."
              : "Es ist nichts umzubuchen: Jeder Posten wird von dem Konto abgebucht, auf dem sein Geld ankommt."}
          </p>
        </Karte>
      ) : (
        <div className={stil.bilanzen}>
          {[...jePerson.values()].map((liste) => (
            <Umbuchungskarte key={liste[0]?.person_id} liste={liste} />
          ))}
        </div>
      )}
    </Abschnitt>
  );
}

function umbuchungssumme(liste: Umbuchung[]): number {
  return liste.reduce((bisher, umbuchung) => bisher + alsZahl(umbuchung.betrag), 0);
}

function Umbuchungskarte({ liste }: { liste: Umbuchung[] }) {
  const person = liste[0]?.person ?? "";
  const ohneKonto = liste.some((umbuchung) => umbuchung.von_konto === null);

  return (
    <Karte className={stil.bilanz}>
      <div className={stil.bilanzkopf}>
        <h3 className={stil.bilanzname}>{person}</h3>
        <Etikett ton="neutral">{`zusammen ${alsEuro(String(umbuchungssumme(liste)))}`}</Etikett>
      </div>

      <ul className={stil.umbuchungen} aria-label={`Umbuchungen von ${person}`}>
        {liste.map((umbuchung) => (
          <li
            key={`${umbuchung.von_konto ?? ""}->${umbuchung.nach_konto}`}
            className={stil.umbuchung}
          >
            <span>
              {umbuchung.von_konto ?? "ohne eigenes Konto"} → {umbuchung.nach_konto}
            </span>
            <span className={stil.kategoriebetrag}>{alsEuro(umbuchung.betrag)}</span>
          </li>
        ))}
      </ul>

      {ohneKonto && (
        <p className={stil.leer}>
          {person} hat kein eigenes Konto. Unter Konten & Personen eingetragen, steht
          hier, von wo überwiesen wird.
        </p>
      )}
    </Karte>
  );
}

function Zeilenblock({
  titel,
  leer,
  zeilen,
  spalte,
  wert,
  fuss,
}: {
  titel: string;
  leer: string;
  zeilen: PostenZeile[];
  spalte: string;
  wert: (zeile: PostenZeile) => string;
  fuss?: string;
}) {
  return (
    <Abschnitt titel={titel} id={`block-${spalte}`} regel>
      {zeilen.length === 0 ? (
        <Karte>
          <p className={stil.leer}>{leer}</p>
        </Karte>
      ) : (
        <div className={stil.rollbereich}>
          <table className={stil.tabelle}>
            <caption className="nur-vorlesen">{titel}</caption>
            <thead>
              <tr>
                <th scope="col">Posten</th>
                <th scope="col">Konto</th>
                <th scope="col">Rhythmus</th>
                <th scope="col" className={stil.rechts}>
                  monatlich
                </th>
                <th scope="col" className={stil.rechts}>
                  {spalte}
                </th>
              </tr>
            </thead>
            <tbody>
              {zeilen.map((zeile) => (
                <tr key={zeile.id}>
                  <td>
                    {zeile.name}
                    <span className={stil.unterzeile}>{zeile.kategorie}</span>
                  </td>
                  <td>{zeile.konto}</td>
                  <td>{rhythmus(zeile.intervall_monate, zeile.faellige_monate)}</td>
                  <td className={stil.rechts} data-spalte="im Monat">
                    {alsEuro(zeile.monatsrate)}
                  </td>
                  <td className={`${stil.rechts} ${stil.betont}`} data-spalte={spalte}>
                    {alsEuro(wert(zeile))}
                  </td>
                </tr>
              ))}
            </tbody>
            {fuss && (
              <tfoot>
                <tr>
                  <td colSpan={4}></td>
                  <td className={`${stil.rechts} ${stil.betont}`}>{fuss}</td>
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      )}
    </Abschnitt>
  );
}
