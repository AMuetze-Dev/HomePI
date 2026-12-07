import stil from "./Schalter.module.css";

interface Props {
  beschriftung: string;
  an: boolean;
  beiWechsel: (an: boolean) => void;
  /**
   * Ohne Recht zu ändern wird der Schalter stumpf - und zwar echt.
   *
   * Vorher schluckte der Aufrufer den Wechsel still: Der Schalter ließ sich
   * drücken und sprang zurück. Das ist die klassische kaputte Zusage, und
   * sie kostet mehr Vertrauen als ein Schalter, der gar nicht erst mitmacht.
   */
  disabled?: boolean;
}

/**
 * Ein Schalter für einen Zustand, der sofort gilt.
 *
 * Auf einem echten Kästchen gebaut: Leertaste, Tabulator und die Ansage
 * „Kontrollkästchen, aktiviert" kommen damit vom Browser. Ein `<button>`
 * mit `aria-pressed` wäre dasselbe in umständlicher - und in der Hälfte der
 * Nachbauten fehlt am Ende das Attribut.
 *
 * Die Beschriftung steht hier nur für Screenreader; sichtbar trägt sie die
 * Zeile links daneben. Ohne sie wäre der Schalter namenlos.
 */
export function Schalter({ beschriftung, an, beiWechsel, disabled = false }: Props) {
  return (
    <label className={disabled ? stil.schalterStumpf : stil.schalter}>
      <input
        type="checkbox"
        className={stil.feld}
        checked={an}
        disabled={disabled}
        onChange={(e) => beiWechsel(e.target.checked)}
      />
      <span className="nur-vorlesen">{beschriftung}</span>
      <span className={stil.bahn} aria-hidden="true">
        <span className={stil.griff} />
      </span>
    </label>
  );
}
