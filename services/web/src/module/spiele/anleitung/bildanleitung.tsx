import type { ReactNode } from "react";

import {
  Brett,
  Buchstaben,
  Farbkarten,
  Kaestchen,
  Karten,
  Muehle,
  Nebeneinander,
  Stifte,
  Tafel,
  Wuerfel,
} from "./Bilder";

/** Ein Schritt der Anleitung: ein Bild und was es zeigt. */
export interface Bildschritt {
  titel: string;
  text: string;
  bild: ReactNode;
}

/*
 * Die Anleitung in Bildern, je Spiel. Die Regeln in Worten kommen vom
 * Server (Spiel.ziel/ablauf); hier steht, wie es aussieht. Was ein Bild
 * zeigt, muss zu den Regeln im Backend passen - wer dort etwas ändert,
 * prüft das Bild hier mit.
 *
 * Marken auf den Brettern: grüner Punkt = dorthin darf man, roter Ring =
 * wird geschlagen, gelb = hervorgehoben, grün getönt = ein Weg.
 */

const LEGENDE_SCHACH =
  "Grüne Punkte zeigen, wohin die Figur ziehen darf, ein roter Ring, was sie schlagen kann.";

const SUDOKU: Bildschritt = {
  titel: "Jede Zahl einmal",
  text: "In dieser Zeile fehlt nur noch ein Feld. Eins bis neun kommen je genau einmal vor - also gehört die 6 hinein. Dasselbe gilt für jede Spalte und jeden der neun Blöcke.",
  bild: (
    <Brett
      beschreibung="Eine Zeile mit 5, 3, 4, 7, leer, 8, 9, 1, 2 - in das leere Feld gehört die 6"
      zeilen={["5347.8912"]}
      marken={["....o...."]}
    />
  ),
};

const WORTWERTUNG: Bildschritt = {
  titel: "Grün, Gelb, Grau",
  text: "Gesucht ist BLUME, geraten wurde LAMPE. E steht richtig: grün. L und M kommen vor, aber an anderer Stelle: gelb. A und P kommen gar nicht vor: grau. Im nächsten Versuch weißt du also: L und M woanders hin, A und P weglassen.",
  bild: (
    <Nebeneinander
      teile={[
        { bild: <Buchstaben wort="LAMPE" wertung="y.y.g" />, unter: "Gesucht: BLUME" },
      ]}
    />
  ),
};

const SCHIFFE_AUFSTELLEN: Bildschritt = {
  titel: "Aufstellen",
  text: "Schiffe stehen gerade, nie schräg, und berühren sich nicht - auch nicht mit einer Ecke. Links ist alles in Ordnung, rechts stoßen zwei Schiffe über Eck zusammen: Das geht nicht.",
  bild: (
    <Nebeneinander
      teile={[
        {
          bild: (
            <Brett
              beschreibung="Erlaubt: zwei Schiffe mit einem freien Feld Abstand"
              zeilen={["###..", ".....", "...#.", "...#.", "....."]}
            />
          ),
          unter: "erlaubt",
        },
        {
          bild: (
            <Brett
              beschreibung="Verboten: zwei Schiffe berühren sich über Eck"
              zeilen={["###..", "...#.", "...#.", ".....", "....."]}
              marken={["..x..", "...x.", ".....", ".....", "....."]}
            />
          ),
          unter: "verboten",
        },
      ]}
    />
  ),
};

const SCHIFFE_SCHIESSEN: Bildschritt = {
  titel: "Schießen",
  text: "Du tippst ein Feld beim anderen an. Ein Punkt heißt Wasser, ein roter Ring Treffer - dann darfst du gleich noch einmal. Hier liegt das getroffene Schiff waagrecht: Links oder rechts davon lohnt sich der nächste Schuss.",
  bild: (
    <Brett
      beschreibung="Feld des anderen: zwei Treffer nebeneinander, daneben zwei Fehlschüsse, die Felder links und rechts der Treffer sind gute Ziele"
      zeilen={["·....", ".##..", ".....", "...·.", "....."]}
      marken={[".....", "oxxo.", ".....", ".....", "....."]}
    />
  ),
};

const MEMORY_PAAR: Bildschritt = {
  titel: "Zwei gleiche",
  text: "Tipp zwei Karten an. Zeigen beide dasselbe Bild - hier zwei Hunde -, gehört das Paar dir, und du darfst gleich noch einmal.",
  bild: (
    <Brett
      beschreibung="Vier Karten, zwei davon aufgedeckt: zweimal der Hund"
      zeilen={[
        ["🐶", "?"],
        ["?", "🐶"],
      ]}
      marken={["*.", ".*"]}
    />
  ),
};

const MEMORY_DANEBEN: Bildschritt = {
  titel: "Passt nicht",
  text: "Zwei verschiedene Bilder bleiben offen liegen, bis der Nächste tippt. Schau genau hin: Wo die Katze liegt, weißt du jetzt.",
  bild: (
    <Brett
      beschreibung="Vier Karten, aufgedeckt ein Frosch und eine Katze - kein Paar"
      zeilen={[
        ["🐸", "?"],
        ["?", "🐱"],
      ]}
      marken={["x.", ".x"]}
    />
  ),
};

export const BILDANLEITUNG: Record<string, Bildschritt[]> = {
  memory: [MEMORY_PAAR, MEMORY_DANEBEN],
  memoryklein: [MEMORY_PAAR, MEMORY_DANEBEN],
  memoryallein: [
    MEMORY_PAAR,
    {
      ...MEMORY_DANEBEN,
      text: "Zwei verschiedene Bilder bleiben offen, bis du wieder tippst. Jedes Mal, wenn du zwei aufdeckst, zählt ein Zug - je weniger, desto besser.",
    },
  ],

  schach: [
    {
      titel: "Die Aufstellung",
      text: "Weiß unten, Schwarz oben, Weiß zieht zuerst. Hinten stehen Turm, Springer, Läufer, Dame, König, Läufer, Springer, Turm - die Dame auf dem Feld ihrer Farbe. Davor die acht Bauern.",
      bild: (
        <Brett
          beschreibung="Das Schachbrett in der Grundstellung"
          art="schach"
          figuren="schach"
          zeilen={[
            "rnbqkbnr",
            "pppppppp",
            "........",
            "........",
            "........",
            "........",
            "PPPPPPPP",
            "RNBQKBNR",
          ]}
        />
      ),
    },
    {
      titel: "Der König",
      text: `Ein Feld in jede Richtung - gerade oder schräg. Er darf nie auf ein Feld, das der andere angreift. Fällt er, ist die Partie verloren, deshalb wird er nie geschlagen, sondern mattgesetzt. ${LEGENDE_SCHACH}`,
      bild: (
        <Brett
          beschreibung="König in der Mitte, die acht Felder um ihn herum sind erlaubt"
          art="schach"
          figuren="schach"
          zeilen={[".....", ".....", "..K..", ".....", "....."]}
          marken={[".....", ".ooo.", ".o.o.", ".ooo.", "....."]}
        />
      ),
    },
    {
      titel: "Die Dame",
      text: "Die stärkste Figur: so weit sie will, gerade und schräg - wie Turm und Läufer zusammen. Springen kann sie nicht: Steht etwas im Weg, ist dort Schluss.",
      bild: (
        <Brett
          beschreibung="Dame in der Mitte, erlaubt sind alle Felder in den acht Richtungen bis zum Rand"
          art="schach"
          figuren="schach"
          zeilen={[
            ".......",
            ".......",
            ".......",
            "...Q...",
            ".......",
            ".......",
            ".......",
          ]}
          marken={[
            "o..o..o",
            ".o.o.o.",
            "..ooo..",
            "ooo.ooo",
            "..ooo..",
            ".o.o.o.",
            "o..o..o",
          ]}
        />
      ),
    },
    {
      titel: "Der Turm",
      text: "So weit er will, aber nur gerade - waagrecht oder senkrecht. Oben steht ein schwarzer Bauer: Den kann er schlagen, dahinter geht es nicht weiter. Rechts steht ein eigener Bauer: Davor ist Schluss.",
      bild: (
        <Brett
          beschreibung="Turm in der Mitte. Nach oben bis zum schwarzen Bauern, den er schlagen kann; nach rechts nur ein Feld bis zum eigenen Bauern; nach links und unten bis zum Rand"
          art="schach"
          figuren="schach"
          zeilen={[
            ".......",
            "...p...",
            ".......",
            "...R.P.",
            ".......",
            ".......",
            ".......",
          ]}
          marken={[
            ".......",
            "...x...",
            "...o...",
            "ooo.o..",
            "...o...",
            "...o...",
            "...o...",
          ]}
        />
      ),
    },
    {
      titel: "Der Läufer",
      text: "So weit er will, aber nur schräg. Damit bleibt er sein Leben lang auf derselben Feldfarbe - jeder hat einen Läufer für die hellen und einen für die dunklen Felder.",
      bild: (
        <Brett
          beschreibung="Läufer auf einem hellen Feld, erlaubt sind die vier Schrägen bis zum Rand, alle hell"
          art="schach"
          figuren="schach"
          zeilen={[
            ".......",
            ".......",
            ".......",
            "...B...",
            ".......",
            ".......",
            ".......",
          ]}
          marken={[
            "o.....o",
            ".o...o.",
            "..o.o..",
            ".......",
            "..o.o..",
            ".o...o.",
            "o.....o",
          ]}
        />
      ),
    },
    {
      titel: "Der Springer",
      text: "Er zieht im Haken: zwei Felder gerade, dann eins zur Seite. Als einzige Figur springt er über alles hinweg - hier ist er von Bauern umringt und kommt trotzdem auf alle acht Felder.",
      bild: (
        <Brett
          beschreibung="Springer, umringt von eigenen Bauern. Er erreicht trotzdem die acht Hakenfelder"
          art="schach"
          figuren="schach"
          zeilen={[".....", ".PPP.", ".PNP.", ".PPP.", "....."]}
          marken={[".o.o.", "o...o", ".....", "o...o", ".o.o."]}
        />
      ),
    },
    {
      titel: "Der Bauer",
      text: "Er geht nur nach vorn, ein Feld - von seinem Startfeld aus darf er auch zwei (links). Schlagen tut er aber schräg nach vorn (rechts). Steht direkt vor ihm etwas, ist er blockiert.",
      bild: (
        <Brett
          beschreibung="Links ein Bauer auf der Startreihe, er darf ein oder zwei Felder vor. Rechts ein Bauer, vor dem ein schwarzer Bauer steht: geradeaus geht nicht, schräg vorn schlägt er"
          art="schach"
          figuren="schach"
          zeilen={[".....", "..ppp", "...P.", ".....", "P...."]}
          marken={[".....", "..x.x", "o....", "o....", "....."]}
        />
      ),
    },
    {
      titel: "Umwandlung",
      text: "Kommt ein Bauer auf der letzten Reihe an, wird er sofort eine andere Figur: Dame, Turm, Läufer oder Springer. Du wählst, wenn es so weit ist - fast immer ist die Dame richtig.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: (
                <Brett
                  beschreibung="Ein weißer Bauer ein Feld vor der letzten Reihe"
                  art="schach"
                  figuren="schach"
                  zeilen={[".....", "..P..", "....."]}
                  marken={["..o..", ".....", "....."]}
                />
              ),
              unter: "vorher",
            },
            {
              bild: (
                <Brett
                  beschreibung="Auf der letzten Reihe ist aus ihm eine Dame geworden"
                  art="schach"
                  figuren="schach"
                  zeilen={["..Q..", ".....", "....."]}
                  marken={["..*..", ".....", "....."]}
                />
              ),
              unter: "nachher",
            },
          ]}
        />
      ),
    },
    {
      titel: "Rochade",
      text: "Einmal pro Partie: Der König geht zwei Felder zum Turm, der Turm springt über ihn auf die andere Seite. Tipp dazu den König an und dann das Feld zwei daneben. Das geht nur, wenn König und Turm noch nie gezogen haben, nichts zwischen ihnen steht und der König weder im Schach steht noch über ein angegriffenes Feld muss.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: (
                <Brett
                  beschreibung="Vorher: König auf e1, Türme auf a1 und h1, dazwischen rechts frei. Ziel des Königs ist g1"
                  art="schach"
                  figuren="schach"
                  zeilen={["PPPPPPPP", "R...K..R"]}
                  marken={["........", "....*.o."]}
                />
              ),
              unter: "König antippen, dann g1",
            },
            {
              bild: (
                <Brett
                  beschreibung="Nachher: König auf g1, Turm auf f1"
                  art="schach"
                  figuren="schach"
                  zeilen={["PPPPPPPP", "R....RK."]}
                  marken={["........", ".....**."]}
                />
              ),
              unter: "nachher",
            },
          ]}
        />
      ),
    },
    {
      titel: "Schlagen en passant",
      text: "Ein Sonderfall: Der schwarze Bauer ist gerade von seinem Startfeld zwei Felder vorgezogen und steht jetzt neben deinem. Du darfst ihn schlagen, als wäre er nur eins gezogen - dein Bauer landet auf dem grünen Punkt. Das geht nur direkt im nächsten Zug.",
      bild: (
        <Brett
          beschreibung="Schwarzer Bauer ist zwei Felder vorgezogen und steht neben dem weißen. Weiß schlägt schräg auf das übersprungene Feld"
          art="schach"
          figuren="schach"
          zeilen={[".....", ".....", "..pP.", "....."]}
          marken={["..~..", "..o..", "..x..", "....."]}
        />
      ),
    },
    {
      titel: "Schach und Schachmatt",
      text: "Greift eine Figur den König an, steht er im Schach. Dann muss der nächste Zug das beheben: König wegziehen, etwas dazwischenstellen oder den Angreifer schlagen. Hier greift der weiße Turm den schwarzen König an. Die eigenen Bauern versperren ihm die Flucht, die Felder daneben greift der Turm an - das ist Schachmatt, Weiß gewinnt.",
      bild: (
        <Brett
          beschreibung="Weißer Turm auf e8 greift den schwarzen König auf g8 an, f7, g7, h7 sind eigene Bauern - kein Ausweg, matt"
          art="schach"
          figuren="schach"
          dunkelZuerst
          zeilen={[".R.k.", "..ppp", "....."]}
          marken={["..~x~", ".....", "....."]}
        />
      ),
    },
    {
      titel: "Patt - aufpassen!",
      text: "Schwarz ist dran, steht nicht im Schach, kann aber nirgends hin: Jedes Feld neben dem König greift die weiße Dame an. Das ist Patt - unentschieden, obwohl Weiß weit vorne lag. Wer gewinnt, lässt dem anderen also ein freies Feld, bis das Matt sitzt.",
      bild: (
        <Brett
          beschreibung="Schwarzer König in der Ecke h8, weiße Dame auf g6. Alle Nachbarfelder sind angegriffen, der König steht aber nicht im Schach"
          art="schach"
          figuren="schach"
          dunkelZuerst
          zeilen={["..k", "...", ".Q."]}
          marken={[".~.", ".~~", "..."]}
        />
      ),
    },
  ],

  vier: [
    {
      titel: "Einwerfen",
      text: "Du tippst eine Spalte an, und der Stein fällt bis auf den untersten freien Platz. Wo er landet, entscheidet die Spalte, nicht du.",
      bild: (
        <Brett
          beschreibung="Ein Stein fällt in Spalte 5 bis ganz nach unten"
          zeilen={[".......", ".......", ".......", ".......", "..ab...", "abba.b."]}
          marken={["....~..", "....~..", "....~..", "....~..", "....~..", "....o.."]}
        />
      ),
    },
    {
      titel: "Vier in einer Reihe",
      text: "Gewonnen hat, wer zuerst vier eigene Steine ohne Lücke verbindet - waagrecht, senkrecht oder wie hier schräg. Schau deshalb nicht nur auf deine Reihen: Wo hat der andere schon drei?",
      bild: (
        <Brett
          beschreibung="Vier blaue Steine schräg von unten links nach oben rechts"
          zeilen={[".......", ".......", "...a...", "..ab...", ".abb...", "abba.b."]}
          marken={[".......", ".......", "...*...", "..*....", ".*.....", "*......"]}
        />
      ),
    },
  ],

  halma: [
    {
      titel: "Ein Schritt",
      text: "Das Brett besteht aus Löchern, jedes hat sechs Nachbarn. Ein einfacher Zug ist ein Schritt in ein freies Nachbarloch - danach ist der andere dran.",
      bild: (
        <Brett
          beschreibung="Ein Stein mit seinen sechs Nachbarlöchern"
          versatz
          zeilen={[".....", ".....", "..a..", ".....", "....."]}
          marken={[".....", "..oo.", ".o.o.", ".oo..", "....."]}
        />
      ),
    },
    {
      titel: "Sprungketten",
      text: "Liegt direkt neben deinem Stein ein anderer - eigener oder fremder - und dahinter ist frei, springst du darüber. Vom neuen Loch darfst du gleich weiterspringen, so oft es geht. Übersprungene Steine bleiben liegen. So kommst du mit einem Zug weit voran.",
      bild: (
        <Brett
          beschreibung="Ein Stein springt über einen fremden und einen eigenen Stein, zwei Sprünge in einem Zug"
          zeilen={["ab.a..."]}
          marken={["..~.o.."]}
        />
      ),
    },
  ],

  muehle: [
    {
      titel: "Eine Mühle schließen",
      text: "Drei eigene Steine auf einer Linie sind eine Mühle. Setzt du hier den dritten Stein auf den grünen Punkt, ist sie geschlossen, und du nimmst dem anderen einen Stein weg (roter Ring). Steine, die selbst in einer Mühle stehen, sind geschützt - außer er hat nur noch solche.",
      bild: (
        <Muehle
          beschreibung="Zwei blaue Steine oben links und oben Mitte, der dritte Punkt oben rechts schließt die Mühle; ein oranger Stein wird weggenommen"
          steine={{ "0.0": "a", "0.1": "a", "1.3": "b", "2.5": "b", "0.6": "b" }}
          ziele={["0.2"]}
          schlaege={["1.3"]}
        />
      ),
    },
    {
      titel: "Ziehen und springen",
      text: "Sind alle neun gesetzt, zieht man einen Stein an einer Linie entlang auf einen freien Nachbarpunkt. Wer nur noch drei Steine hat, darf springen: auf jeden freien Punkt. Mit zwei Steinen ist das Spiel verloren.",
      bild: (
        <Muehle
          beschreibung="Ein Stein auf dem mittleren Ring oben, erlaubt sind die vier Nachbarpunkte an den Linien"
          steine={{ "1.1": "a", "0.0": "b", "2.4": "b" }}
          hervor={["1.1"]}
          ziele={["1.0", "1.2", "0.1", "2.1"]}
        />
      ),
    },
  ],

  dame: [
    {
      titel: "Ziehen",
      text: "Gespielt wird nur auf den dunklen Feldern. Ein Stein zieht ein Feld schräg nach vorn - zurück geht es nicht.",
      bild: (
        <Brett
          beschreibung="Ein Stein, erlaubt sind die beiden Felder schräg vor ihm"
          art="schach"
          zeilen={[".....", ".....", ".....", "..a..", "....."]}
          marken={[".....", ".....", ".o.o.", ".....", "....."]}
        />
      ),
    },
    {
      titel: "Schlagen - und weiter",
      text: "Steht ein fremder Stein schräg neben dir und dahinter ist frei, springst du darüber und nimmst ihn weg - auch nach hinten. Ist danach wieder einer schlagbar, springst du weiter. Wer schlagen kann, muss schlagen.",
      bild: (
        <Brett
          beschreibung="Ein blauer Stein springt über zwei orange Steine hintereinander"
          art="schach"
          zeilen={["......", "......", "...b..", "......", ".b....", "a....."]}
          marken={["......", "....o.", "...x..", "..~...", ".x....", "......"]}
        />
      ),
    },
    {
      titel: "Die Dame",
      text: "Erreicht ein Stein die hinterste Reihe, wird er zur Dame. Sie zieht schräg so weit sie will, vorwärts wie rückwärts, und schlägt auch auf Abstand: über einen Stein hinweg auf ein freies Feld dahinter.",
      bild: (
        <Brett
          beschreibung="Eine Dame in der Mitte, erlaubt sind die vier Schrägen bis zum Rand"
          art="schach"
          zeilen={["......", "......", "......", "..A...", "......", "......"]}
          marken={[".....o", "o...o.", ".o.o..", "......", ".o.o..", "o...o."]}
        />
      ),
    },
  ],

  reversi: [
    {
      titel: "Einschließen",
      text: "Du darfst nur dort setzen, wo du fremde Steine in einer geraden Linie zwischen dem neuen und einem eigenen Stein einschließt. Hier: Der neue Stein auf dem grünen Punkt schließt die zwei orangen ein.",
      bild: (
        <Brett
          beschreibung="Blau, orange, orange, dann ein freies Feld - dort setzt Blau"
          zeilen={["......", "......", ".abb..", "..ab..", "......", "......"]}
          marken={["......", "......", "..**o.", "......", "......", "......"]}
        />
      ),
    },
    {
      titel: "Umdrehen",
      text: "Alle eingeschlossenen Steine wechseln die Farbe - in jeder Richtung, auch schräg und in mehreren Richtungen gleichzeitig. Ein einziger Zug kann das Brett kippen. Gezählt wird erst am Ende.",
      bild: (
        <Brett
          beschreibung="Nach dem Zug: vier blaue Steine in der Reihe"
          zeilen={["......", "......", ".aaaa.", "..ab..", "......", "......"]}
          marken={["......", "......", "..***.", "......", "......", "......"]}
        />
      ),
    },
  ],

  fuenf: [
    {
      titel: "Fünf ohne Lücke",
      text: "Gesetzt wird auf die Schnittpunkte. Wer zuerst fünf eigene Steine ohne Lücke in einer Linie hat - waagrecht, senkrecht oder schräg -, gewinnt.",
      bild: (
        <Brett
          beschreibung="Fünf blaue Steine waagrecht nebeneinander"
          art="schnitt"
          zeilen={[".......", "..b....", ".aaaaa.", "...bb..", "....b..", "......."]}
          marken={[".......", ".......", ".*****.", ".......", ".......", "......."]}
        />
      ),
    },
    {
      titel: "Offene Drei",
      text: "Drei in einer Reihe mit freien Enden auf beiden Seiten sind gefährlich: Daraus wird schnell eine offene Vier, die sich nicht mehr an beiden Enden zumachen lässt. Setz deshalb früh an eines der Enden.",
      bild: (
        <Brett
          beschreibung="Drei orange Steine in einer Reihe, beide Enden frei - dort sollte Blau setzen"
          art="schnitt"
          zeilen={[".......", ".......", ".......", "..bbb..", ".......", "......."]}
          marken={[".......", ".......", ".......", ".o...o.", ".......", "......."]}
        />
      ),
    },
  ],

  kaese: [
    {
      titel: "Kästchen schließen",
      text: "Wer den vierten Strich um ein Kästchen zieht, bekommt es und ist gleich noch einmal dran. Hier fehlte rechts oben nur noch ein Strich - jetzt gehört es Blau.",
      bild: (
        <Kaestchen
          beschreibung="Drei mal zwei Kästchen. Das Kästchen oben Mitte wird mit dem vierten Strich geschlossen und gehört Blau"
          breite={3}
          hoehe={2}
          striche={["h 0,0", "h 1,0", "v 1,0", "h 1,1", "v 0,1", "h 2,2"]}
          neu={["v 2,0"]}
          kaesten={{ "1,0": "a" }}
        />
      ),
    },
    {
      titel: "Der dritte Strich",
      text: "Ziehst du den dritten Strich an einem Kästchen, schenkst du dem anderen den vierten. Am Ende entscheidet oft, wer als Letzter keine solche Lücke mehr aufmachen muss - zähl mit, wie viele sichere Striche noch übrig sind.",
      bild: (
        <Kaestchen
          beschreibung="Ein Kästchen mit drei Strichen - der nächste Spieler kann es schließen"
          breite={2}
          hoehe={1}
          striche={["h 0,0", "v 0,0", "h 0,1"]}
          neu={[]}
        />
      ),
    },
  ],

  kalaha: [
    {
      titel: "Säen",
      text: "Deine Mulden sind die untere Reihe, dein Speicher liegt rechts. Tipp eine Mulde an: Ihre Steine werden einzeln in die folgenden gelegt, nach rechts, dann in deinen Speicher und oben weiter nach links. Hier landet der letzte Stein im Speicher - also bist du gleich noch einmal dran.",
      bild: (
        <Brett
          beschreibung="Untere Reihe: aus der dritten Mulde gehen vier Steine in die nächsten drei Mulden und den Speicher rechts"
          art="mulden"
          zeilen={[
            ["0", "4", "4", "4", "4", "4", "4", " "],
            [" ", "4", "4", "0", "5", "5", "5", "1"],
          ]}
          marken={["........", "...*~~~o"]}
        />
      ),
    },
    {
      titel: "Rauben",
      text: "Landet dein letzter Stein in einer leeren Mulde auf deiner Seite, nimmst du ihn und alle Steine aus der Mulde direkt gegenüber in deinen Speicher.",
      bild: (
        <Brett
          beschreibung="Der letzte Stein landet in einer leeren eigenen Mulde, die fünf Steine gegenüber gehören jetzt dir"
          art="mulden"
          zeilen={[
            ["3", "4", "5", "2", "6", "1", "4", " "],
            [" ", "2", "1", "0", "3", "6", "1", "5"],
          ]}
          marken={["...x....", "...o...."]}
        />
      ),
    },
  ],

  code: [
    {
      titel: "Raten und Antworten",
      text: "Lisa hat Rot, Blau, Blau, Gelb versteckt. Du rätst Rot, Gelb, Blau, Grün. Zwei schwarze Stecker: Rot und das zweite Blau stehen genau richtig. Ein weißer: Gelb kommt vor, aber an anderer Stelle. Grün kommt nicht vor. Welche Farbe welcher Stecker meint, sagt die Antwort nicht - das ist das Rätsel.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Stifte farben={["rot", "blau", "blau", "gelb"]} />,
              unter: "versteckt (siehst du nicht)",
            },
            {
              bild: (
                <Stifte farben={["rot", "gelb", "blau", "gruen"]} schwarz={2} weiss={1} />
              ),
              unter: "dein Versuch und die Antwort",
            },
          ]}
        />
      ),
    },
  ],

  nebel: [
    {
      titel: "Ziehen und angreifen",
      text: "Deine Figuren siehst du mit ihrer Stärke, die des anderen nur als Fragezeichen. Ein Zug geht ein Feld gerade, nie schräg. Ziehst du auf eine fremde Figur, kämpfen beide: Die stärkere bleibt, bei Gleichstand fallen beide. Danach sind beide enttarnt.",
      bild: (
        <Brett
          beschreibung="Deine 4 kann nach links oder rechts ziehen oder die verdeckte Figur oben angreifen; unten stehen deine 1, die Krone, deine 3 und 5"
          zeilen={["??.??", "..?..", "..4..", "1♛35."]}
          marken={[".....", "..x..", ".o.o.", "....."]}
        />
      ),
    },
    {
      titel: "Die Krone",
      text: "Die Krone kämpft nicht: Greift sie an oder wird sie angegriffen, ist sie verloren und mit ihr die Partie. Versteck sie also gut - und stell die starken Figuren so, dass der andere sie nicht leicht findet.",
      bild: (
        <Tafel
          beschreibung="Kämpfe: 4 gegen 2, die 4 bleibt. 3 gegen 3, beide fallen. Angriff auf die Krone gewinnt die Partie"
          zeilen={[
            ["4 greift 2 an", "4 bleibt", "gut"],
            ["3 greift 3 an", "beide fallen"],
            ["Angriff auf die Krone", "gewonnen", "gut"],
          ]}
        />
      ),
    },
  ],

  backgammon: [
    {
      titel: "Ziehen mit zwei Würfeln",
      text: "Jeder Würfel ist ein eigener Zug. Mit 3 und 5 ziehst du einen Stein 3 und einen 5 weit - oder einen Stein erst 3, dann 5, also 8 weit. Grau sind Felder mit zwei oder mehr fremden Steinen: gesperrt, auch als Zwischenstopp.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Wuerfel augen={[3, 5]} /> },
            {
              bild: (
                <Brett
                  beschreibung="Ein Stein, drei Felder weiter frei, vier Felder weiter gesperrt, fünf und acht Felder weiter frei"
                  zeilen={["a...#...."]}
                  marken={["...o.o..o"]}
                />
              ),
              unter: "erlaubt: 3, 5 und 8",
            },
          ]}
        />
      ),
    },
    {
      titel: "Schlagen und die Bar",
      text: "Steht auf deinem Zielfeld genau ein fremder Stein, schlägst du ihn: Er muss auf die Bar und von dort ganz vorn wieder einsteigen, bevor sein Besitzer etwas anderes ziehen darf. Einzelne Steine sind deshalb verwundbar.",
      bild: (
        <Brett
          beschreibung="Ein eigener Stein zieht auf ein Feld mit einem einzelnen fremden Stein und schlägt ihn"
          zeilen={["a..b."]}
          marken={["...x."]}
        />
      ),
    },
    {
      titel: "Pasch",
      text: "Zwei gleiche Würfel zählen doppelt: Mit zwei Vieren ziehst du viermal vier. Wer alle Steine im eigenen Haus hat, darf sie abtragen - wer zuerst alle draußen hat, gewinnt.",
      bild: <Wuerfel augen={[4, 4]} />,
    },
  ],

  tatort: [
    {
      titel: "Aufstellen und ausschließen",
      text: "In jeder Zeile und jeder Spalte steht genau eine Person. Wo ein Möbelstück ist (grau), kann niemand stehen. Ein Kreuz merkt dir, wo jemand sicher nicht ist. Mit „Nur notieren“ schreibt ihr kleine Anfangsbuchstaben ins Feld: Wer könnte hier gewesen sein? So schrumpft die Auswahl, bis nur noch ein Platz übrig bleibt.",
      bild: (
        <Brett
          beschreibung="Ein Raster mit vier Personen A, B, C, D, je eine pro Zeile und Spalte, ein Möbelstück und einige Kreuze"
          zeilen={["A×#×", "××B.", "#.×C", ".D×."]}
        />
      ),
    },
    {
      titel: "Wer war es?",
      text: "Täter ist, wer als Einziger mit Viktor im selben Raum steht. Stimmt die Aufstellung, ist es klar. Ihr habt drei Anklagen - ratet also nicht zu früh.",
      bild: (
        <Tafel
          beschreibung="Beispiel: Viktor und Berta stehen allein im Arbeitszimmer - Berta war es"
          zeilen={[
            ["Arbeitszimmer", "Viktor, Berta"],
            ["Küche", "Anna, Carl"],
            ["Täterin", "Berta", "gut"],
          ]}
        />
      ),
    },
  ],

  sudoku: [
    SUDOKU,
    {
      titel: "Zu zweit",
      text: "Ihr tragt beide gleichzeitig ins selbe Gitter ein. Eine doppelte Zahl in Zeile, Spalte oder Block wird sofort markiert. Mit „Notiz“ schreibst du kleine Kandidaten in ein Feld, um dir Möglichkeiten zu merken.",
      bild: (
        <Brett
          beschreibung="Ein Block mit einer doppelten 4, rot markiert"
          zeilen={["5.4", "6.8", "4.2"]}
          marken={["..x", "...", "x.."]}
        />
      ),
    },
  ],

  kreuzwort: [
    {
      titel: "Gemeinsame Buchstaben",
      text: "Jeder von euch sieht nur die Hälfte der Hinweise. Wo sich zwei Wörter kreuzen, teilen sie einen Buchstaben: Wer HAUS weiß, schenkt dem anderen das A für sein senkrechtes Wort. Sagt euch, was ihr habt.",
      bild: (
        <Brett
          beschreibung="HAUS waagrecht, BALL senkrecht, das A gehört zu beiden"
          zeilen={[" B  ", "HAUS", " L  ", " L  "]}
          marken={["....", ".*..", "....", "...."]}
        />
      ),
    },
  ],

  wuerfelpoker: [
    {
      titel: "Liegen lassen",
      text: "Bis zu dreimal würfeln pro Zug. Was du antippst, bleibt liegen, der Rest wird neu geworfen. Hier bleiben die drei Fünfen liegen - vielleicht wird ein Viererpasch oder ein Poker daraus.",
      bild: <Wuerfel augen={[5, 5, 2, 5, 1]} gehalten={[0, 1, 3]} />,
    },
    {
      titel: "Was wie viel bringt",
      text: "Jedes Feld im Block wird einmal gefüllt. Oben zählen die Augen einer Zahl (drei Vieren = 12, ab 63 oben gibt es 35 dazu). Unten die Kombinationen - passt nichts, trägst du irgendwo eine Null ein.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Wuerfel augen={[4, 4, 4, 2, 6]} />, unter: "Dreierpasch: 20" },
            { bild: <Wuerfel augen={[3, 3, 3, 5, 5]} />, unter: "Full House: 25" },
            { bild: <Wuerfel augen={[1, 2, 3, 4, 6]} />, unter: "Kleine Straße: 30" },
            { bild: <Wuerfel augen={[2, 3, 4, 5, 6]} />, unter: "Große Straße: 40" },
            { bild: <Wuerfel augen={[6, 6, 6, 6, 6]} />, unter: "Poker: 50" },
          ]}
        />
      ),
    },
  ],

  hex: [
    {
      titel: "Eine Kette von Rand zu Rand",
      text: "Jedes Feld hat sechs Nachbarn. Blau will eine durchgehende Kette von oben nach unten, Orange von links nach rechts. Wer zuerst verbunden hat, gewinnt - ein Unentschieden gibt es nicht, irgendwer kommt immer durch.",
      bild: (
        <Brett
          beschreibung="Eine blaue Kette von der oberen zur unteren Reihe, orange Steine daneben"
          versatz
          zeilen={["..a..", "b.ab.", ".ab..", ".ab..", "a...."]}
          marken={["..*..", "..*..", ".*...", ".*...", "*...."]}
        />
      ),
    },
    {
      titel: "Tauschen",
      text: "Wer anfängt, ist im Vorteil. Darum darf der Zweite in seinem ersten Zug statt zu setzen tauschen: Er übernimmt den ersten Stein als seinen. Setz als Erster also nicht zu gut - und nicht zu schlecht.",
      bild: (
        <Brett
          beschreibung="Ein einzelner Stein mitten auf dem Brett - zu stark, der andere würde tauschen"
          versatz
          zeilen={[".....", ".....", "..a..", ".....", "....."]}
          marken={[".....", ".....", "..*..", ".....", "....."]}
        />
      ),
    },
  ],

  go: [
    {
      titel: "Freiheiten und Schlagen",
      text: "Gesetzt wird auf die Schnittpunkte. Ein Stein lebt von seinen freien Nachbarpunkten, den Freiheiten. Hier hat der orange Stein nur noch eine: Setzt Blau dorthin, ist er umzingelt und wird geschlagen.",
      bild: (
        <Brett
          beschreibung="Ein oranger Stein, oben, links und rechts von blauen Steinen umgeben. Der Punkt darunter schließt ihn ein"
          art="schnitt"
          zeilen={[".....", "..a..", ".aba.", ".....", "....."]}
          marken={[".....", ".....", "..x..", "..o..", "....."]}
        />
      ),
    },
    {
      titel: "Gebiet",
      text: "Am Ende zählen deine Steine und die freien Punkte, die nur du umschließt. Hier gehört Blau die Ecke oben links. Passen beide nacheinander, ist Schluss - schlagt vorher, was tot ist.",
      bild: (
        <Brett
          beschreibung="Blaue Steine schließen die Ecke oben links ein, die vier Punkte darin sind blaues Gebiet"
          art="schnitt"
          zeilen={["..a..", "..a..", "aaa..", "...b.", "....."]}
          marken={["~~...", "~~...", ".....", ".....", "....."]}
        />
      ),
    },
  ],

  maumau: [
    {
      titel: "Was passt",
      text: "Auf die oberste Karte passt dieselbe Farbe oder derselbe Rang. Auf die Herz Neun also jede Herz-Karte oder eine andere Neun. Passt nichts, ziehst du eine - und darfst sie gleich legen, wenn sie passt.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-9"]} />, unter: "liegt oben" },
            { bild: <Karten karten={["herz-K", "pik-9"]} />, unter: "passt" },
            { bild: <Karten karten={["kreuz-D"]} />, unter: "passt nicht" },
          ]}
        />
      ),
    },
    {
      titel: "Besondere Karten",
      text: "Sieben: Der andere zieht zwei - außer er legt selbst eine Sieben, dann zieht der Nächste vier. Acht: Der andere setzt aus. Bube: passt auf alles außer einen Buben, und du wünschst dir eine Farbe.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["kreuz-7"]} />, unter: "zwei ziehen" },
            { bild: <Karten karten={["karo-8"]} />, unter: "aussetzen" },
            { bild: <Karten karten={["pik-B"]} />, unter: "Farbe wünschen" },
          ]}
        />
      ),
    },
  ],

  quiztag: [
    {
      titel: "Drei Fragen für euch beide",
      text: "Jeden Tag gibt es drei neue Fragen - für dich und den anderen dieselben, so wie beim Quiz: eine zum Auswählen, eine zum Schätzen und eine zum Sortieren oder Zuordnen. Wann ihr spielt, ist egal. Erst mit Los siehst du die Fragen, dann läuft deine Uhr.",
      bild: (
        <Tafel
          beschreibung="Die drei Fragen eines Tages: auswählen, schätzen, sortieren"
          zeilen={[
            ["1. Auswählen", "Welcher Fluss fließt durch Köln?"],
            ["2. Schätzen", "Wie hoch ist der Kölner Dom?"],
            ["3. Sortieren", "Maus, Pferd, Katze - von klein nach groß"],
          ]}
        />
      ),
    },
    {
      titel: "Wer gewinnt",
      text: "Jede richtige Antwort ist ein Punkt. Bei der Schätzfrage bekommt den Punkt, wer näher dran ist - das steht fest, sobald ihr beide gespielt habt. Wer mehr Punkte hat, gewinnt; bei Gleichstand die kürzere Zeit. Danach siehst du, was der andere geantwortet hat.",
      bild: (
        <Tafel
          beschreibung="Beide haben zwei richtig, Lisa war schneller und gewinnt"
          zeilen={[
            ["Kölner Dom (157 m)", "du 150 m - näher dran", "gut"],
            ["Du", "2 richtig · 1:20"],
            ["Lisa", "2 richtig · 0:55 - gewinnt", "gut"],
          ]}
        />
      ),
    },
  ],

  blackjack: [
    {
      titel: "Was die Karten zählen",
      text: "Zwei bis Zehn zählen, was draufsteht. Bube, Dame und König zählen 10. Das Ass zählt 11 - oder 1, wenn du sonst über 21 kämst. Ass und eine Zehnerkarte als erste zwei Karten sind ein Black Jack.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-K", "pik-7"]} />, unter: "17" },
            { bild: <Karten karten={["karo-A", "kreuz-6"]} />, unter: "17 oder 7" },
            { bild: <Karten karten={["herz-A", "pik-B"]} />, unter: "Black Jack" },
          ]}
        />
      ),
    },
    {
      titel: "Setzen, dann Karten",
      text: "Jeder setzt 10, 20 oder 50 Chips und bekommt zwei Karten. Von der Bank siehst du nur eine. Jetzt entscheidest du: Karte (noch eine ziehen) oder Stehen (aufhören). Mit 16 gegen eine Zehn der Bank lohnt sich meist noch eine.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-10", null]} />, unter: "Bank zeigt 10" },
            {
              bild: <Karten karten={["pik-9", "karo-7"]} />,
              unter: "du: 16 - noch eine?",
            },
          ]}
        />
      ),
    },
    {
      titel: "Über 21 ist verloren",
      text: "Wer über 21 kommt, hat seinen Einsatz sofort verloren - egal, was die Bank hat. Verdoppeln geht nur mit den ersten zwei Karten: doppelter Einsatz, genau eine Karte mehr. Am besten bei 10 oder 11.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Karten karten={["herz-K", "pik-6", "karo-8"]} />,
              unter: "24 - verloren",
            },
            {
              bild: <Karten karten={["kreuz-5", "herz-6"]} />,
              unter: "11 - verdoppeln!",
            },
          ]}
        />
      ),
    },
    {
      titel: "Die Bank zieht bis 17",
      text: "Wenn ihr beide fertig seid, deckt die Bank ihre Karte auf und zieht, bis sie mindestens 17 hat. Kommt sie dabei über 21, gewinnt jeder, der noch drin ist.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Karten karten={["herz-10", "pik-6", "karo-5"]} />,
              unter: "Bank: 21",
            },
            {
              bild: <Karten karten={["kreuz-10", "pik-4", "herz-9"]} />,
              unter: "Bank: 23 - drüber",
            },
          ]}
        />
      ),
    },
    {
      titel: "Wer gewinnt",
      text: "Näher an 21 als die Bank: Du bekommst deinen Einsatz dazu, mit Black Jack sogar das Anderthalbfache. Gleich viel: Der Einsatz bleibt bei dir. Ihr spielt beide gegen die Bank - nach acht Runden gewinnt, wer von euch mehr Chips hat.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-K", "herz-9"]} />, unter: "du: 19" },
            {
              bild: <Karten karten={["karo-10", "kreuz-8"]} />,
              unter: "Bank: 18 - du gewinnst",
            },
          ]}
        />
      ),
    },
  ],

  poker: [
    {
      titel: "Zwei für dich, fünf für alle",
      text: "Du bekommst zwei Karten, die nur du siehst. In die Mitte kommen nach und nach fünf, die euch beiden gehören. Am Ende zählt die beste Hand aus fünf der sieben Karten - hier ein Drilling Asse.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-A", "pik-A"]} />, unter: "deine Hand" },
            {
              bild: <Karten karten={["karo-A", "kreuz-9", "herz-4", null, null]} />,
              unter: "die Mitte",
            },
          ]}
        />
      ),
    },
    {
      titel: "Erst drei, dann eine, dann eine",
      text: "Vor dem ersten Setzen liegt noch nichts in der Mitte. Dann kommen drei Karten (Flop), danach eine (Turn) und die letzte (River). Vor jeder neuen Karte wird gesetzt.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-2", "herz-9", "karo-K"]} />, unter: "Flop" },
            { bild: <Karten karten={["kreuz-5"]} />, unter: "Turn" },
            { bild: <Karten karten={["herz-B"]} />, unter: "River" },
          ]}
        />
      ),
    },
    {
      titel: "Checken, mitgehen, erhöhen, aussteigen",
      text: "Hat noch keiner gesetzt, kannst du checken - nichts setzen und weitergeben. Hat der andere erhöht, gehst du mit (zahlst gleich viel), erhöhst selbst oder steigst aus. Wer aussteigt, verliert, was er schon gesetzt hat, und muss seine Karten nicht zeigen.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={[null, null]} />, unter: "Lisa erhöht auf 40" },
            { bild: <Karten karten={["herz-K", "herz-D"]} />, unter: "du: mitgehen?" },
          ]}
        />
      ),
    },
    {
      titel: "Die starken Hände",
      text: "Von oben nach unten: Royal Flush (Zehn bis Ass in einer Farbe), Straight Flush (fünf in Folge, eine Farbe), Vierling, Full House (Drilling und Paar), Flush (fünf einer Farbe). Die siehst du selten.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Karten karten={["pik-10", "pik-B", "pik-D", "pik-K", "pik-A"]} />,
              unter: "Royal Flush",
            },
            {
              bild: (
                <Karten karten={["herz-9", "pik-9", "karo-9", "kreuz-4", "herz-4"]} />
              ),
              unter: "Full House",
            },
            {
              bild: (
                <Karten karten={["karo-2", "karo-7", "karo-9", "karo-B", "karo-K"]} />
              ),
              unter: "Flush",
            },
          ]}
        />
      ),
    },
    {
      titel: "Die häufigen Hände",
      text: "Weiter nach unten: Straße (fünf in Folge, Farbe egal), Drilling, Zwei Paare, Ein Paar - und ohne alles zählt die höchste Karte. Bei gleicher Hand entscheidet die höhere Karte, sonst wird der Pott geteilt.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: (
                <Karten karten={["herz-5", "pik-6", "karo-7", "kreuz-8", "herz-9"]} />
              ),
              unter: "Straße",
            },
            {
              bild: (
                <Karten karten={["herz-B", "pik-B", "karo-4", "kreuz-4", "herz-A"]} />
              ),
              unter: "Zwei Paare",
            },
            {
              bild: (
                <Karten karten={["herz-D", "pik-D", "karo-3", "kreuz-7", "herz-9"]} />
              ),
              unter: "Ein Paar",
            },
          ]}
        />
      ),
    },
    {
      titel: "Blinds, alles drin, Ende",
      text: "Jede Hand kostet zwei Pflichteinsätze, die Blinds - sie steigen alle vier Hände. Wer alles setzt, ist alles drin: Dann wird nicht mehr gesetzt, die Karten laufen durch. Wer keine Chips mehr hat, verliert; nach 16 Händen gewinnt, wer mehr hat.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={[null, null]} />, unter: "kleiner Blind" },
            { bild: <Karten karten={[null, null]} />, unter: "großer Blind" },
          ]}
        />
      ),
    },
  ],

  hoehertiefer: [
    {
      titel: "Höher oder tiefer?",
      text: "Eine Karte liegt offen. Tippe, ob die nächste höher oder tiefer ist. Der andere tippt gleichzeitig - seinen Tipp siehst du erst, wenn die Karte liegt. Richtig gelegen: ein Punkt.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-7"]} />, unter: "liegt offen" },
            { bild: <Karten karten={["pik-K"]} />, unter: "höher" },
            { bild: <Karten karten={["karo-3"]} />, unter: "tiefer" },
          ]}
        />
      ),
    },
    {
      titel: "Ass oben, Zwei unten",
      text: "Das Ass ist die höchste Karte, die Zwei die tiefste - die Farbe zählt nicht. Kommt eine gleich hohe Karte, bekommt keiner einen Punkt. Nach fünfzehn Karten gewinnt, wer öfter richtig lag.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["kreuz-A"]} />, unter: "die höchste" },
            { bild: <Karten karten={["herz-2"]} />, unter: "die tiefste" },
            {
              bild: <Karten karten={["herz-7", "pik-7"]} />,
              unter: "gleich: kein Punkt",
            },
          ]}
        />
      ),
    },
  ],

  schwimmen: [
    {
      titel: "Zählen",
      text: "Es zählt nur die beste Farbe deiner drei Karten: Ass 11, Bilder und Zehn 10, sonst die Augen. Drei gleiche Ränge sind 30,5. Ganz rechts zählt Kreuz (11 + 8 = 19), der Herz König allein wäre weniger.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Karten karten={["herz-A", "herz-K", "herz-10"]} />,
              unter: "31 - Schnauz!",
            },
            { bild: <Karten karten={["pik-A", "herz-A", "karo-A"]} />, unter: "30,5" },
            { bild: <Karten karten={["kreuz-A", "kreuz-8", "herz-K"]} />, unter: "19" },
          ]}
        />
      ),
    },
    {
      titel: "Tauschen, schieben, klopfen",
      text: "In der Mitte liegen drei offene Karten. Du tauschst eine davon oder alle drei - oder schiebst. Glaubst du, vorn zu liegen, klopfst du: Der andere hat noch einen Zug, dann wird aufgedeckt, und wer weniger hat, verliert ein Leben.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-10", "karo-K", "pik-7"]} />, unter: "Mitte" },
            {
              bild: <Karten karten={["pik-A", "herz-9", "pik-D"]} />,
              unter: "deine Hand: 21",
            },
          ]}
        />
      ),
    },
  ],

  sechsundsechzig: [
    {
      titel: "Augen der Karten",
      text: "Gezählt wird, was in deinen Stichen liegt. Ass 11, Zehn 10, König 4, Dame 3, Bube 2, Neun nichts. Wer 66 erreicht, gewinnt die Runde.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-A"]} />, unter: "11" },
            { bild: <Karten karten={["pik-10"]} />, unter: "10" },
            { bild: <Karten karten={["pik-K"]} />, unter: "4" },
            { bild: <Karten karten={["pik-D"]} />, unter: "3" },
            { bild: <Karten karten={["pik-B"]} />, unter: "2" },
            { bild: <Karten karten={["pik-9"]} />, unter: "0" },
          ]}
        />
      ),
    },
    {
      titel: "Stechen",
      text: "Die höhere Karte derselben Farbe gewinnt den Stich, eine Trumpfkarte schlägt jede andere Farbe. Hier ist Herz Trumpf: Die kleine Herz Neun holt die Pik Zehn.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-10"]} />, unter: "ausgespielt" },
            { bild: <Karten karten={["herz-9"]} />, unter: "Trumpf - sticht" },
          ]}
        />
      ),
    },
    {
      titel: "Melden",
      text: "Hast du König und Dame derselben Farbe, zeigst du sie beim Ausspielen und bekommst 20 - in Trumpf 40. Die Punkte zählen, sobald du einen Stich hast.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Karten karten={["kreuz-K", "kreuz-D"]} />,
              unter: "20 (in Trumpf 40)",
            },
          ]}
        />
      ),
    },
  ],

  romme: [
    {
      titel: "Sätze und Folgen",
      text: "Ein Satz sind drei oder vier gleiche Ränge in verschiedenen Farben. Eine Folge sind mindestens drei Karten einer Farbe in Reihe. Ein Joker vertritt jede Karte - jede Meldung braucht aber mindestens zwei echte.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["herz-7", "pik-7", "karo-7"]} />, unter: "Satz" },
            {
              bild: <Karten karten={["kreuz-4", "kreuz-5", "kreuz-6", "kreuz-7"]} />,
              unter: "Folge",
            },
            {
              bild: <Karten karten={["herz-8", "joker-1", "herz-10"]} />,
              unter: "mit Joker als 9",
            },
          ]}
        />
      ),
    },
    {
      titel: "Das erste Auslegen: 40 Punkte",
      text: "Beim ersten Mal muss alles, was du auslegst, zusammen mindestens 40 Punkte bringen: Ass 11, Bilder 10, sonst die Augen. Drei Könige (30) und Karo 2 bis 5 (14) sind 44 - das reicht. Danach darfst du auch an fremde Meldungen anlegen.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Karten karten={["pik-K", "herz-K", "karo-K"]} />, unter: "30" },
            {
              bild: <Karten karten={["karo-2", "karo-3", "karo-4", "karo-5"]} />,
              unter: "14",
            },
          ]}
        />
      ),
    },
  ],

  wortduell: [
    {
      titel: "Ein Wort verstecken",
      text: "Jeder denkt sich ein Wort mit genau fünf Buchstaben aus - der andere muss es erraten. Umlaute gehen, ß nicht. Eine Wortliste gibt es nicht: Achte selbst darauf, dass es ein echtes Wort ist.",
      bild: <Buchstaben wort="BLUME" wertung="ggggg" />,
    },
    WORTWERTUNG,
  ],

  kennen: [
    {
      titel: "Antworten und tippen",
      text: "Ihr bekommt dieselbe Frage. Erst beantwortest du sie für dich, dann tippst du, was der andere geantwortet hat. Jeder richtige Tipp ist ein Punkt.",
      bild: (
        <Tafel
          beschreibung="Frage: Lieblingsessen? Lisa antwortet Pizza, dein Tipp für Lisa ist Pizza - ein Punkt"
          zeilen={[
            ["Frage", "Lieblingsessen?"],
            ["Lisa antwortet", "Pizza"],
            ["Dein Tipp für Lisa", "Pizza"],
            ["Punkt", "+1", "gut"],
          ]}
        />
      ),
    },
  ],

  entschaerfen: [
    {
      titel: "Beschreiben und nachschlagen",
      text: "Wer das Gerät hat, beschreibt genau, was er sieht. Wer das Handbuch hat, sucht die passende Regel und sagt, was zu tun ist. Zeigt euch die Handys nicht - nur reden. Die Regeln sind jedes Mal anders; hier ein Beispiel.",
      bild: (
        <Tafel
          beschreibung="Beispiel: Gerät zeigt drei Drähte rot, blau, rot. Handbuch: mehr als ein roter, dann den letzten roten schneiden. Also Draht 3"
          zeilen={[
            ["Gerät", "3 Drähte: rot, blau, rot"],
            ["Handbuch", "mehr als ein roter → letzten roten"],
            ["Also", "Draht 3 schneiden", "gut"],
          ]}
        />
      ),
    },
  ],

  kunterbunt: [
    {
      titel: "Was passt",
      text: "Auf die oberste Karte passt dieselbe Farbe oder derselbe Wert. Bunte Karten passen immer, und du wünschst dir eine Farbe. Kannst du nicht, ziehst du eine - und darfst nur diese gleich legen.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Farbkarten karten={["rot-7-1"]} />, unter: "liegt oben" },
            {
              bild: <Farbkarten karten={["rot-2-1", "blau-7-1", "bunt-wunsch-1"]} />,
              unter: "passt",
            },
            { bild: <Farbkarten karten={["gelb-3-1"]} />, unter: "passt nicht" },
          ]}
        />
      ),
    },
    {
      titel: "Plus-Karten stapeln",
      text: "Auf eine Plus-Karte darfst du eine eigene Plus-Karte legen - dann muss der andere alles zusammen ziehen. Hier also vier Karten, wenn Lisa nichts mehr drauflegen kann. Aussetzen: Der andere setzt aus, du bist gleich wieder dran.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Farbkarten karten={["gelb-plus2-1", "blau-plus2-1"]} />,
              unter: "Lisa zieht 4",
            },
            { bild: <Farbkarten karten={["gruen-aus-1"]} />, unter: "aussetzen" },
          ]}
        />
      ),
    },
    {
      titel: "„Letzte!“ rufen",
      text: "Hast du nur noch eine Karte, drück „Letzte!“ - am besten schon, wenn du die vorletzte legst. Vergisst du es und der andere erwischt dich, ziehst du zwei Karten.",
      bild: (
        <Nebeneinander
          teile={[{ bild: <Farbkarten karten={["rot-5-1"]} />, unter: "nur noch eine" }]}
        />
      ),
    },
  ],

  expedition: [
    {
      titel: "Nur aufwärts",
      text: "Jede Farbe ist eine Expedition. Du legst nur höhere Karten an als die letzte - auf die Blau 7 passt keine Blau 5 mehr. Lass also Lücken nicht zu groß werden.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Farbkarten karten={["blau-4", "blau-7"]} />, unter: "liegt" },
            { bild: <Farbkarten karten={["blau-9"]} />, unter: "passt" },
            { bild: <Farbkarten karten={["blau-5"]} />, unter: "passt nicht mehr" },
          ]}
        />
      ),
    },
    {
      titel: "Wertung",
      text: "Jede begonnene Expedition kostet 20. Wetten vor der ersten Zahl verdoppeln, verdreifachen oder vervierfachen das Ergebnis - auch ein Minus. Ab acht Karten gibt es 20 Punkte dazu. Fang also nur an, was du durchziehen kannst.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Farbkarten karten={["gelb-w1", "gelb-3", "gelb-5", "gelb-9"]} /> },
            {
              bild: (
                <Tafel
                  beschreibung="Gelb: 3 plus 5 plus 9 gleich 17, minus 20 ergibt minus 3, mit einer Wette mal 2 ergibt minus 6"
                  zeilen={[
                    ["3 + 5 + 9", "17"],
                    ["− 20", "−3"],
                    ["× 2 (eine Wette)", "−6", "schlecht"],
                  ]}
                />
              ),
            },
          ]}
        />
      ),
    },
  ],

  grenzsteine: [
    {
      titel: "Welche Reihe stärker ist",
      text: "Je Stein legt jeder drei Karten auf seine Seite. Die stärkere Reihe gewinnt den Stein - von stark nach schwach: Farbfolge, Drilling, Farbe, Folge, und sonst die höhere Summe.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Farbkarten karten={["rot-7", "rot-8", "rot-9"]} />,
              unter: "1. Farbfolge",
            },
            {
              bild: <Farbkarten karten={["blau-5", "gelb-5", "rot-5"]} />,
              unter: "2. Drilling",
            },
            {
              bild: <Farbkarten karten={["gruen-2", "gruen-6", "gruen-9"]} />,
              unter: "3. Farbe",
            },
            {
              bild: <Farbkarten karten={["rot-3", "blau-4", "gelb-5"]} />,
              unter: "4. Folge",
            },
            {
              bild: <Farbkarten karten={["lila-9", "orange-8", "blau-2"]} />,
              unter: "5. Summe 19",
            },
          ]}
        />
      ),
    },
    {
      titel: "Früh beanspruchen",
      text: "Du musst nicht warten, bis beide Seiten voll sind: Kannst du zeigen, dass der andere mit keiner der noch freien Karten mehr gewinnt, beanspruchst du den Stein sofort. Gewonnen hat, wer fünf Steine hat oder drei nebeneinander.",
      bild: (
        <Tafel
          beschreibung="Stein 3: Du hast eine fertige Farbfolge, Lisa zwei Karten verschiedener Farben - sie kann keine Farbfolge mehr bauen, du beanspruchst"
          zeilen={[
            ["Du", "Rot 7, 8, 9 - Farbfolge"],
            ["Lisa", "Blau 2, Gelb 6, ?"],
            ["Stein 3", "beanspruchen", "gut"],
          ]}
        />
      ),
    },
  ],

  sudokurennen: [
    SUDOKU,
    {
      titel: "Wettrennen",
      text: "Ihr löst dasselbe Rätsel, jeder für sich. Vom anderen siehst du nur, wie weit er ist - nicht welche Zahlen. Gewonnen hat, wer zuerst alles richtig hat.",
      bild: (
        <Tafel
          beschreibung="Stand: du 38 von 51 Feldern, Lisa 41 von 51"
          zeilen={[
            ["Du", "38 von 51"],
            ["Lisa", "41 von 51"],
          ]}
        />
      ),
    },
  ],

  wortrennen: [WORTWERTUNG],
  tageswort: [WORTWERTUNG],

  blindflug: [
    {
      titel: "Du siehst die Karten des anderen",
      text: "Deine eigenen Karten zeigen dir nur die Rückseite. Die des anderen siehst du - und er deine. Ein Hinweis kostet eine Marke: Du nennst eine Farbe oder eine Zahl, und er sieht, welche seiner Karten dazu passen.",
      bild: (
        <Nebeneinander
          teile={[
            {
              bild: <Farbkarten karten={[null, null, null, null, null]} />,
              unter: "deine Hand",
            },
            {
              bild: (
                <Farbkarten karten={["rot-1", "blau-3", "rot-4", "weiss-1", "gelb-2"]} />
              ),
              unter: "Lisas Hand - Hinweis „Rot“ zeigt ihr Karte 1 und 3",
            },
          ]}
        />
      ),
    },
    {
      titel: "Die Reihen",
      text: "Jede Farbe wird von 1 bis 5 gelegt, ohne Lücke. Liegt Rot bis 2, passt nur die Rot 3. Spielst du eine Karte, die nicht passt, blitzt es - drei Blitze, und der Flug ist vorbei.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Farbkarten karten={["rot-1", "rot-2"]} />, unter: "liegt" },
            { bild: <Farbkarten karten={["rot-3"]} />, unter: "passt" },
            { bild: <Farbkarten karten={["rot-5"]} />, unter: "Blitz" },
          ]}
        />
      ),
    },
  ],

  stichauftrag: [
    {
      titel: "Wer den Stich bekommt",
      text: "Wer ausspielt, gibt die Farbe vor; hast du sie, musst du sie legen. Die höchste Karte dieser Farbe gewinnt - außer jemand hat eine Rakete gelegt: Raketen sind Trumpf.",
      bild: (
        <Nebeneinander
          teile={[
            { bild: <Farbkarten karten={["blau-7"]} />, unter: "ausgespielt" },
            { bild: <Farbkarten karten={["blau-9"]} />, unter: "höher" },
            { bild: <Farbkarten karten={["rakete-1"]} />, unter: "Rakete gewinnt" },
          ]}
        />
      ),
    },
    {
      titel: "Aufträge",
      text: "Jeder Auftrag nennt eine Karte. Erfüllt ist er, wenn du den Stich gewinnst, in dem diese Karte liegt - egal wer sie gespielt hat. Über eure Karten reden dürft ihr nicht; einmal darf jeder eine Karte zeigen.",
      bild: (
        <Tafel
          beschreibung="Dein Auftrag: Gelb 6. Sie liegt in einem Stich, den du gewinnst - erfüllt"
          zeilen={[
            ["Dein Auftrag", "Gelb 6"],
            ["Stich: Gelb 6, Gelb 8 (deine)", "erfüllt", "gut"],
          ]}
        />
      ),
    },
  ],

  minenfeld: [
    {
      titel: "Zahlen lesen",
      text: "Eine Zahl sagt, wie viele Minen in den acht Feldern rundherum liegen. Hier sieht jede 1 nur ein einziges verdecktes Feld - dort muss die Mine sein. Setz eine Fahne darauf, damit du es nicht aus Versehen aufdeckst.",
      bild: (
        <Brett
          beschreibung="Acht Einsen um ein verdecktes Feld - in der Mitte liegt sicher eine Mine"
          zeilen={["111", "1?1", "111"]}
          marken={["...", ".x.", "..."]}
        />
      ),
    },
    {
      titel: "Sicher aufdecken",
      text: "Hat eine 1 schon ihre Mine (Fahne), sind alle anderen Felder um sie herum sicher. Der erste Tipp im Spiel ist immer sicher.",
      bild: (
        <Brett
          beschreibung="Eine 1 mit einer Fahne daneben - die anderen verdeckten Nachbarn sind sicher"
          zeilen={["⚑??", "1??", "..."]}
          marken={[".o.", ".o.", "..."]}
        />
      ),
    },
  ],

  patience: [
    {
      titel: "Reihen bauen",
      text: "In den Reihen legst du absteigend an, abwechselnd Rot und Schwarz: auf den Pik König eine rote Dame, darauf einen schwarzen Buben. Eine Karte darf mit allem, was auf ihr liegt, umziehen. In eine leere Reihe kommt nur ein König.",
      bild: <Karten karten={["pik-K", "herz-D", "kreuz-B", "karo-10"]} />,
    },
    {
      titel: "Die Ziele",
      text: "Auf die vier Ziele kommt je eine Farbe, vom Ass aufwärts bis zum König. Tipp eine Karte an und dann das Ziel - oder eine Reihe.",
      bild: <Karten karten={["herz-A", "herz-2", "herz-3"]} />,
    },
  ],

  schiffe: [SCHIFFE_AUFSTELLEN, SCHIFFE_SCHIESSEN],

  teamschiffe: [
    {
      titel: "Zwei Teams, eine Reihenfolge",
      text: "Platz 1 und 3 spielen gegen Platz 2 und 4. Jedes Team teilt sich eine Flotte - beide im Team sehen und bewegen sie. Geschossen wird reihum durch alle vier; wer trifft, darf noch einmal.",
      bild: (
        <Tafel
          beschreibung="Reihenfolge: Platz 1, Platz 2, Platz 3, Platz 4, dann wieder Platz 1"
          zeilen={[
            ["1. Schuss", "Platz 1 (Team 1)"],
            ["2. Schuss", "Platz 2 (Team 2)"],
            ["3. Schuss", "Platz 3 (Team 1)"],
            ["4. Schuss", "Platz 4 (Team 2)"],
          ]}
        />
      ),
    },
    SCHIFFE_AUFSTELLEN,
    SCHIFFE_SCHIESSEN,
  ],
};

// Die Allein-Fassungen spielen nach denselben Regeln - dieselben Bilder.
BILDANLEITUNG.sudokuallein = BILDANLEITUNG.sudoku!;
BILDANLEITUNG.kreuzwortallein = BILDANLEITUNG.kreuzwort!;
BILDANLEITUNG.tatortallein = BILDANLEITUNG.tatort!;
BILDANLEITUNG.wortallein = BILDANLEITUNG.tageswort!;
BILDANLEITUNG.codeallein = BILDANLEITUNG.code!;

// Im Team: erst der Wechsel im Team, dann die Regeln des Duells.
const IM_TEAM: Bildschritt = {
  titel: "Abwechselnd im Team",
  text: "Platz 1 und 3 spielen gegen Platz 2 und 4. Ist euer Team dran, zieht erst der eine, beim nächsten Mal der andere. Absprechen ist erlaubt.",
  bild: (
    <Brett
      beschreibung="Vier Steine in der Reihenfolge der Züge: Team 1, Team 2, Team 1, Team 2 - im Team abwechselnd"
      zeilen={["abab"]}
    />
  ),
};
BILDANLEITUNG.teamvier = [IM_TEAM, ...BILDANLEITUNG.vier!];
BILDANLEITUNG.teamreversi = [IM_TEAM, ...BILDANLEITUNG.reversi!];
BILDANLEITUNG.teamhex = [IM_TEAM, ...BILDANLEITUNG.hex!];
BILDANLEITUNG.teamgo = [IM_TEAM, ...BILDANLEITUNG.go!];
BILDANLEITUNG.teamfuenf = [IM_TEAM, ...BILDANLEITUNG.fuenf!];
BILDANLEITUNG.teambunt = [
  {
    titel: "Zu viert",
    text: "Platz 1 und 3 spielen gegen 2 und 4, gelegt wird reihum. Aussetzen lässt den Nächsten aus, Plus-Karten treffen den Nächsten. Wird einer von euch blank, gewinnt euer Team.",
    bild: <Farbkarten karten={["rot-aus-1", "rot-plus2-1", "bunt-plus4-1"]} />,
  },
  ...BILDANLEITUNG.kunterbunt!,
];
BILDANLEITUNG.kennenpaare = [
  {
    titel: "Zwei Paare",
    text: "Platz 1 und 3 sind ein Paar, Platz 2 und 4 das andere. Du tippst, was dein Partner antwortet. Jeder Treffer zählt fürs Paar.",
    bild: (
      <Brett
        beschreibung="Zwei Paare: die Steine eines Paares haben dieselbe Farbe"
        zeilen={["abab"]}
      />
    ),
  },
  ...BILDANLEITUNG.kennen!,
];
BILDANLEITUNG.tandem = [
  {
    titel: "Zwei Bretter, zwei Teams",
    text: "Platz 1 und 3 gegen 2 und 4. Auf Brett A spielt 1 Weiß gegen 2, auf Brett B 4 Weiß gegen 3 - Partner haben verschiedene Farben.",
    bild: (
      <Brett
        beschreibung="Zwei Teams: die Steine eines Teams haben dieselbe Farbe"
        zeilen={["ab", "ba"]}
      />
    ),
  },
  {
    titel: "Geschlagenes wandert",
    text: "Was du schlägst, bekommt dein Partner in seine Reserve. Statt zu ziehen, setzt er es auf ein leeres Feld - auch mitten ins Geschehen.",
    bild: (
      <Brett
        art="schach"
        figuren="schach"
        beschreibung="Ein schwarzer Springer wird auf e5 eingesetzt"
        zeilen={[
          "....k...",
          "........",
          "........",
          "....n...",
          "........",
          "........",
          "........",
          "....K...",
        ]}
        marken={[
          "........",
          "........",
          "........",
          "....*...",
          "........",
          "........",
          "........",
          "........",
        ]}
      />
    ),
  },
  ...BILDANLEITUNG.schach!,
];
BILDANLEITUNG.patiencezusammen = [
  {
    titel: "Abwechselnd",
    text: "Ihr legt eine Patience zusammen. Wer dran ist, legt an, so viel er sieht. Wer vom Stapel zieht, gibt an den anderen ab.",
    bild: (
      <Tafel
        beschreibung="Aaron legt an und zieht vom Stapel, dann ist Lisa dran"
        zeilen={[
          ["Aaron", "legt an, legt an, zieht"],
          ["Lisa", "legt an, zieht"],
          ["Aaron", "…"],
        ]}
      />
    ),
  },
  ...BILDANLEITUNG.patience!,
];
BILDANLEITUNG.pyramide = [
  {
    titel: "Paare zu 13",
    text: "Tipp zwei freie Karten an, die zusammen 13 ergeben - sie gehen weg. Bube zählt 11, Dame 12, ein König geht allein.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Karten karten={["herz-6", "pik-7"]} />, unter: "6 + 7" },
          { bild: <Karten karten={["karo-D", "kreuz-A"]} />, unter: "12 + 1" },
          { bild: <Karten karten={["herz-K"]} />, unter: "allein" },
        ]}
      />
    ),
  },
  {
    titel: "Frei ist, was oben liegt",
    text: "Eine Karte ist frei, wenn keine mehr auf ihr liegt. Die oberste Karte neben dem Stapel spielt mit; der Stapel läuft zweimal durch.",
    bild: <Karten karten={[null, "pik-4"]} />,
  },
];
BILDANLEITUNG.freiezellen = [
  {
    titel: "Alles offen",
    text: "Alle Karten liegen offen in acht Spalten. Angelegt wird absteigend, Rot und Schwarz im Wechsel. In eine leere Spalte darf jede Karte.",
    bild: <Karten karten={["pik-9", "herz-8", "kreuz-7"]} />,
  },
  {
    titel: "Vier Zellen zum Parken",
    text: "In jede Zelle passt eine Karte. Je mehr Zellen und Spalten frei sind, desto längere Folgen dürfen am Stück wandern.",
    bild: <Karten karten={["karo-5", null, null, null]} />,
  },
  BILDANLEITUNG.patience![1]!,
];
BILDANLEITUNG.nonogramm = [
  {
    titel: "Zahlen am Rand",
    text: "Die Zahlen sagen, wie lange Blöcke in der Zeile gefüllt sind - der Reihe nach. „3 1“ heißt: drei am Stück, mindestens ein Feld Lücke, dann eins.",
    bild: (
      <Brett
        beschreibung="Eine Zeile mit drei gefüllten Feldern, einer Lücke und einem gefüllten Feld"
        zeilen={["###.#."]}
      />
    ),
  },
  {
    titel: "Füllen und Kreuzen",
    text: "Tipp ein Feld an, um es zu füllen. Mit „Bleibt leer“ (oder lange drücken) setzt du ein Kreuz, wo sicher nichts hinkommt. Raten musst du nie.",
    bild: (
      <Brett
        beschreibung="Gefüllte Felder und ein Feld mit Kreuz"
        zeilen={[["#", "#", "×", "."]]}
      />
    ),
  },
];
BILDANLEITUNG.nonogrammzusammen = [
  {
    titel: "Zu zweit",
    text: "Ihr malt beide gleichzeitig am selben Bild. Teilt euch auf - der eine von oben, der andere von unten.",
    bild: (
      <Brett
        beschreibung="Zwei Spieler malen in verschiedenen Ecken"
        zeilen={["ab", ".."]}
      />
    ),
  },
  ...BILDANLEITUNG.nonogramm,
];
BILDANLEITUNG.steckbrett = [
  {
    titel: "Springen",
    text: "Ein Stift springt gerade über einen Nachbarn in ein freies Loch dahinter. Der übersprungene geht vom Brett.",
    bild: (
      <Brett
        beschreibung="Ein Stift springt über seinen Nachbarn in das freie Loch"
        zeilen={["ww."]}
        marken={["*xo"]}
      />
    ),
  },
  {
    titel: "Einer bleibt",
    text: "Geht kein Sprung mehr, ist Schluss. Geschafft ist es mit einem einzigen Stift - am schönsten genau in der Mitte.",
    bild: (
      <Brett
        beschreibung="Ein einzelner Stift in der Mitte"
        zeilen={["...", ".w.", "..."]}
      />
    ),
  },
];
BILDANLEITUNG.schiebepuzzle = [
  {
    titel: "Schieben",
    text: "Tipp einen Stein in derselben Reihe oder Spalte wie die Lücke an. Er rutscht in die Lücke - die Steine dazwischen rutschen mit.",
    bild: (
      <Brett
        beschreibung="Drei Steine und eine Lücke in einer Reihe"
        zeilen={[["1", "2", " ", "3"]]}
      />
    ),
  },
  {
    titel: "Der Reihe nach",
    text: "Geschafft, wenn die Zahlen der Reihe nach liegen und die Lücke unten rechts ist.",
    bild: (
      <Brett
        beschreibung="Gelöst: 1 bis 8 der Reihe nach, die Lücke unten rechts"
        zeilen={[
          ["1", "2", "3"],
          ["4", "5", "6"],
          ["7", "8", " "],
        ]}
      />
    ),
  },
];
BILDANLEITUNG.schiebepuzzleklein = BILDANLEITUNG.schiebepuzzle;
BILDANLEITUNG.lotse = [
  {
    titel: "Zwei Rollen",
    text: "Wer die Partie beginnt, steuert das Boot - ohne die Riffe zu sehen. Der Lotse sieht sie alle und sagt an oder schickt Pfeile.",
    bild: (
      <Brett
        beschreibung="Das Boot unten links, der Hafen oben rechts, dazwischen Riffe"
        zeilen={[
          ["", "", "▲", "⚓"],
          ["", "▲", "", ""],
          ["", "", "", "▲"],
          ["⛵", "", "", ""],
        ]}
      />
    ),
  },
  {
    titel: "Drei Schrammen",
    text: "Läuft das Boot auf ein Riff, bekommt es eine Schramme und bleibt stehen. Nach drei Schrammen sinkt es. Für die nächste Fahrt tauscht ihr die Rollen.",
    bild: (
      <Brett
        beschreibung="Ein Boot vor einem Riff"
        zeilen={[["⛵", "▲"]]}
        marken={[".x"]}
      />
    ),
  },
];
BILDANLEITUNG.flucht = [
  {
    titel: "Zum Turm",
    text: "Ihr startet unten links, der Turm steht oben rechts. Wer dran ist, hat zwei Aktionen: einen Schritt auf ein Nachbarfeld oder einen Sandsack.",
    bild: (
      <Brett
        beschreibung="Zwei Figuren unten links, der Turm oben rechts"
        zeilen={[
          [".", ".", "🗼"],
          [".", ".", "."],
          ["a", "b", "."],
        ]}
      />
    ),
  },
  {
    titel: "Das Wasser steigt",
    text: "Nach jedem Zug werden nasse Felder überflutet und neue werden nass. Ein Sandsack hält ein Feld für immer trocken. Wer überflutet wird, ertrinkt - dann habt ihr beide verloren.",
    bild: (
      <Nebeneinander
        teile={[
          {
            bild: <Brett beschreibung="Ein nasses Feld" zeilen={[["~"]]} />,
            unter: "nass",
          },
          {
            bild: <Brett beschreibung="Ein überflutetes Feld" zeilen={["#"]} />,
            unter: "Wasser",
          },
          {
            bild: <Brett beschreibung="Ein Sandsack" zeilen={[["▦"]]} />,
            unter: "Sandsack",
          },
        ]}
      />
    ),
  },
];
BILDANLEITUNG.whist = [
  {
    titel: "Zwei Teams, eine Trumpffarbe",
    text: "Platz 1 und 3 spielen gegen 2 und 4, jeder hat dreizehn Karten. Die letzte Karte des Gebers zeigt Trumpf.",
    bild: <Karten karten={["pik-7"]} />,
  },
  {
    titel: "Bedienen und stechen",
    text: "Die Farbe, die ausgespielt wird, musst du bedienen. Kannst du nicht, darfst du trumpfen. Den Stich nimmt der höchste Trumpf, sonst die höchste Karte der Farbe.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Karten karten={["herz-9", "herz-K"]} />, unter: "bedient" },
          { bild: <Karten karten={["pik-2"]} />, unter: "Trumpf sticht" },
        ]}
      />
    ),
  },
  {
    titel: "Punkte",
    text: "Nach dreizehn Stichen zählt jeder Stich über sechs einen Punkt fürs Team. Wer zuerst fünf Punkte hat, gewinnt.",
    bild: (
      <Tafel
        beschreibung="Acht Stiche bringen zwei Punkte"
        zeilen={[
          ["8 Stiche", "2 Punkte"],
          ["5 Stiche", "0 Punkte"],
        ]}
      />
    ),
  },
];
const BEGRIFFE_BILD = [
  {
    titel: "Erklären, ohne das Wort zu sagen",
    text: "Wer dran ist, startet die Uhr. Auf seinem Handy steht ein Wort - der Partner rät. Verboten sind das Wort selbst, Teile davon, Zeigen und Geräusche.",
    bild: (
      <Tafel
        beschreibung="Das Handy des Erklärers zeigt Leuchtturm, die Tafel nur die Uhr"
        zeilen={[
          ["Handy", "Leuchtturm"],
          ["Fernseher", "0:42"],
        ]}
      />
    ),
  },
  {
    titel: "Richtig oder passen",
    text: "Erraten? Auf „Richtig“ tippen, und das nächste Wort kommt. Zu schwer? Passen. Nach einer Minute ist der Nächste dran.",
    bild: (
      <Tafel
        beschreibung="Zwei erratene Wörter und ein übersprungenes"
        zeilen={[
          ["✓", "Giraffe"],
          ["✓", "Pfannkuchen"],
          ["✗", "Déjà-vu"],
        ]}
      />
    ),
  },
];
BILDANLEITUNG.begriffe = [
  ...BEGRIFFE_BILD,
  {
    titel: "Im Team",
    text: "1 und 3 spielen gegen 2 und 4. Die Gegner sehen das Wort auch und passen auf. Jeder ist zweimal dran - mehr erratene Begriffe gewinnen.",
    bild: (
      <Tafel
        beschreibung="Zwei Teams"
        zeilen={[
          ["Team 1", "Platz 1 und 3"],
          ["Team 2", "Platz 2 und 4"],
        ]}
      />
    ),
  },
];
BILDANLEITUNG.begriffezwei = BEGRIFFE_BILD;
const ZEICHNEN_BILD = [
  {
    titel: "Malen statt reden",
    text: "Wer dran ist, startet die Uhr und malt mit dem Finger auf dem Handy, was dort steht. Das Bild erscheint sofort auf dem Fernseher - der Partner ruft, was er sieht.",
    bild: (
      <Tafel
        beschreibung="Das Handy zeigt das Wort und die Malfläche, der Fernseher das Bild"
        zeilen={[
          ["Handy", "Haus + Malfläche"],
          ["Fernseher", "das Bild"],
        ]}
      />
    ),
  },
  {
    titel: "Keine Buchstaben",
    text: "Gemalt wird nur, keine Buchstaben und keine Zahlen. Erraten? „Richtig“ tippen - das Blatt wird leer und das nächste Wort kommt.",
    bild: (
      <Tafel
        beschreibung="Richtig, Passen, Wegwischen"
        zeilen={[
          ["✓ Richtig", "Passen"],
          ["Wegwischen", ""],
        ]}
      />
    ),
  },
];
BILDANLEITUNG.zeichnen = ZEICHNEN_BILD;
BILDANLEITUNG.zeichnenzwei = ZEICHNEN_BILD;
function desTages(wertung: "zeit" | "zuege") {
  return {
    titel: "Dasselbe Rätsel für beide",
    text:
      wertung === "zeit"
        ? "Heute bekommt ihr beide dasselbe Rätsel. Jeder spielt, wann er will - auch allein. Erst nach „Los“ siehst du es, und deine Uhr läuft - die kürzere Zeit gewinnt. Abends am gemeinsamen Tisch steht der Vergleich."
        : "Heute bekommt ihr beide dasselbe Rätsel. Jeder spielt, wann er will - auch allein. Erst nach „Los“ siehst du es - wer weniger Züge braucht, gewinnt. Abends am gemeinsamen Tisch steht der Vergleich.",
    bild: (
      <Tafel
        beschreibung="Aaron hat mittags allein gespielt, Lisa nachmittags - abends steht der Vergleich"
        zeilen={[
          ["Aaron, mittags allein", wertung === "zeit" ? "✓ 1:40" : "✓ 7 Züge"],
          ["Lisa, nachmittags", wertung === "zeit" ? "✓ 1:25" : "✓ 9 Züge"],
          [
            "Abends am Tisch",
            wertung === "zeit" ? "Lisa gewinnt" : "Aaron gewinnt",
            "gut",
          ],
        ]}
      />
    ),
  };
}
BILDANLEITUNG.memorytag = [desTages("zeit"), ...BILDANLEITUNG.memory!];
BILDANLEITUNG.sudokutag = [desTages("zeit"), ...BILDANLEITUNG.sudoku!];
BILDANLEITUNG.nonogrammtag = [desTages("zeit"), ...BILDANLEITUNG.nonogramm];
BILDANLEITUNG.kreuzworttag = [desTages("zeit"), ...BILDANLEITUNG.kreuzwort!];
BILDANLEITUNG.codetag = [desTages("zuege"), ...BILDANLEITUNG.code!];
BILDANLEITUNG.schiebetag = [desTages("zuege"), ...BILDANLEITUNG.schiebepuzzle];

BILDANLEITUNG.seilschaft = [
  {
    titel: "Vier Würfel, nur für dich",
    text: "Jede Etappe würfelt jeder vier Würfel. Deine siehst nur du auf deinem Handy - die des anderen kennst du nicht. Auf der Tafel stehen vier Aufgaben, eine davon ist die Sicherung.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Wuerfel augen={[2, 5, 3, 6]} />, unter: "deine Würfel" },
          {
            bild: (
              <Tafel
                beschreibung="Vier Aufgaben: Summe genau 7, Pasch, Summe höchstens 5 als Sicherung, Summe mindestens 9"
                zeilen={[
                  ["Summe genau 7", ""],
                  ["Pasch", ""],
                  ["Summe höchstens 5", "Sicherung"],
                  ["Summe mindestens 9", ""],
                ]}
              />
            ),
            unter: "die Aufgaben",
          },
        ]}
      />
    ),
  },
  {
    titel: "Abwechselnd legen - ohne Worte",
    text: "Wer dran ist, legt einen Würfel offen an eine Aufgabe. Jede Aufgabe braucht einen Würfel von jedem. Geredet wird dabei nicht: Was du legst, ist deine einzige Nachricht. Legst du eine 2 an „Summe genau 7“, weiß der andere: Er braucht eine 5.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Wuerfel augen={[2]} />, unter: "du legst" },
          { bild: <Wuerfel augen={[5]} />, unter: "der andere ergänzt" },
          {
            bild: (
              <Tafel
                beschreibung="Summe genau 7 erfüllt"
                zeilen={[["2 + 5", "✓ 7", "gut"]]}
              />
            ),
            unter: "geschafft",
          },
        ]}
      />
    ),
  },
  {
    titel: "Seillängen und Seile",
    text: "Liegen alle acht Würfel, zählt die Etappe: Jede erfüllte Aufgabe bringt eine Seillänge. Hält die Sicherung nicht, reißt eines von drei Seilen. Mit 18 Seillängen nach sieben Etappen seid ihr oben - ohne Seil ist die Tour vorbei.",
    bild: (
      <Tafel
        beschreibung="Etappe gewertet: drei Aufgaben geschafft, die Sicherung hat gehalten"
        zeilen={[
          ["Summe genau 7", "✓", "gut"],
          ["Pasch", "✗", "schlecht"],
          ["Summe höchstens 5 (Sicherung)", "✓", "gut"],
          ["Summe mindestens 9", "✓", "gut"],
          ["Seillängen", "+3"],
        ]}
      />
    ),
  },
  {
    titel: "Haken und Pausen",
    text: "Drei Haken hat die Seilschaft zusammen. Ein Haken dreht einen deiner Würfel um ein Auge weiter oder zurück - aus der 4 wird eine 5. Zwischen den Etappen dürft ihr euch absprechen.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Wuerfel augen={[4]} />, unter: "vorher" },
          { bild: <Wuerfel augen={[5]} />, unter: "mit Haken" },
        ]}
      />
    ),
  },
];

BILDANLEITUNG.gleichtakt = [
  {
    titel: "Aufsteigend, ohne Worte",
    text: "Jeder hat Karten von 1 bis 100. Zusammen legt ihr alle auf einen Stapel - von klein nach groß, ohne Reihenfolge und ohne zu reden. Wer glaubt, seine kleinste Karte ist jetzt dran, legt sie.",
    bild: (
      <Tafel
        beschreibung="Gelegt wurden 12, 37 und 58 - aufsteigend"
        zeilen={[
          ["Du", "12", "gut"],
          ["der andere", "37", "gut"],
          ["Du", "58", "gut"],
        ]}
      />
    ),
  },
  {
    titel: "Zu früh gelegt",
    text: "Legst du die 58, und der andere hatte noch die 41, kostet das ein Leben. Alle kleineren Karten fliegen raus, dann geht es weiter. Drei Leben habt ihr am Anfang.",
    bild: (
      <Tafel
        beschreibung="58 gelegt, aber 41 lag noch beim anderen"
        zeilen={[
          ["Du legst", "58"],
          ["der andere hatte", "41", "schlecht"],
          ["Leben", "−1", "schlecht"],
        ]}
      />
    ),
  },
  {
    titel: "Stufe um Stufe",
    text: "In Stufe 1 hat jeder eine Karte, in Stufe 2 zwei - bis Stufe 8. Jede Stufe beginnt, wenn beide „Bereit“ gedrückt haben. Nach Stufe 3 und 6 gibt es ein Leben dazu.",
    bild: (
      <Tafel
        beschreibung="Stufe 1 eine Karte, Stufe 2 zwei Karten, Stufe 8 acht Karten"
        zeilen={[
          ["Stufe 1", "1 Karte"],
          ["Stufe 2", "2 Karten"],
          ["…", ""],
          ["Stufe 8", "8 Karten"],
        ]}
      />
    ),
  },
];

BILDANLEITUNG.maexchen = [
  {
    titel: "Was ein Wurf heißt",
    text: "Zwei Würfel, der höhere ist der Zehner: 5 und 3 ist 53. Am kleinsten ist 31, dann 32 bis 65. Darüber stehen die Pasche von 11 bis 66, ganz oben 21 - das Mäxchen.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Wuerfel augen={[3, 1]} />, unter: "31 - kleinster" },
          { bild: <Wuerfel augen={[5, 3]} />, unter: "53" },
          { bild: <Wuerfel augen={[4, 4]} />, unter: "Pasch 4" },
          { bild: <Wuerfel augen={[2, 1]} />, unter: "Mäxchen" },
        ]}
      />
    ),
  },
  {
    titel: "Ansagen - ehrlich oder nicht",
    text: "Dein Handy ist der Becher: Nur du siehst, was du gewürfelt hast. Sag einen Wurf an, der höher ist als der vorige. Ob er stimmt, weißt nur du.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Wuerfel augen={[4, 2]} />, unter: "im Becher: 42" },
          {
            bild: <Tafel beschreibung="Angesagt: 54" zeilen={[["angesagt", "54"]]} />,
            unter: "geflunkert",
          },
        ]}
      />
    ),
  },
  {
    titel: "Glauben oder aufdecken",
    text: "Glaubst du, würfelst du selbst und musst noch höher ansagen. Deckst du auf und es lag mindestens das Angesagte im Becher, verlierst du ein Leben - sonst der, der geflunkert hat. Ein echtes Mäxchen aufdecken kostet zwei Leben.",
    bild: (
      <Tafel
        beschreibung="Angesagt 54, darunter lag 42: der Ansager verliert ein Leben"
        zeilen={[
          ["angesagt", "54"],
          ["im Becher", "42"],
          ["Ansager", "−1 Leben", "schlecht"],
        ]}
      />
    ),
  },
];

BILDANLEITUNG.schocken = [
  {
    titel: "Drei Würfe, Würfel liegen lassen",
    text: "Wer anfängt, würfelt bis zu dreimal mit drei Würfeln und darf zwischendurch Würfel liegen lassen. So oft er gewürfelt hat, so oft darf danach auch der andere.",
    bild: <Wuerfel augen={[1, 1, 4]} gehalten={[0, 1]} />,
  },
  {
    titel: "Was gewinnt",
    text: "Am besten ist Schock aus (drei Einsen), dann Schock (zwei Einsen und eine Zahl), General (drei gleiche) und Straße (drei in Folge). Sonst zählt die Zahl, der höchste Würfel vorn: 6, 4, 2 ist 642.",
    bild: (
      <Tafel
        beschreibung="Die Würfe von hoch nach tief und wie viele Deckel sie bringen"
        zeilen={[
          ["Schock aus · 1-1-1", "alles"],
          ["Schock 5 · 1-1-5", "5 Deckel"],
          ["General · 4-4-4", "3 Deckel"],
          ["Straße · 3-4-5", "2 Deckel"],
          ["Zahl · 6-4-2", "1 Deckel"],
        ]}
      />
    ),
  },
  {
    titel: "Deckel bekommen",
    text: "Der Verlierer der Runde bekommt so viele Deckel, wie der Wurf des Gewinners wert ist - erst aus der Mitte, dann vom Gewinner. Wer alle dreizehn hat, verliert. Gleich hoch: Wer weniger Würfe brauchte, gewinnt.",
    bild: (
      <Tafel
        beschreibung="Du gewinnst mit General, der andere bekommt drei Deckel"
        zeilen={[
          ["Du · General 4", "gewinnt", "gut"],
          ["der andere · 652", "+3 Deckel", "schlecht"],
        ]}
      />
    ),
  },
];

BILDANLEITUNG.zankstapel = [
  {
    titel: "Den Vorrat loswerden",
    text: "Jeder hat einen Vorrat von fünfzehn Karten, die oberste liegt offen. Wer seinen Vorrat zuerst los ist, gewinnt. Dazu gibt es fünf Handkarten und vier eigene Ablagen.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Karten karten={["herz-7"]} />, unter: "Vorrat oben" },
          {
            bild: <Karten karten={[null, null, null, null, null]} />,
            unter: "fünf Handkarten",
          },
        ]}
      />
    ),
  },
  {
    titel: "Von Ass bis Dame",
    text: "In der Mitte baut ihr bis zu vier Stapel auf, jeder fängt mit einem Ass an und geht bis zur Dame - die Farbe ist egal. Der König passt überall. Ein voller Stapel wandert zurück in den Stapel.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Karten karten={["pik-A", "herz-2", "karo-3"]} />, unter: "aufwärts" },
          { bild: <Karten karten={["kreuz-K"]} />, unter: "passt als 4" },
        ]}
      />
    ),
  },
  {
    titel: "Dein Zug",
    text: "Leg an die Stapel, so viel du kannst: aus der Hand, vom Vorrat oder von deinen Ablagen. Ist die Hand leer, gibt es fünf neue. Zum Schluss legst du eine Handkarte auf eine deiner Ablagen - dann ist der andere dran.",
    bild: (
      <Nebeneinander
        teile={[
          { bild: <Karten karten={["karo-5"]} />, unter: "an den Stapel" },
          { bild: <Karten karten={["pik-9"]} />, unter: "auf die Ablage" },
        ]}
      />
    ),
  },
];

BILDANLEITUNG.basar = [
  {
    titel: "Markt und Hand",
    text: "Fünf Waren liegen auf dem Markt, fünf hast du auf der Hand - höchstens sieben. Wer dran ist, nimmt eine Ware, tauscht zwei oder mehr gegen ebenso viele vom Markt, oder verkauft.",
    bild: (
      <Tafel
        beschreibung="Auf dem Markt: Safran, Tee, Tee, Salz, Wolle"
        zeilen={[["Markt", "🌸 🍵 🍵 🧂 🧶"]]}
      />
    ),
  },
  {
    titel: "Wer zuerst verkauft",
    text: "Verkaufen heißt: Karten einer Ware ablegen. Jede bringt den vordersten Preis der Leiste, und die Leiste wird kürzer. Wer zuerst Tee verkauft, bekommt 5, 4, 3 - wer danach kommt, nur noch 3, 2, 1.",
    bild: (
      <Tafel
        beschreibung="Die Preise für Tee: 5, 4, 3, 3, 2, 1"
        zeilen={[
          ["Tee", "5 · 4 · 3 · 3 · 2 · 1"],
          ["3 Tee verkauft", "5 + 4 + 3 + 2 Bonus = 14", "gut"],
        ]}
      />
    ),
  },
  {
    titel: "Bonus und Schluss",
    text: "Ab drei Karten auf einmal gibt es Bonus: 2, bei vier 4, ab fünf 6 Münzen. Safran und Seide gehen nur zu zweit oder mehr. Schluss ist, wenn der Markt leer bleibt oder drei Waren ausverkauft sind - mehr Münzen gewinnen.",
    bild: (
      <Tafel
        beschreibung="Bonus für drei, vier und fünf Karten"
        zeilen={[
          ["3 Karten", "+2"],
          ["4 Karten", "+4"],
          ["5 Karten", "+6"],
        ]}
      />
    ),
  },
];

BILDANLEITUNG.stadtland = [
  {
    titel: "Ein Buchstabe, sechs Spalten",
    text: "Die Tafel zeigt einen Buchstaben. Schreib zu Stadt, Land, Fluss, Name, Tier und Beruf je ein Wort, das damit anfängt. Fertig? Abgeben - dann haben die anderen noch zwanzig Sekunden.",
    bild: (
      <Tafel
        beschreibung="Buchstabe B: Berlin, Belgien, Bode, Bernd, Bär, Bäcker"
        zeilen={[
          ["Stadt", "Berlin"],
          ["Land", "Belgien"],
          ["Fluss", "Bode"],
          ["Name", "Bernd"],
          ["Tier", "Bär"],
          ["Beruf", "Bäcker"],
        ]}
      />
    ),
  },
  {
    titel: "Punkte",
    text: "Ein Wort, das sonst keiner hat: 10 Punkte. Dasselbe wie ein anderer: 5. Als Einziger überhaupt etwas in der Spalte: 20. Beim Werten dürft ihr Wörter streichen, die nicht gelten.",
    bild: (
      <Tafel
        beschreibung="Berlin bei beiden 5 Punkte, Belgien 10, Bode allein 20"
        zeilen={[
          ["Berlin · Berlin", "5 und 5"],
          ["Belgien · Brasilien", "10 und 10"],
          ["Bode · –", "20", "gut"],
        ]}
      />
    ),
  },
];
BILDANLEITUNG.stadtlandteam = [
  {
    titel: "Zu viert",
    text: "Platz 1 und 3 spielen gegen 2 und 4. Jeder schreibt auf seinem eigenen Handy, am Ende zählt das Team zusammen. Schreibt ihr im Team dasselbe Wort, gibt es auch nur 5.",
    bild: (
      <Tafel
        beschreibung="Team 1 und Team 2 zählen ihre Punkte zusammen"
        zeilen={[
          ["Team 1", "Platz 1 + Platz 3"],
          ["Team 2", "Platz 2 + Platz 4"],
        ]}
      />
    ),
  },
  ...BILDANLEITUNG.stadtland,
];

BILDANLEITUNG.ludo = [
  {
    titel: "Raus mit der 6",
    text: "Alle Figuren warten im Haus. Nur mit einer 6 kommt eine aufs Startfeld - und nach einer 6 würfelst du noch einmal. Ist keine Figur draußen, hast du drei Versuche.",
    bild: <Wuerfel augen={[6]} />,
  },
  {
    titel: "Laufen und rauswerfen",
    text: "Zieh eine Figur so viele Felder weiter, wie der Würfel zeigt. Landest du auf einer fremden Figur, muss sie zurück ins Haus. Auf ein Feld mit einer eigenen Figur darfst du nicht.",
    bild: (
      <Brett
        beschreibung="Eine rote Figur zieht drei Felder und wirft die blaue raus"
        zeilen={["a..b."]}
        marken={["...x."]}
      />
    ),
  },
  {
    titel: "Ins Ziel",
    text: "Einmal herum, dann geht es in die vier Zielfelder deiner Farbe - nur mit genauer Zahl, und dort wird nicht übersprungen. Wer zuerst alle vier im Ziel hat, gewinnt.",
    bild: <Brett beschreibung="Vier Zielfelder, zwei schon besetzt" zeilen={["..aa"]} />,
  },
];
BILDANLEITUNG.teamludo = [
  {
    titel: "2 gegen 2",
    text: "Platz 1 und 3 spielen gegen 2 und 4, gewürfelt wird reihum. Die Figuren deines Partners kannst du nicht schlagen. Bist du fertig, würfelst du für deinen Partner weiter.",
    bild: (
      <Brett
        beschreibung="Zwei Teams: die Steine eines Teams haben dieselbe Farbe"
        zeilen={["abab"]}
      />
    ),
  },
  ...BILDANLEITUNG.ludo,
];
