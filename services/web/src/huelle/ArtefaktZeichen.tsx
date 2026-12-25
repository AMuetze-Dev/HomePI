import { Zeichen } from "../ui";
import stil from "./ArtefaktZeichen.module.css";
import { kennzeichenFuer } from "./kennzeichen";

interface Props {
  id: string;
  /** Steht im Zeichen, solange das Artefakt kein eigenes Symbol hat. */
  kuerzel: string;
  groesse?: "sm" | "md" | "lg";
  className?: string | undefined;
}

/**
 * Das Zeichen eines Artefakts: sein Symbol in der Form eines App-Symbols,
 * getönt in der Grundfarbe aus den Einstellungen - alle in derselben.
 * Man erkennt ein Artefakt am Symbol, bevor man den Namen gelesen hat, und
 * wer noch nicht lesen kann, erkennt es trotzdem.
 *
 * Immer Schmuck: Der Name steht daneben.
 */
export function ArtefaktZeichen({ id, kuerzel, groesse = "md", className }: Props) {
  const { zeichen } = kennzeichenFuer(id);
  return (
    <span
      className={[stil.zeichen, className].filter(Boolean).join(" ")}
      data-groesse={groesse}
      data-testid="artefaktzeichen"
      aria-hidden="true"
    >
      {zeichen ? (
        <Zeichen name={zeichen} className={stil.symbol} strich={1.6} />
      ) : (
        <span className={stil.kuerzel}>{kuerzel}</span>
      )}
    </span>
  );
}
