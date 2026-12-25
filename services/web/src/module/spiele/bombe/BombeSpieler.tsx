import { Knopf, Knopfzeile } from "../../../ui";
import type { BombenSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Geraet } from "./Geraet";
import { Handbuch } from "./Handbuch";
import { Loesung, Status, Uhr } from "./Uhr";
import { useAblauf, useRestzeit } from "./zeit";

/**
 * Entschärfen am Handy. Wer das Gerät hat, sieht nur das Gerät; wer das
 * Handbuch hat, nur das Handbuch. Gestartet wird gemeinsam.
 */
export function BombeSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<BombenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const rest = useRestzeit(sicht.frist, sicht.ende !== null);
  useAblauf(rest, sicht.ende, ziehe);
  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";
  const amGeraet = sicht.rolle === "geraet";

  return (
    <div className={brett.spiel}>
      <p className={brett.auftrag}>
        {amGeraet
          ? `Du hast das Gerät. Beschreib ${anderer}, was du siehst.`
          : `Du hast das Handbuch. ${anderer} beschreibt dir das Gerät.`}
      </p>
      {sicht.frist === null ? (
        <>
          <p>
            Startet die Uhr, wenn ihr bereit seid - dann habt ihr {sicht.sekunden / 60}{" "}
            Minuten und {sicht.fehler_max - 1} Fehler frei.
          </p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "start" })}
            >
              Uhr starten
            </Knopf>
          </Knopfzeile>
        </>
      ) : (
        <Uhr sicht={sicht} rest={rest} />
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.ende && <Loesung sicht={sicht} />}
      {!amGeraet && <Status sicht={sicht} />}
      {amGeraet || sicht.ende
        ? sicht.seriennummer && (
            <Geraet
              sicht={sicht}
              sende={sende}
              gesperrt={arbeitet || sicht.frist === null || sicht.ende !== null}
            />
          )
        : null}
      {sicht.handbuch && !amGeraet && <Handbuch buch={sicht.handbuch} />}
    </div>
  );
}
