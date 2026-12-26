import type { RennSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Sudokubrett } from "../sudoku/Sudokubrett";
import { Fortschritt } from "./Fortschritt";
import { alsSudoku } from "./wettlauf";
import stil from "./Wettlauf.module.css";

/** Die Tafel zeigt die Vorgabe und den Stand - die Zahlen der beiden nicht. */
export function RennTafel({ sicht, namen }: TafelProps<RennSicht>) {
  return (
    <div className={stil.tafel}>
      <Fortschritt sicht={sicht} namen={namen} sitz={null} />
      <Sudokubrett sicht={alsSudoku(sicht, null)} sitz={null} namen={namen} />
    </div>
  );
}
