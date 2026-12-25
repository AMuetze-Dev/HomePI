import { lazy, Suspense, type ReactNode } from "react";

import { Anmeldeformular } from "../../anmeldung/Anmeldeformular";
import { useAnmeldung } from "../../anmeldung/kontext";
import { Hinweis, Platzhalter, Tafel } from "../../ui";
import type { ModulProps } from "../typen";
import { SpielerTafel } from "./SpielerTafel";

// Wer mitspielt, lädt nur das Mitspielen. Leitung, Tafel und Katalogpflege
// sind mehr als doppelt so viel Code - auf dem Handy im Keller zählt jedes
// Kilobyte, bevor die erste Frage erscheint.
const AnzeigeTafel = lazy(() =>
  import("./AnzeigeTafel").then((m) => ({ default: m.AnzeigeTafel })),
);
const Leiten = lazy(() => import("./Leiten").then((m) => ({ default: m.Leiten })));
const KatalogTafel = lazy(() =>
  import("./KatalogTafel").then((m) => ({ default: m.KatalogTafel })),
);

function Nachladen({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div role="status" aria-label="Wird geladen">
          <Platzhalter breite="40%" hoehe="2rem" />
          <Platzhalter hoehe="12rem" />
        </div>
      }
    >
      {children}
    </Suspense>
  );
}

/**
 * Drei Wege, und zwei davon gehen ohne Konto.
 *
 * **Mitspielen** und **Leiten** stehen jedem offen: Wer eine Runde startet,
 * leitet sie mit einem Moderatorcode, nicht mit einem Konto. Die
 * **Anzeigetafel** ist kein eigener Bereich mehr - sie öffnet die Leitung
 * für den Beamer. **Kataloge** pflegt nur, wer ein Recht hat; geprüft wird
 * im Backend noch einmal.
 */
export function QuizSeite({ unterseite = "spielen" }: ModulProps) {
  const { darf, zustand } = useAnmeldung();

  if (unterseite === "spielen") return <SpielerTafel />;
  if (unterseite === "tafel")
    return (
      <Nachladen>
        <AnzeigeTafel />
      </Nachladen>
    );
  if (unterseite === "leiten")
    return (
      <Nachladen>
        <Leiten />
      </Nachladen>
    );

  if (!darf("quiz", "leser")) {
    return (
      <Tafel titel="Fragenkataloge">
        <Hinweis>
          Kataloge pflegt, wer Rechte auf das Quiz hat. Leiten kann jeder.
        </Hinweis>
        {zustand === "abgemeldet" && (
          <Anmeldeformular
            titel="Anmeldung nötig"
            beschreibung="Zum Pflegen von Katalogen brauchst du ein Recht für diese Anwendung."
          />
        )}
      </Tafel>
    );
  }

  return (
    <Nachladen>
      <KatalogTafel
        darfLeiten={darf("quiz", "nutzer")}
        darfVerwalten={darf("quiz", "verwalter")}
      />
    </Nachladen>
  );
}
