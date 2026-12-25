import type { BombenSicht } from "../api";
import type { TafelProps } from "../katalog";
import stil from "./Bombe.module.css";
import { Loesung, Status, Uhr } from "./Uhr";
import { useRestzeit } from "./zeit";

/** Auf der Tafel nur, was beide sehen dürfen: Uhr, Fehler, welche Module noch scharf sind. */
export function BombeTafel({ sicht, namen }: TafelProps<BombenSicht>) {
  const rest = useRestzeit(sicht.frist, sicht.ende !== null);
  const geraet = namen[sicht.geraet - 1] ?? "";
  const buch = namen[2 - sicht.geraet] ?? "";
  return (
    <div className={stil.tafel}>
      <p>
        {geraet} hat das Gerät, {buch} das Handbuch.
      </p>
      <Uhr sicht={sicht} rest={rest} />
      <Status sicht={sicht} />
      <Loesung sicht={sicht} />
    </div>
  );
}
