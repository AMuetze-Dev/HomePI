import { Knopf } from "../../../ui";
import type { RommeSicht } from "../api";
import { anzahl } from "../karten/karten";
import { Karte } from "../karten/Karte";
import stil from "./Romme.module.css";

interface Props {
  sicht: RommeSicht;
  /** Ist eine Karte gewählt und darf angelegt werden, bekommt jede Meldung einen Knopf. */
  anlegen?: ((an: number) => void) | undefined;
  gesperrt?: boolean;
}

/** Was auf dem Tisch liegt: Stapel, Ablage und alle Meldungen. */
export function Auslage({ sicht, anlegen, gesperrt = false }: Props) {
  return (
    <div className={stil.auslage}>
      <div className={stil.stapel}>
        <span className={stil.platz}>
          <Karte karte={null} />
          <span>Stapel: {anzahl(sicht.stapel)}</span>
        </span>
        <span className={stil.platz}>
          {sicht.ablage ? <Karte karte={sicht.ablage} /> : <span className={stil.leer} />}
          <span>Ablage</span>
        </span>
      </div>
      {sicht.tisch.length > 0 && (
        <ol className={stil.meldungen} aria-label="Ausgelegt">
          {sicht.tisch.map((m, i) => (
            <li key={i} className={stil.meldung}>
              <span
                className={stil.reihe}
                role="group"
                aria-label={`Meldung ${i + 1}: ${m.art === "satz" ? "Satz" : "Folge"}`}
              >
                {m.karten.map((k) => (
                  <Karte key={k} karte={k} groesse="sm" />
                ))}
              </span>
              {anlegen && (
                <Knopf groesse="sm" disabled={gesperrt} onClick={() => anlegen(i)}>
                  An Meldung {i + 1} anlegen
                </Knopf>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
