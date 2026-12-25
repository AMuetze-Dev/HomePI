import { Abschnitt, Knopf, Regel, Tafel } from "../../ui";
import stil from "./LeitfadenTafel.module.css";

/**
 * Der Weg durch StaffelPilot, in der Reihenfolge, in der man ihn geht.
 *
 * `ziel` ist ein Bereich aus `src/module/register.ts`. Ein Test hält fest,
 * dass es ihn gibt: ein Verweis auf einen unbekannten Bereich landet stumm auf
 * der Übersicht.
 */
export const SCHRITTE = [
  {
    titel: "Einrichten",
    text: "StaffelPilot braucht deinen DFBnet-Zugang und deine Staffeln. Das Passwort wird verschlüsselt abgelegt, die Staffeln holt er selbst aus DFBnet. Das machst du einmal je Saison; später findest du den Zugang unter „Einstellungen“ und die Mannschaften samt ihren höheren unter „Staffeln“.",
    ziel: "einrichten",
    wort: "Zur Einrichtung",
  },
  {
    titel: "Regeln einstellen",
    text: "Alle Regeln der Spielordnung sind vorbelegt, du musst nichts tun. Was du nicht brauchst, schaltest du aus. Bei Fristen kannst du die Werte ändern. Beides gilt nur für dich und deine Staffeln. Ganz unten stehen die Regeldateien: der Quelltext der Prüfungen, für den, der eine Regel selbst schärfen will.",
    ziel: "regeln",
    wort: "Zu den Regeln",
  },
  {
    titel: "Prüflauf starten",
    text: "Ein Klick, und StaffelPilot liest die Spielberichte aus DFBnet und prüft sie. Das dauert ein paar Minuten; du kannst die Seite so lange verlassen. Berichte, die du in DFBnet schon freigegeben hast, lässt er aus.",
    ziel: "prueflauf",
    wort: "Zum Prüflauf",
  },
  {
    titel: "Befunde entscheiden",
    text: "Was auffällt, steht als Befund am Spiel. Zu jedem entscheidest du: zur Kenntnis nehmen, mit Begründung verwerfen oder ein Schreiben daraus machen. Jede Entscheidung lässt sich zurücknehmen, solange kein Schreiben dazu versandt ist.",
    ziel: "spiele",
    wort: "Zur Spielprüfung",
  },
  {
    titel: "Schreiben vorbereiten",
    text: "Aus einem Befund wird eine Mahnung oder ein Antrag ans Sportgericht, mit festen Sätzen und dem passenden Paragrafen. Verschickt wird nichts: Du liest den Entwurf, änderst ihn, wenn du willst, und sendest ihn aus deinem Mailprogramm.",
    ziel: "vorgaenge",
    wort: "Zu den Vorgängen",
  },
  {
    titel: "Abhaken und freigeben",
    text: "Sind alle Befunde eines Spiels entschieden, hakst du es ab. Damit wird die Prüferfreigabe in DFBnet vorgemerkt. Eingetragen wird sie mit deinem DFBnet-Zugang, und erst, wenn du unter „Prüflauf“ die Übertragung freigibst; am Anfang ist sie angehalten. Dort siehst du auch, was eingetragen wurde und was nicht.",
    ziel: "prueflauf",
    wort: "Zum Prüflauf",
  },
  {
    titel: "Nachschlagen",
    text: "Unter „Statistik“ steht, was in der Saison zusammengekommen ist: die Karten bis zum einzelnen Spieler und wer bei der nächsten Gelben gesperrt ist, dazu Tore und Spielausgänge und die Befunde nach Regel, Mannschaft und Monat.",
    ziel: "statistik",
    wort: "Zur Statistik",
  },
] as const;

const FRAGEN = [
  {
    frage: "Mir reicht es, wenn am selben Tag bestätigt wird. Wo stelle ich das ein?",
    antwort:
      "Unter „Regeln“ die Regel „Bestätigung zu spät“ aufklappen und bei Kulanz 6 Stunden eintragen. Aus 18:00 Uhr wird damit Mitternacht. Für die Freigabe durch den Schiedsrichter gibt es dieselbe Einstellung an „Freigabe des Schiedsrichters zu spät“.",
  },
  {
    frage: "Eine Regel meldet ständig etwas, das mich nicht interessiert.",
    antwort:
      "Schalte sie unter „Regeln“ aus. Ab dem nächsten Prüflauf meldet sie in deinen Staffeln nichts mehr. Wie viele Regeln aus waren, steht im Protokoll des Prüflaufs.",
  },
  {
    frage: "Ich habe etwas verstellt. Wie komme ich zurück?",
    antwort:
      "Der Filter „Angepasst“ zeigt alles, was bei dir von der Vorgabe abweicht. „Auf Vorgabe zurücksetzen“ in der Ausklappung stellt die Werte einer Regel wieder her.",
  },
  {
    frage: "Wir sind mehrere Staffelleiter. Wer sieht was?",
    antwort:
      "Jedes Konto hat seine eigenen Staffeln, Einstellungen, Regeln und Sätze und seinen eigenen DFBnet-Zugang. Andere Konten sehen davon nichts, auch ein Verwalter nicht. Wie viele Staffeln du hast, ist egal: StaffelPilot nimmt die, die du anlegst oder aus DFBnet holst.",
  },
  {
    frage: "Wir betreuen eine Staffel zu zweit. Teilen wir uns die Berichte?",
    antwort:
      "Nein. Jeder holt die Staffel in sein Konto und prüft und entscheidet jeder für sich. Sprecht ab, wer schreibt und wer in DFBnet freigibt. Was der andere dort schon freigegeben hat, lässt dein nächster Prüflauf aus.",
  },
  {
    frage: "Mein Auftrag wartet. Läuft der Prüfdienst nicht?",
    antwort:
      "Er arbeitet die Aufträge aller Konten nacheinander ab. Unter „Prüflauf“ steht, wie viele vor dir sind. Steht dort keine Zahl und nichts bewegt sich, frag den Betreiber.",
  },
  {
    frage: "Ich habe abgehakt, aber die Freigabe geht nicht hinaus.",
    antwort:
      "Zwei Schalter müssen an sein: „Übertragung freigeben“ unter „Prüflauf“ und beim Betreiber die Erlaubnis, in DFBnet einzutragen. Was fehlt, steht unter „Prüflauf“ über den Zahlen. Scheitert eine Freigabe, steht sie dort mit dem Grund und lässt sich wiederholen. Hast du den Bericht in DFBnet selbst geregelt, etwa weil das Spiel ausgefallen ist, klickst du auf „Selbst geprüft“.",
  },
  {
    frage:
      "Das Sportgericht oder eine Mannschaft will wissen, wer wo gespielt hat. Geht das?",
    antwort:
      "Ja. In der Spielprüfung mit der rechten Maustaste auf das Spiel klicken und die Mannschaft wählen. StaffelPilot liest die Einsätze aus DFBnet und macht daraus ein PDF. Verglichen wird mit den höheren Mannschaften, die du unter „Staffeln“ hinterlegt hast. Im PDF stehen Geburtsdaten, also achte darauf, wem du es gibst.",
  },
  {
    frage: "Was passiert mit den Befunden, wenn ich noch einmal prüfe?",
    antwort:
      "Sie werden neu geschrieben. Deine Entscheidungen bleiben dabei stehen, solange Regel und Person dieselben sind.",
  },
] as const;

/**
 * Wie StaffelPilot funktioniert — zum Lesen, nicht zum Durchklicken.
 *
 * Eine Seite und keine Einblendungen über der Oberfläche: Eine Führung, die
 * sich beim ersten Besuch über alles legt, klickt man weg, bevor man weiß,
 * wonach man fragen würde. Diese Seite bleibt da, wenn die Frage kommt.
 */
export function LeitfadenTafel({ onWechsel }: { onWechsel: (ziel: string) => void }) {
  return (
    <Tafel titel="Leitfaden">
      <p className={stil.einleitung}>
        StaffelPilot liest die Spielberichte deiner Staffeln aus DFBnet, vergleicht sie
        mit der Spielordnung und legt dir vor, was auffällt. Was daraus wird, entscheidest
        immer du.
      </p>

      <Abschnitt titel="So geht es" regel>
        <ol className={stil.schritte} aria-label="Die sieben Schritte">
          {SCHRITTE.map((schritt, i) => (
            <li key={schritt.titel} className={stil.schritt}>
              <span className={stil.zahl} aria-hidden="true">
                {i + 1}
              </span>
              <div className={stil.inhalt}>
                <h3 className={stil.titel}>{schritt.titel}</h3>
                <p className={stil.text}>{schritt.text}</p>
                <div>
                  <Knopf groesse="sm" onClick={() => onWechsel(schritt.ziel)}>
                    {schritt.wort}
                  </Knopf>
                </div>
              </div>
            </li>
          ))}
        </ol>
      </Abschnitt>

      <Abschnitt titel="Häufige Fragen" regel>
        <div className={stil.fragen}>
          {FRAGEN.map((f) => (
            <div key={f.frage}>
              <h3 className={stil.titel}>{f.frage}</h3>
              <p className={stil.text}>{f.antwort}</p>
              <Regel kurz className={stil.linie} />
            </div>
          ))}
        </div>
      </Abschnitt>
    </Tafel>
  );
}
