import { AUGEN } from "./poker";
import stil from "./Poker.module.css";

/** Ein Würfel mit Augen statt Ziffer - so liest man ihn auch vom Sofa. */
export function Wuerfelbild({ augen }: { augen: number }) {
  const punkte = new Set(AUGEN[augen] ?? []);
  return (
    <span className={stil.augen} aria-hidden="true">
      {Array.from({ length: 9 }, (_, i) => (
        <span key={i} className={stil.auge} data-an={punkte.has(i) || undefined} />
      ))}
    </span>
  );
}
