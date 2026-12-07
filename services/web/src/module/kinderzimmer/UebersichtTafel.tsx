import { Link } from "react-router-dom";

import { Abschnitt, Etikett, Hinweis, Leerzustand } from "../../ui";
import type { Aufnahme, Einstellungen, Figur, Geraet, Uebersicht } from "./api";
import { GeraeteStand } from "./bausteine";
import stil from "./KinderzimmerSeite.module.css";
import { anzahl, istEingerichtet, zeit } from "./texte";

const PFAD = "/modul/kinderzimmer";

interface Props {
  uebersicht: Uebersicht;
  einstellungen: Einstellungen;
  figuren: readonly Figur[];
  aufnahmen: readonly Aufnahme[];
  geraete: readonly Geraet[];
}

interface Schritt {
  ziel: string;
  wort: string;
  /** `null` für die Grenzen: Sie gelten immer schon, sie sind kein Schritt. */
  erledigt: boolean | null;
  satz: string;
}

/**
 * Die Fläche, auf der die Kachel landet.
 *
 * Sie beantwortet die zwei Fragen, mit denen man dieses Artefakt aufmacht:
 * beim ersten Mal „was muss ich tun", danach „läuft es noch". Vorher lag
 * hier der Spielekatalog - ein guter Text, aber keine Antwort auf beides,
 * und die nötige Reihenfolge (Gerät, Aufnahmen, Figuren, Grenzen) stand
 * nirgends. Die Bereichsleiste nennt sie genau umgekehrt.
 *
 * Die Schritte verschwinden, sobald sie getan sind. Eine Checkliste, die
 * nach einer Woche noch dasteht, ist Möbel; danach zählt nur der Zustand.
 */
export function UebersichtTafel({
  uebersicht,
  einstellungen,
  figuren,
  aufnahmen,
  geraete,
}: Props) {
  const grenzen =
    `Lautstärke höchstens ${einstellungen.lautstaerke_max} %, ` +
    `Licht höchstens ${einstellungen.helligkeit_max} %, ` +
    `still nach ${anzahl(einstellungen.ruhe_nach_min, "Minute", "Minuten")}`;

  const bereite = uebersicht.spiele.filter((s) => s.bereit);
  // Nicht `spiel.aktiv`: Maßgeblich ist, was in den Einstellungen steht -
  // dieselbe Liste, die das Gerät im Manifest bekommt.
  const aktive = bereite.filter((s) => einstellungen.spiele_aktiv.includes(s.id));

  const schritte: Schritt[] = [
    {
      ziel: "geraete",
      wort: "Gerät anmelden",
      erledigt: geraete.length > 0,
      satz:
        geraete.length > 0
          ? `${geraete.map((g) => `„${g.name}“`).join(", ")} angemeldet.`
          : "Hier entsteht das Token, das in die Firmware des Geräts gehört.",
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
          : "Legt eine Figur mit Tag aufs Gerät, dann steht sie dort zum Anlegen.",
    },
    {
      ziel: "einstellungen",
      wort: "Grenzen setzen",
      erledigt: null,
      satz: `${grenzen}. Prüft das, bevor das Gerät zum Kind kommt.`,
    },
  ];

  const eingerichtet = istEingerichtet({ figuren, aufnahmen, geraete });

  return (
    <>
      {eingerichtet ? (
        <Abschnitt titel="Zustand" regel>
          <dl className={stil.zustand}>
            <dt>{geraete.length === 1 ? "Gerät" : "Geräte"}</dt>
            <dd>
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
            </dd>
            <dt>Inhalt</dt>
            <dd>
              {anzahl(aufnahmen.length, "Aufnahme", "Aufnahmen")},{" "}
              {anzahl(figuren.length, "Figur", "Figuren")}
            </dd>
            <dt>Grenzen</dt>
            <dd>{grenzen}</dd>
          </dl>
        </Abschnitt>
      ) : (
        <Abschnitt titel="Einrichtung" regel>
          <div className={stil.formular}>
            <Hinweis>
              Vier Schritte, dann spielt das Gerät. Eine dauernde Verbindung braucht es
              danach nicht – fällt der Pi aus, spielt es mit dem letzten Stand weiter.
            </Hinweis>
            <ol className={stil.schritte} aria-label="Einrichtung">
              {schritte.map((schritt, i) => (
                <li key={schritt.ziel} className={stil.schritt}>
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
      )}

      <Abschnitt
        titel="Was das Gerät gerade kann"
        beiwort={`${aktive.length} von ${bereite.length} fertigen Spielen`}
        regel
      >
        <div className={stil.formular}>
          {aktive.length === 0 ? (
            <Leerzustand titel="Kein Spiel eingeschaltet">
              Das Gerät leuchtet und klingt erst, wenn mindestens ein Spiel eingeschaltet
              ist – bei den Einstellungen unter „Spiele am Gerät“.
            </Leerzustand>
          ) : (
            <ul className={stil.zustandsliste} aria-label="Eingeschaltete Spiele">
              {aktive.map((spiel) => (
                <li key={spiel.id}>
                  <span>{spiel.titel}</span>
                  <span className={stil.nebensache}>{spiel.alter}</span>
                  {spiel.id === einstellungen.startspiel && (
                    <Etikett>startet damit</Etikett>
                  )}
                </li>
              ))}
            </ul>
          )}
          <Link to={`${PFAD}/spiele`} className={stil.weiter}>
            Warum diese Spiele
            <span aria-hidden="true"> →</span>
          </Link>
        </div>
      </Abschnitt>
    </>
  );
}
