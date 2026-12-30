import type { ModulProps } from "../typen";
import { Heute } from "./Heute";
import { Start } from "./Start";
import { TafelSeite } from "./TafelSeite";
import { TischSeite } from "./TischSeite";

/**
 * Drei Ansichten, keine davon braucht ein Konto:
 *
 * - **Start** - Tisch aufmachen oder mit Code Platz nehmen.
 * - **Tisch** - das Handy eines Spielers, mit allem, was nur er sehen darf.
 * - **Tafel** - der Fernseher, mit allem, was beide sehen dürfen.
 * - **Heute** - die Rangliste der Spiele des Tages, über alle Tische.
 *
 * Was wer sehen darf, entscheidet der Server am Platz-Cookie; die Ansichten
 * zeigen nur, was sie bekommen.
 */
export function SpieleSeite({ unterseite = "start" }: ModulProps) {
  if (unterseite === "tisch") return <TischSeite />;
  if (unterseite === "tafel") return <TafelSeite />;
  if (unterseite === "heute") return <Heute />;
  return <Start />;
}
