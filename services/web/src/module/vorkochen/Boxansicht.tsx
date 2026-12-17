import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "../../api/client";
import { Etikett, Hinweis, Knopf, Leerzustand, Platzhalter, Tafel } from "../../ui";
import * as api from "./api";
import { ARTNAME, type Plan } from "./api";
import { gramm, makros, meldung, tagLesbar } from "./darstellung";
import { ADRESSE } from "./gemeinsam";
import stil from "./VorkochenSeite.module.css";

/** Ganze Tage seit dem Kochtag, in Ortszeit. */
function tageSeit(iso: string): number {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  const gekocht = new Date(jahr ?? 0, (monat ?? 1) - 1, tag ?? 1);
  const heute = new Date();
  heute.setHours(0, 0, 0, 0);
  return Math.round((heute.getTime() - gekocht.getTime()) / 86_400_000);
}

function seit(tage: number): string {
  if (tage <= 0) return "heute gekocht";
  if (tage === 1) return "gestern gekocht";
  return `vor ${tage} Tagen gekocht`;
}

/**
 * Eine Box unter ihrer eigenen Adresse - dorthin führt der QR-Code auf der
 * Dose. Oben steht, was man beim Scannen wissen will: Kalorien und Eiweiß.
 */
export function Boxansicht({ planId, nummer }: { planId: string; nummer: number }) {
  const [plan, setPlan] = useState<Plan | null | "weg">(null);
  const [fehler, setFehler] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    const abbruch = new AbortController();
    api.ladePlan(planId, abbruch.signal).then(setPlan, (f: unknown) => {
      if (abbruch.signal.aborted) return;
      if (f instanceof ApiError && (f.status === 404 || f.status === 422)) setPlan("weg");
      else setFehler(meldung(f));
    });
    return () => abbruch.abort();
  }, [planId]);

  const zurueck = (
    <Knopf auspraegung="leise" onClick={() => void navigate(ADRESSE)}>
      Zur Woche
    </Knopf>
  );
  const box = plan && plan !== "weg" ? plan.boxen.find((b) => b.nummer === nummer) : null;

  if (plan === null) {
    return (
      <Tafel titel="Box" aktionen={zurueck}>
        {fehler ? (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        ) : (
          <div role="status" aria-label="Box wird geladen">
            <Platzhalter hoehe="12rem" />
          </div>
        )}
      </Tafel>
    );
  }
  if (plan === "weg" || !box) {
    return (
      <Tafel titel="Box" aktionen={zurueck}>
        <Leerzustand titel="Diese Box gibt es nicht mehr">
          Die Woche wurde inzwischen geändert oder gelöscht. Die Nährwerte stehen auch auf
          dem Etikett.
        </Leerzustand>
      </Tafel>
    );
  }

  const nw = box.naehrwerte;
  return (
    <Tafel
      titel={`${box.person} · Tag ${box.tag}`}
      beiwort={`${tagLesbar(plan.kochtag)} · ${seit(tageSeit(plan.kochtag))}`}
      aktionen={zurueck}
    >
      {box.probe && (
        <p>
          <Etikett>Probe</Etikett>
        </p>
      )}
      <p className={stil.makrozeile}>{makros(nw)}</p>
      {nw && (
        <p className={stil.leise}>
          {Math.round(nw.fett)} g Fett · {Math.round(nw.kh)} g Kohlenhydrate
        </p>
      )}
      <ul className={stil.zeilen}>
        {box.teile.map((t) => (
          <li key={`${t.art}-${t.rezept_id}`} className={stil.box}>
            <span className={stil.art}>{ARTNAME[t.art]}</span>
            <Link className={stil.zeilenlink} to={`${ADRESSE}/rezepte/${t.rezept_id}`}>
              {t.name}
            </Link>
            <span className={stil.leise}>{gramm(t.gramm)}</span>
          </li>
        ))}
      </ul>
    </Tafel>
  );
}
