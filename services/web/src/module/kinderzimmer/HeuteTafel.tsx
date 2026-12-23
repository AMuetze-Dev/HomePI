import { useState } from "react";
import { Link } from "react-router-dom";

import { Abschnitt, Etikett, Hinweis, Knopf, KnopfWeg } from "../../ui";
import type {
  Abend,
  AbendAngebot,
  Aufnahme,
  Einstellungen,
  Ereignis,
  Figur,
  FigurEingabe,
  Geraet,
  UnbekannteFigur,
} from "./api";
import { Auswahl, GeraeteStand } from "./bausteine";
import { Figurformular } from "./FigurenTafel";
import stil from "./KinderzimmerSeite.module.css";
import {
  anzahl,
  istEingerichtet,
  LEERE_FIGUR,
  spieldauer,
  uidLesbar,
  wirkung,
  zeit,
} from "./texte";

const PFAD = "/modul/kinderzimmer";
const RITUALE = "rituale";
/** So viele Meldungen stehen hier; der Rest im Tagebuch. */
const ZULETZT = 5;

interface Props {
  einstellungen: Einstellungen;
  figuren: readonly Figur[];
  aufnahmen: readonly Aufnahme[];
  geraete: readonly Geraet[];
  unbekannte: readonly UnbekannteFigur[];
  protokoll: readonly Ereignis[];
  abend: Abend | null;
  angebot: readonly AbendAngebot[];
  darfAendern: boolean;
  onWaehlen: (wahl: { geschichte: string; lesung: string | null }) => Promise<boolean>;
  onVergessen: () => Promise<boolean>;
  onRitualeEin: () => Promise<boolean>;
  onFigurAnlegen: (werte: FigurEingabe) => Promise<boolean>;
}

/** `g1|l1` - eine Geschichte und welche Aufnahme davon. */
function schluessel(wahl: { geschichte: string; lesung: string | null }): string {
  return `${wahl.geschichte}|${wahl.lesung ?? ""}`;
}

function wer(vorleser: string | null): string {
  return vorleser === null ? "KI-Stimme" : `liest ${vorleser}`;
}

/**
 * Die Fläche, auf der die Kachel landet: was heute ansteht.
 *
 * Vorher stand hier eine Übersicht, die Zahlen wiederholte, die jede andere
 * Fläche auch nennt. Jetzt nur, was man am Abend in die Hand nimmt: die
 * Geschichte aussuchen, einen frisch aufgelegten Tag anlernen, nachsehen, was
 * an der Box los war. Beim ersten Mal steht die Einrichtung davor.
 */
export function HeuteTafel(props: Props) {
  const { einstellungen, figuren, aufnahmen, geraete, unbekannte, protokoll } = props;
  const eingerichtet = istEingerichtet({ figuren, aufnahmen, geraete });

  return (
    <>
      {!eingerichtet && (
        <Einrichtung
          einstellungen={einstellungen}
          figuren={figuren}
          aufnahmen={aufnahmen}
          geraete={geraete}
        />
      )}
      <HeuteAbend {...props} />
      {props.darfAendern && unbekannte.length > 0 && (
        <NeuAufgelegt
          unbekannte={unbekannte}
          aufnahmen={aufnahmen}
          onFigurAnlegen={props.onFigurAnlegen}
        />
      )}
      {eingerichtet && <DieBox einstellungen={einstellungen} geraete={geraete} />}
      {protokoll.length > 0 && <Zuletzt protokoll={protokoll} />}
    </>
  );
}

function HeuteAbend({
  einstellungen,
  figuren,
  geraete,
  abend,
  angebot,
  darfAendern,
  onWaehlen,
  onVergessen,
  onRitualeEin,
}: Props) {
  const gutenacht = figuren.filter((f) => wirkung(f.art) === "abend");
  const ritualeAus =
    !einstellungen.spiele_aktiv.includes(RITUALE) &&
    figuren.some((f) => wirkung(f.art) !== "spiel");
  const [wahl, setWahl] = useState(() =>
    abend ? schluessel(abend) : angebot[0] ? schluessel(angebot[0]) : "",
  );
  const [laeuft, setLaeuft] = useState(false);
  // Die Box fragt in jeder Spielpause nach, spätestens nach einer Minute.
  const holtNoch = geraete.some((g) => g.stand_aktuell === false);

  async function tue(was: () => Promise<boolean>) {
    if (laeuft) return;
    setLaeuft(true);
    await was();
    setLaeuft(false);
  }

  function waehle() {
    const [geschichte = "", lesung = ""] = wahl.split("|");
    void tue(() => onWaehlen({ geschichte, lesung: lesung === "" ? null : lesung }));
  }

  return (
    <Abschnitt
      id="kz-heute-abend"
      titel="Heute Abend"
      beiwort="die Gute-Nacht-Geschichte"
      regel
    >
      <div className={stil.formular}>
        {abend ? (
          <div className={stil.abend}>
            <p className={stil.abendtitel}>{abend.titel}</p>
            <p className={stil.nebensache}>
              {wer(abend.vorleser)} · {spieldauer(abend.dauer_ms)}
            </p>
            <p className={stil.nebensache}>
              {geraete.length === 0
                ? "Noch kein Gerät angemeldet – die Geschichte wartet hier."
                : holtNoch
                  ? "Die Box holt sie in der nächsten Spielpause, spätestens in einer Minute."
                  : "Die Box hat sie."}
            </p>
          </div>
        ) : (
          angebot.length > 0 && (
            <p className={stil.nebensache}>
              Noch keine Geschichte ausgesucht. Die Box spielt dann nichts, wenn die
              Gute-Nacht-Figur aufgelegt wird.
            </p>
          )
        )}

        {angebot.length === 0 ? (
          <p className={stil.nebensache}>
            Noch keine Geschichte zum Anhören. Unter{" "}
            <Link to={`${PFAD}/geschichten`} className={stil.weiter}>
              Geschichten
            </Link>{" "}
            eine schreiben lassen und vertonen – oder selbst einlesen.
          </p>
        ) : (
          darfAendern && (
            <div className={stil.abendwahl}>
              <Auswahl
                beschriftung="Geschichte für heute Abend"
                wert={wahl}
                optionen={angebot.map(
                  (a) =>
                    [
                      schluessel(a),
                      `${a.titel} – ${wer(a.vorleser)} · ${spieldauer(a.dauer_ms)}`,
                    ] as const,
                )}
                beiWahl={setWahl}
              />
              <div className={stil.handlungen}>
                <Knopf
                  auspraegung="primaer"
                  disabled={laeuft || (abend !== null && wahl === schluessel(abend))}
                  onClick={waehle}
                >
                  Für heute Abend
                </Knopf>
                {abend && (
                  <Knopf
                    auspraegung="leise"
                    disabled={laeuft}
                    onClick={() => void tue(onVergessen)}
                  >
                    Keine Geschichte
                  </Knopf>
                )}
              </div>
            </div>
          )
        )}

        {gutenacht.length === 0 ? (
          <p className={stil.nebensache}>
            Noch keine Figur „Gute Nacht“. Legt unter{" "}
            <Link to={`${PFAD}/figuren`} className={stil.weiter}>
              Figuren
            </Link>{" "}
            eine an – sie spielt die Geschichte, die hier ausgesucht ist.
          </p>
        ) : (
          <p className={stil.nebensache}>
            {gutenacht.map((f) => `„${f.name}“`).join(" oder ")} auflegen, dann spielt
            sie. Wegnehmen hält an, zurücklegen spielt weiter.
          </p>
        )}

        {ritualeAus && (
          <Hinweis ton="warnung">
            <span>
              „Rituale“ ist in den Einstellungen ausgeschaltet – Gute-Nacht-Figur und
              Zahnbürste bleiben bis dahin stumm.
            </span>
            {darfAendern && (
              <Knopf
                groesse="sm"
                disabled={laeuft}
                onClick={() => void tue(onRitualeEin)}
              >
                Rituale einschalten
              </Knopf>
            )}
          </Hinweis>
        )}
      </div>
    </Abschnitt>
  );
}

function NeuAufgelegt({
  unbekannte,
  aufnahmen,
  onFigurAnlegen,
}: {
  unbekannte: readonly UnbekannteFigur[];
  aufnahmen: readonly Aufnahme[];
  onFigurAnlegen: (werte: FigurEingabe) => Promise<boolean>;
}) {
  const [uid, setUid] = useState<string | null>(null);

  return (
    <Abschnitt
      id="kz-neu-aufgelegt"
      titel="Neu aufgelegt"
      beiwort="letzte sieben Tage"
      regel
    >
      <div className={stil.formular}>
        <ul className={stil.unbekannt} aria-label="Unbekannte Tags">
          {unbekannte.map((u) => (
            <li key={u.uid} className={stil.unbekanntzeile}>
              <span>
                <span className={stil.mono}>{uidLesbar(u.uid)}</span>
                <span className={stil.beiwortTrenner} aria-hidden="true">
                  ·
                </span>
                <span className={stil.nebensache}>{zeit(u.zuletzt)}</span>
              </span>
              <Knopf
                groesse="sm"
                aria-label={`Tag ${uidLesbar(u.uid)} anlernen`}
                onClick={() => setUid(u.uid)}
              >
                Anlernen
              </Knopf>
            </li>
          ))}
        </ul>
        {uid !== null && (
          <Figurformular
            key={uid}
            anfang={{ ...LEERE_FIGUR, uid }}
            bearbeitet={null}
            aufnahmen={aufnahmen}
            onAbbrechen={() => setUid(null)}
            onSpeichern={async (werte) => {
              const geklappt = await onFigurAnlegen(werte);
              if (geklappt) setUid(null);
              return geklappt;
            }}
          />
        )}
      </div>
    </Abschnitt>
  );
}

function DieBox({
  einstellungen,
  geraete,
}: {
  einstellungen: Einstellungen;
  geraete: readonly Geraet[];
}) {
  return (
    <Abschnitt titel="Die Box" regel>
      <div className={stil.formular}>
        <ul className={stil.zustandsliste} aria-label="Geräte">
          {geraete.map((geraet) => (
            <li key={geraet.id}>
              <span>„{geraet.name}“</span>
              <GeraeteStand geraet={geraet} />
              <span className={stil.nebensache}>
                {geraet.zuletzt_gesehen
                  ? `zuletzt gemeldet ${zeit(geraet.zuletzt_gesehen)}`
                  : "hat sich noch nie gemeldet"}
              </span>
            </li>
          ))}
        </ul>
        <p className={stil.nebensache}>
          Lautstärke höchstens {einstellungen.lautstaerke_max} %, Licht höchstens{" "}
          {einstellungen.helligkeit_max} %, still nach{" "}
          {anzahl(einstellungen.ruhe_nach_min, "Minute", "Minuten")}.
        </p>
      </div>
    </Abschnitt>
  );
}

function Zuletzt({ protokoll }: { protokoll: readonly Ereignis[] }) {
  return (
    <Abschnitt id="kz-zuletzt" titel="Zuletzt an der Box" regel>
      <div className={stil.formular}>
        <ul className={stil.zustandsliste}>
          {protokoll.slice(0, ZULETZT).map((e) => (
            <li key={e.id}>
              <span className={stil.nebensache}>{zeit(e.zeitpunkt)}</span>
              <span>{e.text}</span>
            </li>
          ))}
        </ul>
        <KnopfWeg
          to={`${PFAD}/tagebuch`}
          auspraegung="leise"
          groesse="sm"
          className={stil.wegStart}
        >
          Ganzes Tagebuch
          <span aria-hidden="true"> →</span>
        </KnopfWeg>
      </div>
    </Abschnitt>
  );
}

/** Beim ersten Mal: Gerät, Aufnahmen, Figuren, Grenzen - in dieser Reihenfolge. */
function Einrichtung({
  einstellungen,
  figuren,
  aufnahmen,
  geraete,
}: {
  einstellungen: Einstellungen;
  figuren: readonly Figur[];
  aufnahmen: readonly Aufnahme[];
  geraete: readonly Geraet[];
}) {
  const schritte: {
    ziel: string;
    wort: string;
    erledigt: boolean | null;
    satz: string;
  }[] = [
    {
      ziel: "einstellungen",
      wort: "Gerät anmelden",
      erledigt: geraete.length > 0,
      satz:
        geraete.length > 0
          ? `${geraete.map((g) => `„${g.name}“`).join(", ")} angemeldet.`
          : "Unter Einstellungen, ganz unten: Dort entsteht das Token für die Firmware.",
    },
    {
      ziel: "aufnahmen",
      wort: "Stimmen aufnehmen",
      erledigt: aufnahmen.length > 0,
      satz:
        aufnahmen.length > 0
          ? `${anzahl(aufnahmen.length, "Aufnahme", "Aufnahmen")} gespeichert.`
          : "Ohne Aufnahme bleibt das Gerät stumm – es hat keine eingebaute Stimme.",
    },
    {
      ziel: "figuren",
      wort: "Figuren anlernen",
      erledigt: figuren.length > 0,
      satz:
        figuren.length > 0
          ? `${anzahl(figuren.length, "Figur", "Figuren")} angelegt.`
          : "Legt eine Figur mit Tag aufs Gerät, dann steht sie hier zum Anlernen.",
    },
    {
      ziel: "einstellungen",
      wort: "Grenzen setzen",
      erledigt: null,
      satz:
        `Lautstärke höchstens ${einstellungen.lautstaerke_max} %, ` +
        `Licht höchstens ${einstellungen.helligkeit_max} %. ` +
        "Prüft das, bevor das Gerät zum Kind kommt.",
    },
  ];

  return (
    <Abschnitt titel="Einrichtung" regel>
      <div className={stil.formular}>
        <Hinweis>
          Vier Schritte, dann spielt das Gerät – auch, wenn der Pi später ausfällt.
        </Hinweis>
        <ol className={stil.schritte} aria-label="Einrichtung">
          {schritte.map((schritt, i) => (
            <li key={schritt.wort} className={stil.schritt}>
              <span className={stil.schrittnummer} aria-hidden="true">
                {i + 1}.
              </span>
              <Link to={`${PFAD}/${schritt.ziel}`} className={stil.schrittwort}>
                {schritt.wort}
              </Link>
              {schritt.erledigt === null ? (
                <Etikett>eingestellt</Etikett>
              ) : schritt.erledigt ? (
                <Etikett ton="gut">erledigt</Etikett>
              ) : (
                <Etikett ton="warnung">offen</Etikett>
              )}
              <p className={stil.nebensache}>{schritt.satz}</p>
            </li>
          ))}
        </ol>
      </div>
    </Abschnitt>
  );
}
