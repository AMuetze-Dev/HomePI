import { Etikett, Hinweis, type Ton } from "../../ui";
import type { Befund, Gesamt, Pruefung, Regel, Spieler, Urteil } from "./api";
import stil from "./SpielrechtSeite.module.css";
import { wannGeprueft } from "./zeit";

const GESAMT_TON: Record<Gesamt, "gut" | "warnung" | "fehler" | "neutral"> = {
  zulaessig: "gut",
  pruefen: "warnung",
  nicht_zulaessig: "fehler",
  keine_aufstellung: "neutral",
};

const URTEIL: Record<Urteil, { wort: string; ton: Ton }> = {
  spielberechtigt: { wort: "spielberechtigt", ton: "gut" },
  pruefen: { wort: "selbst prüfen", ton: "warnung" },
  nicht_spielberechtigt: { wort: "nicht spielberechtigt", ton: "fehler" },
};

/** Wer nicht spielen darf, kommt zuerst - dann, wer selbst zu prüfen ist. */
const RANG: Record<Urteil, number> = {
  nicht_spielberechtigt: 0,
  pruefen: 1,
  spielberechtigt: 2,
};

/**
 * Was der Prüfdienst über eine Aufstellung sagt - je Spieler ein Urteil.
 *
 * Wer nicht spielberechtigt ist, steht oben und trägt den Grund offen, nicht
 * hinter einem Klick: Eine halbe Stunde vor dem Anpfiff liest niemand eine
 * Ausklappung nach der anderen auf. Die Spielberechtigten liegen gesammelt
 * darunter und sind nur dann aufgeklappt, wenn es sonst nichts zu tun gibt.
 */
export function Ergebnis({
  pruefung,
  jetzt = new Date(),
}: {
  pruefung: Pruefung;
  jetzt?: Date;
}) {
  const wann = wannGeprueft(pruefung.geprueft, jetzt);
  const zuKlaeren = pruefung.spieler
    .filter((s) => s.urteil !== "spielberechtigt")
    .sort((a, b) => RANG[a.urteil] - RANG[b.urteil]);
  const berechtigt = pruefung.spieler.filter((s) => s.urteil === "spielberechtigt");
  const allesGut = zuKlaeren.length === 0 && pruefung.mannschaft.length === 0;

  return (
    <div className={stil.stapel}>
      <Hinweis ton={GESAMT_TON[pruefung.gesamt]} beschriftung="Ergebnis">
        <strong>{pruefung.zusammenfassung}</strong>
        {wann && (
          <span className={stil.leise}>
            {" "}
            Geprüft {wann}
            {pruefung.entwurf && " (Entwurf)"}.
          </span>
        )}
      </Hinweis>

      {pruefung.vorlaeufig && (
        <Hinweis ton="warnung">
          Vorläufig: Die höheren Mannschaften sind nicht bestätigt. Gezählt wurden{" "}
          {pruefung.hoehere.length > 0 ? pruefung.hoehere.join(", ") : "keine"} - für die
          Stammspielerregel bitte oben bestätigen und neu prüfen.
        </Hinweis>
      )}
      {pruefung.unvollstaendig && (
        <Hinweis ton="warnung">
          Das Ergebnis ist unvollständig: Für einzelne Spieler kamen nicht alle Angaben
          aus DFBnet. Was fehlt, wurde nicht als Verstoß gewertet.
        </Hinweis>
      )}

      {zuKlaeren.length > 0 && (
        <ul className={stil.spieler} aria-label="Zu klären">
          {zuKlaeren.map((s) => (
            <SpielerZeile key={`${s.pass_nr}-${s.name}`} spieler={s} />
          ))}
        </ul>
      )}

      {pruefung.mannschaft.length > 0 && (
        <section className={stil.stapelEng} aria-label="Betrifft die ganze Aufstellung">
          <h3 className={stil.untertitel}>Betrifft die ganze Aufstellung</h3>
          {pruefung.mannschaft.map((b, i) => (
            <BefundZeile key={`${b.regel}-${i}`} befund={b} />
          ))}
        </section>
      )}

      {berechtigt.length > 0 && (
        <details key={pruefung.geprueft} className={stil.aufklapp} open={allesGut}>
          <summary>{berechtigt.length} Spieler spielberechtigt</summary>
          <ul className={stil.berechtigt} aria-label="Spielberechtigt">
            {berechtigt.map((s) => (
              <li key={`${s.pass_nr}-${s.name}`} className={stil.berechtigtZeile}>
                <span className={stil.trikot} aria-label={`Trikot ${s.trikot || "ohne"}`}>
                  {s.trikot || "–"}
                </span>
                <span className={stil.spielerName}>{s.name}</span>
                {s.aufstellung === "bank" && <Etikett>Bank</Etikett>}
                {s.hinweis && <span className={stil.leise}>{s.hinweis}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}

      {pruefung.regeln.length > 0 && <Regeln regeln={pruefung.regeln} />}
    </div>
  );
}

function SpielerZeile({ spieler }: { spieler: Spieler }) {
  const urteil = URTEIL[spieler.urteil];
  return (
    <li className={stil.spielerZeile}>
      <div className={stil.spielerKopf}>
        <span className={stil.trikot} aria-label={`Trikot ${spieler.trikot || "ohne"}`}>
          {spieler.trikot || "–"}
        </span>
        <span className={stil.spielerName}>{spieler.name}</span>
        {spieler.aufstellung === "bank" && <Etikett>Bank</Etikett>}
        <span className={stil.urteil}>
          <Etikett ton={urteil.ton}>{urteil.wort}</Etikett>
        </span>
      </div>
      {spieler.hinweis && <p className={stil.leise}>{spieler.hinweis}</p>}
      {spieler.befunde.map((b, i) => (
        <BefundZeile key={`${b.regel}-${i}`} befund={b} />
      ))}
    </li>
  );
}

export function BefundZeile({ befund }: { befund: Befund }) {
  const kopf = [befund.paragraf, befund.regelname].filter(Boolean).join(" · ");
  return (
    <div
      className={
        befund.schwere === "kritisch"
          ? `${stil.befund} ${stil.befundKritisch}`
          : befund.schwere === "warnung"
            ? `${stil.befund} ${stil.befundWarnung}`
            : stil.befund
      }
    >
      {kopf && <p className={stil.befundKopf}>{kopf}</p>}
      {befund.text && <p>{befund.text}</p>}
      {befund.erklaerung && <p className={stil.leise}>{befund.erklaerung}</p>}
    </div>
  );
}

/**
 * Dieselben Regeln, nach denen der Staffelleiter nach dem Spiel prüft -
 * gruppiert nach der Datei, in der sie stehen.
 */
function Regeln({ regeln }: { regeln: Regel[] }) {
  const gruppen = new Map<string, Regel[]>();
  for (const r of regeln) {
    const quelle = r.quelle || "Ohne Angabe";
    gruppen.set(quelle, [...(gruppen.get(quelle) ?? []), r]);
  }
  return (
    <details className={stil.aufklapp}>
      <summary>
        Wonach geprüft wird ({regeln.length} {regeln.length === 1 ? "Regel" : "Regeln"})
      </summary>
      <p className={stil.leise}>
        Dieselben Regeln, nach denen die Staffelleitung den Spielbericht nach dem Spiel
        prüft.
      </p>
      {[...gruppen].map(([quelle, liste]) => (
        <section key={quelle} className={stil.regelgruppe} aria-label={quelle}>
          <h4 className={stil.quelle}>{quelle}</h4>
          <ul className={stil.regeln}>
            {liste.map((r) => (
              <li key={r.schluessel}>
                <span className={stil.regelName}>
                  {[r.paragraf, r.name].filter(Boolean).join(" · ")}
                </span>
                {r.beschreibung && <span className={stil.leise}>{r.beschreibung}</span>}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </details>
  );
}
