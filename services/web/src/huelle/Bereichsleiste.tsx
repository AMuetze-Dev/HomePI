import { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useMatch } from "react-router-dom";

import { sichtbareUnterseiten } from "../module/register";
import stil from "./Bereichsleiste.module.css";

/**
 * Die Bereiche des geöffneten Artefakts — direkt unter der Kopfleiste.
 *
 * Sie stand bis hierher **im Inhalt**, und damit in dessen Spalte: Ein
 * Bereich mit `breite: "text"` ist 40 rem breit, einer mit `"voll"` nimmt
 * den ganzen Monitor. Die Leiste wanderte also bei jedem Wechsel mit — sie
 * sprang in der Breite und, weil die Spalte zentriert war, auch seitwärts.
 * Auf einem breiten Monitor saß sie mitten im Bild statt an einer Kante.
 *
 * Navigation gehört zur Hülle, nicht zum Inhalt. Hier steht sie über die
 * volle Breite, an derselben Kante wie die Brotkrume darüber, und bleibt
 * stehen, egal wie breit der Bereich darunter sein will.
 *
 * Sie rendert nichts, wo es nichts zu wechseln gibt: kein Artefakt offen,
 * oder eines ohne zweite Ebene.
 */
export function Bereichsleiste() {
  // useMatch und nicht useParams: Die Leiste steht in der Hülle und damit
  // AUSSERHALB von <Routes>. Dort liefert useParams immer ein leeres Objekt.
  const treffer = useMatch("/modul/:id/*");
  const id = treffer?.params.id ?? "";
  const bereiche = sichtbareUnterseiten(id);
  const { pathname } = useLocation();
  const ref = useRef<HTMLElement>(null);
  // Welche Kante noch Inhalt verbirgt - dort blendet die Leiste aus. Ein
  // harter Schnitt mitten im Wort sah aus wie ein Darstellungsfehler, nicht
  // wie „hier geht es weiter".
  const [mehr, setMehr] = useState({ links: false, rechts: false });

  useEffect(() => {
    const leiste = ref.current;
    if (!leiste) return;
    const messen = () =>
      setMehr({
        links: leiste.scrollLeft > 1,
        rechts: leiste.scrollLeft + leiste.clientWidth < leiste.scrollWidth - 1,
      });
    // Der aktive Bereich in den Blick: wer über einen Link auf „Statistik"
    // kommt, soll sehen, wo er ist.
    const ausrichten = () => {
      leiste
        .querySelector('[aria-current="page"]')
        ?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
      messen();
    };
    ausrichten();
    leiste.addEventListener("scroll", messen, { passive: true });
    window.addEventListener("resize", messen);
    // Die Leiste teilt die Zeile mit Brotkrume und Konto. Laden die nach, wird
    // sie schmaler, ohne dass sich das Fenster ändert - dann stand der aktive
    // Bereich abgeschnitten am Rand, und der Verlauf fehlte.
    const beobachter =
      typeof ResizeObserver === "function" ? new ResizeObserver(ausrichten) : null;
    beobachter?.observe(leiste);
    return () => {
      leiste.removeEventListener("scroll", messen);
      window.removeEventListener("resize", messen);
      beobachter?.disconnect();
    };
  }, [pathname, bereiche.length]);

  if (bereiche.length === 0) return null;

  return (
    <nav
      ref={ref}
      className={stil.leiste}
      aria-label="Bereiche"
      data-mehr-links={mehr.links || undefined}
      data-mehr-rechts={mehr.rechts || undefined}
    >
      {bereiche.map((bereich) => (
        <NavLink
          key={bereich.id}
          to={`/modul/${id}/${bereich.id}`}
          className={({ isActive }) => (isActive ? stil.bereichAktiv : stil.bereich)}
        >
          {bereich.wort}
        </NavLink>
      ))}
    </nav>
  );
}
