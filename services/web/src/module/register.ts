import { modulAusPfad, nachladbar } from "./nachladbar";
import type { Breite, ModulOberflaeche, Unterseite } from "./typen";

/*
 * Jede Oberfläche ist ein eigenes Stück des Bündels und wird erst geladen,
 * wenn jemand das Artefakt öffnet. Vorher waren es 460 KB JavaScript in
 * einem Block - auch für die Startseite, die nur zwölf Namen zeigt, und
 * auf dem Telefon im Mobilnetz spürbar. Die Modulseite fängt das Laden mit
 * einem Platzhalter ab (Suspense).
 */

const StaffelpilotSeite = nachladbar(() =>
  import("./staffelpilot/StaffelpilotSeite").then((m) => m.StaffelpilotSeite),
);
const VerwaltungSeite = nachladbar(() =>
  import("./verwaltung/VerwaltungSeite").then((m) => m.VerwaltungSeite),
);
const HaushaltsbuchSeite = nachladbar(() =>
  import("./haushaltsbuch/HaushaltsbuchSeite").then((m) => m.HaushaltsbuchSeite),
);
const TischtennisSeite = nachladbar(() =>
  import("./tischtennis/TischtennisSeite").then((m) => m.TischtennisSeite),
);
const KinderzimmerSeite = nachladbar(() =>
  import("./kinderzimmer/KinderzimmerSeite").then((m) => m.KinderzimmerSeite),
);
const IhkSeite = nachladbar(() => import("./ihk/IhkSeite").then((m) => m.IhkSeite));
const QuizSeite = nachladbar(() => import("./quiz/QuizSeite").then((m) => m.QuizSeite));
const SchiedsrichterSeite = nachladbar(() =>
  import("./schiedsrichter/SchiedsrichterSeite").then((m) => m.SchiedsrichterSeite),
);
const SpielrechtSeite = nachladbar(() =>
  import("./spielrecht/SpielrechtSeite").then((m) => m.SpielrechtSeite),
);
const BestellungenSeite = nachladbar(() =>
  import("./bestellungen/BestellungenSeite").then((m) => m.BestellungenSeite),
);
const EinkaufslisteSeite = nachladbar(() =>
  import("./einkaufsliste/EinkaufslisteSeite").then((m) => m.EinkaufslisteSeite),
);
const VorkochenSeite = nachladbar(() =>
  import("./vorkochen/VorkochenSeite").then((m) => m.VorkochenSeite),
);

const SpieleSeite = nachladbar(() =>
  import("./spiele/SpieleSeite").then((m) => m.SpieleSeite),
);

/**
 * Eigene Oberflächen der Artefakte.
 *
 * Hier trägt sich ein Artefakt ein, das mehr will als die generische Ansicht.
 * Die Liste ist zur Build-Zeit fest - das ist der bewusste Unterschied zu
 * Module Federation: ein Bundle, ein Container, keine Laufzeit-Abhängigkeit
 * zwischen Frontend-Teilen. Der Preis ist ein neuer Shell-Build, wenn eine
 * Oberfläche dazukommt; das sind rund zwei Minuten in der CI.
 *
 * Kacheln auf der Startseite brauchen diesen Eintrag NICHT - die kommen aus
 * dem Manifest des Gateways und erscheinen ohne Frontend-Änderung.
 *
 * Neben der Komponente steht hier der Platzbedarf und die zweite
 * Navigationsebene. Beides gehört in dieselbe Zeile wie die Komponente und
 * nicht in die jeweilige Ansicht: So steht an einer Stelle, wie sich die
 * Artefakte zueinander verhalten, statt verteilt auf drei Dateien.
 */
export const OBERFLAECHEN: readonly ModulOberflaeche[] = [
  {
    id: "spiele",
    Komponente: SpieleSeite,
    breite: "normal",
    unterseiten: [
      // Offen wie das Quiz: Wer die Kachel ohne Konto antippt, landet hier -
      // mit dem Handy, also schmal.
      // Am Rechner links Tisch und Fernseher, rechts die Spiele - deshalb weit.
      { id: "start", wort: "Spiele", breite: "weit", eigenerTitel: true },
      // Das Handy am Tisch: erreicht man über Code oder QR, kein Menüpunkt.
      {
        id: "tisch",
        wort: "Am Tisch",
        // Am Rechner: das Brett so groß, wie der Schirm hoch ist, Spieler
        // und Fernseher in einer Spalte daneben.
        breite: "weit",
        eigenerTitel: true,
        versteckt: true,
      },
      // Für den Fernseher: beide Felder nebeneinander, so breit es geht.
      { id: "tafel", wort: "Tafel", breite: "voll", eigenerTitel: true },
      // Die Rangliste der Spiele des Tages - am Handy, über alle Tische.
      { id: "heute", wort: "Heute", breite: "weit", eigenerTitel: true },
    ],
  },
  {
    id: "vorkochen",
    Komponente: VorkochenSeite,
    // Die Woche zuerst: dort steht die eine Handlung, die gerade dran ist.
    // Die Kochanzeige ist schmal - sie wird am Telefon gewischt.
    breite: "normal",
    unterseiten: [
      { id: "woche", wort: "Woche", eigenerTitel: true },
      { id: "kochen", wort: "Kochen", breite: "text", eigenerTitel: true },
      { id: "rezepte", wort: "Rezepte", eigenerTitel: true },
      { id: "zutaten", wort: "Zutaten", eigenerTitel: true },
      { id: "einstellungen", wort: "Einstellungen", breite: "text", eigenerTitel: true },
    ],
  },
  {
    id: "einkaufsliste",
    Komponente: EinkaufslisteSeite,
    // Eine Liste und ihre Treffer - Zeilen zum Lesen, auch auf dem Handy im
    // Laden. Jeder Bereich baut seinen Kopf selbst: daneben steht, wie viel
    // offen ist.
    breite: "normal",
    unterseiten: [
      { id: "liste", wort: "Liste", eigenerTitel: true },
      { id: "meldungen", wort: "Meldungen", eigenerTitel: true },
      { id: "begriffe", wort: "Begriffe", eigenerTitel: true },
    ],
  },
  {
    id: "bestellungen",
    Komponente: BestellungenSeite,
    // Jede Ansicht baut ihren Kopf selbst: daneben stehen Verkaeufer und
    // Kundennummer.
    breite: "normal",
    eigenerTitel: true,
  },
  {
    id: "spielrecht",
    Komponente: SpielrechtSeite,
    // Eine Spalte Spieler mit ihren Gruenden - mehr Breite machte nur die
    // Zeilen laenger. Die Tafel bringt ihren Kopf selbst: daneben steht die
    // gewaehlte Mannschaft.
    breite: "normal",
    unterseiten: [
      { id: "pruefung", wort: "Prüfung", eigenerTitel: true },
      { id: "kaderplaner", wort: "Kaderplaner", eigenerTitel: true },
    ],
  },
  { id: "schiedsrichter", Komponente: SchiedsrichterSeite },
  {
    id: "quiz",
    Komponente: QuizSeite,
    breite: "normal",
    // Jeder Bereich baut seinen Kopf selbst: daneben steht die Runde, der
    // eigene Punktestand, die Zahl der Spieler.
    unterseiten: [
      // Zuerst, und das mit Absicht: diese Flaeche ist der Grund, warum das
      // Artefakt oeffentlich ist. Wer die Kachel ohne Konto antippt, landet
      // hier - mit dem Handy, also schmal.
      { id: "spielen", wort: "Mitspielen", breite: "text", eigenerTitel: true },
      // Jeder darf leiten, mit oder ohne Konto. Das Dashboard braucht die
      // ganze Breite - es zeigt Fragen, Bühne und Spieler nebeneinander.
      { id: "leiten", wort: "Leiten", breite: "voll", eigenerTitel: true },
      { id: "kataloge", wort: "Kataloge", eigenerTitel: true },
      // Für den Beamer, geöffnet aus der Leitung - kein Menüpunkt.
      {
        id: "tafel",
        wort: "Anzeigetafel",
        breite: "voll",
        eigenerTitel: true,
        versteckt: true,
      },
    ],
  },
  {
    id: "ihk",
    Komponente: IhkSeite,
    // Am Prüfling stehen Dokument und Bewertungsraster nebeneinander - das
    // braucht jeden Millimeter. Jede Ebene baut ihren Kopf selbst: Daneben
    // stehen Datum, Punkte und Note, die nur sie kennt.
    breite: "voll",
    eigenerTitel: true,
  },
  {
    id: "kinderzimmer",
    Komponente: KinderzimmerSeite,
    // Texte und Listen, keine Raster: Die Spiele sind Absätze zum Lesen, die
    // Listen haben vier Spalten. Mehr Breite machte nur die Zeilen länger.
    breite: "normal",
    // Jeder Bereich baut seinen Kopf selbst: daneben steht die Zahl der
    // Figuren, der Stand, und die eine Handlung der Fläche.
    //
    // Neun Bereiche waren zu viele (Dezember 2026). Was dieselbe Frage
    // beantwortet, steht zusammen: Figuren und Plättchen („welches Bild macht
    // welches Geräusch?“), Einstellungen und Geräte. Die Startseite steht
    // nicht in der Leiste - auf ihr landet die Kachel, ein Eintrag wäre doppelt.
    unterseiten: [
      // Was heute ansteht: die Abendgeschichte, frisch aufgelegte Tags, was
      // zuletzt an der Box war. Beim ersten Mal die Einrichtung.
      {
        id: "uebersicht",
        wort: "Heute",
        breite: "text",
        eigenerTitel: true,
        versteckt: true,
      },
      { id: "figuren", wort: "Figuren", eigenerTitel: true },
      { id: "aufnahmen", wort: "Klänge", eigenerTitel: true },
      // Gute-Nacht-Geschichten: von einer KI geschrieben, von einer zweiten
      // gegengelesen, von euch freigegeben.
      { id: "geschichten", wort: "Geschichten", eigenerTitel: true },
      { id: "tagebuch", wort: "Tagebuch", eigenerTitel: true },
      { id: "einstellungen", wort: "Einstellungen", breite: "text", eigenerTitel: true },
      // Warum es diese Spiele gibt - verlinkt aus den Einstellungen.
      { id: "spiele", wort: "Spiele", eigenerTitel: true, versteckt: true },
      // Alte Adressen: Sie zeigen jetzt die Fläche, in der das steht.
      { id: "symbole", wort: "Plättchen", eigenerTitel: true, versteckt: true },
      {
        id: "geraete",
        wort: "Geräte",
        breite: "text",
        eigenerTitel: true,
        versteckt: true,
      },
    ],
  },
  {
    id: "haushaltsbuch",
    Komponente: HaushaltsbuchSeite,
    // Je Person eine Bilanzkarte nebeneinander, darunter Tabellen mit
    // Rhythmus und Betrag. Bei "normal" stehen die Karten untereinander und
    // der Vergleich, um den es geht, findet nicht mehr statt.
    breite: "weit",
    // Jeder Bereich baut seinen Kopf selbst: Neben dem Namen steht der Monat
    // oder die Zahl, um die es hier geht. Siehe `eigenerTitel` in typen.ts.
    // Die Wörter stehen ein zweites Mal in `haushaltsbuch/daten.ts`, weil die
    // Fläche ihren Titel schon braucht, solange sie lädt.
    unterseiten: [
      // Der Stand aus echten Buchungen: einfach für den kurzen Blick,
      // detailliert für die Planung. Steht vorn, weil man hier landet.
      { id: "ueberblick", wort: "Überblick", eigenerTitel: true },
      { id: "buchungen", wort: "Buchungen", eigenerTitel: true },
      { id: "uebersicht", wort: "Monatsplan", eigenerTitel: true },
      // Ein Bild, das ganz von der Breite lebt: jede Spalte ist eine Station,
      // und die Beschriftung steht daneben, nicht darunter.
      { id: "fluss", wort: "Geldfluss", breite: "voll", eigenerTitel: true },
      { id: "posten", wort: "Posten", eigenerTitel: true },
      // Formulare. Ein Eingabefeld über die ganze Monitorbreite ist nicht
      // großzügig, sondern unlesbar.
      {
        id: "stammdaten",
        wort: "Konten & Personen",
        breite: "normal",
        eigenerTitel: true,
      },
    ],
  },
  {
    id: "staffelpilot",
    Komponente: StaffelpilotSeite,
    // Grundmaß für die Flächen, die Listen zeigen. Die Bereiche, bei denen
    // das falsch wäre, sagen es unten selbst.
    breite: "voll",
    // Jeder Bereich baut seinen Kopf selbst: Neben dem Namen steht hier
    // ueberall etwas, das nur der Bereich kennt - eine Zahl, ein Filter, die
    // eine Handlung dieser Flaeche. Siehe `eigenerTitel` in typen.ts.
    unterseiten: [
      // Kennzahlen und die Liste des Tages - lebt von der Breite.
      { id: "uebersicht", wort: "Übersicht", eigenerTitel: true },
      // Paarung, Datum, Befunde, Aktionen in einer Zeile. Der Grund, warum
      // dieses Modul überhaupt "voll" bekommt.
      { id: "spiele", wort: "Spielprüfung", eigenerTitel: true },
      { id: "prueflauf", wort: "Prüflauf", breite: "normal", eigenerTitel: true },
      // Bis 30.11.2026 "Ergebnisse" -- gezaehlt wird, nicht aufgelistet.
      { id: "statistik", wort: "Statistik", breite: "weit", eigenerTitel: true },
      // Formulare. Ein Eingabefeld über die ganze Monitorbreite ist nicht
      // großzügig, sondern unlesbar: Der Blick findet den Anfang der
      // nächsten Zeile nicht mehr.
      { id: "staffeln", wort: "Staffeln", breite: "normal", eigenerTitel: true },
      { id: "vorgaenge", wort: "Vorgänge", breite: "weit", eigenerTitel: true },
      // Mit den Regeldateien darunter: der Schalter und der Quelltext sind
      // dieselbe Sache in zwei Tiefen. Breiter als ein Formular, denn dort
      // steht Python mit Einrueckung.
      { id: "regeln", wort: "Regeln", breite: "normal", eigenerTitel: true },
      // Mit dem DFBnet-Zugang darunter -- einmal eingerichtet, selten wieder.
      { id: "einstellungen", wort: "Einstellungen", breite: "text", eigenerTitel: true },
      // Zuletzt, weil man ihn selten braucht -- aber sichtbar, weil man ihn
      // sucht, wenn man ihn braucht. Der Erstzustand verweist ohnehin darauf.
      { id: "leitfaden", wort: "Leitfaden", breite: "text", eigenerTitel: true },
      // Ein Weg, keine Flaeche: einmal durchlaufen, danach nur noch bei
      // Bedarf aus den Einstellungen heraus. Deshalb versteckt -- in der
      // Leiste waere es ein Eintrag, der ab dem zweiten Tag nur stoert.
      // Die alten Adressen. Verweise und Lesezeichen zeigen noch dorthin; sie
      // landen an der Stelle, wo es seit dem 30.11.2026 steht.
      {
        id: "ergebnisse",
        wort: "Ergebnisse",
        breite: "weit",
        versteckt: true,
        eigenerTitel: true,
      },
      {
        id: "regeldateien",
        wort: "Regeldateien",
        breite: "normal",
        versteckt: true,
        eigenerTitel: true,
      },
      {
        id: "zugang",
        wort: "DFBnet-Zugang",
        breite: "text",
        versteckt: true,
        eigenerTitel: true,
      },
      {
        id: "einrichten",
        wort: "Einrichtung",
        breite: "text",
        versteckt: true,
        eigenerTitel: true,
      },
    ],
  },
  {
    id: "tischtennis",
    Komponente: TischtennisSeite,
    // Die Dashboard-Ansicht lebt von der Breite: zwei Tische nebeneinander,
    // darunter Gruppen und Raster.
    breite: "weit",
    // Jeder Bereich baut seinen Kopf selbst: Neben dem Namen steht hier
    // ueberall etwas, das nur der Bereich kennt - das Turnier, sein Zustand,
    // seine Zahlen. Siehe `eigenerTitel` in typen.ts.
    unterseiten: [
      // Zuerst, und das mit Absicht: diese Flaeche ist der Grund, warum das
      // Artefakt oeffentlich ist. Wer die Kachel ohne Konto antippt, landet
      // auf der ersten Unterseite - also hier.
      { id: "dashboard", wort: "Dashboard", breite: "voll", eigenerTitel: true },
      // Teilnehmer, Auswuerfeln und Spielplan in einem. Drei Reiter waren
      // richtig, solange ein Ergebnis aus sechs Zahlen bestand; seit es ein
      // Name ist, sind es zwei Handgriffe und einer zu viel.
      { id: "turnier", wort: "Turnier", eigenerTitel: true },
      { id: "einstellungen", wort: "Einstellungen", breite: "text", eigenerTitel: true },
    ],
  },
  {
    id: "verwaltung",
    Komponente: VerwaltungSeite,
    // Eine Liste von Konten mit Rechten daneben - sie lebt nicht von der
    // Breite, und ein Formular ueber den ganzen Monitor ist unlesbar.
    breite: "weit",
    // Beide Bereiche bauen ihren Kopf selbst: daneben steht, wie viele
    // Konten es gibt und wie viele Dienste eingetragen sind.
    unterseiten: [
      { id: "konten", wort: "Konten", eigenerTitel: true },
      { id: "dienste", wort: "Schlüssel & Dienste", eigenerTitel: true },
    ],
  },
];

/**
 * Holt die Oberfläche eines Moduls, ohne sie zu zeigen. Unbekannte Kennungen
 * und Module ohne eigene Oberfläche tun nichts.
 */
export function vorladen(id: string): void {
  void oberflaecheFuer(id)?.Komponente.vorladen?.();
}

/** Dasselbe für eine Adresse - beim Start für die aufgerufene Seite. */
export function vorladenFuerPfad(pfad: string): void {
  const id = modulAusPfad(pfad);
  if (id) vorladen(id);
}

export function oberflaecheFuer(id: string): ModulOberflaeche | undefined {
  return OBERFLAECHEN.find((o) => o.id === id);
}

/** Voreinstellung für Module ohne eigene Oberfläche. */
export const BREITE_VOREINSTELLUNG: Breite = "normal";

/**
 * Die Breite für ein Modul, wahlweise für einen bestimmten Bereich.
 *
 * Drei Stufen, von genau nach grob: Bereich, dann Modul, dann
 * Voreinstellung. Damit muss ein Bereich nur dann etwas sagen, wenn er vom
 * Modul abweicht - und die Liste im Register bleibt lesbar.
 */
export function breiteFuer(id: string, unterseite?: string): Breite {
  const oberflaeche = oberflaecheFuer(id);
  const bereich = unterseite
    ? oberflaeche?.unterseiten?.find((u) => u.id === unterseite)
    : undefined;
  return bereich?.breite ?? oberflaeche?.breite ?? BREITE_VOREINSTELLUNG;
}

/**
 * Baut die Fläche ihre Überschrift selbst?
 *
 * Dieselbe Staffelung wie bei der Breite: erst der Bereich, dann das
 * Artefakt. Ein Artefakt ohne zweite Ebene kann die Angabe nur an sich
 * selbst tragen - die Verwaltung ist der Fall.
 *
 * Die Modulseite selbst fragt nicht hier, sondern liest die Oberfläche, die
 * sie ohnehin schon geholt hat - ein zweiter Zugriff auf dasselbe Register
 * wäre eine Abfrage zu viel. Diese Funktion ist für alle anderen da, die
 * die Regel brauchen, ohne das Register zu kennen.
 */
export function traegtTitelSelbst(id: string, unterseite?: string): boolean {
  const oberflaeche = oberflaecheFuer(id);
  const bereich = unterseite
    ? oberflaeche?.unterseiten?.find((u) => u.id === unterseite)
    : undefined;
  return bereich?.eigenerTitel ?? oberflaeche?.eigenerTitel ?? false;
}

export function unterseitenFuer(id: string): readonly Unterseite[] {
  return oberflaecheFuer(id)?.unterseiten ?? [];
}

/**
 * Dieselbe Liste ohne die versteckten.
 *
 * Die Navigation nimmt diese, alles andere die ganze: eine versteckte
 * Unterseite ist eine echte Adresse und soll sich verlinken, neu laden und
 * mit dem Zurück-Knopf verlassen lassen — sie steht nur in keiner Leiste.
 */
export function sichtbareUnterseiten(id: string): readonly Unterseite[] {
  return unterseitenFuer(id).filter((u) => !u.versteckt);
}

/**
 * Die erste Unterseite ist die Startfläche des Moduls.
 *
 * Bewusst die erste aus der Liste und keine eigene Angabe: Zwei Stellen, die
 * festlegen, womit ein Modul beginnt, laufen irgendwann auseinander.
 */
export function ersteUnterseite(id: string): string | undefined {
  return unterseitenFuer(id)[0]?.id;
}
