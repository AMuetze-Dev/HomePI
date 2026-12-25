import type { SudokuSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Sudokubrett } from "./Sudokubrett";
import { sudokuStand } from "./sudoku";

export function SudokuTafel({ sicht, namen }: TafelProps<SudokuSicht>) {
  return (
    <div className={stil.tafel}>
      <p className={stil.auftrag}>{sicht.loesung ? "Die Lösung" : sudokuStand(sicht)}</p>
      <Sudokubrett sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
