import {
  expect,
  test,
  type Browser,
  type BrowserContext,
  type Page,
} from "@playwright/test";

/**
 * Ein Spieleabend zu zweit ohne Konto: zwei Handys, jedes mit eigenen
 * Cookies, und der Fernseher als Tafel. Die Tests bauen aufeinander auf.
 *
 * Wer anfängt, lost der Server aus - die Tests fragen deshalb die Handys,
 * wer dran ist, statt es vorauszusetzen.
 */

/** Nur fürs Einrichten der frischen Testumgebung - nie eine echte Installation. */
const EINRICHTUNG_PASSWORT = "spiele-abend-pferd-batterie";

let aaron: Page;
let lisa: Page;
let tafel: Page;
let tom: Page;
let mia: Page;
const kontexte: BrowserContext[] = [];
let code = "";

async function geraet(browser: Browser, breite: number, hoehe: number): Promise<Page> {
  const kontext = await browser.newContext({
    viewport: { width: breite, height: hoehe },
  });
  kontexte.push(kontext);
  return kontext.newPage();
}

/** Das Handy, das gerade dran ist, und das andere. */
async function reihenfolge(): Promise<[Page, Page]> {
  // Zwei Seiten lassen sich nicht in einem Locator verbinden - also fragen,
  // bis eine von beiden es sagt.
  const wer = async () =>
    (await aaron.getByText("Du bist dran").isVisible())
      ? "aaron"
      : (await lisa.getByText("Du bist dran").isVisible())
        ? "lisa"
        : "";
  await expect.poll(wer).not.toBe("");
  return (await wer()) === "aaron" ? [aaron, lisa] : [lisa, aaron];
}

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  aaron = await geraet(browser, 375, 812);
  lisa = await geraet(browser, 375, 812);
  tafel = await geraet(browser, 1280, 720);
  tom = await geraet(browser, 375, 812);
  mia = await geraet(browser, 375, 812);
});

/** Kein Handy scrollt seitwärts. */
async function ohneSeitwaerts(...handys: Page[]) {
  for (const handy of handys) {
    const breite = await handy.evaluate(() => document.documentElement.scrollWidth);
    expect(breite).toBeLessThanOrEqual(375);
  }
}

async function setzDich(handy: Page, name: string) {
  await handy.goto(`/modul/spiele/tisch?code=${code}`);
  const platz = handy.getByRole("form", { name: "Platz nehmen" });
  await platz.getByLabel("Dein Name").fill(name);
  await platz.getByRole("button", { name: "Platz nehmen" }).click();
}

/** Wählt die Spielart. Die Leiste oben klebt und deckt den Umschalter zu,
 * wenn Playwright ihn an den oberen Rand rollt - deshalb erst nach oben. */
async function spielart(handy: Page, name: string) {
  // Schon gewählt: nicht noch einmal klicken - eine laufende Uhr in der
  // Partie darüber lässt die lange Seite sonst nie ruhig genug stehen.
  if (await handy.getByRole("radio", { name }).isChecked()) return;
  await handy.evaluate(() => window.scrollTo(0, 0));
  await handy
    .getByRole("radiogroup", { name: "Spielart" })
    .getByText(name, { exact: true })
    .click();
  await expect(handy.getByRole("radio", { name })).toBeChecked();
}

/** Wer eine laufende Partie mitspielt, gibt auf (mit Rückfrage). */
async function gibAuf(handy: Page, knopf = "Aufgeben") {
  await handy.getByRole("button", { name: knopf, exact: true }).click();
  const frage = handy.getByRole("alertdialog");
  await frage.getByRole("button", { name: /Aufgeben|Beenden|Aufdecken/ }).click();
}

test.afterAll(async () => {
  for (const k of kontexte) await k.close();
});

test.describe("Ein Spieleabend", () => {
  test("die Installation wird eingerichtet", async ({ page }) => {
    // Eine frische Installation zeigt jedem die Ersteinrichtung - erst danach
    // sind die Spiele ohne Konto erreichbar.
    const token = process.env.E2E_EINRICHTUNGSTOKEN;
    expect(token, "E2E_EINRICHTUNGSTOKEN fehlt - siehe make e2e").toBeTruthy();
    await page.goto("/");
    await page.getByLabel("Einrichtungstoken").fill(token!);
    await page.getByLabel("Benutzername").fill("verwalter");
    await page.getByLabel("Passwort", { exact: true }).fill(EINRICHTUNG_PASSWORT);
    await page.getByLabel("Passwort wiederholen").fill(EINRICHTUNG_PASSWORT);
    await page.getByRole("button", { name: "Einrichten" }).click();
    await expect(page.getByRole("heading", { name: "Ersteinrichtung" })).toBeHidden();
  });

  test("Aaron macht einen Tisch auf, die Tafel und Lisa kommen dazu", async () => {
    await aaron.goto("/modul/spiele/start");
    const neu = aaron.getByRole("form", { name: "Neuer Tisch" });
    await neu.getByLabel("Dein Name").fill("Aaron");
    await neu.getByRole("button", { name: "Tisch aufmachen" }).click();
    await expect(aaron.getByText("Warte auf deinen Mitspieler")).toBeVisible();
    code = new URL(aaron.url()).searchParams.get("code") ?? "";
    expect(code).toMatch(/^[A-Z0-9]{5}$/);

    await tafel.goto(`/modul/spiele/tafel?code=${code}`);
    await expect(tafel.getByText(code).first()).toBeVisible();

    await lisa.goto(`/modul/spiele/tisch?code=${code}`);
    const platz = lisa.getByRole("form", { name: "Platz nehmen" });
    await platz.getByLabel("Dein Name").fill("Lisa");
    await platz.getByRole("button", { name: "Platz nehmen" }).click();

    // Ohne Neuladen: der Weckkanal sagt Aaron und der Tafel Bescheid.
    await expect(aaron.getByRole("button", { name: /^Vier gewinnt/ })).toBeVisible();
    await expect(tafel.getByRole("list", { name: "Am Tisch" })).toContainText("Lisa");
  });

  test("eine Partie Vier gewinnt bis zum Sieg", async () => {
    await aaron.getByRole("button", { name: /^Vier gewinnt/ }).click();
    await expect(tafel.getByRole("group", { name: "Brett" })).toBeVisible();

    const [erster, zweiter] = await reihenfolge();
    for (let runde = 0; runde < 3; runde++) {
      await erster.getByRole("button", { name: "In Spalte 1 einwerfen" }).click();
      await expect(zweiter.getByText("Du bist dran")).toBeVisible();
      await zweiter.getByRole("button", { name: "In Spalte 2 einwerfen" }).click();
      await expect(erster.getByText("Du bist dran")).toBeVisible();
    }
    await erster.getByRole("button", { name: "In Spalte 1 einwerfen" }).click();

    await expect(erster.getByText("Du gewinnst!")).toBeVisible();
    const sieger = erster === aaron ? "Aaron" : "Lisa";
    await expect(zweiter.getByText(`${sieger} gewinnt`)).toBeVisible();
    await expect(tafel.getByText(`${sieger} gewinnt`)).toBeVisible();
  });

  test("danach Schach - die Tafel zeigt jeden Zug", async () => {
    await lisa.getByRole("button", { name: /^Schach/ }).click();
    await expect(tafel.getByRole("group", { name: "Schachbrett" })).toBeVisible();

    const [weiss, schwarz] = await reihenfolge();
    await expect(weiss.getByText("Du spielst Weiß")).toBeVisible();
    await expect(schwarz.getByText("Du spielst Schwarz")).toBeVisible();
    // Schwarz am Zug hat nichts anzutippen.
    await expect(
      schwarz.getByRole("button", { name: "e7: schwarzer Bauer" }),
    ).toBeDisabled();

    await weiss.getByRole("button", { name: "e2: weißer Bauer" }).click();
    await weiss.getByRole("button", { name: "e4", exact: true }).click();
    await expect(tafel.getByRole("list", { name: "Züge" })).toContainText("e2-e4");
    await expect(schwarz.getByText("Du bist dran")).toBeVisible();
    await expect(tafel.getByRole("img", { name: "e4: weißer Bauer" })).toBeVisible();
  });

  test("am Desktop: großes Brett, daneben Spieler und Fernseher", async ({ browser }) => {
    // Derselbe Platz am Rechner - Aarons Handy wird kurz zum Bildschirm.
    await aaron.setViewportSize({ width: 1440, height: 900 });
    const brett = aaron.getByRole("group", { name: "Schachbrett" });
    await expect(brett).toBeVisible();
    const b = (await brett.boundingBox())!;
    // Vorher klebte ein Brett von 30rem links am Rand.
    expect(b.width).toBeGreaterThan(560);
    expect(b.y + b.height).toBeLessThanOrEqual(900);
    // Fernseher und Mitspieler stehen rechts daneben, ohne zu scrollen.
    const fernseher = aaron.getByRole("heading", { name: "Fernseher" });
    const f = (await fernseher.boundingBox())!;
    expect(f.x).toBeGreaterThan(b.x + b.width);
    expect(f.y).toBeLessThan(900);
    expect(
      await aaron.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(1440);
    await aaron.setViewportSize({ width: 375, height: 812 });

    // Die Startseite: Formulare links, die Spiele daneben in mehreren Spalten.
    const rechner = await geraet(browser, 1440, 900);
    await rechner.goto("/modul/spiele/start");
    const formular = (await rechner
      .getByRole("form", { name: "Neuer Tisch" })
      .boundingBox())!;
    const sammlung = rechner.getByRole("heading", { name: "Die Spiele" });
    await expect(sammlung).toBeVisible();
    const s = (await sammlung.boundingBox())!;
    expect(s.x).toBeGreaterThan(formular.x + formular.width);
    expect(s.y).toBeLessThan(400);
  });

  test("bei 375 px scrollt kein Handy seitwärts", async () => {
    await ohneSeitwaerts(aaron, lisa);
  });

  test("ein Dritter setzt sich dazu und schaut beim Duell nur zu", async () => {
    await setzDich(tom, "Tom");
    await expect(
      tom.getByText(/Du schaust zu - diese Partie spielen Aaron und Lisa/),
    ).toBeVisible();
    await expect(tom.getByRole("group", { name: "Schachbrett" })).toBeVisible();
    await expect(tom.getByRole("button", { name: "Aufgeben", exact: true })).toHaveCount(
      0,
    );
    // Ein Zuschauer kann nichts antippen.
    await expect(tom.getByRole("button", { name: /^e7:/ })).toHaveCount(0);
    await expect(aaron.getByRole("list", { name: "Am Tisch" })).toContainText("Tom");
    await expect(aaron.getByRole("list", { name: "Am Tisch" })).toContainText(
      "schaut zu",
    );
  });

  test("Kunterbunt: ein Doppeltipp legt oder zieht nur einmal", async () => {
    const [weiss] = await reihenfolge();
    await gibAuf(weiss);
    await aaron.getByRole("button", { name: /^Kunterbunt/ }).click();
    await expect(tafel.getByRole("img", { name: /^Stapel:/ })).toBeVisible();

    const [dran, anderer] = await reihenfolge();
    const hand = dran.getByRole("group", { name: "Deine Hand" });
    await expect(hand.getByRole("button")).toHaveCount(7);
    // Die Karten des anderen kommen nicht an.
    await expect(anderer.getByRole("img", { name: /: 7 Karten$/ })).toBeVisible();

    const frei = hand.locator("button:enabled").filter({ hasNotText: /✱|\+4/ });
    if ((await frei.count()) > 0) {
      await frei.first().dblclick();
      await expect(hand.getByRole("button")).toHaveCount(6);
    } else {
      await dran.getByRole("button", { name: "Karte ziehen" }).dblclick();
      await expect(hand.getByRole("button")).toHaveCount(8);
    }
    await ohneSeitwaerts(aaron, lisa, tom);
  });

  test("neu laden mitten in der Partie behält Platz und Hand", async () => {
    const vorher = await lisa
      .getByRole("group", { name: "Deine Hand" })
      .getByRole("button")
      .count();
    await lisa.reload();
    await expect(
      lisa.getByRole("group", { name: "Deine Hand" }).getByRole("button"),
    ).toHaveCount(vorher);
    await expect(lisa.getByRole("list", { name: "Am Tisch" })).toContainText("du");
  });

  test("allein: Tom spielt Minenfeld, die anderen schauen zu", async () => {
    await gibAuf(aaron);
    // Nach dem Aufgeben ist keine Karte mehr antippbar - auch nicht beim Sieger.
    await expect(lisa.getByText("Du bist dran")).toBeHidden();
    await expect(
      lisa.getByRole("group", { name: "Deine Hand" }).locator("button:enabled"),
    ).toHaveCount(0);
    await spielart(tom, "Allein");
    await tom.getByRole("button", { name: /^Minenfeld/ }).click();
    // Ein Rätsel vom Computer: erst die Frage, wie schwer.
    const wieSchwer = tom.getByRole("dialog", { name: "Minenfeld - wie schwer?" });
    await wieSchwer.getByRole("button", { name: /^Schwer/ }).click();
    await expect(tom.getByText(/das erste Feld ist immer sicher/)).toBeVisible();
    await expect(tom.getByText("Schwierigkeit: schwer")).toBeVisible();
    await expect(
      tom.getByRole("button", { name: /^Zeile 12, Spalte 12\b/ }),
    ).toBeVisible();
    await tom.getByRole("button", { name: /^Zeile 5, Spalte 5\b/ }).click();
    await expect(tom.getByText(/das erste Feld ist immer sicher/)).toBeHidden();
    // Das erste Feld ist aufgedeckt - und ein zweiter Tipp darauf geht nicht.
    const erstes = tom.getByRole("button", { name: /^Zeile 5, Spalte 5\b/ });
    await expect(erstes).not.toHaveAccessibleName(/verdeckt/);
    await expect(erstes).toBeDisabled();

    await expect(
      aaron.getByText(/Du schaust zu - diese Partie spielen Tom/),
    ).toBeVisible();
    await expect(aaron.getByRole("button", { name: /^Zeile 1, Spalte 1\b/ })).toHaveCount(
      0,
    );
    await ohneSeitwaerts(tom);

    await gibAuf(tom, "Spiel beenden");
    await expect(tom.getByText("Nicht geschafft")).toBeVisible();
  });

  test("zu viert: Schiffe im Team, und wer geht, lässt sein Team verlieren", async () => {
    await expect(aaron.getByRole("radio", { name: "2 gegen 2" })).toBeVisible();
    await spielart(aaron, "2 gegen 2");
    await expect(aaron.getByRole("button", { name: /^Schiffe im Team/ })).toBeDisabled();
    await expect(aaron.getByText(/fehlt noch eine Person/).first()).toBeVisible();

    await setzDich(mia, "Mia");
    await expect(aaron.getByRole("button", { name: /^Schiffe im Team/ })).toBeEnabled();
    await aaron.getByRole("button", { name: /^Schiffe im Team/ }).click();

    // Tom stellt für Team 1 auf - Aaron sieht dieselbe Flotte und meldet bereit.
    await tom.getByRole("button", { name: "Zufällig aufstellen" }).click();
    await expect(aaron.getByRole("button", { name: "Bereit" })).toBeEnabled();
    await aaron.getByRole("button", { name: "Bereit" }).click();
    await mia.getByRole("button", { name: "Zufällig aufstellen" }).click();
    await lisa.getByRole("button", { name: "Bereit" }).click();

    const handys = [aaron, lisa, tom, mia];
    const schuetze = async () => {
      for (const h of handys) if (await h.getByText("Du schießt").isVisible()) return h;
      return null;
    };
    await expect.poll(schuetze).not.toBeNull();
    const wer = (await schuetze())!;
    const partner = handys[(handys.indexOf(wer) + 2) % 4]!;
    await expect(partner.getByText(/schießt für euer Team/)).toBeVisible();

    await mia.getByRole("button", { name: "Tisch verlassen" }).click();
    await mia.getByRole("alertdialog").getByRole("button", { name: "Verlassen" }).click();
    await expect(aaron.getByText("Dein Team gewinnt!")).toBeVisible();
    await expect(lisa.getByText("Aaron & Tom gewinnen")).toBeVisible();
    await ohneSeitwaerts(aaron, lisa, tom);
  });

  test("Grenzsteine passen auch auf 375 px", async () => {
    await spielart(lisa, "Duell");
    await lisa.getByRole("button", { name: /^Grenzsteine/ }).click();
    await expect(aaron.getByRole("group", { name: "Grenzsteine" })).toBeVisible();
    await ohneSeitwaerts(aaron, lisa, tom);
  });

  test("Memory des Tages: jeder spielt sein eigenes, die offene Karte leuchtet", async () => {
    await gibAuf(lisa);
    await spielart(aaron, "Duell");
    await expect(aaron.getByRole("heading", { name: /Spiele des Tages/ })).toBeVisible();
    await aaron.getByRole("button", { name: /^Memory des Tages/ }).click();
    await expect(lisa.getByRole("button", { name: "Los", exact: true })).toBeVisible();

    await aaron.getByRole("button", { name: "Los", exact: true }).click();
    const karten = aaron.getByRole("group", { name: "Memory-Karten" });
    await karten.getByRole("button", { name: "Karte 1: verdeckt" }).click();
    await expect(
      karten.getByRole("button", { name: /^Karte 1: .+, aufgedeckt$/ }),
    ).toBeVisible();
    await expect(aaron.getByRole("timer")).toBeVisible();

    // Lisa sieht, dass Aaron spielt - sein Brett nicht.
    await expect(lisa.getByText("spielt gerade")).toBeVisible();
    await expect(lisa.getByRole("group", { name: "Memory-Karten" })).toHaveCount(0);
    await ohneSeitwaerts(aaron, lisa);
    await karten.getByRole("button", { name: "Karte 2: verdeckt" }).click();
    await expect(
      karten.getByRole("button", { name: /^Karte 2: .+, aufgedeckt$|^Karte 2: [^,]+$/ }),
    ).toBeVisible();
  });

  test("Blackjack: beide setzen, stehen, die Bank deckt auf", async () => {
    // Die Seite trägt inzwischen viele Spiele; das Setzen dauert am Handy.
    test.slow();
    // Memory des Tages läuft noch - es hält den Tisch nicht fest.
    await expect(
      aaron.getByRole("button", { name: "Aufgeben", exact: true }),
    ).toHaveCount(0);
    await spielart(aaron, "Duell");
    await aaron.getByRole("button", { name: /^Blackjack/ }).click();
    await aaron.getByRole("button", { name: "10 setzen" }).click();
    await lisa.getByRole("button", { name: "20 setzen" }).click();
    for (const handy of [aaron, lisa]) {
      await expect(handy.getByRole("group", { name: "Deine Hand" })).toBeVisible();
      const stehen = handy.getByRole("button", { name: "Stehen" });
      if (await stehen.isVisible()) await stehen.click();
    }
    await expect(aaron.getByText(/^Bank hat \d+/)).toBeVisible();
    await expect(tafel.getByRole("list", { name: "Chips" })).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("Poker: mitgehen, checken - dann kommt der Flop", async () => {
    await gibAuf(lisa);
    await spielart(lisa, "Duell");
    await lisa.getByRole("button", { name: /^Poker/ }).click();
    for (const handy of [aaron, lisa]) {
      await expect(handy.getByRole("status", { name: "Pott 15" })).toBeVisible();
    }
    const [zuerst, dann] = (await aaron
      .getByRole("button", { name: "Mitgehen (5)" })
      .isVisible())
      ? [aaron, lisa]
      : [lisa, aaron];
    // Die Karten des anderen bleiben zu.
    await expect(
      zuerst.getByRole("img", { name: "verdeckte Karte" }).first(),
    ).toBeVisible();
    await zuerst.getByRole("button", { name: "Mitgehen (5)" }).click();
    await dann.getByRole("button", { name: "Checken" }).click();
    await expect(tafel.getByText(/^Flop · Hand 1 von 16/)).toBeVisible();
    await expect(tafel.getByRole("group", { name: "Karten in der Mitte" })).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("Quiz des Tages: Los, und die erste Frage sieht nur, wer spielt", async () => {
    await gibAuf(aaron);
    await spielart(aaron, "Duell");
    await aaron.getByRole("button", { name: /^Quiz des Tages/ }).click();
    // Ohne Gemini-Schlüssel kommen die Fragen aus dem Vorrat.
    await expect(lisa.getByText("Heute aus dem eingebauten Fragenvorrat.")).toBeVisible();
    await aaron.getByRole("button", { name: "Los", exact: true }).click();
    await expect(aaron.getByText(/^Frage 1 von 3/)).toBeVisible();
    await expect(
      aaron.getByRole("button", { name: "Antworten", exact: true }),
    ).toBeVisible();
    await expect(lisa.getByText("spielt gerade")).toBeVisible();
    await expect(lisa.getByText(/^Frage 1 von 3/)).toHaveCount(0);
    await ohneSeitwaerts(aaron, lisa);
  });
  test("Seilschaft: verdeckte Würfel, offen an die Aufgabe gelegt", async () => {
    await spielart(aaron, "Teamwork");
    await aaron.getByRole("button", { name: /^Seilschaft/ }).click();
    await expect(tafel.getByRole("list", { name: "Aufgaben" })).toBeVisible();
    const zuerst = (await aaron
      .getByText("Du bist dran: Tipp einen deiner Würfel an.")
      .isVisible())
      ? aaron
      : lisa;
    await zuerst
      .getByRole("button", { name: /^Dein Würfel: \d$/ })
      .first()
      .click();
    await zuerst
      .getByRole("button", { name: /legen$/ })
      .first()
      .click();
    // Der gelegte Würfel ist offen - auf der Tafel und beim anderen.
    await expect(tafel.getByRole("img", { name: /^(Aaron|Lisa): \d$/ })).toBeVisible();
    await expect(zuerst.getByText(/legt - kein Wort!$/)).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("Mäxchen: verdeckt ansagen, der andere deckt auf", async () => {
    await gibAuf(aaron, "Lösung aufdecken");
    await spielart(lisa, "Duell");
    await lisa.getByRole("button", { name: /^Mäxchen/ }).click();
    const becher = (handy: Page) =>
      handy.getByRole("region", { name: "Unter deinem Becher" });
    await expect
      .poll(async () => (await becher(aaron).count()) + (await becher(lisa).count()))
      .toBe(1);
    const [ansager, anderer] = (await becher(aaron).isVisible())
      ? [aaron, lisa]
      : [lisa, aaron];
    await expect(becher(anderer)).toHaveCount(0);
    await ansager
      .getByRole("group", { name: "Ansagen" })
      .getByRole("button")
      .first()
      .click();
    await anderer.getByRole("button", { name: "Aufdecken" }).click();
    await expect(tafel.getByRole("region", { name: "Letzte Runde" })).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("Stadt, Land, Fluss: abgeben und gemeinsam werten", async () => {
    await gibAuf(lisa);
    await spielart(aaron, "Duell");
    await aaron.getByRole("button", { name: /^Stadt, Land, Fluss/ }).click();
    const buchstabe = (await tafel
      .getByLabel(/^Buchstabe /)
      .getAttribute("aria-label"))!.slice(-1);
    await aaron.getByRole("textbox", { name: "Stadt" }).fill(`${buchstabe}aaronstadt`);
    await lisa.getByRole("textbox", { name: "Stadt" }).fill(`${buchstabe}aaronstadt`);
    await lisa.getByRole("textbox", { name: "Tier" }).fill(`${buchstabe}lisatier`);
    await aaron.getByRole("button", { name: "Fertig - Stopp!" }).click();
    await expect(lisa.getByRole("timer")).toBeVisible();
    await lisa.getByRole("button", { name: "Abgeben" }).click();
    await expect(tafel.getByRole("table")).toBeVisible();
    // Dasselbe Wort: 5 für beide; allein in der Spalte: 20.
    await expect(tafel.getByRole("listitem", { name: "Aaron: 5 Punkte" })).toBeVisible();
    await expect(tafel.getByRole("listitem", { name: "Lisa: 25 Punkte" })).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("Ludo: würfeln, das Brett passt aufs Handy", async () => {
    await gibAuf(aaron);
    await spielart(aaron, "Duell");
    await aaron.getByRole("button", { name: /^Ludo/ }).click();
    await expect(tafel.getByRole("group", { name: "Ludo-Brett" })).toBeVisible();
    const zuerst = (await aaron.getByRole("button", { name: "Würfeln" }).isVisible())
      ? aaron
      : lisa;
    await zuerst.getByRole("button", { name: "Würfeln" }).click();
    await expect(zuerst.getByText(/würfelt eine \d/)).toBeVisible();
    await ohneSeitwaerts(aaron, lisa);
  });

  test("allein: ein Spiel des Tages mittags anfangen, der Stand bleibt", async ({
    browser,
  }) => {
    const ole = await geraet(browser, 375, 812);
    await ole.goto("/modul/spiele/start");
    const neu = ole.getByRole("form", { name: "Neuer Tisch" });
    await neu.getByLabel("Dein Name").fill("Ole");
    await neu.getByRole("button", { name: "Tisch aufmachen" }).click();
    await spielart(ole, "Allein");
    const heute = ole.getByRole("region", { name: /Spiele des Tages/ });
    await heute.getByRole("button", { name: /^Memory des Tages/ }).click();
    await ole.getByRole("button", { name: "Los", exact: true }).click();
    const karten = ole.getByRole("group", { name: "Memory-Karten" });
    await karten.getByRole("button", { name: "Karte 1: verdeckt" }).click();
    await expect(ole.getByText(/Dein Ergebnis ist aufgehoben/)).toBeVisible();
    await expect(ole.getByRole("button", { name: "Aufgeben", exact: true })).toHaveCount(
      0,
    );

    // Zwischendurch etwas anderes - danach geht es weiter, wo Ole war.
    await ole.getByRole("button", { name: /^Minenfeld/ }).click();
    await ole.getByRole("button", { name: /^Leicht/ }).click();
    await expect(ole.getByText(/das erste Feld ist immer sicher/)).toBeVisible();
    await gibAuf(ole, "Spiel beenden");
    await spielart(ole, "Allein");
    await ole
      .getByRole("region", { name: /Spiele des Tages/ })
      .getByRole("button", { name: /^Memory des Tages/ })
      .click();
    await expect(ole.getByRole("group", { name: "Memory-Karten" })).toBeVisible();
    await expect(ole.getByRole("button", { name: "Los", exact: true })).toHaveCount(0);
    await ohneSeitwaerts(ole);

    // Die Rangliste des Tages kennt Ole - ohne gemeinsamen Tisch.
    await ole.getByRole("link", { name: "Rangliste des Tages" }).click();
    const memory = ole.getByRole("list", { name: "Memory des Tages" });
    await expect(memory.getByRole("listitem").filter({ hasText: "Ole" })).toContainText(
      "spielt noch",
    );
    await expect(ole.getByRole("list", { name: "Gesamt" })).toContainText("Ole");
    await ohneSeitwaerts(ole);
  });
});
