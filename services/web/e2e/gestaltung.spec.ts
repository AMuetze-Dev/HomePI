import { expect, test, type Page } from "@playwright/test";

/**
 * Was kein Komponententest sieht: wie die fertigen Seiten **aussehen**.
 *
 * jsdom rechnet keine Farben und kein Layout. Ob ein Text auf seinem Grund
 * lesbar ist, ob ein Knopf groß genug zum Treffen ist und ob bei 375 px etwas
 * seitlich herausragt, zeigt erst ein echter Browser - und bisher nur einer,
 * in den jemand hineingesehen hat. Diese Reise misst es auf jeder Seite, die
 * die Startseite und die Bereichsleisten anbieten. Ein neues Artefakt ist
 * damit ohne Änderung hier mitgeprüft.
 *
 * Gemessen wird nach WCAG 2.2:
 * - Kontrast 1.4.3: Text 4,5:1, großer Text 3:1, gegen den tatsächlich
 *   zusammengesetzten Grund (halbdurchsichtige Flächen eingerechnet).
 *   Gesperrte Bedienelemente sind davon ausgenommen, wie in der Norm.
 * - Zielgröße 2.5.8: 24 × 24 px. Verweise mitten im Satz sind ausgenommen,
 *   ein Kästchen zählt mit seiner Beschriftung.
 * - Umbruch 1.4.10: bei 375 px kein seitliches Scrollen.
 * - Fokus 2.4.7: jedes fokussierbare Element zeigt beim Tastaturfokus etwas.
 *
 * Die Installation ist frisch, die Seiten zeigen also ihre Erstzustände -
 * genau die, die man sonst am seltensten ansieht.
 */

const PRUEFER = { name: "gestalter", passwort: "korrekt-pferd-batterie-heftklammer" };

test.describe.configure({ mode: "serial" });

function konto(page: Page) {
  return page.getByRole("banner").getByRole("button", { name: /^Konto von / });
}

async function anmelden(page: Page): Promise<void> {
  await page.goto("/anmelden");
  await page.getByLabel("Benutzername").fill(PRUEFER.name);
  await page.getByLabel("Passwort").fill(PRUEFER.passwort);
  await page.getByRole("button", { name: "Anmelden" }).click();
  await expect(konto(page)).toBeVisible();
}

/**
 * Bis Ladeflächen verschwunden sind und die Seite eine halbe Sekunde lang
 * nichts mehr ändert. Nicht "networkidle": manche Seiten halten eine
 * Verbindung offen, und Teile wie "Erste Schritte" laden nach, ohne eine
 * Ladefläche zu zeigen.
 */
async function ruhig(page: Page): Promise<void> {
  await expect(page.getByRole("status", { name: /geladen/ })).toHaveCount(0, {
    timeout: 15_000,
  });
  await page.evaluate(
    () =>
      new Promise<void>((fertig) => {
        let uhr = setTimeout(ende, 500);
        const spaetestens = setTimeout(ende, 5_000);
        const beobachter = new MutationObserver(() => {
          clearTimeout(uhr);
          uhr = setTimeout(ende, 500);
        });
        function ende() {
          beobachter.disconnect();
          clearTimeout(uhr);
          clearTimeout(spaetestens);
          fertig();
        }
        beobachter.observe(document.body, {
          subtree: true,
          childList: true,
          characterData: true,
          attributes: true,
        });
      }),
  );
}

let seiten: string[] = [];

test.describe("Die Gestaltung hält, was sie verspricht", () => {
  test("Einrichtung: ein Konto mit Recht auf jedem Artefakt", async ({ page }) => {
    const token = process.env.E2E_EINRICHTUNGSTOKEN;
    expect(token, "E2E_EINRICHTUNGSTOKEN fehlt — siehe make e2e").toBeTruthy();

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Ersteinrichtung" })).toBeVisible();
    await page.getByLabel("Einrichtungstoken").fill(token!);
    await page.getByLabel("Benutzername").fill(PRUEFER.name);
    await page.getByLabel("Passwort", { exact: true }).fill(PRUEFER.passwort);
    await page.getByLabel("Passwort wiederholen").fill(PRUEFER.passwort);
    await page.getByRole("button", { name: "Einrichten" }).click();
    await expect(konto(page)).toBeVisible();

    // Jedes Recht auf die höchste Rolle, die das Artefakt kennt.
    await page.goto("/modul/verwaltung");
    await page
      .getByRole("button", { name: new RegExp(`^${PRUEFER.name} ${PRUEFER.name} Du`) })
      .click();
    const bereich = page.getByRole("list", { name: `Rechte von ${PRUEFER.name}` });
    const wahlen = bereich.getByRole("combobox");
    const anzahl = await wahlen.count();
    expect(anzahl, "keine Rechte zum Vergeben gefunden").toBeGreaterThan(0);
    for (let i = 0; i < anzahl; i++) {
      const wahl = wahlen.nth(i);
      const hoechste = await wahl.locator("option").last().getAttribute("value");
      if ((await wahl.inputValue()) === hoechste) continue;
      await wahl.selectOption(hoechste);
      await expect(wahl).toHaveValue(hoechste!);
    }

    // Alle Seiten: die Startseite, jedes Artefakt, jeder seiner Bereiche.
    await page.goto("/");
    const liste = page.getByRole("list", { name: "Anwendungen" }).getByRole("link");
    await expect(liste.first()).toBeVisible();
    const artefakte = await liste.evaluateAll((a) =>
      a.map((el) => new URL((el as HTMLAnchorElement).href).pathname),
    );
    const gefunden = new Set(["/", "/einstellungen"]);
    for (const pfad of artefakte) {
      gefunden.add(pfad);
      await page.goto(pfad);
      await ruhig(page);
      const bereiche = page
        .getByRole("navigation", { name: "Bereiche" })
        .getByRole("link");
      for (const href of await bereiche.evaluateAll((a) =>
        a.map((el) => new URL((el as HTMLAnchorElement).href).pathname),
      )) {
        gefunden.add(href);
      }
    }
    // Mindestens das, was die Einrichtung selbst mitbringt - sonst misst
    // die Reise zwei Seiten und meldet Grün.
    expect(artefakte.length, "die Startseite zeigt keine Artefakte").toBeGreaterThan(3);
    seiten = [...gefunden];
    // Steht im Protokoll, damit ein Grün auch sagt, worüber es grün ist.
    console.log(`${seiten.length} Seiten: ${seiten.join(" ")}`);
    expect(seiten.length).toBeGreaterThan(artefakte.length);
  });

  // Ein Test mit Schritten statt vier Tests: im seriellen Ablauf überspränge
  // Playwright nach dem ersten roten alle weiteren - man sähe dann die Funde
  // einer Einstellung und hielte die übrigen für sauber.
  test("Kontrast, Zielgröße, Umbruch und Fokus auf jeder Seite", async ({ browser }) => {
    test.setTimeout(900_000);
    const einstellungen = [
      { schema: "light", breite: 375 },
      { schema: "light", breite: 1440 },
      { schema: "dark", breite: 375 },
      { schema: "dark", breite: 1440 },
    ] as const;

    for (const { schema, breite } of einstellungen) {
      await test.step(`${schema}, ${breite} px`, async () => {
        const kontext = await browser.newContext({
          colorScheme: schema,
          reducedMotion: "reduce",
          viewport: { width: breite, height: 900 },
        });
        const page = await kontext.newPage();
        await anmelden(page);
        const funde: string[] = [];
        for (const pfad of seiten) {
          await page.goto(pfad);
          await ruhig(page);
          for (const fund of await page.evaluate(messen)) funde.push(`${pfad}: ${fund}`);
        }
        await kontext.close();
        expect.soft(funde, `${schema}, ${breite} px`).toEqual([]);
      });
    }

    await test.step("Tastaturfokus", async () => {
      const kontext = await browser.newContext({ reducedMotion: "reduce" });
      const page = await kontext.newPage();
      await anmelden(page);
      const funde: string[] = [];
      for (const pfad of seiten) {
        await page.goto(pfad);
        await ruhig(page);
        // Ein Tastendruck stellt den Browser auf Tastaturbedienung um - erst
        // dann gilt :focus-visible auch für Fokus aus dem Skript.
        await page.keyboard.press("Shift");
        for (const fund of await page.evaluate(fokusMessen))
          funde.push(`${pfad}: ${fund}`);
      }
      await kontext.close();
      expect.soft(funde, "Tastaturfokus").toEqual([]);
    });
  });
});

/**
 * Läuft in der Seite. Muss deshalb alles, was es braucht, selbst mitbringen -
 * Playwright überträgt die Funktion als Text.
 */
function messen(): string[] {
  const leinwand = document.createElement("canvas");
  leinwand.width = leinwand.height = 1;
  const stift = leinwand.getContext("2d", { willReadFrequently: true })!;
  type Farbe = [number, number, number, number];
  const lies = (css: string): Farbe => {
    stift.clearRect(0, 0, 1, 1);
    stift.fillStyle = "#000";
    stift.fillStyle = css;
    stift.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = stift.getImageData(0, 0, 1, 1).data;
    return [r!, g!, b!, a! / 255];
  };
  const ueber = (oben: Farbe, unten: Farbe): Farbe => {
    const a = oben[3];
    return [
      oben[0] * a + unten[0] * (1 - a),
      oben[1] * a + unten[1] * (1 - a),
      oben[2] * a + unten[2] * (1 - a),
      1,
    ];
  };
  const leuchte = ([r, g, b]: Farbe) => {
    const k = (v: number) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * k(r) + 0.7152 * k(g) + 0.0722 * k(b);
  };
  const grund = (el: Element): Farbe => {
    const schichten: Farbe[] = [];
    for (let e: Element | null = el; e; e = e.parentElement) {
      const c = lies(getComputedStyle(e).backgroundColor);
      if (c[3] > 0) schichten.push(c);
      if (c[3] >= 1) break;
    }
    let farbe = lies(getComputedStyle(document.body).backgroundColor);
    if (farbe[3] < 1) farbe = ueber(farbe, [255, 255, 255, 1]);
    for (let i = schichten.length - 1; i >= 0; i--) farbe = ueber(schichten[i]!, farbe);
    return farbe;
  };

  const funde: string[] = [];
  const gesehen = new Set<string>();
  const melde = (text: string) => {
    if (!gesehen.has(text)) funde.push(text);
    gesehen.add(text);
  };
  const name = (el: Element) =>
    (el.getAttribute("aria-label") || el.textContent || "")
      .trim()
      .replace(/\s+/g, " ")
      .slice(0, 40);

  for (const el of Array.from(document.body.querySelectorAll("*"))) {
    const stil = getComputedStyle(el);
    if (
      stil.visibility === "hidden" ||
      stil.display === "none" ||
      Number(stil.opacity) === 0
    )
      continue;
    const rahmen = el.getBoundingClientRect();
    if (!rahmen.width || !rahmen.height) continue;

    const hatText = Array.from(el.childNodes).some(
      (n) => n.nodeType === Node.TEXT_NODE && n.textContent!.trim(),
    );
    if (
      hatText &&
      !el.closest(
        '[aria-hidden="true"], svg, :disabled, [aria-disabled="true"], .nur-vorlesen',
      )
    ) {
      const hinten = grund(el);
      const vorn = ueber(lies(stil.color), hinten);
      const [hell, dunkel] = [leuchte(vorn), leuchte(hinten)].sort((a, b) => b - a);
      const kontrast = (hell! + 0.05) / (dunkel! + 0.05);
      const px = parseFloat(stil.fontSize);
      const gross = px >= 24 || (px >= 18.66 && Number(stil.fontWeight) >= 700);
      if (kontrast < (gross ? 3 : 4.5))
        melde(`Kontrast ${kontrast.toFixed(2)}:1 bei "${name(el)}"`);
    }

    if (
      el.matches(
        "button, a[href], input:not([type=hidden]), select, textarea, [role=button]",
      )
    ) {
      if (el.closest(".nur-vorlesen")) continue;
      const imSatz = el.tagName === "A" && stil.display === "inline";
      const kaestchen = el.matches("input[type=checkbox], input[type=radio]");
      const ziel = (kaestchen && el.closest("label")) || el;
      const flaeche = ziel.getBoundingClientRect();
      if (!imSatz && (flaeche.width < 24 || flaeche.height < 24))
        melde(
          `Ziel ${Math.round(flaeche.width)}×${Math.round(flaeche.height)} px bei "${name(el)}"`,
        );
    }
  }

  const wurzel = document.documentElement;
  if (wurzel.scrollWidth > wurzel.clientWidth)
    melde(
      `seitliches Scrollen: ${wurzel.scrollWidth} px Inhalt auf ${wurzel.clientWidth} px`,
    );
  return funde;
}

/** Läuft in der Seite, wie `messen`. */
function fokusMessen(): string[] {
  const bild = (el: Element) => {
    const s = getComputedStyle(el);
    return [
      s.outlineStyle,
      s.outlineWidth,
      s.outlineColor,
      s.boxShadow,
      s.borderColor,
    ].join("|");
  };
  const funde: string[] = [];
  const ziele = document.querySelectorAll<HTMLElement>(
    'button:not(:disabled), a[href], input:not([type=hidden]):not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
  );
  for (const el of Array.from(ziele)) {
    const rahmen = el.getBoundingClientRect();
    if (!rahmen.width || !rahmen.height || el.closest("[inert], [aria-hidden=true]"))
      continue;
    (document.activeElement as HTMLElement | null)?.blur();
    // Ein verstecktes Kästchen zeigt den Fokus an seiner sichtbaren Hülle
    // oder am Nachbarn - beides zählt.
    const umfeld = [el, el.parentElement, el.nextElementSibling].filter(
      (e): e is Element => e !== null,
    );
    const ohne = umfeld.map(bild).join("#");
    el.focus();
    if (document.activeElement !== el) continue;
    if (umfeld.map(bild).join("#") === ohne) {
      const name = (el.getAttribute("aria-label") || el.textContent || el.tagName)
        .trim()
        .replace(/\s+/g, " ")
        .slice(0, 40);
      funde.push(`kein sichtbarer Fokus bei "${name}"`);
    }
  }
  (document.activeElement as HTMLElement | null)?.blur();
  return funde;
}

test("ein alter Browser bekommt die übersetzte Fassung unter derselben Adresse", async ({
  page,
}) => {
  // Woran ihn die Weiche erkennt (kompat/plugin.ts): kein light-dark().
  await page.addInitScript(() => {
    const kennt = CSS.supports.bind(CSS);
    CSS.supports = (a: string, b?: string) =>
      b === undefined ? kennt(a) : !b.includes("light-dark") && kennt(a, b);
  });
  const fehler: string[] = [];
  page.on("pageerror", (e) => fehler.push(e.message));

  await page.goto("/anmelden?von=test");

  await expect(page.getByLabel("Benutzername")).toBeVisible();
  await expect(page).toHaveURL(/\/anmelden\?von=test$/);
  const quellen = await page.evaluate(() =>
    Array.from(document.scripts, (s) => s.getAttribute("src")).filter(Boolean),
  );
  expect(quellen.every((q) => q?.startsWith("/kompat/"))).toBe(true);
  expect(fehler).toEqual([]);
});
